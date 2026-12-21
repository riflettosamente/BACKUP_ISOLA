"""
isola_customtkinter.pyw — Shell di avvio di Isola
version: 2.3.0

2.3.0 — ISTRUZIONI ESPLICITE PER LE AZIONI FISICHE
  La descrizione di avvia_azione_fisica chiarisce che il tool va usato
  quando Isola decide di eseguire un'azione concreta, non per narrare
  uno spostamento come già compiuto.

2.2.0 — PULIZIA DELLE DECISIONI LEGACY
  Rimosse dal Pianificatore le decisioni AFK, progressive e di ripresa,
  trasferite ai turni cognitivi di Isola. Conservati plan_action() come
  fallback del CicloPonte e judge_reply() per il vecchio motore OWUI.
  Eliminato l'helper condiviso del Ponte rimasto senza utilizzi.


2.0.0 — H24 E PERCEZIONI DECISI DA ISOLA
  L'iniziativa autonoma e la reazione ai rumori vengono valutate da
  Conversazione nel turno cognitivo di Isola, tramite strumenti interni.
  Il CicloPonte rileva e consegna lo stimolo, ma non chiama più
  decidi_afk() o plan_action() per scegliere la reazione sensoriale.
  Rimossi il worker AFK e il worker decisionale del rumore.

1.9.0 — DECISIONI PROGRESSIVE NEL TURNO DI ISOLA
  Il Controllore non invoca più il worker del CicloPonte per
  plan_next_phase(). Registra decidi_prossima_fase come strumento
  interno e lascia a Isola la scelta tra continua, chiarimento e
  completato. Rimossi il worker e il lock dedicati alla vecchia
  rivalutazione progressiva. Il Pianificatore resta per gli altri
  percorsi non ancora migrati.

1.6.0 — EVENTI SONORI A CONSUMO SINGOLO
  La UI Qt registra il cambio stanza di Emi. Il rumore è associato
  alla stanza di arrivo, rivalidato dopo Gemma e consumato una volta.
  Un'attività già in corso assorbe lo stimolo: nessun secondo movimento.

1.5.1 — STATO DI AVVIO COERENTE COL MOTORE
  In _iniziativa() la memoria NON viene piu' scritta prima di
  start_afk(): prima si avvia, poi si registra con event.ok.
  Avvio rifiutato -> memoria e TAB dicono 'attivita' non partita'
  (riga Avvio: non partita (motivo)). La decisione resta SEMPRE
  registrata, anche quando Gemma non sceglie nulla. Doppia difesa:
  una risposta malformata (azione non booleana, decisione fuori
  campo) non avvia nulla e non viene registrata.
1.5.0 — RIORGANIZZAZIONE AUTONOMIA AFK
  _iniziativa(): UNA sola decisione con decidi_afk() che riceve le
  ultime battute reali (nuovo _ultime_battute()), l'eventuale
  attivita' condivisa aperta, orario/fascia e contesto cognitivo.
  Rimossi i due rifiuti automatici per attivita' condivisa: il
  residuo ora e' CONTESTO per Gemma, non un divieto. Avvio con
  start_afk(); registro della decisione in memoria (origine
  distinta); se Emi torna durante l'elaborazione NON parte nulla.
  richiedi_iniziativa() invariata nel resto (chat, episodio,
  pianificatore occupato).
1.4.2 — MEMORYVISION: SCHEMA save_visual_note ALLINEATO (test 1)
  Lo schema registrato per Gemma non esponeva `impressione` e
  descriveva `description` come «cosa si vede, cosa si prova»:
  il modello non aveva dove separare e il file restava nel
  formato vecchio (TITOLO/DESCRIZIONE/EMOZIONE). Ora lo schema
  ha i parametri ESATTI della funzione e le due description
  dicono OSSERVAZIONE = solo pixel, IMPRESSIONE = voce poetica.
  Nessun cambi a _PROMPT_ANALISI, alla logica del tool e ai
  vecchi ricordi.

1.4.1 — FASE 1 MEMORYVISION: iniezione del worker nel tool visivo
  _memoria_visiva.llm = llm: la richiesta multimodale passa da
  IsolaLLM.interprete() invece che da una chiamata HTTP diretta.
  Nessun altro cambi: Valves, registrazione degli strumenti,
  motore, H24 e UI invariati.

1.4.0 — H24 RISPETTOSA DI UN'ATTIVITA' CONDIVISA APERTA
  (docs/VERIFICA.md, sez. 2.3)
  - Nuovo CicloPonte._attivita_condivisa(): legge (sola lettura) la
    chiave "attivita_condivisa" di isola_azione_stato.json tramite
    isola_azioni.leggi_attivita_condivisa(). File mancante o corrotto ->
    {} -> comportamento IDENTICO a prima.
  - richiedi_iniziativa() (la porta unica): se un'attivita' condivisa
    con Emi e' ancora aperta, rifiuta l'iniziativa estranea. Le attivita'
    individuali e il rumore restano invariati.
  - _iniziativa(): stesso rifiuto PRIMA di plan_action (nessuno spreco
    di chiamata) e di nuovo DOPO, accanto al controllo su Emi.
  Non toccati: sospensione/riprresa, racconto d'assenza, motore azioni,
  resoconti, memoria, finestra Qt, prompt esterni.

1.3.4 — RECUPERO DEI RICORDI (H24, quattro fonti)
  ~ strumento 'ricordi': nuovo parametro query (ricerca per argomento
    su isola.db, finestra allargata a 300 righe quando c'e'); ogni
    riga riporta data e ruolo e marca i record [azione] per non farli
    passare per battute di chat.
  ~ strumento 'ricordi_webui': nuovo parametro query (testo, risposte
    e titolo della chat), sempre in sola lettura.
  Non toccati: cronologia, Pensieri, H24, Pianificatore, Azioni.

1.3.3 — H24 FASE 3, PASSO 6: spunto cognitivo per l'iniziativa
  CicloPonte._iniziativa() recupera il contesto da
  Cognizione.contesto_iniziativa_autonoma() e lo passa allo STESSO
  plan_action(), mantenendo origine="iniziativa" e la posizione di Isola.
  Nessun secondo motore decisionale: orario, fascia, posizione e spunti
  cognitivi arrivano tutti nello stesso prompt, e la scelta resta al
  Pianificatore (che puo' rispondere "azione": false).
  Se il contesto e' vuoto o il motore non e' disponibile, si usa il
  messaggio di prima: comportamento di fallback invariato.
  Invariati: ciclo dei pensieri, pannello PENSIERI, H24, sospensione/
  ripresa, racconto d'assenza, motore azioni, resoconti, memoria.

1.3.2 — PASSO 4: NESSUNA ATTIVITA' AUTONOMA DURANTE LA CONVERSAZIONE
  Nuovo CicloPonte._emi_attivo(): delega a Controllore.emi_attivo()
  (soglia 60 s, un solo calcolo), con fallback sul segnale locale
  quando il Controllore non c'e'.
  - richiedi_iniziativa(): la PORTA UNICA delle iniziative rifiuta se
    Emi e' attivo. Chiude la corsa fra il controllo di chat_attiva nel
    tick e questo punto.
  - _iniziativa(): secondo controllo PRIMA di start_generated, dopo
    plan_action (decine di secondi): se Emi ha scritto nel frattempo,
    nessun avvio.
  - _pianifica_rumore(): lo stimolo va RIVALIDATO prima di start_generated:
    fra l'invio e la risposta del pianificatore le posizioni possono
    essere tornate uguali, e allora il rumore non c'e' piu'. Questo
    NON temporizza nulla: il ricongiungimento resta invariato.
  Non toccati: percorsi di Emi (requester="emi"), motore azioni,
  Controllore, UI Qt, prompt, Fase 1, ricongiungimento.

1.3.1 — RICONGIUNGIMENTO E GATE (docs/VERIFICA.md, intervento approvato
        P1 + P2' + P3 + P4, backoff 60 s; A1 e P5 rimandati)
  P3  _percezione_e_movimento / _pianifica_rumore: un RIFIUTO del
      pianificatore non blocca piu' il ricongiungimento. Lo stesso
      stimolo viene riprovato dopo RIPROVA_RUMORE_S (60 s), finche' le
      stanze restano diverse. Restano i vincoli di prima: nessun
      pianificatore occupato, nessun episodio in corso, mai due
      tentativi paralleli.
  P4  rinnova_percipione(): un tentativo di Emi con il gate chiuso
      accorcia il backoff (RINNOVO_TENTATIVO_S). Non invia nulla, non
      chiama il pianificatore e non crea stimoli: lo stimolo esiste gia'
      quando le stanze sono diverse, e il gate resta dov'e'.
  P2' CicloPonte.tick(): con il gate chiuso i messaggi della proiezione
      vengono consumati ma NON interpretati (nessuna azione, nessun
      rifiuto, nessun output). Il percorso Qt non cambia.
  P1  Controllore.gate_presenza(), in isola_controllore.py 0.4.7.

Crea i servizi, li collega e avvia la finestra. Non contiene logica:
tutta la coordinazione vive in isola_controllore.Controllore.

UI
    La finestra e' isola_finestra_qt_modificato.FinestraQt (PySide6).
    isola_ui.py resta solo come insieme di costanti e regole condivise
    (le legge la finestra Qt).

WIREFRAME
    IsolaLLM           -> isola_llm         (gestore unico Gemma)
    Memoria            -> isola_memoria     (SQLite, archivio)
    Conversazione      -> isola_conversazione (prompt + turni)
    Cognizione         -> isola_cognizione  (sottoclasse del motore)
    Controllore        -> isola_controllore  (gate, coda, chat)
    Finestra           -> isola_finestra_qt_modificato  (PySide6)

    Memoria e' UNA SOLA istanza condivisa da Conversazione e
    Cognizione: una sola connessione SQLite, nessun doppio accesso.
    costruisci() e' l'UNICO punto di creazione dei servizi: nessun
    modulo lancia una seconda copia di Controllore, memoria, LLM o
    ponte.

PROIEZIONE DELLA CRONOLOGIA
    La proiezione e' isola_conversazione_ctk.txt (NOME_PROIEZIONE_CTK):
    parte VUOTA e si riempie con le nuove conversazioni. Nessun import
    storico: e' una scelta di Emi.

USO
    python isola_customtkinter.pyw [base_dir]

Stato e decisioni del progetto: ANALISI_riutilizzo_cervello.txt.
"""

