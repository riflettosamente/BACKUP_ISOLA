"""
isola_controllore.py — il Controllore di Isola (separato dalla UI)
version: 0.4.2

Contiene SOLO la logica di coordinazione: ciclo di pensieri, gate di
presenza, sintesi in cache, avanzamento delle azioni. Nessun widget,
nessun import di Tk/CustomTkinter: e' la parte che deve poter girare
sotto un altro toolkit (preparazione alla migrazione PySide6).

La Finestra resta in isola_ui.py, che importa da QUI (senza cicli). I
nomi condivisi (costanti, STATI_INTUIZIONE, _leggi_jsonl) vivono qui e
vengono reimportati da isola_ui.

COMPATIBILITA': isola_ui.Controllore continua a esistere (re-export),
quindi `from isola_ui import Controllore` e `isola_ui.Controllore(...)`
funzionano come prima.
"""

from __future__ import annotations

import json
import logging
import queue
import random
import re
import threading
import time
from pathlib import Path
from typing import Any, Callable, Optional

from isola_cognitive_engine import (
    HOUSE_ROOM_NAMES,
    resolve_house_room,
    room_chat_label,
)
from isola_cognizione import Cognizione
from isola_conversazione import Conversazione
from isola_llm import PRIORITA_INTERPRETE
from isola_memoria import Memoria
from isola_posizioni import avviso_blocco, leggi_presenza

LOGGER = logging.getLogger(__name__)

# ---------------------------------------------------------------------
# RITORNO AL PUNTO DI PARTENZA (solo azioni chieste da Emi)
# ---------------------------------------------------------------------
# Se Emi le chiede di restare dove arriva, o se lo scopo stesso E'
# raggiungerlo, il ritorno non va aggiunto.
_RESTARE = re.compile(
    r"(?:resta|rimani|fermati|lascia)\s+(?:l[eì]|l[i']|dove\s+sei|in\s+quella\s+stanza|li\b)"
    r"|non\s+(?:tornare|torni|riporta)", re.IGNORECASE)
_RAGGIUNGERE = re.compile(
    r"raggiungimi|raggiungermi|mi\s+raggiungi|raggiungerla|vieni\s+(?:qui|da\s+me)"
    r"|unisciti|raggiungi\s+(?:emi|me)", re.IGNORECASE)
_RAGGIUNGERE_OBIETTIVO = re.compile(r"raggiunger\w*\s+(?:emi\b|me\b)|raggiungerla",
                                    re.IGNORECASE)


def _id_da_etichetta(etichetta: str) -> str:
    """Etichetta canonica ('camera da letto') -> id ('camera')."""
    cerca = str(etichetta or "").strip().lower()
    if not cerca:
        return ""
    return {str(v).lower(): k for k, v in HOUSE_ROOM_NAMES.items()}.get(cerca, "")


def _destinazione_piano(passi: list) -> str:
    """ID della stanza in cui il piano lascia Isola.

    Guarda SOLO i passi intent="muovi" con meta["luogo"]: sono gli unici
    che muovono Isola (regola FASE 5). Nessuna deduzione dal testo.
    """
    ultima = ""
    for passo in passi or []:
        if not isinstance(passo, dict):
            continue
        if str(passo.get("intent") or "").strip().lower() != "muovi":
            continue
        stanza = resolve_house_room(str(passo.get("luogo") or ""), "")
        if stanza:
            ultima = stanza
    return ultima


def prepara_ritorno(testo: str, outcome: dict, partenza: str,
                    posizione_emi: str = "", *, aggiungi: bool = True) -> str:
    """Aggiunge all'episodio il passo di ritorno al punto di partenza.

    Vale SOLO per le azioni nate da una richiesta di Emi: le iniziative
    autonome (rumori) non passano di qui. Il ritorno e' un vero passo
    intent="muovi" nello STESSO episodio, quindi la posizione si
    aggiorna con le regole normali del motore azioni.

    Non si aggiunge quando:
      - Emi chiede esplicitamente di restare dove arriva;
      - lo scopo dell'azione E' raggiungere (Emi o la destinazione);
      - la destinazione finale coincide con la posizione attuale di Emi;
      - il piano non lascia la stanza di partenza (o ci torna gia' da se').
    Se la posizione di Emi non e' disponibile, mantiene la regola precedente.
    Restituisce l'etichetta della stanza di ritorno, o "" se niente.
    """
    if not isinstance(outcome, dict) or not outcome.get("azione"):
        return ""
    id_partenza = _id_da_etichetta(partenza)
    if not id_partenza:
        return ""                       # posizione di partenza ignota
    richiesta = str(testo or "")
    if _RESTARE.search(richiesta):
        return ""
    if _RAGGIUNGERE.search(richiesta) or _RAGGIUNGERE_OBIETTIVO.search(
            str(outcome.get("obiettivo") or "")):
        return ""
    passi = outcome.get("passi")
    if not isinstance(passi, list) or not passi:
        return ""
    destinazione = _destinazione_piano(passi)
    if not destinazione:
        # In modalità progressiva la prima fase può essere locale e una
        # fase successiva può spostare Isola. Conserviamo l'intenzione di
        # rientro: al termine verrà verificata la posizione effettiva.
        return room_chat_label(id_partenza) if not aggiungi else ""
    id_emi = resolve_house_room(str(posizione_emi or ""), "")
    if id_emi and destinazione == id_emi:
        LOGGER.info(
            "ritorno non pianificato: destinazione %s coincide con la "
            "posizione attuale di Emi", room_chat_label(id_emi))
        return ""
    if destinazione == id_partenza:
        return ""                       # non si allontana, o gia' torna
    etichetta = room_chat_label(id_partenza)
    if not aggiungi:
        # In modalità progressiva il ritorno è una fase finale futura:
        # restituiamo la destinazione senza inserirla nel piano iniziale.
        LOGGER.info("ritorno rinviato a fase finale: %s", etichetta)
        return etichetta
    passo = {"testo": f"Torno in {etichetta}.", "durata": 3.0,
             "intent": "muovi", "oggetto": "", "luogo": etichetta}
    passi.append(dict(passo))
    # se c'e' un imprevisto, i suoi passi sostituiscono la coda del
    # piano: il ritorno va aggiunto anche li', altrimenti si perde
    imprevisto = outcome.get("imprevisto")
    if isinstance(imprevisto, dict) and isinstance(
            imprevisto.get("passi_dopo"), list) and imprevisto["passi_dopo"]:
        imprevisto["passi_dopo"].append(dict(passo))
    LOGGER.info("ritorno pianificato: %s", etichetta)
    return etichetta


def json_loads(testo: str) -> dict:
    import json

    return json.loads(testo)


# Stati che il motore scrive davvero nelle intuizioni.
STATI_INTUIZIONE = ("AVAILABLE", "RESTING", "ARCHIVED")

# Stessa finestra del motore originale (_schedule_next_thought).
PAUSA_PENSIERO_MS = (90_000, 180_000)

ATTESA_RIPOSO_MS = 8_000

# ---------------------------------------------------------------------
# FASE H24-1 — INIZIATIVA AUTONOMA (il "quando", non il "come")
# ---------------------------------------------------------------------
# Quanto deve stare ferma Emi prima che Isola possa pensare a qualcosa
# di proprio. Molto piu' lunga dell'attesa del riposo della chat (8 s):
# qui si aspetta che la conversazione sia davvero finita.
INIZIATIVA_RIPOSO_S = 300
# Minimo fra due richieste: evita di interpellare il pianificatore a
# ogni tick (il tick gira ogni 500 ms).
INIZIATIVA_INTERVALLO_S = 240

# --- SINTESI DEI DESIDERI (opzione B, provata a v1.19.0) ---
# Il modello esprime in PRIMA PERSONA cio' che Isola vuole, non cio' che
# ha capito: la nota di progresso (traccia_nota) descrive il lavoro
# cognitivo, non il desiderio. Una chiamata per traccia, poi cache.
SINTESI_FILE = "isola_desideri_sintesi.json"   # {id: {sintesi, data}}