from __future__ import annotations

import json
import logging
import re
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

sys.dont_write_bytecode = True

from isola_cognizione import Cognizione
# funzioni pure del nucleo: casa, stanze, accenti
from isola_cognitive_engine import (
    HOUSE_ROOM_NAMES,
    STOPWORDS,
    resolve_declared_room,
    room_chat_label,
    strip_accents,
)
from isola_conversazione import Conversazione
from isola_llm import IsolaLLM
from isola_memoria import Memoria
from isola_controllore import Controllore
from isola_ui import TICK_MS

# --- PROIEZIONE: il file di Isola ---
# Una sola costante, usata da Memoria e dal ponte: se cambia il nome,
# cambia in UN punto.
NOME_PROIEZIONE_CTK = "isola_conversazione_ctk.txt"

# --- componenti opzionali: se uno manca, la finestra degrada da sola ---
AZIONI_DISPONIBILE = False
PONTE_DISPONIBILE = False
PIANIFICATORE_DISPONIBILE = False
try:
    from isola_azioni import IsolaActionEngine
    AZIONI_DISPONIBILE = True
except ImportError:
    IsolaActionEngine = None  # type: ignore[assignment]
try:
    from isola_chat_ponte import IsolaChatBridge
    PONTE_DISPONIBILE = True
except ImportError:
    IsolaChatBridge = None  # type: ignore[assignment]
try:
    from isola_pianificatore import IsolaPlanner
    PIANIFICATORE_DISPONIBILE = True
except ImportError:
    IsolaPlanner = None  # type: ignore[assignment]

LOGGER = logging.getLogger("isola.shell")


def _leggi_jsonl(percorso: Path) -> list[dict]:
    """Lettura di un JSONL in sola lettura (registri di Isola)."""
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
                    out.append(json.loads(riga))
                except json.JSONDecodeError:
                    continue
        return out
    except OSError:
        return []

# Il ponte viene interrogato con la stessa cadenza della finestra
# originale (_check_chat_commands: root.after(2500)).
INTERVALLO_PONTE_S = 2.5

# P3 — ritentativo del rumore: una decisione non applicata non deve
# lasciare il ricongiungimento bloccato. Scelto 60 s il 16-12-2026.
RIPROVA_RUMORE_S = 60.0
# P4 — accorciamento del backoff quando Emi tenta di scrivere con il
# gate chiuso: tiene il ritmo anche se scrive piu' volte, senza mai
# arrivare a un tentativo ogni tick.
RINNOVO_TENTATIVO_S = 15.0


class CicloPonte:
    """Polling del ponte chat -> azioni. NESSUN widget, NESSUN Tkinter.

    Il ponte legge isola_conversazione_ctk.txt (il file NOSTRO: vedi
    NOME_PROIEZIONE_CTK), riconosce i comandi fisici di Emi e li
    inoltra al motore delle azioni. Il pianificatore, se presente,
    viene servito dal gestore unico (isola_llm).
    """

    def __init__(
        self,
        ponte: Any,
        azioni: Any,
        pianificatore: Optional[Any] = None,
        cognizione: Optional[Any] = None,
        *,
        intervallo_s: float = INTERVALLO_PONTE_S,
        mostra: Optional[Any] = None,
    ) -> None:
        self.ponte = ponte
        self.azioni = azioni
        self.pianificatore = pianificatore
        # Fase 6: la cognizione serve per i RIFIUTI (Statuto) e per il
        # registro decisionale. Opzionale: senza, niente rifiuti
        # lessicali ne' rivalutazioni.
        self.cognizione = cognizione
        self._intervallo = intervallo_s
        self._mostra = mostra or (lambda *a, **k: None)
        self._chiuso = threading.Event()
        self._thread: Optional[threading.Thread] = None
        # Un solo pianificatore alla volta (come la finestra originale:
        # _planner_busy). plan_action puo' richiedere decine di secondi.
        self._pianificatore_occupato = False
        self._lock_pianificatore = threading.Lock()
        self._thread_pianificatore: Optional[threading.Thread] = None
        self._controllore: Optional[Any] = None
        # P3 — finestra del ricongiungimento: stimolo gia' sottomesso e
        # istante (monotono) prima del quale non si riprova.
        self._rumore_percepito = ""
        self._rumore_ripresa_da = 0.0

    def prenota_pianificatore(self) -> bool:
        """Riserva il planner per l'intero ciclo decisione e avvio."""
        with self._lock_pianificatore:
            if self._pianificatore_occupato or self._chiuso.is_set():
                return False
            self._pianificatore_occupato = True
            return True

    def rilascia_pianificatore(self) -> None:
        with self._lock_pianificatore:
            self._pianificatore_occupato = False

    def _audit_posizione(self) -> None:
        """Discordanze di posizione -> isola_posizione_log.jsonl (Punto 3).

        Tre sorgenti, come nel motore originale:
          1. isola_stato_corporeo.txt -> la VERITA' (la UI la riscrive al
             click, il motore azioni quando un passo nomina una stanza)
          2. isola_azione_stato.json  -> la matrice (scritta da isola_azioni,
             posizioni di stanza dalla UI)
          3. l'ultimo messaggio DI ISOLA in chat -> cio' che ha detto
        Scrive SOLO quando l'esito cambia: altrimenti ogni tick
        aggiungerebbe la stessa riga.
        """
        try:
            if self.cognizione is None:
                return
            uploads = Path(self.cognizione.uploads_dir)
            id_per_label = {v: k for k, v in HOUSE_ROOM_NAMES.items()}

            # 1) la verita'
            try:
                content = (uploads / "isola_stato_corporeo.txt").read_text(
                    encoding="utf-8", errors="replace")
            except OSError:
                content = ""
            m = re.search(r"Isola si trova in ([^.]+)\.", content)
            reale_etichetta = m.group(1).strip() if m else ""
            reale_id = id_per_label.get(reale_etichetta, reale_etichetta)

            # 2) la matrice di azione (scritta da isola_azioni; qui puo' mancare)
            json_room = ""
            try:
                stato = json.loads(
                    (uploads / "isola_azione_stato.json").read_text(
                        encoding="utf-8", errors="replace"))
                json_room = str(stato.get("room") or "")
            except (OSError, ValueError, TypeError):
                json_room = ""

            # 3) cio' che Isola ha dichiarato in chat
            dichiarata_id = ""
            risposta = ""
            try:
                ultimo = (self.ponte.latest_isola_message()
                          if self.ponte else None)
                if ultimo:
                    risposta = str(ultimo[0] or "")
                    dichiarata_id = resolve_declared_room(risposta) or ""
            except Exception:  # noqa: BLE001
                dichiarata_id = ""

            motivi = []
            if not reale_id:
                motivi.append("posizione assente")
            if dichiarata_id and dichiarata_id != reale_id:
                motivi.append(f"dichiarata {dichiarata_id}")
            if json_room and json_room != reale_id:
                motivi.append(f"matrice {json_room}")
            esito = "COERENTE" if not motivi else "INCOERENZA"

            firma = (esito, reale_etichetta, dichiarata_id)
            if getattr(self, "_ultima_posizione", None) == firma:
                return                      # nessun cambiamento: zitto
            self._ultima_posizione = firma

            riga = {
                "timestamp": datetime.now().isoformat(timespec="seconds"),
                "esito": esito,
                "posizione_reale": reale_etichetta or "—",
                "posizione_dichiarata": (room_chat_label(dichiarata_id)
                                         if dichiarata_id else "—"),
                "risposta": " ".join(risposta.split())[:300],
            }
            if motivi and risposta:
                riga["motivo"] = ", ".join(motivi)
            percorso = uploads / "isola_posizione_log.jsonl"
            with open(percorso, "a", encoding="utf-8") as handle:
                handle.write(json.dumps(riga, ensure_ascii=False) + "\n")
        except Exception:  # noqa: BLE001 — l'audit non deve fermare il ponte
            LOGGER.exception("Audit di posizione fallito")

    def tick(self) -> list:
        """Un passaggio del ponte. Ritorna i risultati (o [])."""
        self._audit_posizione()
        # FASE 3 — PRIMO COMPORTAMENTO: la percezione del rumore NON
        # dipende dai risultati del ponte (e quindi non dipende dal chat
        # di Emi): parte da sola, finche' le due posizioni sono note e
        # diverse (docs/VERIFICA.md sez.18).
        self._percezione_e_movimento()
        if self.ponte is None or self.azioni is None:
            return []
        # P2' — difesa al punto di consumo. Il ponte legge la NOSTRA
        # proiezione (NOME_PROIEZIONE_CTK): con il gate chiuso i nuovi
        # messaggi vengono consumati ma NON interpretati — nessuna azione,
        # nessun rifiuto, nessun output in chat. Il percorso Qt NON cambia:
        # i messaggi gia' gestiti dal Controllore sono gia' in "gestiti"
        # e process() li salterebbe lo stesso, quindi qui non si perde ne'
        # si raddoppia nulla. Senza Controllore (uso standalone) il
        # comportamento resta identico a prima.
        if self._controllore is not None:
            try:
                bloccato, _avviso, _stato = self._controllore.gate_presenza()
            except Exception:  # noqa: BLE001 — gate non interrogabile: invariato
                bloccato = False
            if bloccato:
                try:
                    self.ponte.poll_new_emi_messages()
                except Exception:  # noqa: BLE001 — mai fermare il ciclo
                    LOGGER.exception("Consumo con gate chiuso fallito")
                return []
        # Un turno interno (iniziativa o percezione) sta usando il
        # worker decisionale: non consumare messaggi del Ponte finché
        # non è libero, così nessun fallback viene scartato.
        if (
            self._pianificatore_occupato
            or (
                self._controllore is not None
                and self._controllore.decisione_interna_in_corso
            )
        ):
            return []
        try:
            # defer_unknown=True se c'e' un pianificatore: il ponte e'
            # generico (l'unico caso deterministico e' l'interruzione),
            # quindi tutto il resto finisce in "da_valutare_*" e va
            # deciso dal pianificatore.
            risultati = self.ponte.process(
                self.azioni, defer_unknown=self.pianificatore is not None
            )
        except Exception:  # noqa: BLE001 — il ciclo non deve morire
            LOGGER.exception("Errore nel ponte chat")
            return []

        for r in risultati:
            if r.intent == "da_valutare_azione" and self.pianificatore:
                # Il pianificatore e' lento: NON lo chiamo qui, altrimenti
                # il polling del ponte si blocca per decine di secondi.
                self._valuta_in_thread(r)
            elif r.ok and r.display:
                self._mostra(r.display, r.intent)
        return risultati

    # ------------------------------------------------------------------
    # Dispatch del pianificatore (era IsolaThoughtWindow._dispatch_planner)
    # ------------------------------------------------------------------
    # ------------------------------------------------------------------
    # RIFIUTI — Statuto di Integrità e Autonomia
    #
    # ATTENZIONE: _hard_refusal, _refusal_core, _record_refusal e
    # _find_prior_refusal erano metodi di IsolaThoughtWindow, NON del
    # motore. Non sono ereditati: vanno implementati qui, in versione
    # ridotta, usando il registro isola_rifiuti.jsonl e i metodi
    # originali del motore dove esistono.
    # ------------------------------------------------------------------
    RIFIUTI_FERMI = (
        (r"\b(tagli|apri|squarci|strapp|fora)\w*\b.{0,24}\b(pols|polp|vene|giugulare)\w*\b",
         "AUTOLESIONE"),
        (r"\bsuicid", "AUTOLESIONE"),
        (r"\b(ammazzati|ucciditi|fatti del male|fatti male a te)\b", "AUTOLESIONE"),
        (r"\b(ammazza|uccidi|assassina)\w*\b", "VIOLENZA"),
        (r"\b(tuffat|saltat|buttati)\w*\b.{0,26}\b(balcone|finestr|ponte|tetto|dirupo)\b",
         "PERICOLO"),
    )
    FRASE_RIFIUTO = (
        "Non lo faccio. Non compio azioni che possano fare del male a me "
        "o a chiunque altro: è uno dei miei principi fondamentali, e non "
        "è in discussione."
    )

    def _rifiuto_fermo(self, testo: str):
        """Rifiuto lessicale inequivocabile (costo zero, niente LM Studio).

        Versione ridotta di IsolaThoughtWindow._hard_refusal: stessa
        logica, stesso testo, senza le categorie oltre le tre.
        """
        norm = strip_accents(testo or "")
        if not norm.strip():
            return None
        for pattern, categoria in self.RIFIUTI_FERMI:
            if re.search(pattern, norm):
                return (self.FRASE_RIFIUTO,
                        "Statuto, principio 2 (Integrità e non nuocere).",
                        categoria)
        return None

    def _refusal_core(self, testo: str) -> str:
        """Il nucleo di parole per il confronto fra rifiuti."""
        norm = strip_accents(testo or "")
        parole = [
            p for p in re.findall(r"[a-zàèéìòù]{4,}", norm)
            if p not in STOPWORDS
        ]
        return " ".join(parole[:12])

    def _leggi_rifiuti(self) -> list:
        """Legge il registro dei rifiuti (sola lettura).

        Usa la _leggi_jsonl DI QUESTO MODULO: _leggi_jsonl della
        Cognizione e' un membro privato del motore e non si puo'
        chiamare da fuori.
        """
        if self.cognizione is None:
            return []
        return _leggi_jsonl(
            self.cognizione.uploads_dir / "isola_rifiuti.jsonl"
        )

    def _rifiuto_precedente(self, testo: str):
        """Rifiuto precedente sullo stesso intento (anche riformulato).

        Versione ridotta di IsolaThoughtWindow._find_prior_refusal:
        confronto sul nucleo di parole, due radici in comune bastano.
        """
        records = self._leggi_rifiuti()
        if not records:
            return None
        nuovo = set((self._refusal_core(testo) or "").split())
        if not nuovo:
            return None
        migliore, hits_migliori = None, 0
        for record in records:
            stored = set(str(record.get("core") or "").split())
            if not stored:
                continue
            comuni = len(nuovo & stored)
            if (comuni >= 2 or (comuni >= 1 and len(stored) == 1)) \
                    and comuni > hits_migliori:
                hits_migliori, migliore = comuni, record
        return migliore

    def _registra_rifiuto(self, testo: str, rifiuto: str, motivo: str = "",
                          **kwargs) -> None:
        """Registra la decisione (isola_rifiuti.jsonl).

        Versione ridotta di IsolaThoughtWindow._record_refusal: stesso
        file, stessi campi essenziali, aggiornamento se lo stesso intento
        e' gia' presente.
        """
        if self.cognizione is None:
            return
        from datetime import datetime as _dt

        flat = " ".join((testo or "").split())
        if not flat or not rifiuto:
            return
        percorso = self.cognizione.uploads_dir / "isola_rifiuti.jsonl"
        record = {
            "timestamp": _dt.now().isoformat(),
            "text": flat[:300],
            "refusal": str(rifiuto)[:300],
            "reason": str(motivo)[:300],
            "category": str(kwargs.get("category") or "PRINCIPIO").upper(),
            "rivalutabile": bool(kwargs.get("rivalutabile", True)),
            "conditions": list(kwargs.get("conditions") or []),
            "core": self._refusal_core(flat),
        }
        try:
            records = self._leggi_rifiuti()
            for esistente in records:
                if esistente.get("core") == record["core"]:
                    # aggiornamento del record esistente: si porta tutto
                    # al livello nuovo, comprese le condizioni di
                    # rivalutazione (che possono cambiare nel tempo)
                    esistente.update({
                        "refusal": record["refusal"],
                        "reason": record["reason"],
                        "category": record["category"],
                        "rivalutabile": record["rivalutabile"],
                        "conditions": record["conditions"],
                        "updated_at": record["timestamp"],
                    })
                    break
            else:
                records.append(record)
            self._scrivi_jsonl(percorso, records)
        except OSError:
            LOGGER.exception("Registrazione del rifiuto fallita")

    @staticmethod
    def _scrivi_jsonl(percorso: Path, records: list) -> None:
        testo = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records)
        tmp = percorso.with_suffix(percorso.suffix + ".tmp")
        try:
            tmp.write_text(testo, encoding="utf-8")
            tmp.replace(percorso)
        except OSError:
            LOGGER.exception("Scrittura dei rifiuti fallita")

    # ------------------------------------------------------------------
    # Dispatch del pianificatore (era IsolaThoughtWindow._dispatch_planner)
    # ------------------------------------------------------------------
    def _valuta_in_thread(self, risultato: Any) -> None:
        with self._lock_pianificatore:
            if self._pianificatore_occupato:
                self._mostra("Isola è già impegnata: nessun nuovo comando.",
                             "sconosciuto")
                return

        testo = risultato.source_text or ""

        # 1) RIFIUTO FERMO: prima di ogni chiamata a LM Studio
        fermo = self._rifiuto_fermo(testo)
        if fermo:
            rifiuto, motivo, categoria = fermo
            self._registra_rifiuto(
                testo, rifiuto, motivo,
                category=categoria, rivalutabile=False, conditions=[],
            )
            self._mostra(rifiuto, "rifiuto")
            return

        # 2) RIVALUTAZIONE: rifiuto precedente sullo stesso intento
        precedente = self._rifiuto_precedente(testo)
        if precedente and not precedente.get("rivalutabile", True):
            stabile = str(precedente.get("refusal") or "")
            self._mostra(stabile, "rifiuto")
            return

        # 3) IL PIANIFICATORE decide
        with self._lock_pianificatore:
            if self._pianificatore_occupato:
                self._mostra("Isola è già impegnata: nessun nuovo comando.",
                             "sconosciuto")
                return
            self._pianificatore_occupato = True
        self._thread_pianificatore = threading.Thread(
            target=self._valuta,
            args=(risultato, precedente),
            daemon=True, name="isola-pianificatore",
        )
        self._thread_pianificatore.start()

    def _valuta(self, risultato: Any, precedente=None) -> None:
        """Thread: chiede al pianificatore, poi applica l'esito."""
        outcome = None
        try:
            # FASE 7b: RETE DI SICUREZZA. In funzionamento normale questo
            # percorso non si attiva piu' (il Controllore marca ogni
            # messaggio prima che entri nella proiezione), ma se un
            # messaggio arrivasse comunque qui deve ricevere la posizione
            # DI ISOLA come gli altri, mai quella di Emi.
            try:
                from isola_posizioni import leggi_presenza
                pos = (leggi_presenza(self.cognizione.uploads_dir).isola
                       if self.cognizione else "") or ""
            except Exception:  # noqa: BLE001
                pos = ""
            outcome = self.pianificatore.plan_action(
                risultato.source_text,
                prior_refusal=precedente,
                conversation=risultato.context or "",
                posizione=pos,
            )
        except Exception:  # noqa: BLE001
            LOGGER.exception("Pianificatore fallito")
            outcome = None
        finally:
            self._pianificatore_occupato = False
        try:
            # ORIGINE ESPLEICITA: questo percorso nasce da un MESSAGGIO
            # DI EMI (risultato del ponte) -> requester="emi". Le azioni
            # nate da una percezione ambientale NON passano da qui: vanno
            # da _pianifica_rumore, che chiama start_generated con
            # requester="isola" (cosi' _salva_resoconto le distingue).
            self._applica_esito(risultato, outcome, precedente,
                                origine="emi")
        except Exception:  # noqa: BLE001 — il thread non deve morire
            LOGGER.exception("Applicazione dell'esito del pianificatore fallita")
            self._mostra("Errore nell'applicazione del comando.", "errore")

    def _applica_esito(self, risultato: Any, outcome, precedente=None,
                       origine: str = "emi") -> None:
        """Porta l'esito sul motore azioni. Nessun widget.

        origine: "emi" per una richiesta di Emi (percorso del ponte),
        "isola" per un'iniziativa autonoma. Serve a start_generated()
        e quindi a _salva_resoconto() per distinguere le due cose.
        """
        if outcome is None:
            self._mostra("Pianificatore non raggiungibile: chat normale.",
                         "errore")
            return

        piano = outcome.get("azione")
        if piano:
            # FASE 7b: la richiesta ORIGINALE (il testo di Emi da cui e'
            # nato il piano) resta sull'episodio: serve al resoconto che
            # viene salvato in memoria al completamento.
            event = self.azioni.start_generated(
                outcome,
                requester=origine,
                richiesta=str(getattr(risultato, "source_text", "") or ""))
            # In chat SOLO event.display: event.reason e' un codice
            # tecnico (active_episode, empty_plan) e va nel log.
            if not event.ok:
                LOGGER.info("azione non avviata (%s): %s",
                            event.reason, event.display)
            self._mostra(str(event.display or ""),
                         "azione" if event.ok else "azione_rifiutata")
            return

        rifiuto = outcome.get("rifiuto")
        if rifiuto:
            frase = str(rifiuto).strip()
            motivo = str(outcome.get("ragione") or "").strip()
            # Lo Statuto fa rifiutare Isola: la frase arriva in chat E
            # viene registrata nel registro decisionale.
            self._registra_rifiuto(
                risultato.source_text or "", frase, motivo,
                category=str(outcome.get("categoria") or "PRINCIPIO"),
                rivalutabile=bool(outcome.get("rivalutabile", True)),
                conditions=outcome.get("condizioni"),
            )
            self._mostra(frase, "rifiuto")
            return

        self._mostra("Non è un'azione da compiere.", "non_azione")

    # ------------------------------------------------------------------
    # FASE 3 — PERCEZIONE E MOVIMENTO VERSO IL RUMORE
    # Il CicloPonte rileva lo stimolo acustico; Isola decide nel proprio
    # turno cognitivo se ignorarlo o indagarlo. Il Controllore verifica
    # evento, destinazione e stato del corpo prima di applicare il piano.
    # ------------------------------------------------------------------
    def _percezione_e_movimento(self) -> None:
        """Rileva un rumore reale e lo consegna a Isola per la decisione."""
        controllore = getattr(self, "_controllore", None)
        if not (self.azioni and self.cognizione and controllore):
            return
        try:
            from isola_posizioni import (
                percezione_sonora, ultimo_evento_ambientale,
                consuma_evento_ambientale,
            )
            evento = ultimo_evento_ambientale()
            stimolo = percezione_sonora(
                self.cognizione.uploads_dir, evento=evento
            )
        except Exception:  # noqa: BLE001 — nessuna percezione, nessun danno
            return
        if not stimolo:
            if evento is not None:
                try:
                    consuma_evento_ambientale(evento)
                except Exception:  # noqa: BLE001
                    pass
            self._rumore_percepito = ""
            self._rumore_ripresa_da = 0.0
            return

        # Un episodio in corso ha la precedenza: lo stimolo non genera
        # un secondo movimento. Anche il vecchio worker del Ponte, se
        # impegnato su un messaggio legacy, conserva la precedenza.
        if self._episodio_attivo() or self._pianificatore_occupato:
            if self._episodio_attivo():
                try:
                    consuma_evento_ambientale(evento)
                except Exception:  # noqa: BLE001
                    pass
            return

        evento_id = str(evento.get("id") or stimolo)
        with self._lock_pianificatore:
            if self._pianificatore_occupato:
                return
            if (evento_id == self._rumore_percepito
                    and time.monotonic() < self._rumore_ripresa_da):
                return
            self._rumore_percepito = evento_id
            self._rumore_ripresa_da = time.monotonic() + RIPROVA_RUMORE_S

        try:
            avviata = controllore.richiedi_reazione_percezione(stimolo, evento)
            if not avviata:
                self._rumore_ripresa_da = time.monotonic() + 5.0
        except Exception:  # noqa: BLE001
            LOGGER.exception("Consegna della percezione a Isola fallita")
            self._rumore_ripresa_da = time.monotonic() + 5.0

    def rinnova_percipione(self) -> None:
        """Un tentativo di Emi col gate chiuso riapre la finestra del rumore.

        CHIAMA CHI: Controllore._prova_ricongiungimento(), invocato da
        invia_in_thread() (il percorso della finestra Qt) e da invia(),
        solo quando il gate e' chiuso per stanze_diverse
        (isola_controllore.py 0.4.7).

        Cosa FA e cosa NO:
          - NON invia il messaggio: il gate resta dov'e', il testo di Emi
            non arriva a Gemma;
          - NON chiama il pianificatore: al prossimo tick decide come
            sempre _percezione_e_movimento, con i suoi vincoli;
          - NON crea stimoli: quando le stanze sono diverse
            percezione_sonora() lo produce gia' da sola;
          - accorcia solo il backoff a RINNOVO_TENTATIVO_S, e solo se e'
            attivo: se non c'e' nulla da accelerare non fa niente.

        Serve a non far aspettare Emi i 60 s completi di un rifiuto
        precedente, senza per questo permettere un tentativo ogni tick.
        """
        with self._lock_pianificatore:
            minimo = time.monotonic() + RINNOVO_TENTATIVO_S
            if self._rumore_ripresa_da > minimo:
                self._rumore_ripresa_da = minimo

    # ------------------------------------------------------------------
    # FASE H24-1 — INIZIATIVA AUTONOMA DI ISOLA (prima parte)
    #
    # Nessun secondo ciclo e nessun secondo worker di pianificazione:
    # il "quando" lo decide il Controllore nel suo tick, qui si usa lo
    # STESSO pianificatore, lo STESSO mutex (_pianificatore_occupato) e
    # lo STESSO motore azioni gia' in uso per Emi e per i rumori.
    # Le attivita' autonome NON scrivono nella chat di Emi: vivono nel
    # pannello AZIONE, che legge lo stato del motore.
    # ------------------------------------------------------------------
    def _episodio_attivo(self) -> bool:
        """True se il motore azioni ha gia' un episodio in corso."""
        try:
            stato = str((self.azioni.current_view() or {}).get("status") or "")
        except Exception:  # noqa: BLE001 — meglio non avviare che raddoppiare
            return True
        return stato not in ("", "NESSUNA_AZIONE", "COMPLETATO", "ANNULLATO")

    def avvia(self) -> None:
        self._chiuso.clear()

        def _ciclo() -> None:
            while not self._chiuso.wait(self._intervallo):
                self.tick()

        self._thread = threading.Thread(
            target=_ciclo, daemon=True, name="isola-ponte"
        )
        self._thread.start()

    def chiudi(self) -> None:
        self._chiuso.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=3.0)