SINTESI_TEMPERATURE = 0.2

SINTESI_MAX_TOKEN = 80

SINTESI_TENTATIVI = 3                          # max prove per traccia, a sessione

SINTESI_PROMPT = """Sei un editor fedele. Ricevi un pensiero scritto in prima persona da Isola ed estrarre UNA SOLA frase che esprima cio' che Isola DESIDERA in quel momento.
REGOLE
- Prima persona, come Isola: "Vorrei...", "Voglio...", "Mi piacerebbe..."
- Esprimi il DESIDERIO, non cio' che ha capito, non il progresso cognitivo, non una descrizione della scena.
- Massimo 30 parole. Niente virgolette, niente markdown, niente spiegazioni.
- Se nel testo non emerge un desiderio identificabile, rispondi esattamente: NESSUN DESIDERIO
Rispondi solo con la frase."""

def _leggi_jsonl(percorso: Path) -> list[dict]:
    """Lettura in sola di un JSONL del motore. Nessuna scrittura."""
    try:
        if not percorso.exists():
            return []
        out = []
        for riga in percorso.read_text(
            encoding="utf-8", errors="replace"
        ).splitlines():
            riga = riga.strip()
            if riga:
                try:
                    out.append(json_loads(riga))
                except Exception:  # noqa: BLE001
                    continue
        return out
    except OSError:
        return []