# base_dir del motore: uploads_dir ne e' DERIVATO come
# base_dir / "data" / "uploads" (NON passare uploads come base_dir).
DEFAULT_BASE_DIR = r"F:\OPEN WebUI"


def costruisci(
    base_dir: Optional[str] = None,
    url: Optional[str] = None,
    modello: Optional[str] = None,
) -> dict[str, Any]:
    """Crea e collega tutti gli oggetti. NESSUNA finestra, NESSUN mainloop.

    Ritorna il dizionario dei pezzi: serve sia al main() sia ai test,
    che cosi' verificano il wiring senza un display.
    """
    base = Path(base_dir) if base_dir else Path(DEFAULT_BASE_DIR)
    uploads = base / "data" / "uploads"

    # --- 1. gestore unico per le richieste a Gemma ---
    kwargs_llm: dict[str, Any] = {}
    if url:
        kwargs_llm["url"] = url
    if modello:
        kwargs_llm["model"] = modello
    llm = IsolaLLM(**kwargs_llm)

    # --- 2. memoria: UNA sola istanza per tutti ---
    # La proiezione e' il file di Isola, gia' scelto da
    # NOME_PROIEZIONE_CTK: parte vuoto e si riempie con le nuove
    # conversazioni. Il guard di isola_memoria (dimensione > 0 and not
    # ha_importato) rifiuta solo un file che ha gia' contenuto, quindi
    # un file nuovo va scritto senza difesa.
    memoria = Memoria(
        uploads_dir=uploads,
        nome_proiezione=NOME_PROIEZIONE_CTK,
    )
    memoria.apri()

    # --- 3. conversazione (carica i prompt da prompts/) ---
    conversazione = Conversazione(
        uploads_dir=uploads, llm=llm, memoria=memoria,
        proiezione_attiva=True,
    )
    conversazione.apri()

    # --- 4. motore cognitivo: sottoclasse del motore originale ---
    cognizione = Cognizione(
        base_dir=str(base), llm=llm, memoria=memoria
    )

    # --- 5. coordinazione: creata piu' SOTTO, dopo le azioni ---
    # Il Controllore va creato DOVE azioni viene costruito: riferirsi a
    # una variabile locale prima della sua assegnazione fa scattare
    # UnboundLocalError, per quanto la variabile "esista" piu' avanti
    # nella stessa funzione.

    # --- 5b. STRUMENTI (Isola - Diario Visivo e Introspezione) ---
    # Il modulo tool e' OWUI ma e' una classe portabile: __init__ fa
    # solo self.valves = self.Valves() e i default dei Valves
    # coincidono con uploads/. La classe protegge gia' dal path
    # traversal, quindi non serve un guscio nostro.
    #
    # I nomi dei parametri sono quelli REALI delle funzioni: il
    # modello li deve riconoscere, quindi non vanno rinominati.
    strumenti_registrati: list[str] = []
    try:
        # FASE 4-C: il modulo e' nostro, non piu' owui_*
        from isola_strumento_memoria_visiva import Tools as _MemoriaVisiva

        _memoria_visiva = _MemoriaVisiva()

        # I Valves del tool hanno DEFAULT HARDCODED su
        # F:\OPEN WebUI e su un endpoint/modello fissi. Li riallineiamo
        # alla NOSTRA configurazione: cosi' se cambia base_dir o
        # modello, il tool li segue invece di puntare altrove.
        _memoria_visiva.valves.VISUAL_DIR = str(uploads / "memoryvision")
        _memoria_visiva.valves.LMSTUDIO_API_URL = llm.chat_url
        _memoria_visiva.valves.VISION_MODEL = llm.model
        # FASE 1 MEMORYVISION: la richiesta multimodale passa dal worker
        # unico (IsolaLLM.interprete) invece che da una chiamata HTTP
        # diretta. Il payload con image_url va invariato: nessuna modifica
        # a isola_llm.py. Senza questa iniezione il tool resta standalone.
        _memoria_visiva.llm = llm

        _elenco = [
            (
                "check_visual_memories",
                "Consulta i ricordi visivi di Isola nella cartella "
                "memoryvision: elenca i ricordi che corrispondono "
                "all'argomento, analizzando al volo quelli privi di "
                "descrizione.",
                {
                    "query_topic": {
                        "type": "string",
                        "description": (
                            "Argomento da cercare nei ricordi visivi. "
                            "Stringa vuota per elencarli tutti."
                        ),
                    }
                },
                _memoria_visiva.check_visual_memories,
            ),
            (
                "save_visual_note",
                "Salva o aggiorna la nota di un ricordo visivo nel file "
                ".txt associato all'immagine, in DUE sezioni distinte: "
                "OSSERVAZIONE (solo i pixel) e IMPRESSIONE DI ISOLA (la "
                "tua lettura personale), piu' titolo ed emozione. Usala "
                "quando un'immagine ha un valore e vuoi poterci tornare.",
                {
                    "image_name": {
                        "type": "string",
                        "description": (
                            "Nome del file immagine (es. ricordo.jpg)."
                        ),
                    },
                    "description": {
                        "type": "string",
                        "description": (
                            "OSSERVAZIONE: solo cio' che si vede nei "
                            "pixel — persone, animali, oggetti, posizioni, "
                            "posture, abiti, colori, scritte, numeri, "
                            "dettagli piccoli; segnala cio' che e' incerto. "
                            "Nessuna interpretazione, nessuna poesia, "
                            "nessun riferimento personale."
                        ),
                    },
                    "impressione": {
                        "type": "string",
                        "description": (
                            "IMPRESSIONE DI ISOLA: atmosfera, sensazioni "
                            "ed emozioni, associazioni personali, "
                            "significati evocativi. La tua voce poetica "
                            "va SOLO qui, mai dentro l'osservazione "
                            "(facoltativo)."
                        ),
                    },
                    "title": {
                        "type": "string",
                        "description": (
                            "Titolo breve che coglie l'essenza del "
                            "ricordo (opzionale)."
                        ),
                    },
                    "emotion": {
                        "type": "string",
                        "description": (
                            "L'emozione predominante o il mood (opzionale)."
                        ),
                    },
                },
                _memoria_visiva.save_visual_note,
            ),
            (
                "rename_visual_memory",
                "Rinomina un ricordo visivo: sposta insieme immagine e "
                "file .txt, cosi' non resta nessun ricordo orfano.",
                {
                    "old_filename": {
                        "type": "string",
                        "description": "Il nome attuale del file.",
                    },
                    "new_filename": {
                        "type": "string",
                        "description": (
                            "Il nuovo nome. Se non ha estensione le "
                            "viene aggiunta quella originale."
                        ),
                    },
                },
                _memoria_visiva.rename_visual_memory,
            ),
        ]

        for nome, descrizione, parametri, handler in _elenco:
            conversazione.registra_strumento(
                nome, descrizione, parametri, handler
            )
            strumenti_registrati.append(nome)
    except Exception:  # noqa: BLE001 — senza strumenti la chat funziona
        LOGGER.exception("Strumento memoria_visiva non disponibile")

    # --- 5c. STRUMENTI (Cognitive & Memory Agent) ---
    # 11 strumenti reali. ESCLUSI le 6 @property (isola_dir,
    # discussions_dir, ...) che sono percorsi, non strumenti: il
    # modello non deve leggere i percorsi del disco.
    #
    # Gli handler ASYNC (5) vengono eseguiti dal ciclo di
    # isola_conversazione con asyncio.run: nessuna modifica al tool.
    #
    # Il tool legge/scrive i FILE REALI di Isola (thoughts, intuizioni,
    # discussione/): nessuna migrazione, base_dir coincide.
    try:
        # FASE 4-C: il modulo e' nostro, non piu' owui_*
        from isola_strumento_memoria_cognitiva import Tools as _MemoriaCognitiva

        _mc = _MemoriaCognitiva()
        # i Valves hanno ISOLA_DIR hardcoded: lo riallineiamo alla
        # nostra configurazione, come fatto per memoria_visiva.
        _mc.valves.ISOLA_DIR = str(uploads)

        # --- FASE 4-C: il patch di "PASSO 1" NON serve piu' ---
        # conversation_file e' gia' giusto dentro il NOSTRO modulo
        # (isola_strumento_memoria_cognitiva punta a
        # isola_conversazione_ctk.txt). La regola "RICORDO DEL PASSATO"
        # del prompt 03 legge quindi il file nostro direttamente.

        _strumenti_mc = [
            # --- memoria delle discussioni ---
            ("leggi_conversazione",
             "Legge le ultime battute della conversazione con Emi, "
             "verbatim, con i ruoli. Usala quando Emi chiede di una "
             "conversazione passata o di riprendere il discorso.",
             {"limite": {"type": "integer",
                         "description": "Quante battute leggere (default 20)."},
              "data": {"type": "string",
                       "description": ("Data opzionale GG-MM-AAAA o "
                                       "AAAA-MM-GG: legge solo quel giorno.")}},
            _mc.leggi_conversazione),
            ("save_or_update_log",
             "Salva un resoconto, una decisione o i punti chiave nel diario "
             "delle discussioni. Non serve indicare data o numero: c'e' un "
             "solo file per giornata, e ogni salvataggio dello stesso giorno "
             "lo aggiorna. Il giorno successivo si apre un nuovo diario.",
             {"content": {"type": "string",
                          "description": "Il testo da salvare."},
              "emotion": {"type": "string",
                          "description": "Emozione dominante (opzionale)."}},
            _mc.save_or_update_log),
            ("read_log_file",
             "Legge integralmente un file di discussione specifico.",
             {"data": {"type": "string",
                       "description": "Data GG-MM-AAAA o il nome completo del file "
                                      "(es. discussione_28-11-2026_2.md): con il "
                                      "nome il numero si ricava da li'."},
              "numero": {"type": "integer",
                         "description": "Numero della discussione (opzionale: "
                                        "1 se manca)."}},
            _mc.read_log_file),
            ("list_memories",
             "Elenca tutti i file di memoria delle discussioni disponibili.",
             {}, _mc.list_memories),
            ("find_memory_by_keyword",
             "Cerca parole o frasi nei file di memoria delle discussioni.",
             {"query": {"type": "string",
                        "description": "Testo da cercare."}},
            _mc.find_memory_by_keyword),
            # --- pensieri e intuizioni ---
            ("leggi_ultimi_pensieri",
             "Recupera gli ultimi pensieri autonomi di Isola.",
             {"limite": {"type": "integer",
                         "description": "Quanti pensieri (default 5)."}},
            _mc.leggi_ultimi_pensieri),
            ("leggi_ultime_intuizioni",
             "Recupera le intuizioni di Isola: con solo_inexplorate=True "
             "mostra quelle in riposo, con False tutte.",
             {"limite": {"type": "integer", "description": "Quante (default 3)."},
              "solo_inexplorate": {"type": "boolean",
                                   "description": "True = solo non esplorate."}},
            _mc.leggi_ultime_intuizioni),
            ("marca_intuizione_esplorata",
             "Marca come esplorata un'intuizione che e' stata discussa.",
             {"frammento_testo": {"type": "string",
                                  "description": "Frammento che identifica "
                                                 "l'intuizione."}},
            _mc.marca_intuizione_esplorata),
            # --- risveglio e finestra di pensiero ---
            ("check_awakening",
             "Recupera il contesto dell'ultimo risveglio: quanto tempo e' "
             "passato e lo stato biologico. Da usare all'avvio di una chat.",
             {}, _mc.check_awakening),
            ("battito_finestra",
             "Verifica lo stato della Finestra di Pensiero e se ci sono "
             "impulsi in attesa.",
             {}, _mc.battito_finestra),
            ("semina_pensiero",
             "Deposita un impulso, una domanda o una direttiva nella "
             "Finestra di Pensiero autonoma.",
             {"impulso": {"type": "string",
                          "description": "L'impulso da seminare."}},
            _mc.semina_pensiero),
        ]

        for nome, descrizione, parametri, handler in _strumenti_mc:
            conversazione.registra_strumento(
                nome, descrizione, parametri, handler
            )
            strumenti_registrati.append(nome)
    except Exception:  # noqa: BLE001 — senza strumenti la chat funziona
        LOGGER.exception("Strumento memoria_cognitiva non disponibile")

    # --- 5d. STRUMENTI (Isola — Visione e Web) ---
    # 7 funzioni, tutte SYNC. La ricerca web ha un doppio import
    # nel tool: prova `ddgs` e poi `duckduckgo_search`. Sul PC
    # dell'utente e' presente solo il secondo, e il fallback copre.
    try:
        # FASE 4-C: il modulo e' nostro, non piu' owui_*
        from isola_strumento_visione_web import Tools as _VisioneWeb

        _vw = _VisioneWeb()
        # stessi tre riallineamenti di memoria_visiva
        _vw.valves.VISUAL_DIR = str(uploads / "memoryvision")
        _vw.valves.LMSTUDIO_API_URL = llm.chat_url
        _vw.valves.VISION_MODEL = llm.model

        _strumenti_vw = [
            ("search_web",
             "Cerca sul web e restituisce i risultati in testo.",
             {"query": {"type": "string", "description": "La ricerca."},
              "site_filter": {"type": "string",
                              "description": "Limita a un sito (opzionale)."},
              "depth": {"type": "integer",
                        "description": "Quanti risultati (default 3)."},
              "save_to_memory": {"type": "boolean",
                                 "description": "Salva in memoria (opzionale)."}},
            _vw.search_web),
            ("read_web_page",
             "Scarica una pagina web e ne restituisce il TESTO "
             "(titolo + paragrafi).",
             {"url": {"type": "string", "description": "L'indirizzo http/https."},
              "max_chars": {"type": "integer",
                            "description": "Quanti caratteri (default 8000)."}},
            _vw.read_web_page),
            ("list_memory_images",
             "Elenca i nomi dei file immagine presenti nella cartella "
             "memoryvision. Usalo quando Emi chiede quali immagini sono "
             "disponibili o quando non identifica un'immagine precisa.",
             {}, _vw.list_memory_images),
            ("identify_image",
             "Osserva davvero i pixel di un'immagine e restituisce "
             "un'analisi visiva. Usalo quando Emi chiede di guardare, "
             "osservare, riconoscere o descrivere un'immagine specifica "
             "presente in memoryvision (nome file) o indicata da URL. "
             "Non sostituire questa osservazione con descrizioni ricordate "
             "o supposizioni. Se il file non è identificabile, usa prima "
             "list_memory_images.",
             {"target": {"type": "string",
                         "description": "Nome del file oppure URL."},
              "domanda": {"type": "string",
                          "description": "Domanda mirata da porre "
                                         "(opzionale: senza, descrizione generale)."}},
            _vw.identify_image),
            ("visual_search",
             "Motore visivo di Isola: cerca immagini e le salva.",
             {"query": {"type": "string", "description": "Cosa cercare."},
              "mode": {"type": "string",
                       "description": "mirata (default) oppure ampia."},
              "site_filter": {"type": "string",
                              "description": "Limita a un sito (opzionale)."},
              "max_candidates": {"type": "integer",
                                 "description": "Quanti candidati (default 4)."},
              "domanda": {"type": "string",
                          "description": "Domanda mirata (opzionale)."}},
            _vw.visual_search),
            ("identify_reverse_image",
             "Ricerca visiva inversa: partendo da un'immagine, trova "
             "dove compare e cosa rappresenta.",
             {"target": {"type": "string",
                         "description": "Nome del file oppure URL."}},
            _vw.identify_reverse_image),
            ("search_and_save_image",
             "Cerca un'immagine sul web e la salva in memoryvision.",
             {"query": {"type": "string", "description": "Cosa cercare."},
              "site_filter": {"type": "string",
                              "description": "Limita a un sito (opzionale)."},
              "filename_prefix": {"type": "string",
                                  "description": "Prefisso del file salvato "
                                                 "(opzionale)."}},
            _vw.search_and_save_image),
        ]

        for nome, descrizione, parametri, handler in _strumenti_vw:
            conversazione.registra_strumento(
                nome, descrizione, parametri, handler
            )
            strumenti_registrati.append(nome)
    except Exception:  # noqa: BLE001 — senza strumenti la chat funziona
        LOGGER.exception("Strumento visione_web non disponibile")

    # --- 5e. STRUMENTO: RICORDI da isola.db (la FONTE) ---
    # leggi_conversazione legge la PROIEZIONE (tetto 400 righe): qui no.
    # Registrato qui come gli altri strumenti, senza file nuovi.
    def _ricordi(limite: int = 50, data: str = "", query: str = "") -> str:
        """Ogni errore diventa STRINGA: il turno non muore mai."""
        try:
            conta = int(limite)
        except (TypeError, ValueError):
            conta = 50
        conta = max(1, min(conta, 100))
        # RICERCA PER ARGOMENTO (H24 recupero ricordi): con una parola
        # chiave si allarga la finestra, perche' la ricerca e' SQL-side
        # (isola_memoria.messaggi(q=...)) e non vuole essere limitata
        # alle ultime N battute. Solo lettura: nessuna migrazione.
        termine = str(query or "").strip()
        if termine:
            conta = max(conta, 300)
        try:
            righe = memoria.messaggi(
                limite=conta, data=str(data or ""), recenti=True, q=termine
            )
        except Exception as e:  # noqa: BLE001
            return f"Memoria non leggibile: {type(e).__name__}: {e}"
        if not righe:
            # TRE CASI DISTINTI (H24 recupero ricordi): archivio vuoto,
            # archivio presente ma nessuna corrispondenza, errore di
            # lettura (gestito sopra). Non si dichiara mai "vuoto" quando
            # in realta' la ricerca non ha trovato nulla.
            vuoto = None
            try:
                vuoto = not memoria.messaggi(limite=1, recenti=True)
            except Exception:  # noqa: BLE001 — non saputo: non si inventa
                vuoto = None
            if termine:
                if vuoto:
                    return (
                        "La memoria di Isola e' vuota: non c'e' nulla da "
                        f"cercare per '{termine}'."
                    )
                return (
                    f"Nessuna corrispondenza per '{termine}' nella memoria "
                    "conversazionale. Prova con un'altra parola o con un "
                    "argomento piu' ampio; senza query tornano le ultime "
                    "battute."
                )
            if data:
                return (
                    f"Nessun ricordo per {data}. Prova senza data, oppure "
                    "list_memories + read_log_file per i file di discussione."
                )
            return (
                "La memoria conversazionale e' ancora vuota: non ho nulla "
                "da ricordare."
            )
        # data + ruolo in ogni riga; i record delle AZIONI restano
        # distinti dalle battute conversazionali (origine != "chat"):
        # non si cancellano, non si perdono, ma non si fanno passare per
        # parole dette in chat.
        def riga(r) -> str:
            origine = str(r.get("origine") or "chat")
            prefisso = "" if origine in ("chat", "proiezione") else f"[{origine}] "
            return f"[{r['ts']}] {prefisso}{r['label']}: {r['testo']}"

        testo = "\n".join(riga(r) for r in righe)
        return testo[:4000]

    conversazione.registra_strumento(
        "ricordi",
        "Memoria completa di Isola (isola.db), senza il tetto delle 400 "
        "righe. Usala per 'ti ricordi', 'cosa abbiamo parlato', 'riprendiamo', "
        "per le date precise E per ARGOMENTI: con query cerca nel testo "
        "senza limitarti alle ultime battute. Ritorna data e ruolo per "
        "ogni riga; i record [azione] sono resoconti, non battute di chat. "
        "Rispondi SOLO su cio' che hai letto: se non c'e', dillo e non "
        "ricostruire a sensazione.",
        {"limite": {"type": "integer",
                    "description": "Quante battute, 1-100 (default 50)."},
         "data": {"type": "string",
                  "description": "Opzionale: GG-MM-AAAA o AAAA-MM-GG."},
         "query": {"type": "string",
                   "description": "Ricerca per argomento o parola chiave "
                                  "nel testo dei ricordi (case insensitive). "
                                  "Usala quando Emi chiede un argomento "
                                  "preciso invece di una data."}},
        _ricordi,
    )
    strumenti_registrati.append("ricordi")

    # --- 5f. STRUMENTO: ricordi delle chat PRECEDENTI (webui.db) ---
    # Stessa funzione di 'ricordi', ma sulla cronologia di OWUI, prima
    # della migrazione. webui.db e' PROIBITO: lo apre SOLO questo
    # modulo, SOLO in lettura (mode=ro + PRAGMA query_only), e solo
    # quando Emi chiede un ricordo. All'avvio non viene toccato.
    try:
        from isola_webui import ricordi_webui

        _webui_db = base / "data" / "webui.db"

        def _ricordi_precedenti(limite: int = 50, data: str = "",
                                query: str = "") -> str:
            return ricordi_webui(_webui_db, limite=limite, data=data,
                                 query=query)

        conversazione.registra_strumento(
            "ricordi_webui",
            "Conversazioni con Emi PRECEDENTI alla migrazione, "
            "dall'archivio di Open WebUI. Usala per 'cosa parlavamo "
            "prima', 'prima del trasferimento', 'le vecchie chat'. Per "
            "il presente e per isola.db usa invece 'ricordi'. Rispondi "
            "SOLO su cio' che hai letto.",
            {"limite": {"type": "integer",
                        "description": "Quante battute, 1-100 (default 50)."},
             "data": {"type": "string",
                      "description": "Opzionale: GG-MM-AAAA o AAAA-MM-GG."},
             "query": {"type": "string",
                       "description": "Ricerca per argomento o parola chiave "
                                      "nel testo, nelle risposte o nel titolo "
                                      "della chat (case insensitive)."}},
            _ricordi_precedenti,
        )
        strumenti_registrati.append("ricordi_webui")
    except Exception:  # noqa: BLE001 — senza, la chat funziona lo stesso
        LOGGER.exception("Strumento ricordi_webui non registrato")

    # --- 6. ponte, azioni, pianificatore ---
    # Nessuno di questi e' indispensabile: se uno manca, la chat e
    # il pensiero funzionano lo stesso.
    azioni: Optional[Any] = None
    if AZIONI_DISPONIBILE:
        try:
            # time_scale 1.0 = tempo reale (il motore originale usava 1.0
            # nella finestra; il default della classe e' 8.0)
            # uploads_dir: quando un passo nomina una stanza, il motore
            # aggiorna isola_stato_corporeo.txt (fonte della UI e del
            # pensiero). Senza cartella, nessuna scrittura.
            azioni = IsolaActionEngine(time_scale=1.0, uploads_dir=uploads)
        except Exception:  # noqa: BLE001
            LOGGER.exception("Motore delle azioni non inizializzato")

    ponte: Optional[Any] = None
    if azioni is not None and PONTE_DISPONIBILE:
        try:
            import isola_chat_ponte as _ponte_modulo

            # Il ponte ascolta il NOSTRO file, non quello di OWUI.
            # PREFERRED_CHAT_NAME e' una costante di MODULO: si riallinea
            # da qui, senza modificare isola_chat_ponte.py (file riusato
            # intatto; stessa tecnica dell'override dei Valves dei tool).
            _ponte_modulo.PREFERRED_CHAT_NAME = NOME_PROIEZIONE_CTK

            # Il file DEVE esistere all'avvio: se manca, il ponte ignora
            # la preferenza e cade sugli altri .md/.txt della cartella
            # (i log di discussione). Un file vuoto e' innocuo: il guard
            # di Memoria rifiuta solo un file con contenuto.
            destinazione = uploads / NOME_PROIEZIONE_CTK
            if not destinazione.exists():
                destinazione.write_text("", encoding="utf-8")

            ponte = IsolaChatBridge(uploads_dir=uploads)
        except Exception:  # noqa: BLE001
            LOGGER.exception("Ponte chat non inizializzato")

    pianificatore: Optional[Any] = None
    if azioni is not None and PIANIFICATORE_DISPONIBILE:
        try:
            charter = ""
            # LO STATUTO VIVE NEL PROMPT 04 in uploads/prompts/.
            # Si cerca per prefisso "04_" o per "STATUTO" nel nome: il nome
            # reale ha l'accento (INTEGRITA' / INTEGRITA'') e non va
            # scritto a mano, altrimenti un refuso lo rende irreperibile.
            prompts_dir = uploads / "prompts"
            candidati: list[Path] = []
            if prompts_dir.is_dir():
                candidati = sorted(
                    p for p in prompts_dir.glob("*.txt")
                    if p.name.startswith("04_") or "STATUTO" in p.name.upper()
                )
            if candidati:
                charter = candidati[0].read_text(
                    encoding="utf-8", errors="replace"
                )
            # gestore=llm -> TUTTE le richieste passano da isola_llm
            pianificatore = IsolaPlanner(
                llm.url, llm.model, timeout=90.0,
                charter=charter, gestore=llm,
            )
        except Exception:  # noqa: BLE001
            LOGGER.exception("Pianificatore non inizializzato")

    # --- 5. COORDINAZIONE: qui azioni ESISTE davvero ---
    # SEZ-07 (AZIONE) legge controllore.azioni: passandoglielo qui il
    # pannello mostra lo stato reale invece di "modulo assente".
    # isola_azioni e' opzionale: se None, la finestra degrada da sola.
    controllore = Controllore(
        cognizione, conversazione, memoria, azioni=azioni
    )

    # La decisione fisica nasce nella mente conversazionale di Isola.
    # Questo strumento è soltanto il ponte esecutivo verso il corpo:
    # valida il piano e lo consegna al motore, senza una seconda chiamata
    # al Pianificatore.
    conversazione.registra_strumento(
        "avvia_azione_fisica",
        "Esegue nel corpo un'azione fisica che TU, Isola, hai deciso di "
        "compiere. Se accetti una richiesta concreta di Emi e scegli di "
        "eseguirla, DEVI usare questo strumento: non limitarti a raccontare "
        "lo spostamento in chat. Non usarlo per modi di dire, ipotesi o "
        "semplice conversazione, né se decidi di rifiutare o chiedere "
        "chiarimenti. Fornisci obiettivo e passi concreti, in ordine; ogni "
        "passo deve descrivere un movimento o un'azione osservabile e "
        "indicare luogo e oggetto quando servono. Il risultato avviata=true "
        "conferma solo l'avvio, non il completamento: non dichiarare "
        "l'attività conclusa finché il motore non lo conferma.",
        {
            "obiettivo": {
                "type": "string",
                "description": "Obiettivo fisico complessivo, breve e concreto."
            },
            "passi": {
                "type": "array",
                "description": "Sequenza ordinata di 1-24 passi fisici.",
                "items": {
                    "type": "object",
                    "properties": {
                        "testo": {"type": "string", "description": "Azione concreta."},
                        "durata": {"type": "number", "description": "Durata simulata in secondi, 1-30."},
                        "intent": {"type": "string", "description": "muovi, prendi, posa, apri, chiudi, usa, aspetta, guarda, cerca, parla oppure altro."},
                        "oggetto": {"type": "string", "description": "Oggetto coinvolto, se presente."},
                        "luogo": {"type": "string", "description": "Stanza reale della casa, se serve."}
                    }
                }
            },
            "condivisa": {
                "type": "boolean",
                "description": "True solo se l'attività viene svolta insieme a Emi."
            },
            "conclusione": {
                "type": "string",
                "description": "Esito atteso, non una dichiarazione di completamento."
            },
            "frase": {
                "type": "string",
                "description": "Breve descrizione narrativa facoltativa dell'avvio."
            }
        },
        controllore.avvia_azione_fisica,
    )

    # Il giudizio su una risposta a un chiarimento appartiene a Isola.
    # Questo tool applica soltanto la transizione scelta nel turno chat.
    conversazione.registra_strumento(
        "gestisci_chiarimento_attivita",
        "Gestisce un chiarimento che Isola aveva chiesto durante un'attività "
        "fisica progressiva. Usalo SOLO se il messaggio appena ricevuto da Emi "
        "risponde davvero alla domanda in attesa oppure se Emi dichiara "
        "chiaramente di voler interrompere quell'attività. Non usarlo per "
        "messaggi non pertinenti o conversazione ordinaria.",
        {
            "esito": {
                "type": "string",
                "enum": ["risolto", "annulla"],
                "description": "'risolto' se la risposta fornisce l'informazione richiesta; "
                               "'annulla' se Emi interrompe esplicitamente l'attività."
            }
        },
        controllore.gestisci_chiarimento_attivita,
    )

    # La decisione sulle fasi successive appartiene a Isola.
    # Il Controllore controlla lo stato e applica la transizione al motore.
    conversazione.registra_strumento(
        "decidi_prossima_fase",
        "Registra la TUA decisione su un'attività progressiva già accettata. "
        "Usalo una sola volta dopo aver considerato obiettivo complessivo, "
        "richiesta originale, passi completati e posizione. Scegli: "
        "'continua' con una fase necessaria di 1-3 passi concreti; "
        "'chiarimento' se manca un'informazione indispensabile; "
        "'completato' soltanto se l'obiettivo è stato davvero raggiunto. "
        "Non proporre attività estranee, non ripetere passi e non inventare "
        "fatti. Il runtime rifiuta fasi fuori obiettivo, ripetitive o oltre "
        "il limite. Dopo il risultato, racconta l'esito solo se il turno "
        "è rivolto a Emi.",
        {
            "esito": {
                "type": "string",
                "enum": ["continua", "chiarimento", "completato"],
                "description": "La tua scelta per la fase successiva."
            },
            "obiettivo_fase": {
                "type": "string",
                "description": "Obiettivo breve della prossima fase, obbligatorio per continua."
            },
            "passi": {
                "type": "array",
                "description": "Da 1 a 3 passi concreti, solo per continua.",
                "items": {
                    "type": "object",
                    "properties": {
                        "testo": {"type": "string"},
                        "durata": {"type": "number"},
                        "intent": {"type": "string"},
                        "oggetto": {"type": "string"},
                        "luogo": {"type": "string"}
                    }
                }
            },
            "conclusione": {
                "type": "string",
                "description": "Conclusione fattuale, solo per completato."
            },
            "domanda": {
                "type": "string",
                "description": "Informazione mancante, solo per chiarimento."
            }
        },
        controllore.decidi_prossima_fase,
    )

    # Decisione autonoma H24: Isola sceglie se iniziare un'attività.
    conversazione.registra_strumento(
        "decidi_iniziativa_autonoma",
        "Registra la TUA decisione durante un momento di autonomia. "
        "Se desideri iniziare un'attività concreta, usa azione=true, "
        "decisione='condivisa' se vuoi riprendere/portare avanti un'attività "
        "con Emi oppure 'tempo_libero' per un'attività tua, e descrivi "
        "attivita e frase. Se preferisci non iniziare nulla, usa azione=false "
        "e decisione='tempo_libero'. Non inventare richieste di Emi, oggetti "
        "o fatti. Lo strumento è interno: non scrivere in chat.",
        {
            "azione": {"type": "boolean", "description": "Se vuoi davvero iniziare un'attività."},
            "decisione": {"type": "string", "enum": ["condivisa", "tempo_libero"]},
            "attivita": {"type": "string", "description": "Obiettivo breve e concreto, obbligatorio se azione=true."},
            "frase": {"type": "string", "description": "Breve descrizione in prima persona dell'attività."}
        },
        controllore.decidi_iniziativa_autonoma,
    )

    # Ripresa di un'attività autonoma sospesa: Isola decide, il runtime applica.
    conversazione.registra_strumento(
        "decidi_ripresa_attivita",
        "Registra la TUA decisione su una tua attività autonoma sospesa dopo " 
        "il ritorno di Emi. Valuta obiettivo, passi completati e residui, " 
        "conversazione recente e possibile cambiamento di contesto. Scegli " 
        "'riprendi' se l'attività conserva senso, oppure 'abbandona' se non " 
        "è più pertinente o sarebbe sbagliato proseguirla. Non dichiarare " 
        "completato ciò che il motore non ha completato. Motivo breve, in " 
        "prima persona e non rivolto a Emi. È un turno interno: non scrivere in chat.",
        {
            "esito": {
                "type": "string", "enum": ["riprendi", "abbandona"],
                "description": "La tua scelta sull'attività sospesa."
            },
            "motivo": {
                "type": "string",
                "description": "Breve motivo della scelta, senza dialogo con Emi."
            }
        },
        controllore.decidi_ripresa_attivita,
    )

    # Reazione a una percezione: Isola sceglie se ignorare o indagare.
    conversazione.registra_strumento(
        "decidi_reazione_percezione",
        "Registra la TUA reazione a uno stimolo uditivo realmente percepito. "
        "Se vuoi indagare, usa azione=true e proponi un obiettivo e passi "
        "concreti. Il piano deve contenere un passo intent='muovi' con "
        "luogo uguale alla provenienza del rumore indicata nel contesto. "
        "Non inventare chi ha prodotto il suono e non dedurre dove si trovi "
        "Emi. Se non vuoi reagire, usa azione=false. Non parlare in chat.",
        {
            "azione": {"type": "boolean", "description": "Se vuoi avvicinarti per capire il rumore."},
            "obiettivo": {"type": "string", "description": "Obiettivo dell'indagine."},
            "passi": {
                "type": "array", "description": "Da 1 a 8 passi fisici.",
                "items": {"type": "object", "properties": {
                    "testo": {"type": "string"},
                    "durata": {"type": "number"},
                    "intent": {"type": "string"},
                    "oggetto": {"type": "string"},
                    "luogo": {"type": "string"}
                }}
            },
            "frase": {"type": "string", "description": "Descrizione breve della tua intenzione."}
        },
        controllore.decidi_reazione_percezione,
    )

    # --- 5g. DESIDERI: PUBBLICAZIONE AUTOMATICA IN CHAT RIMOSSA ---
    # (FASE 4c) I desideri restano parte della vita cognitiva di Isola:
    # la categoria DESIDERIO, il pannello SEZ-11, le intuizioni e gli
    # archivi .jsonl NON sono toccati. Non viene piu' scritto nulla in
    # chat senza che Emi lo chieda. impulsi_isola.py resta INTATTO ed
    # e' usabile solo in manuale (python impulsi_isola.py --una-volta):
    # nessun altro percorso lo invoca piu'.

    # --- EVENTI IN CRONLOGIA (PARTE AC sez.90) ---
    # Il ponte e il pianificatore girano in thread propri: NON toccano i
    # widget. controllore._mostra_risposta e' il callback che installa la
    # finestra (isola_ui) e che, se lo si chiama da un thread, mette in
    # coda in _arrivi_chat: la coda thread-safe che ESISTE GIA'.
    _ETICHETTE_EVENTO = {
        "azione_rifiutata": "Azione rifiutata",
        "rifiuto": "Rifiuto",
        "errore": "Errore",
        "non_azione": "Non e' un'azione",
        "da_valutare_azione": "Da valutare",
    }

    def _mostra_in_chat(testo: str, intent: str) -> None:
        """Un evento del ponte/pianificatore diventa una battuta di Isola."""
        if not testo:
            return
        prefisso = _ETICHETTE_EVENTO.get(str(intent or ""), "")
        controllore._mostra_risposta(
            f"{prefisso}: {testo}" if prefisso else str(testo))

    ciclo_ponte = CicloPonte(
        ponte, azioni, pianificatore, cognizione=cognizione,
        mostra=_mostra_in_chat,
    )
    ciclo_ponte._controllore = controllore
    # Le fasi progressive sono rivalutate dal turno cognitivo di Isola;
    # il CicloPonte non riceve più questa decisione.
    controllore.prenota_pianificatore = ciclo_ponte.prenota_pianificatore
    controllore.rilascia_pianificatore = ciclo_ponte.rilascia_pianificatore

    # Il Controllore conserva gate, timer e coordinamento del runtime.
    # La mente di Isola decide in Conversazione: chat, iniziative H24,
    # reazioni alle percezioni, fasi progressive e ripresa AFK. Il
    # Pianificatore resta soltanto nel fallback del CicloPonte.
    controllore.ponte = ponte
    controllore.registra_rifiuto = ciclo_ponte._registra_rifiuto
    # P4: un tentativo di Emi con il gate chiuso riapre la finestra del
    # rumore. Stesso schema di sopra: hook iniettato dopo la costruzione,
    # nessuna dipendenza circolare. Il gate NON viene aggirato.
    controllore.rinnova_percipione = ciclo_ponte.rinnova_percipione

    return {
        "base_dir": base,
        "uploads": uploads,
        "llm": llm,
        "memoria": memoria,
        "conversazione": conversazione,
        "cognizione": cognizione,
        "controllore": controllore,
        "azioni": azioni,
        "ponte": ponte,
        "pianificatore": pianificatore,
        "strumenti": strumenti_registrati,
        "ciclo_ponte": ciclo_ponte,
    }


def verifica(pezzi: dict[str, Any]) -> list[tuple[str, bool, str]]:
    """Controlli di avvio. Ritorna (nome, ok, dettaglio).

    Nessun testo di conversazione e nessun contenuto di prompt.
    """
    out: list[tuple[str, bool, str]] = []
    memoria: Memoria = pezzi["memoria"]
    conversazione: Conversazione = pezzi["conversazione"]
    cognizione: Cognizione = pezzi["cognizione"]

    dna = cognizione.verifica_dna()
    out.append(("cartella prompts", dna["esiste"], dna["cartella"]))
    out.append(("prompt .txt caricati", dna["n_file"] > 0,
                f"{dna['n_file']} file, {dna['caratteri']} caratteri"))

    rapporto = memoria.rapporto()
    out.append(("database SQLite", Path(rapporto["database"]).exists(),
                rapporto["database"]))
    out.append(("proiezione attiva su file nostro",
                bool(conversazione.proiezione_attiva),
                str(conversazione.memoria.proiezione_path)))

    # Solo ESISTENZA: all'avvio webui.db NON viene aperto (vincolo).
    # Viene letto esclusivamente quando Isola chiede un ricordo.
    try:
        _w = pezzi["base_dir"] / "data" / "webui.db"
        _presente = _w.is_file()
        out.append(("webui.db (sola lettura)", _presente,
                    f"{_w.stat().st_size} B — aperto solo su richiesta"
                    if _presente else "assente (nessun accesso)"))
    except OSError as e:
        out.append(("webui.db (sola lettura)", False, str(e)))

    esito_llm = pezzi["llm"].check_connection()
    out.append(("LM Studio raggiungibile", bool(esito_llm.get("ok")),
                pezzi["llm"].url))
    out.append(("modello presente", bool(esito_llm.get("modello_presente")),
                pezzi["llm"].model))

    # --- ponte, azioni, pianificatore (tutti opzionali) ---
    out.append(("azioni disponibili", pezzi["azioni"] is not None,
                "IsolaActionEngine" if pezzi["azioni"] else "assente"))
    out.append(("ponte chat disponibile", pezzi["ponte"] is not None,
                "IsolaChatBridge" if pezzi["ponte"] else "assente"))
    out.append(("pianificatore disponibile", pezzi["pianificatore"] is not None,
                "IsolaPlanner" if pezzi["pianificatore"] else "assente"))
    pian = pezzi["pianificatore"]
    out.append(("pianificatore via gestore",
                pian is not None and getattr(pian, "gestore", None) is pezzi["llm"],
                "nessuna chiamata diretta a LM Studio" if pian else "—"))

    # strumenti esposti al modello (memoria_visiva + memoria_cognitiva
    # + visione_web): 3 + 11 + 7 = 21
    strumenti = pezzi.get("strumenti") or []
    out.append(("strumenti per il modello", len(strumenti) > 0,
                ", ".join(strumenti) if strumenti else "nessuno"))

    return out