class Controllore:
    """Coordinazione dei motori + lettura degli archivi. Nessun widget."""

    def __init__(
        self,
        cognizione: Cognizione,
        conversazione: Conversazione,
        memoria: Memoria,
        *,
        azioni: Optional[Any] = None,
        mostra_pensiero: Optional[Callable[..., None]] = None,
        mostra_risposta: Optional[Callable[..., None]] = None,
        mostra_stato: Optional[Callable[[str], None]] = None,
        pausa_ms: tuple[int, int] = PAUSA_PENSIERO_MS,
        attesa_riposo_ms: int = ATTESA_RIPOSO_MS,
        rand: Optional[random.Random] = None,
    ) -> None:
        self.cognizione = cognizione
        self.conversazione = conversazione
        self.memoria = memoria
        # Il motore delle azioni (fase 6). Opzionale: se manca, SEZ-07
        # mostra "modulo assente" invece di esplodere (isola_azioni.py
        # e' un componente opzionale anche nello shell).
        self.azioni = azioni
        # La chat riceve il registro direttamente dalla fonte autorevole:
        # Controllore + episodio del motore + resoconti SQLite.
        self.conversazione.fonte_azioni = self.registro_azioni

        self._mostra_pensiero = mostra_pensiero or (lambda *a, **k: None)
        self._mostra_risposta = mostra_risposta or (lambda *a, **k: None)
        self._mostra_stato = mostra_stato or (lambda *a: None)

        self._pausa = pausa_ms
        self._attesa_riposo = attesa_riposo_ms / 1000.0
        self._rand = rand or random.Random()

        self._chiuso = threading.Event()
        self._in_corso = threading.Event()
        self._coda_pensieri: "queue.Queue[tuple]" = queue.Queue()

        self._ultimo_messaggio = 0.0
        self._prossimo_pensiero = 0.0
        # --- FASE H24-1: iniziativa autonoma ---
        # Il "come" non sta qui: viene eseguito dal CicloPonte, che possiede
        # gia' pianificatore, motore azioni e mutex. Senza callback, nessuna
        # iniziativa viene mai richiesta.
        self.iniziativa: Optional[Callable[[], bool]] = None
        self._ultima_iniziativa = 0.0
        self._riposo_da = 0.0
        self._thread: Optional[threading.Thread] = None
        self._thread_invio: Optional[threading.Thread] = None

        # --- da dove parte il prossimo pensiero (vedi _prossimo_trigger) ---
        self._primo_pensiero = True      # primo della sessione -> CONTESTO CORPOREO
        self._ripresa_dopo_chat = False  # dopo che Emi ha finito -> CONTESTO CORPOREO

        # --- avanzamento azioni (PARTE AC sez.89): scadenza del passo ---
        self._azione_scadenza = 0.0
        # FASE 2: le rivalutazioni vengono calcolate in background dal
        # CicloPonte e applicate soltanto nel tick del Controllore.
        self.rivalutatore: Optional[Callable[[str], bool]] = None
        self.prenota_pianificatore: Optional[Callable[[], bool]] = None
        self.rilascia_pianificatore: Optional[Callable[[], None]] = None
        self._decisioni_progressive: "queue.Queue[tuple[str, Optional[dict]]]" = queue.Queue()
        self._decisione_richiesta_id = ""
        self._decisione_ritenta = 0.0
        self._decisione_fallimenti: dict[str, int] = {}
        self._decisione_sospesa = False

        # --- sintesi dei desideri (opzione B): cache + coda in background ---
        self._mx_sintesi = threading.Lock()
        self._sintesi: Optional[dict] = None          # {id: {sintesi, data}}
        self._sintesi_fila: list[tuple[str, str]] = []  # [(id, testo)]
        self._thread_sintesi: Optional[threading.Thread] = None
        self._tentativi: dict[str, int] = {}     # id -> prove fatte (max3)

    # ------------------------------------------------------------------
    # Stato della chat — chat_attiva e' l'unica fonte di verita'
    # ------------------------------------------------------------------
    @property
    def chat_attiva(self) -> bool:
        return self.cognizione.chat_attiva

    @property
    def sta_scrivendo(self) -> bool:
        """True finche' la risposta di Isola e' in produzione.

        E' la condizione dell'indicatore "Isola sta scrivendo" in chat:
        mentre e' vera, il flusso dei PENSIERI resta fermo (generazione
        e animazione). Thread-safe: is_alive() non tocca la UI.
        """
        thread = self._thread_invio
        return bool(thread and thread.is_alive())

    # ------------------------------------------------------------------
    # SINTESI DEI DESIDERI — una chiamata per traccia, poi cache.
    # Tutta la logica sta qui (Controllore = coordinazione): il modulo
    # non tocca il motore, non tocca i JSONL originali e non blocca mai
    # il thread della UI.
    # ------------------------------------------------------------------
    def _percorso_sintesi(self) -> Path:
        return Path(self.memoria.uploads) / SINTESI_FILE

    def carica_sintesi(self) -> dict:
        """Cache {id -> {sintesi, data}}. Letta una volta, poi in memoria."""
        if self._sintesi is None:
            try:
                dati = json.loads(self._percorso_sintesi().read_text(encoding="utf-8"))
                self._sintesi = dati if isinstance(dati, dict) else {}
            except (OSError, ValueError):
                self._sintesi = {}
        return self._sintesi

    def sintesi_di(self, traccia_id: str) -> str:
        """La sintesi gia' calcolata, oppure '' (nessuna).

        Un record {"nessuno": True} (il modello ha dichiarato NESSUN
        DESIDERIO) NON e' una sintesi: qui ritorna '' e la traccia viene
        esclusa dal pannello con desiderio_escluso().
        """
        voce = self.carica_sintesi().get(str(traccia_id))
        if not isinstance(voce, dict):
            return ""
        return str(voce.get("sintesi") or "")

    def desiderio_escluso(self, traccia_id: str) -> bool:
        """True se il modello ha dichiarato NESSUN DESIDERIO per questa
        traccia: non la si mostra e non la si riprova (il testo non
        cambia)."""
        voce = self.carica_sintesi().get(str(traccia_id))
        return bool(isinstance(voce, dict) and voce.get("nessuno"))

    def _salva_sintesi(self) -> None:
        try:
            percorso = self._percorso_sintesi()
            percorso.parent.mkdir(parents=True, exist_ok=True)
            tmp = percorso.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(self.carica_sintesi(), ensure_ascii=False,
                                      indent=2), encoding="utf-8")
            tmp.replace(percorso)
        except OSError:
            LOGGER.exception("Cache sintesi non scritta")

    def chiedi_sintesi(self, coppie: list[tuple[str, str]]) -> None:
        """Accoda le sintesi mancanti e le calcola in background.

        Mai bloccante: e' chiamata dal tick della finestra. Un id gia'
        nella cache o gia' in fila non viene riaccodato (anche se il
        tentativo e' fallito: una sola prova per traccia, per non
        martellare il modello).
        """
        if not coppie:
            return
        cache = self.carica_sintesi()
        with self._mx_sintesi:
            in_fila = {i for i, _ in self._sintesi_fila}
            for tid, testo in coppie:
                if (not tid or not testo or tid in cache or tid in in_fila
                        or self._tentativi.get(tid, 0) >= SINTESI_TENTATIVI):
                    continue
                in_fila.add(tid)
                self._sintesi_fila.append((tid, testo))
            if not self._sintesi_fila:
                return
            if self._thread_sintesi and self._thread_sintesi.is_alive():
                return
            self._thread_sintesi = threading.Thread(
                target=self._lavora_sintesi, daemon=True, name="isola-sintesi")
            self._thread_sintesi.start()

    def _lavora_sintesi(self) -> None:
        """Worker: una richiesta alla volta, priorita' la piu' bassa.

        PRIORITA_INTERPRETE: se Emi scrive, la chat la annulla da sola.
        """
        while True:
            with self._mx_sintesi:
                if not self._sintesi_fila:
                    self._thread_sintesi = None
                    return
                tid, testo = self._sintesi_fila.pop(0)
            try:
                payload = {
                    "model": self.cognizione.llm.model,
                    "temperature": SINTESI_TEMPERATURE,
                    "max_tokens": SINTESI_MAX_TOKEN,
                    "stream": False,
                    "messages": [
                        {"role": "system", "content": SINTESI_PROMPT},
                        {"role": "user", "content": testo},
                    ],
                }
                esito = self.cognizione.llm.esegui(
                    payload, PRIORITA_INTERPRETE, stream=False)
                contenuto = str(
                    ((esito or {}).get("message") or {}).get("content") or ""
                ).strip()
                if not contenuto:
                    # nessuna risposta: si riprova, ma al massimo
                    # SINTESI_TENTATIVI volte per non martellare il modello
                    with self._mx_sintesi:
                        self._tentativi[tid] = self._tentativi.get(tid, 0) + 1
                    continue
                risposta = " ".join(contenuto.split())
                # NESSUN DESIDERIO: il modello dichiara che nel testo non
                # c'e' un desiderio identificabile. NON si salva come
                # sintesi, NON si mostra nel pannello, e non si riprova
                # (intuition_desire non cambia): si registra la decisione.
                if risposta.strip(".!? ").upper() == "NESSUN DESIDERIO":
                    with self._mx_sintesi:
                        self.carica_sintesi()[tid] = {
                            "nessuno": True,
                            "data": time.strftime("%Y-%m-%d %H:%M:%S"),
                        }
                        self._salva_sintesi()
                        self._tentativi[tid] = SINTESI_TENTATIVI
                    LOGGER.info("Desiderio %s: NESSUN DESIDERIO dichiarato",
                                tid[:12])
                    continue
                with self._mx_sintesi:
                    self.carica_sintesi()[tid] = {
                        "sintesi": risposta,
                        "data": time.strftime("%Y-%m-%d %H:%M:%S"),
                    }
                    self._salva_sintesi()
                LOGGER.info("Sintesi desiderio %s: %s", tid[:12],
                            risposta[:70])
            except Exception:      # noqa: BLE001 — il ciclo non muore
                with self._mx_sintesi:
                    self._tentativi[tid] = self._tentativi.get(tid, 0) + 1
                LOGGER.exception("Sintesi desiderio %s fallita", tid[:12])

    def segnala_attivita_chat(self, motivo: str = "chat in corso") -> None:
        self.cognizione.segnala_attivita(motivo)
        self._ultimo_messaggio = time.monotonic()
        self._mostra_stato(f"Chat attiva — {motivo}")

    def segnala_riposo_chat(self) -> None:
        if not self.cognizione.chat_attiva:
            return
        self.cognizione.segnala_riposo()
        # il pensiero che seguira' riparte dal corpo, come nel motore
        # originale ("RIPRESA DOPO ATTIVITA")
        self._ripresa_dopo_chat = True
        self._mostra_stato("A riposo — il flusso di pensiero riprende")

    # ------------------------------------------------------------------
    # LETTURA DEGLI ARCHIVI (sola lettura, nessuna scrittura)
    # ------------------------------------------------------------------
    def pensieri(self, limite: int = 40) -> list[dict]:
        """Ultimi pensieri da isola_thoughts.jsonl, dal piu' recente."""
        try:
            records = _leggi_jsonl(Path(self.cognizione.thoughts_file))
        except Exception:  # noqa: BLE001
            return []
        return records[-limite:][::-1] if limite else records[::-1]

    def ultima_modalita(self) -> str:
        """La modalita' (flash | normale | profondo) dell'ultimo pensiero.

        NON e' nel tuple di generate_thought_via_lm_studio: sta solo
        nel record JSONL, quindi si legge dal file.
        """
        records = self.pensieri(limite=1)
        return str(records[0].get("modalita") or "") if records else ""

    def intuizioni(self) -> list[dict]:
        """Tutte le intuizioni con il loro STATO REALE."""
        try:
            return _leggi_jsonl(Path(self.cognizione.intuitions_file))
        except Exception:  # noqa: BLE001
            return []

    def stato_interiore(self) -> list[str]:
        """Le tracce aperte che il motore scrive in isola_stato_interiore.txt.

        Formato: "[CATEGORIA] testo" — una riga per traccia.
        """
        try:
            percorso = Path(self.cognizione.interior_state_file)
            if not percorso.exists():
                return []
            return [
                riga.strip()
                for riga in percorso.read_text(
                    encoding="utf-8", errors="replace"
                ).splitlines()
                if riga.strip()
            ]
        except OSError:
            return []

    def desideri(self) -> list[dict]:
        """Desideri e impulsi: tracce con categoria DESIDERIO.

        Le lette da isola_stato_interiore.txt sono gia' pronte; qui si
        integrano con le tracce archiviate di categoria DESIDERIO, che
        sono la fonte completa.
        """
        fuori = []
        for record in self.intuizioni():
            if record.get("status") == "ARCHIVED":
                continue
            categoria = str(record.get("category") or "")
            libero = str(record.get("category_free") or "")
            if categoria == "DESIDERIO" or libero.upper() == "DESIDERIO":
                fuori.append(record)
        return fuori

    def statistiche_memoria(self) -> dict:
        """Conteggi per il pannello MEMORIA. Nessun contenuto."""
        try:
            rapporto = self.memoria.rapporto()
            messaggi = rapporto.get("messaggi", {})
        except Exception:  # noqa: BLE001
            messaggi = {}
        pensieri = len(_leggi_jsonl(Path(self.cognizione.thoughts_file)))
        intuizioni = self.intuizioni()
        per_stato = {s: 0 for s in STATI_INTUIZIONE}
        for record in intuizioni:
            stato = str(record.get("status") or "AVAILABLE")
            per_stato[stato] = per_stato.get(stato, 0) + 1
        return {
            "messaggi": int(messaggi.get("totale", 0)),
            "pensieri": pensieri,
            "intuizioni": len(intuizioni),
            "per_stato": per_stato,
            "desideri": len(self.desideri()),
            "tracce_aperte": len(self.stato_interiore()),
        }

    # ------------------------------------------------------------------
    # Ciclo
    # ------------------------------------------------------------------
    def accoda_decisione_progressiva(
        self, episode_id: str, decisione: Optional[dict]
    ) -> None:
        """Riceve dal worker una decisione senza toccare il motore."""
        self._decisioni_progressive.put((str(episode_id or ""), decisione))

    def _applica_decisioni_progressive(self) -> None:
        """Applica nel tick le decisioni prodotte da Gemma."""
        while True:
            try:
                episode_id, decisione = self._decisioni_progressive.get_nowait()
            except queue.Empty:
                return
            episodio = getattr(self.azioni, "episode", None) if self.azioni else None
            if (
                not isinstance(episodio, dict)
                or episodio.get("id") != episode_id
                or not episodio.get("staged")
                or episodio.get("status") != "IN_ATTESA_DI_DECISIONE"
            ):
                continue
            self._decisione_richiesta_id = ""
            # FASE H24: anche qui la chat segue l'origine dell'episodio.
            parla = self._parla_in_chat(episodio)
            if not isinstance(decisione, dict):
                tentativi = self._decisione_fallimenti.get(episode_id, 0) + 1
                self._decisione_fallimenti[episode_id] = tentativi
                LOGGER.warning(
                    "Rivalutazione episodio %s senza esito valido (%s/3)",
                    episode_id[:12], tentativi,
                )
                if tentativi >= 3:
                    # L'episodio resta IN_ATTESA_DI_DECISIONE: nessun
                    # completamento inventato e nessuna chiamata infinita.
                    self._decisione_sospesa = True
                    messaggio = (
                        "La valutazione si è interrotta perché non ricevo "
                        "una risposta valida. L'attività resta in sospeso. "
                        "Scrivimi «riprova» quando vuoi che continui."
                    )
                    if parla:
                        self._mostra_risposta(messaggio)
                    else:
                        LOGGER.info("iniziativa silente: %s", messaggio[:60])
                else:
                    self._decisione_ritenta = time.monotonic() + (10.0 * tentativi)
                continue
            esito = str(decisione.get("esito") or "")
            episodio["decision_note"] = ""
            if esito == "continua":
                self._decisione_fallimenti.pop(episode_id, None)
                self._decisione_sospesa = False
                evento = self.azioni.append_phase({
                    "obiettivo_fase": decisione.get("obiettivo_fase", ""),
                    "passi": decisione.get("passi", []),
                })
                if not evento.ok:
                    LOGGER.warning("Nuova fase rifiutata: %s", evento.reason)
                    if evento.reason in ("repeated_phase", "phase_limit", "goal_mismatch"):
                        # Arresto sicuro: non eseguire fasi ripetitive,
                        # oltre il limite o estranee alla richiesta originale.
                        fermata = self.azioni.cancel(evento.display)
                        if fermata.ok:
                            if evento.reason == "goal_mismatch":
                                messaggio = (
                                    "Mi fermo: la fase proposta non è collegata "
                                    "con sufficiente chiarezza alla richiesta iniziale. "
                                    "Non l'ho eseguita e il compito resta incompleto."
                                )
                            elif evento.reason == "phase_limit":
                                messaggio = (
                                    "Mi fermo: ho raggiunto il limite di fasi. "
                                    "Il compito non viene dichiarato completato."
                                )
                            else:
                                messaggio = (
                                    "Mi fermo: la prossima fase ripete un'attività "
                                    "già svolta. Il compito non viene dichiarato completato."
                                )
                            episodio["final_display"] = messaggio
                            if parla:
                                self._mostra_risposta(messaggio)
                            else:
                                LOGGER.info("iniziativa silente: %s",
                                            messaggio[:60])
                            self._salva_resoconto(episodio)
                        self._decisione_fallimenti.pop(episode_id, None)
                    else:
                        self._decisione_ritenta = time.monotonic() + 15.0
                else:
                    messaggio = (
                        f"Proseguo: {decisione.get('obiettivo_fase') or episodio.get('goal')}"
                    )
                    if parla:
                        self._mostra_risposta(messaggio)
                    else:
                        LOGGER.info("iniziativa silente: %s", messaggio[:60])
                continue
            if esito == "chiarimento":
                self._decisione_fallimenti.pop(episode_id, None)
                evento = self.azioni.wait_staged_for_emi(
                    str(decisione.get("domanda") or "Mi serve un chiarimento per proseguire.")
                )
                if evento.ok:
                    if parla:
                        self._mostra_risposta(evento.display)
                    else:
                        LOGGER.info("iniziativa silente (chiarimento): %s",
                                    evento.display)
                continue
            if esito == "completato":
                self._decisione_fallimenti.pop(episode_id, None)
                # L'eventuale ritorno viene gestito come ultima fase, non
                # confuso con il completamento del compito principale.
                ritorno = str(episodio.get("ritorno") or "").strip()
                partenza = str(episodio.get("partenza") or "").strip()
                posizione = ""
                try:
                    posizione = leggi_presenza(
                        getattr(self.cognizione, "uploads_dir", None)
                    ).isola or ""
                except Exception:  # noqa: BLE001
                    pass
                if ritorno and partenza and posizione and posizione.lower() != partenza.lower():
                    evento = self.azioni.append_phase({
                        "_finale": True,
                        "obiettivo_fase": f"Rientrare in {partenza}",
                        "conclusione": str(
                            decisione.get("conclusione") or "Ho completato l'attività."
                        ),
                        "passi": [{
                            "testo": f"Torno in {partenza}.",
                            "durata": 3.0, "intent": "muovi",
                            "oggetto": "", "luogo": partenza,
                        }],
                    })
                    if evento.ok:
                        messaggio = f"Ho concluso il compito. Ora torno in {partenza}."
                        if parla:
                            self._mostra_risposta(messaggio)
                        else:
                            LOGGER.info("iniziativa silente: %s", messaggio)
                        continue
                evento = self.azioni.finish_staged(
                    str(decisione.get("conclusione") or "Ho completato l'attività.")
                )
                if evento.ok:
                    if parla:
                        self._mostra_risposta(f"✓ {evento.display}")
                    else:
                        LOGGER.info("iniziativa silente (completata): %s",
                                    evento.display)
                    self._salva_resoconto(episodio)
                continue
            LOGGER.warning("Esito progressivo sconosciuto: %s", esito)

    def _richiedi_decisione_progressiva(self) -> None:
        episodio = getattr(self.azioni, "episode", None) if self.azioni else None
        if (
            not isinstance(episodio, dict)
            or not episodio.get("staged")
            or episodio.get("status") != "IN_ATTESA_DI_DECISIONE"
        ):
            return
        episode_id = str(episodio.get("id") or "")
        if not episode_id or self._decisione_richiesta_id == episode_id:
            return
        if time.monotonic() < self._decisione_ritenta:
            return
        callback = self.rivalutatore
        if callback is None or self._decisione_sospesa:
            return
        try:
            if callback(episode_id):
                self._decisione_richiesta_id = episode_id
        except Exception:  # noqa: BLE001
            LOGGER.exception("Richiesta di rivalutazione progressiva fallita")
            self._decisione_ritenta = time.monotonic() + 5.0

    def _avanza_azioni(self) -> None:
        """Fa avanzare l'episodio di azione (PARTE AC, sez.89).

        Pilota begin_current_step() / complete_current_step() con le
        DURATE REALI del motore (duration / time_scale). NESSUN thread
        nuovo: gira nel tick, in main thread.

        - episodio non in corso          -> niente
        - passo non iniziato             -> begin + scadenza reale
        - scadenza raggiunta             -> complete (che aggiorna la
          stanza e, se il piano e' finito, chiama da solo
          _complete_episode)
        - eventi in cronologia           -> passo concluso, attesa di Emi,
          azione conclusa (l'avvio lo mostra gia' _applica_esito)
        """
        azioni = getattr(self, "azioni", None)
        if azioni is None:
            return
        try:
            vista = azioni.current_view()
        except Exception:  # noqa: BLE001
            LOGGER.exception("current_view fallito")
            return
        if vista.get("status") == "IN_ATTESA_DI_DECISIONE":
            self._richiedi_decisione_progressiva()
            return
        if vista.get("status") != "IN_CORSO":
            return
        episodio = getattr(azioni, "episode", None) or {}
        indice = int(episodio.get("current_index", 0))
        piano = episodio.get("plan") or []
        if not (0 <= indice < len(piano)):
            return
        passo = piano[indice]

        if not episodio.get("step_started"):
            try:
                evento = azioni.begin_current_step()
            except Exception:  # noqa: BLE001
                LOGGER.exception("begin_current_step fallito")
                return
            if not evento.ok:
                return                      # es. attesa di Emi: non avanza
            durata = float(passo.get("duration", 0.0))
            self._azione_scadenza = (
                time.monotonic()
                + max(0.0, float(azioni.real_seconds_for(durata)))
            )
            return

        if time.monotonic() < self._azione_scadenza:
            return                          # il passo sta ancora durando
        try:
            evento = azioni.complete_current_step()
        except Exception:  # noqa: BLE001
            LOGGER.exception("complete_current_step fallito")
            return
        if not evento.ok:
            return
        # eventi significativi nella cronologia di Isola. La chat e'
        # riservata agli episodi chiesti da Emi: le attivita' di Isola
        # (requester="isola") restano silenti e finiscono nel log.
        parla = self._parla_in_chat(episodio)
        if evento.event_type == "EPISODE_COMPLETED":
            if parla:
                self._mostra_risposta(f"✓ {evento.display}")
            else:
                LOGGER.info("episodio di Isola completato (silente): %s",
                            evento.display)
            # FASE 7: il resoconto FEDELE dell'episodio entra in SQLite.
            # Deriva solo dai dati reali (richiesta, obiettivo, passi
            # previsti/completati, esito): non lo inventa Gemma. UNA
            # scrittura per episodio — questo ramo scatta una volta
            # sola, perche' poi lo stato non e' piu' IN_CORSO e il tick
            # esce prima (nessuna duplicazione).
            self._salva_resoconto(episodio)
        elif evento.event_type == "WAITING_EMI":
            if parla:
                self._mostra_risposta(str(evento.display))
            else:
                LOGGER.info("episodio di Isola in attesa (silente): %s",
                            evento.display)
        elif evento.event_type == "STEP_COMPLETED":
            if parla:
                self._mostra_risposta(f"✓ {evento.display}")
            else:
                LOGGER.info("passo di Isola completato (silente): %s",
                            evento.display)
        elif evento.event_type == "PHASE_COMPLETED":
            LOGGER.info("Fase progressiva completata: %s", evento.display)
            self._richiedi_decisione_progressiva()

    # ------------------------------------------------------------------
    # FASE H24 — silenzio in chat per le attivita' di Isola
    # ------------------------------------------------------------------
    @staticmethod
    def _parla_in_chat(episodio: Any) -> bool:
        """True se gli eventi di QUESTO episodio possono parlare a Emi.

        L'origine e' il campo `requester` dell'episodio, non il testo del
        messaggio: le attivita' con requester="isola" (iniziativa autonoma
        H24 e reazioni ai rumori) restano completamente silenziose nella
        chat, ne' all'avvio, ne' ai singoli passi, ne' alla conclusione o
        all'annullamento. L'avanzamento resta visibile nel TAB AZIONE, che
        legge il motore, e il resoconto fedele finisce comunque in SQLite.
        Gli episodi con requester="emi" (richieste di Emi) e quelli senza
        campo (casi precedenti) mantengono il comportamento di sempre.
        """
        try:
            return str((episodio or {}).get("requester") or "emi") == "emi"
        except Exception:  # noqa: BLE001 — mai zittire Emi per un dubbio
            return True

    def registro_azioni(self) -> str:
        """Vista breve e verificabile delle azioni per il prompt chat.

        Lo stato corrente arriva dall'episodio del motore; gli episodi
        terminali arrivano dai resoconti salvati in SQLite. Nessun testo
        generato dal modello viene promosso a prova di esecuzione.
        """
        righe: list[str] = []
        episodio = getattr(self.azioni, "episode", None) if self.azioni else None
        if isinstance(episodio, dict):
            stato = str(episodio.get("status") or "SCONOSCIUTO")
            richiesta = str(episodio.get("richiesta") or "").strip()
            obiettivo = str(episodio.get("goal") or "").strip()
            piano = list(episodio.get("plan") or [])
            storico = list(episodio.get("completed_steps") or [])
            indice = max(0, min(int(episodio.get("current_index", 0)), len(piano)))
            completati = len(storico) + indice
            totale_noto = len(storico) + len(piano)
            if stato in (
                "IN_CORSO", "IN_ATTESA_DI_EMI", "IN_ATTESA_DI_DECISIONE"
            ):
                riga = f"EPISODIO ATTUALE: {stato}; id={episodio.get('id', '')}"
                if richiesta:
                    riga += f"; richiesta={richiesta}"
                if obiettivo:
                    riga += f"; obiettivo={obiettivo}"
                riga += f"; passi completati={completati}; passi pianificati finora={totale_noto}"
                righe.append(riga)
            elif stato in ("COMPLETATO", "ANNULLATO"):
                riga = f"ULTIMO EPISODIO: {stato}; id={episodio.get('id', '')}"
                if richiesta:
                    riga += f"; richiesta={richiesta}"
                if obiettivo:
                    riga += f"; obiettivo={obiettivo}"
                riga += f"; passi completati={completati}; passi pianificati finora={totale_noto}"
                righe.append(riga)

        try:
            archivio = self.memoria.messaggi(
                origine="azione", limite=5, recenti=True)
        except Exception:  # noqa: BLE001
            LOGGER.exception("Registro azioni SQLite non leggibile")
            archivio = []
        for record in archivio:
            testo = " ".join(str(record.get("testo") or "").split())
            if testo:
                righe.append(f"RESOCONTO ARCHIVIATO: {testo[:900]}")
        if not righe:
            return ("Nessun episodio di azione registrato. Non affermare di "
                    "aver eseguito azioni fisiche non documentate.")
        return "\n".join(righe)[:5000]

    def _salva_azione_non_avviata(self, richiesta: str,
                                   motivo: str = "") -> None:
        """Registra che il motore NON ha avviato l'azione richiesta."""
        try:
            testo = (
                f"Richiesta di Emi: {str(richiesta or '').strip()}\n"
                "Esito verificato dal motore: NON_AVVIATO. "
                "Nessun episodio e nessun passo sono stati eseguiti."
            )
            if motivo:
                testo += f" Motivo: {str(motivo).strip()}"
            self.memoria.aggiungi(
                ts=time.strftime("%Y-%m-%d %H:%M:%S"),
                label="Isola", testo=testo, origine="azione", riga=None,
            )
        except Exception:  # noqa: BLE001
            LOGGER.exception("Esito azione non avviata non salvato")

    def _salva_resoconto(self, episodio: dict) -> None:
        """Resoconto verificabile dell'episodio -> SQLite.

        Vengono archiviati soltanto episodi terminali realmente gestiti
        dal motore. COMPLETATO e ANNULLATO restano distinti; i passi
        completati non vengono confusi con quelli soltanto pianificati.
        """
        if not isinstance(episodio, dict):
            return
        if episodio.get("_resoconto_salvato"):
            return
        stato = str(episodio.get("status") or "")
        if stato not in ("COMPLETATO", "ANNULLATO"):
            return
        try:
            piano_corrente = list(episodio.get("plan") or [])
            storico = list(episodio.get("completed_steps") or [])
            indice_corrente = max(0, min(
                int(episodio.get("current_index", 0)), len(piano_corrente)))
            piano = storico + piano_corrente
            completati = len(storico) + indice_corrente
            autonomo = str(episodio.get("requester") or "emi") != "emi"
            richiesta = str(episodio.get("richiesta") or "").strip()
            if not richiesta and not autonomo:
                for r in reversed(self.memoria.messaggi()):
                    if str(r.get("ruolo") or "") == "emi":
                        richiesta = str(r.get("testo") or "")
                        break

            righe = [f"ID episodio: {episodio.get('id') or 'non disponibile'}"]
            righe.append(
                "Origine: iniziativa autonoma di Isola"
                if autonomo else "Origine: richiesta di Emi")
            if richiesta:
                righe.append(f"Richiesta di Emi: {richiesta}")
            obiettivo = str(episodio.get("goal") or "").strip()
            if obiettivo:
                righe.append(f"Obiettivo: {obiettivo}")

            if piano:
                previsti = "; ".join(
                    f"{i + 1}) {(p.get('meta') or {}).get('intent') or 'altro'}"
                    + (f" -> {(p.get('meta') or {}).get('luogo')}"
                       if (p.get('meta') or {}).get('luogo') else "")
                    for i, p in enumerate(piano))
                righe.append(f"Passi pianificati ({len(piano)}): {previsti}")

            fatti = [
                str(p.get("display") or "").strip()
                for p in piano[:completati]
                if str(p.get("display") or "").strip()
            ]
            if fatti:
                righe.append(f"Passi completati ({len(fatti)}): " + "; ".join(fatti))

            non_fatti = [
                str(p.get("display") or "").strip()
                for p in piano[completati:]
                if str(p.get("display") or "").strip()
            ]
            if stato == "ANNULLATO" and non_fatti:
                righe.append(
                    f"Passi non eseguiti ({len(non_fatti)}): " + "; ".join(non_fatti))

            esito = str(episodio.get("final_display") or "").strip()
            if stato == "COMPLETATO":
                righe.append(f"Esito verificato dal motore: COMPLETATO"
                             + (f" — {esito}" if esito else ""))
            else:
                righe.append(f"Esito verificato dal motore: ANNULLATO"
                             + (f" — {esito}" if esito else ""))

            testo = "\n".join(righe)
            salvato = self.memoria.aggiungi(
                ts=time.strftime("%Y-%m-%d %H:%M:%S"),
                label="Isola", testo=testo, origine="azione", riga=None,
            )
            # La chiamata e' idempotente per la vita dell'episodio:
            # anche se SQLite segnala un duplicato, non si ritenta a ogni tick.
            episodio["_resoconto_salvato"] = True
            if salvato and getattr(self.conversazione, "proiezione_attiva", False):
                self.memoria.rigenera_proiezione()
            LOGGER.info("resoconto episodio %s salvato: %s",
                        str(episodio.get("id") or "")[:12], stato)
        except Exception:  # noqa: BLE001 — mai bloccare il ciclo azioni
            LOGGER.exception("Resoconto azione non salvato")

    def tick(self) -> bool:
        if self._chiuso.is_set():
            return False
        # Le decisioni Gemma vengono applicate nel thread UI, mai dal worker.
        self._applica_decisioni_progressive()
        # --- AZIONI: avanzano SEMPRE, anche mentre Isola scrive ---
        try:
            self._avanza_azioni()
        except Exception:  # noqa: BLE001
            LOGGER.exception("Avanzamento azioni fallito")
        # --- ISOLA STA SCRIVENDO: niente pensieri.
        # Prima dei controlli di riposo, perche' chat_attiva si spegne
        # dopo 8 s anche se la risposta e' ancora in corso.
        if self.sta_scrivendo:
            return False
        # FASE 4c: la pubblicazione AUTOMATICA dei desideri in chat e'
        # stata rimossa. I desideri restano nella vita cognitiva di
        # Isola (categoria DESIDERIO, pannello SEZ-11, intuizioni,
        # archivi): nessun percorso li pubblica piu' da solo.
        if self.cognizione.chat_attiva:
            if time.monotonic() - self._ultimo_messaggio >= self._attesa_riposo:
                self.segnala_riposo_chat()
            return False
        if self._in_corso.is_set():
            return False
        # --- PENSIERO AUTONOMO ---
        # Stesso cancello del cervello (is_locked_by_webui, 19 call
        # site): Emi non e' attivo solo se la chat e' ferma oltre la
        # soglia OPPURE la finestra non e' in primo piano. Finche' e'
        # bloccato, il pensiero non parte nemmeno qui.
        if self.cognizione.is_locked_by_webui():
            return False
        # FASE H24-1 — qui Isola e' davvero a riposo (Emi non scrive, nessun
        # pensiero in corso, finestra libera): e' il momento giusto per
        # chiederle se ha voglia di fare qualcosa di proprio. Si auto-limita
        # con le due soglie, quindi non interpellera' il pianificatore a
        # ogni tick.
        self._iniziativa_autonoma()
        if time.monotonic() < self._prossimo_pensiero:
            return False
        self._in_corso.set()
        self._thread = threading.Thread(
            target=self._genera, daemon=True, name="isola-pensiero"
        )
        self._thread.start()
        return True

    # ------------------------------------------------------------------
    # FASE H24-1 — INIZIATIVA AUTONOMA: solo il "quando"
    # ------------------------------------------------------------------
    def _iniziativa_autonoma(self) -> bool:
        """Chiede al CicloPonte un'attivita' autonoma, se e' il momento.

        Regole di tempo (lo stato temporale era gia' disponibile):
          - Emi deve essere ferma da INIZIATIVA_RIPOSO_S, misurato
            dall'ultimo messaggio o dall'avvio della sessione;
          - tra due richieste devono passare INIZIATIVA_INTERVALLO_S,
            cosi' il pianificatore non viene interpellato a ogni tick.
        Il "come" (pianificatore, scelta, avvio, mutex) e' tutto nel
        CicloPonte: qui non nasce nessun secondo ciclo di lavoro.
        """
        richiesta = getattr(self, "iniziativa", None)
        if richiesta is None:
            return False
        adesso = time.monotonic()
        riposa_da = adesso - max(self._ultimo_messaggio, self._riposo_da)
        if riposa_da < INIZIATIVA_RIPOSO_S:
            return False
        if adesso - self._ultima_iniziativa < INIZIATIVA_INTERVALLO_S:
            return False
        # si segna il tentativo anche se poi non parte: senza questo, un
        # CicloPonte impegnato provocherebbe una richiesta ogni 500 ms
        self._ultima_iniziativa = adesso
        try:
            return bool(richiesta())
        except Exception:  # noqa: BLE001 — mai fermare il ciclo dei pensieri
            LOGGER.debug("iniziativa autonoma non richiesta", exc_info=True)
            return False

    def _annulla(self) -> bool:
        return self.cognizione.chat_attiva

    def _prossimo_trigger(self) -> str:
        """Da dove parte il prossimo pensiero.

        Il motore aggiunge il CONTESTO CORPOREO solo per "AVVIO SISTEMA"
        e "RIPRESA DOPO ATTIVITA" (isola_cognitive_engine, riga1741):
        con un trigger sempre uguale ("FLUSSO INTERIORE") il primo
        pensiero della sessione non riceveva MAI il corpo.
        """
        if self._primo_pensiero:
            self._primo_pensiero = False
            return "AVVIO SISTEMA"
        if self._ripresa_dopo_chat:
            self._ripresa_dopo_chat = False
            return "RIPRESA DOPO ATTIVITA"
        return "FLUSSO INTERIORE"

    def _genera(self) -> None:
        try:
            esito = self.cognizione.generate_thought_via_lm_studio(
                trigger_source=self._prossimo_trigger(),
                cancel_check=self._annulla,
            )
            if esito:
                self._coda_pensieri.put(esito)
        except Exception:  # noqa: BLE001
            LOGGER.exception("Generazione del pensiero fallita")
        finally:
            self._in_corso.clear()
            pausa = self._rand.randint(self._pausa[0], self._pausa[1])
            self._prossimo_pensiero = time.monotonic() + pausa / 1000.0

    def svuota_pensieri(self, limite: int = 20) -> list[tuple]:
        presi: list[tuple] = []
        while len(presi) < limite:
            try:
                presi.append(self._coda_pensieri.get_nowait())
            except queue.Empty:
                break
        return presi

    @property
    def pensiero_in_corso(self) -> bool:
        return self._in_corso.is_set()

    # ------------------------------------------------------------------
    # Chat
    # ------------------------------------------------------------------
    # ------------------------------------------------------------------
    # FASE 1 — GATE DI PRESENZA (docs/VERIFICA.md sez.12 e 13)
    # Un solo controllo, PRIMA di ogni chiamata a conversazione.rispondi:
    # il messaggio bloccato non entra nello storico e quindi non arriva
    # nemmeno al ponte (che legge la proiezione della cronologia).
    # Entrambi i percorsi sono coperti e nessuno e' aggirabile:
    #   sincrono  -> invia()
    #   asincrono -> invia_in_thread() -> _invia_sotto(), che e'
    #                raggiungibile SOLO da invia_in_thread()
    # ------------------------------------------------------------------
    def _gate_presenza(self) -> Optional[str]:
        """Avviso da mostrare, oppure None se la comunicazione e' permessa."""
        try:
            esito = leggi_presenza(
                getattr(self.cognizione, "uploads_dir", None))
        except Exception:  # noqa: BLE001 — nessuna lettura: resta ignoto
            esito = None
        # nessuna posizione -> non si sblocca inventando una stanza
        if esito is None or not esito.consentita:
            return avviso_blocco(esito)
        return None

    def invia(self, testo: str) -> dict[str, Any]:
        testo = (testo or "").strip()
        if not testo:
            return {"eseguito": False, "motivo": "messaggio vuoto"}
        # FASE 1: qui si decide se il messaggio entra o no.
        # Prima di segnala_attivita_chat(): nessun turno comincia.
        blocco = self._gate_presenza()
        if blocco:
            self._mostra_risposta(blocco)
            return {
                "eseguito": False,
                "motivo": "comunicazione non possibile",
                "avviso": blocco,
            }
        return self._inoltra(testo)

    # ------------------------------------------------------------------
    # FASE 4 — INGRESSO UNICO: chat e azioni nello stesso punto
    # (docs/VERIFICA.md sez.22)
    # Il messaggio di Emi viene valutato UNA SOLA volta, dal
    # pianificatore:
    #   AZIONE   -> battuta di Isola + start_generated, SENZA una seconda
    #               chiamata a Gemma
    #   RIFIUTO  -> motivazione in chat, nessun movimento
    #   NESSUNA  -> Conversazione.rispondi (strumenti e memoria)
    # In ogni caso il messaggio e' registrato UNA volta e marcato per il
    # ponte, che non lo rielabora piu'. Il gate di presenza resta il
    # primo controllo, invariato, e il ciclo autonomo dei rumori non
    # passa da qui.
    # ------------------------------------------------------------------
    def _chat(self, testo: str) -> dict[str, Any]:
        """Turno ordinario: strumenti e memoria, come sempre."""
        esito = self.conversazione.rispondi(testo)
        if esito.get("eseguito"):
            self._mostra_risposta(esito.get("risposta", ""))
        else:
            self._mostra_stato(f"Chat: {esito.get('motivo', 'errore')}")
        return esito

    def _registra_turno(self, testo: str, risposta: str) -> None:
        """Emi + Isola nello storico SENZA chiamare Gemma (una volta)."""
        try:
            self.memoria.aggiungi(
                ts=time.strftime("%Y-%m-%d %H:%M:%S"), label="Utente",
                testo=testo, origine="chat", riga=None,
            )
            self.memoria.aggiungi(
                ts=time.strftime("%Y-%m-%d %H:%M:%S"), label="Isola",
                testo=risposta, origine="chat", riga=None,
            )
        except Exception:  # noqa: BLE001
            LOGGER.exception("Registrazione del turno fallita")
            return
        try:
            if getattr(self.conversazione, "proiezione_attiva", False):
                self.memoria.rigenera_proiezione()
        except Exception:  # noqa: BLE001
            LOGGER.debug("Proiezione non rigenerata", exc_info=True)

    def _segna_ponte(self, testo: str) -> None:
        """Il ponte non deve rielaborare un messaggio gia' gestito qui."""
        ponte = getattr(self, "ponte", None)
        if ponte is None:
            return
        try:
            ponte.segna_gestito(testo)
        except Exception:  # noqa: BLE001
            LOGGER.debug("messaggio non marcato per il ponte", exc_info=True)

    def _e_interrupt(self, testo: str) -> bool:
        ponte = getattr(self, "ponte", None)
        if ponte is None:
            return False
        try:
            return bool(ponte.e_interrupt(testo))
        except Exception:  # noqa: BLE001
            return False

    def _inoltra(self, testo: str) -> dict[str, Any]:
        """Unica valutazione del messaggio di Emi (gate gia' fatto)."""
        self.segnala_attivita_chat()

        # MARCATURA PRIMA DI TUTTO (FASE 4b): va fatta PRIMA di
        # plan_action, che richiede decine di secondi, cosi' il polling
        # di CicloPonte.tick() non puo' intercettare il messaggio durante
        # l'elaborazione — e va fatta ANCHE quando si cade sulla chat
        # normale (pianificatore assente o irraggiungibile).
        # Stesso oggetto ponte -> stesso dict di stato: nessuna corsa
        # con il thread del ponte (docs/VERIFICA.md sez.23).
        self._segna_ponte(testo)

        # (0) ANNULLAMENTO: deterministico, nessuna chiamata a Gemma
        if self._e_interrupt(testo):
            event = None
            if self.azioni is not None:
                try:
                    event = self.azioni.cancel("Richiesta di Emi dalla chat")
                except Exception:  # noqa: BLE001
                    LOGGER.exception("Annullamento fallito")
            frase = (event.display if event is not None and event.ok
                     else "Non sto facendo nulla da annullare.")
            if (event is not None and event.ok
                    and event.event_type == "EPISODE_CANCELLED"):
                # Anche un episodio interrotto lascia un resoconto fedele:
                # i passi completati restano distinti da quelli non eseguiti.
                self._salva_resoconto(getattr(self.azioni, "episode", None) or {})
            self._registra_turno(testo, frase)
            self._mostra_risposta(frase)
            return {"eseguito": True, "risposta": frase, "tipo": "annulla"}

        # Una risposta a un chiarimento progressivo appartiene
        # all'episodio attivo: non deve essere interpretata come nuovo comando.
        episodio_attivo = getattr(self.azioni, "episode", None) if self.azioni else None
        attesa = (episodio_attivo or {}).get("waiting") or {}
        if (
            isinstance(episodio_attivo, dict)
            and episodio_attivo.get("staged")
            and episodio_attivo.get("status") == "IN_ATTESA_DI_DECISIONE"
            and self._decisione_sospesa
            and testo.strip().lower() in {"riprova", "riprendi", "continua"}
        ):
            episode_id = str(episodio_attivo.get("id") or "")
            self._decisione_sospesa = False
            self._decisione_fallimenti[episode_id] = 0
            self._decisione_richiesta_id = ""
            self._decisione_ritenta = 0.0
            frase = "Riprovo a valutare come proseguire, senza perdere ciò che è già stato completato."
            self._registra_turno(testo, frase)
            self._mostra_risposta(frase)
            return {"eseguito": True, "risposta": frase, "tipo": "ripresa_decisione"}
        if (
            isinstance(episodio_attivo, dict)
            and episodio_attivo.get("staged")
            and episodio_attivo.get("status") == "IN_ATTESA_DI_EMI"
            and attesa.get("type") == "CHIARIMENTO_PROGRESSIVO"
        ):
            evento = self.azioni.resume_staged_decision(testo)
            if evento.ok:
                # La nuova decisione appartiene allo stesso episodio:
                # azzera il token della rivalutazione precedente.
                self._decisione_richiesta_id = ""
                self._decisione_ritenta = 0.0
                self._decisione_fallimenti.pop(
                    str(episodio_attivo.get("id") or ""), None)
                self._decisione_sospesa = False
            frase = (
                "Grazie, considero quello che mi hai detto e rivaluto come proseguire."
                if evento.ok else evento.display
            )
            self._registra_turno(testo, frase)
            self._mostra_risposta(frase)
            return {"eseguito": True, "risposta": frase,
                    "tipo": "chiarimento_azione"}

        pianificatore = getattr(self, "pianificatore", None)
        if pianificatore is None:
            return self._chat(testo)      # nessun pianificatore: chat

        # FASE 6: al pianificatore va SOLO la posizione di Isola (punto di
        # partenza). Quella di Emi resta fuori: lui non deve saperla.
        try:
            presenza = leggi_presenza(
                getattr(self.cognizione, "uploads_dir", None))
            pos = presenza.isola or ""
            posizione_emi = presenza.emi or ""
        except Exception:  # noqa: BLE001
            pos = ""
            posizione_emi = ""
        # FASE 7: contesto conversazionale al pianificatore. La richiesta
        # CORRENTE non e' ancora nello storico (viene registrata dopo, in
        # _registra_turno/_chat): nessuna duplicazione fra `message` e
        # `conversation`.
        # il contesto e' FACOLTATIVO: se non si puo' costruire (storia
        # non leggibile), il pianificatore lavora comunque sul messaggio
        # singolo invece di non essere nemmeno chiamato.
        try:
            contesto = "\n".join(
                ("Emi: " if m.get("role") == "user" else "Isola: ")
                + str(m.get("content") or "")
                for m in self.conversazione.storia())
        except Exception:  # noqa: BLE001
            contesto = ""
        prenotato = False
        prenota = getattr(self, "prenota_pianificatore", None)
        rilascia = getattr(self, "rilascia_pianificatore", None)

        def _rilascia_planner() -> None:
            nonlocal prenotato
            if prenotato and rilascia is not None:
                try:
                    rilascia()
                finally:
                    prenotato = False

        if prenota is not None:
            try:
                prenotato = bool(prenota())
            except Exception:  # noqa: BLE001
                LOGGER.exception("Prenotazione Pianificatore fallita")
                prenotato = False
            if not prenotato:
                frase = "Sto già valutando un'altra attività. Riprova tra poco."
                self._registra_turno(testo, frase)
                self._mostra_risposta(frase)
                return {"eseguito": True, "risposta": frase, "tipo": "planner_occupato"}
        try:
            outcome = pianificatore.plan_action(
                testo, posizione=pos, conversation=contesto,
                fase_progressiva=True)
        except Exception:  # noqa: BLE001
            LOGGER.exception("Pianificatore sul messaggio di Emi fallito")
            outcome = None
        if outcome is None:
            _rilascia_planner()
            return self._chat(testo)      # non raggiungibile: chat

        if outcome.get("azione"):
            # Il motore deve accettare l'episodio PRIMA che Isola dichiari
            # di aver iniziato. La decisione del pianificatore, da sola,
            # non prova che l'azione sia partita.
            if self.azioni is None:
                _rilascia_planner()
                battuta = ("Non posso avviare questa azione: il motore "
                           "delle azioni non è disponibile.")
                self._salva_azione_non_avviata(testo, "motore azioni assente")
                self._registra_turno(testo, battuta)
                self._mostra_risposta(battuta)
                return {"eseguito": True, "risposta": battuta,
                        "tipo": "azione_non_avviata",
                        "motivo": "motore azioni assente"}

            # Il ritorno viene conservato come possibile fase finale,
            # mai aggiunto in anticipo alla prima fase.
            ritorno = prepara_ritorno(
                testo, outcome, pos, posizione_emi, aggiungi=False)
            try:
                event = self.azioni.start_staged(
                    str(outcome.get("obiettivo") or "Completare la richiesta di Emi"),
                    requester="emi", richiesta=testo, partenza=pos,
                    posizione_emi=posizione_emi, ritorno=ritorno)
                if event.ok:
                    fase = self.azioni.append_phase(outcome)
                    if not fase.ok:
                        self.azioni.cancel("Prima fase progressiva non valida")
                        event = fase
            finally:
                # La prenotazione resta attiva fino all'accettazione della
                # prima fase: rumori e iniziative non possono inserirsi.
                _rilascia_planner()
            if event.ok:
                self._decisione_sospesa = False
                self._decisione_ritenta = 0.0
                self._decisione_richiesta_id = ""
                if event.episode_id:
                    self._decisione_fallimenti.pop(event.episode_id, None)
            if not event.ok:
                # Nessuna frase del piano viene mostrata come azione
                # iniziata se il motore l'ha rifiutata.
                battuta = str(event.display or "").strip() or (
                    "Non sono riuscita ad avviare l'azione.")
                LOGGER.info("azione non avviata (%s): %s",
                            event.reason, battuta)
                self._salva_azione_non_avviata(testo, event.reason)
                self._registra_turno(testo, battuta)
                self._mostra_risposta(battuta)
                return {"eseguito": True, "risposta": battuta,
                        "tipo": "azione_non_avviata",
                        "motivo": event.reason}

            battuta = str(outcome.get("risposta") or "").strip()
            if not battuta:
                battuta = "Comincio adesso."
            self._registra_turno(testo, battuta)
            # Il TAB AZIONI mostra l'episodio effettivamente accettato.
            self._mostra_risposta(battuta)
            return {"eseguito": True, "risposta": battuta, "tipo": "azione",
                    "episode_id": event.episode_id, "ritorno": ritorno}

        _rilascia_planner()
        rifiuto = str(outcome.get("rifiuto") or "").strip()
        if rifiuto:
            motivo = str(outcome.get("ragione") or "").strip()
            self._registra_turno(testo, rifiuto)
            self._mostra_risposta(rifiuto)
            cb = getattr(self, "registra_rifiuto", None)
            if cb is not None:            # registro di Statuto, come prima
                try:
                    cb(testo, rifiuto, motivo,
                       category=str(outcome.get("categoria") or "PRINCIPIO"),
                       rivalutabile=bool(outcome.get("rivalutabile", True)),
                       conditions=outcome.get("condizioni"))
                except Exception:  # noqa: BLE001
                    LOGGER.debug("rifiuto non registrato", exc_info=True)
            return {"eseguito": True, "risposta": rifiuto,
                    "tipo": "rifiuto", "motivo": motivo}

        return self._chat(testo)          # nessuna azione: chat

    def invia_in_thread(self, testo: str) -> None:
        # FASE 1: gate PRIMA del thread — il percorso asincrono non deve
        # mai arrivare a conversazione.rispondi()
        blocco = self._gate_presenza()
        if blocco:
            self._mostra_risposta(blocco)
            return
        if self._thread_invio and self._thread_invio.is_alive():
            return
        self._thread_invio = threading.Thread(
            target=self._invia_sotto, args=(testo,), daemon=True
        )
        self._thread_invio.start()

    def _invia_sotto(self, testo: str) -> None:
        try:
            self._inoltra(testo)
        except Exception:  # noqa: BLE001
            LOGGER.exception("Invio del messaggio fallito")
            self._mostra_stato("Chat: errore durante l'invio")

    # ------------------------------------------------------------------
    def avvia(self) -> None:
        self._chiuso.clear()
        self.cognizione.segnala_riposo()
        # nuova sessione: il primo pensiero riparte dal corpo
        self._primo_pensiero = True
        self._ripresa_dopo_chat = False
        # FASE H24-1: la sessione riparte da adesso. Senza, il primo tick
        # dopo l'avvio chiederebbe gia' un'iniziativa autonoma.
        self._riposo_da = time.monotonic()
        self._ultima_iniziativa = 0.0
        pausa = self._rand.randint(self._pausa[0], self._pausa[1])
        self._prossimo_pensiero = time.monotonic() + pausa / 1000.0
        self._mostra_stato("A riposo — in ascolto dei pensieri")

    def chiudi(self) -> None:
        self._chiuso.set()
        for thread in (self._thread, self._thread_invio):
            if thread and thread.is_alive():
                thread.join(timeout=3.0)

    def stato(self) -> dict[str, Any]:
        return {
            "chat_attiva": self.chat_attiva,
            "pensiero_in_corso": self.pensiero_in_corso,
            "in_coda": self._coda_pensieri.qsize(),
            "attesa_riposo_s": round(self._attesa_riposo, 1),
            "pausa_pensiero_ms": list(self._pausa),
            "prossimo_pensiero_tra_s": round(
                max(0.0, self._prossimo_pensiero - time.monotonic()), 1
            ),
            "proiezione_attiva": self.conversazione.proiezione_attiva,
        }