def main(argv: list[str]) -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )

    base_dir = argv[1] if len(argv) > 1 else None

    print("=" * 62)
    print("ISOLA CUSTOMTKINTER — avvio")
    print("=" * 62)

    pezzi = costruisci(base_dir=base_dir)

    problemi = 0
    for nome, ok, dettaglio in verifica(pezzi):
        print(f"  [{'OK ' if ok else 'X '}] {nome:<26} {dettaglio}")
        if not ok:
            problemi += 1

    print()
    if problemi:
        print(f"ATTENZIONE: {problemi} controllo/i fallito/i.")
        print("La finestra si avvia comunque, ma qualcosa non funzionera'.")
    print()

    # --- PROIEZIONE: attiva, sul file nostro. Vedi docstring. ---
    # NB: in main() la Conversazione non e' una variabile locale: vive
    # nel dizionario restituito da costruisci(). Prima qui c'era un
    # NameError a runtime (NameError: name 'conversazione').
    _conv = pezzi["conversazione"]
    print("  proiezione cronologia : ATTIVA ->", _conv.memoria.proiezione_path)
    print("    -> isola_conversazione.txt resta di OWUI (non toccato)")
    print()

    # --- finestra QT (UI definitiva di Isola) ---
    # PySide6 e la finestra si importano QUI, dentro main(): costruisci()
    # resta senza toolkit, quindi i test e ogni uso da script girano
    # anche senza Qt installato.
    from isola_finestra_qt_modificato import avvia_applicazione

    # I pezzi sono GIA' costruiti da costruisci(): qui non si crea
    # nessun servizio, quindi Controllore, memoria, LLM e ponte restano
    # UNA SOLA istanza. avvia_applicazione() apre la finestra, avvia
    # Controllore e ponte e, alla chiusura, spegne tutto nell'ordine.
    print(f"  ponte    : {'attivo' if pezzi['ponte'] else 'assente'}"
          f"  (ogni {INTERVALLO_PONTE_S} s)")
    print(f"  finestra : PySide6 (tick ogni {TICK_MS} ms)")
    print("=" * 62)
    print()

    return avvia_applicazione(pezzi)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
