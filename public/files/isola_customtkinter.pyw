"""
isola_customtkinter.pyw — Shell di avvio di Isola CustomTkinter
version: 0.13.0

Crea i quattro oggetti, li collega e avvia la finestra. Non contiene
logica: tutta la coordinazione vive in isola_ui.Controllore.

WIREFRAME
    IsolaLLM           -> isola_llm         (gestore unico Gemma)
    Memoria            -> isola_memoria     (SQLite, archivio)
    Conversazione      -> isola_conversazione (prompt + turni)
    Cognizione         -> isola_cognizione  (sottoclasse del motore)
    Controllore        -> isola_ui          (gate, coda, chat)
    Finestra           -> isola_ui          (due aree)

    Memoria e' UNA SOLA istanza condivisa da Conversazione e
    Cognizione: una sola connessione SQLite, nessun doppio accesso.

PROIEZIONE DELLA CRONOLOGIA — ATTIVA, SU FILE NOSTRO
    isola_conversazione.txt resta di OWUI Function: non lo tocca nessuno.
    Questo shell usa isola_conversazione_ctk.txt (NOME_PROIEZIONE_CTK),
    che parte VUOTO e si riempie con le nuove conversazioni.
    OWUI continua a funzionare: due file separati, mai in conflitto.
    Nessun import storico: il file nostro parte vuoto (decisione Emi).
    La vecchia sequenza O3 resta valida SOLO se un giorno si volesse
    scrivere direttamente sul file di OWUI — non e' il nostro caso.

USO
    python isola_customtkinter.pyw

FASE 5 del progetto Isola CustomTkinter.
Vedere ANALISI_riutilizzo_cervello.txt v1.9.0, sez. 14 e 34.3.
"""

from __future__ import annotations

import json
import logging
import re
import sys
import threading
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

sys.dont_write_bytecode = True

from isola_cognizione import Cognizione
# FASE 4-B: funzioni pure del nucleo, non piu' da MOTORE
from isola_cognitive_engine import (
    HOUSE_ROOM_NAMES,
    STOPWORDS,
    resolve_declared_room,
    room_chat_label,
    strip_accents,
)
from isola_conversazione import Conversazione
from isola_llm import IsolaLLM
from isola_memoria import DEFAULT_UPLOADS, Memoria
from isola_ui import Controllore, TICK_MS

# --- PROIEZIONE: il nostro file, separato da quello di OWUI ---
# Una sola costante, usata da Memoria e dal ponte: se cambia il nome,
# cambia in UN punto.
NOME_PROIEZIONE_CTK = "isola_conversazione_ctk.txt"

# --- componenti della FASE 6, opzionali come nel motore originale ---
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
        self._thread_pianificatore: Optional[threading.Thread] = None

    def _audit_posizione(self) -> None:
        """Discordanze di posizione -> isola_posizione_log.jsonl (Punto 3).

        Tre sorgenti, come nel motore originale:
          1. isola_stato_corporeo.txt -> la VERITA' (la UI la riscrive al
             click, il motore azioni quando un passo nomina una stanza)
          2. isola_azione_stato.json  -> la matrice (scritta da OWUI)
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

            # 2) la matrice di azione (scritta da OWUI; qui puo' mancare)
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
        if self.ponte is None or self.azioni is None:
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
            outcome = self.pianificatore.plan_action(
                risultato.source_text,
                prior_refusal=precedente,
                conversation=risultato.context or "",
            )
        except Exception:  # noqa: BLE001
            LOGGER.exception("Pianificatore fallito")
            outcome = None
        finally:
            self._pianificatore_occupato = False
        try:
            self._applica_esito(risultato, outcome, precedente)
        except Exception:  # noqa: BLE001 — il thread non deve morire
            LOGGER.exception("Applicazione dell'esito del pianificatore fallita")
            self._mostra("Errore nell'applicazione del comando.", "errore")

    def _applica_esito(self, risultato: Any, outcome, precedente=None) -> None:
        """Porta l'esito sul motore azioni. Nessun widget."""
        if outcome is None:
            self._mostra("Pianificatore non raggiungibile: chat normale.",
                         "errore")
            return

        piano = outcome.get("azione")
        if piano:
            event = self.azioni.start_generated(outcome)
            self._mostra(
                event.display if event.ok else event.reason,
                "azione" if event.ok else "azione_rifiutata",
            )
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
    # --- PROIEZIONE SEPARATA: il nostro file, non quello di OWUI ---
    # OWUI Function continua a scrivere isola_conversazione.txt: a noi
    # serve un file NOSTRO che parte vuoto e si riempie con le nuove
    # conversazioni. Nessun import storico: il guard di isola_memoria
    # (dimensione > 0 and not ha_importato) rifiuta solo un file che ha
    # gia' contenuto, quindi un file nuovo va scritto senza difesa.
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

    # --- 5. coordinazione: VEDI DOPO LA FASE 6 ---
    # Il Controllore va creato DOVE azioni viene costruito (FASE 6,
    # sotto): riferirsi a una variabile locale prima della sua
    # assegnazione fa scattare UnboundLocalError, per quanto la
    # variabile "esista" piu' avanti nella stessa funzione.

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
                "Salva o aggiorna la nota di un ricordo visivo: titolo, "
                "descrizione ed emozione nel file .txt associato "
                "all'immagine. Usala quando un'immagine ha un valore e "
                "vuoi poterci tornare.",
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
                            "Il testo completo della descrizione: cosa "
                            "si vede, cosa si prova."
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
             "Salva un resoconto, una decisione o i punti chiave di una "
             "sessione nel diario delle discussioni.",
             {"content": {"type": "string",
                          "description": "Il testo da salvare."},
              "numero": {"type": "integer",
                         "description": "Numero della discussione del giorno."},
              "emotion": {"type": "string",
                          "description": "Emozione dominante (opzionale)."},
              "data": {"type": "string",
                       "description": "Data GG-MM-AAAA (opzionale, oggi se manca)."}},
            _mc.save_or_update_log),
            ("read_log_file",
             "Legge integralmente un file di discussione specifico.",
             {"data": {"type": "string",
                       "description": "Data GG-MM-AAAA o il nome completo del file."},
              "numero": {"type": "integer",
                         "description": "Numero della discussione."}},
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
             "memoryvision.",
             {}, _vw.list_memory_images),
            ("identify_image",
             "Osserva un'immagine (nome file in memoryvision, oppure un "
             "URL http/https) e la descrive.",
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

    # --- 5e. STRUMENTO: RICORDI da isola.db (la FONTE, decisione O3) ---
    # leggi_conversazione legge la PROIEZIONE (tetto 400 righe): qui no.
    # Registrato qui come gli altri: nessun file nuovo, nessuna modifica
    # ai tool OWUI consegnati.
    def _ricordi(limite: int = 50, data: str = "") -> str:
        """Ogni errore diventa STRINGA: il turno non muore mai."""
        try:
            conta = int(limite)
        except (TypeError, ValueError):
            conta = 50
        conta = max(1, min(conta, 100))
        try:
            righe = memoria.messaggi(
                limite=conta, data=str(data or ""), recenti=True
            )
        except Exception as e:  # noqa: BLE001
            return f"Memoria non leggibile: {type(e).__name__}: {e}"
        if not righe:
            if data:
                return (
                    f"Nessun ricordo per {data}. Prova senza data, oppure "
                    "list_memories + read_log_file per i file di discussione."
                )
            return (
                "La memoria conversazionale e' ancora vuota: non ho nulla "
                "da ricordare."
            )
        testo = "\n".join(
            f"[{r['ts']}] {r['label']}: {r['testo']}" for r in righe
        )
        return testo[:4000]

    conversazione.registra_strumento(
        "ricordi",
        "Memoria completa di Isola (isola.db), senza il tetto delle 400 "
        "righe. Usala per 'ti ricordi', 'cosa abbiamo parlato', 'riprendiamo' "
        "e per le date precise. Rispondi SOLO su cio' che hai letto: se non "
        "c'e', dillo e non ricostruire a sensazione.",
        {"limite": {"type": "integer",
                    "description": "Quante battute, 1-100 (default 50)."},
         "data": {"type": "string",
                  "description": "Opzionale: GG-MM-AAAA o AAAA-MM-GG."}},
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

        def _ricordi_precedenti(limite: int = 50, data: str = "") -> str:
            return ricordi_webui(_webui_db, limite=limite, data=data)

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
                      "description": "Opzionale: GG-MM-AAAA o AAAA-MM-GG."}},
            _ricordi_precedenti,
        )
        strumenti_registrati.append("ricordi_webui")
    except Exception:  # noqa: BLE001 — senza, la chat funziona lo stesso
        LOGGER.exception("Strumento ricordi_webui non registrato")

    # --- 6. FASE 6: ponte, azioni, pianificatore ---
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
            # LO STATUTO VIVE NEL PROMPT 04 (sostituisce isola_statuto.txt).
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
            if not candidati:
                # fallback: il file vecchio, se esiste ancora
                vecchio = uploads / "isola_statuto.txt"
                if vecchio.exists():
                    candidati = [vecchio]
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
    try:
        controllore = Controllore(
            cognizione, conversazione, memoria, azioni=azioni
        )
    except TypeError:
        # SCOSTAMENTO DI VERSIONE: isola_ui.py v0.5.0 (quello consegnato
        # da Emi) non ha ancora il parametro `azioni`, aggiunto in v0.6.0.
        # Si assegna l'attributo direttamente: funziona con ENTRAMBE le
        # versioni, senza costringere a riscaricare anche isola_ui.py.
        controllore = Controllore(cognizione, conversazione, memoria)
        controllore.azioni = azioni

    # --- 5g. DESIDERI: l'impulso di Isola verso la SUA chat ---
    # Il modulo riconosce e deduplica; QUI si decide DOVE si scrive:
    #   SQLite (la fonte) -> proiezione _ctk -> finestra (SEZ-11).
    # Nessun POST su localhost:8080: OWUI non c'e' piu'.
    impulsi = None
    try:
        from impulsi_isola import Impulsi

        def _pubblica_desiderio(testo: str) -> str:
            """Ogni errore diventa STRINGA: il ciclo dei pensieri vive."""
            try:
                from datetime import datetime as _dt

                nuovo = memoria.aggiungi(
                    ts=_dt.now().strftime("%Y-%m-%d %H:%M:%S"),
                    label="Isola",
                    testo=testo,
                    origine="impulso",
                )
                if not nuovo:
                    return "gia' pubblicato"
                memoria.rigenera_proiezione()
                # visibile nella finestra: il callback lo installa SEZ-11,
                # prima dell'avvio resta un no-op
                controllore._mostra_risposta(testo)
                return "pubblicato"
            except Exception as e:  # noqa: BLE001
                return f"errore: {type(e).__name__}: {e}"

        impulsi = Impulsi(
            thoughts_file=cognizione.thoughts_file,
            state_file=uploads / "isola_desideri.jsonl",
            pubblica=_pubblica_desiderio,
            log=lambda m: LOGGER.info("[impulsi] %s", m),
        )
        controllore.impulsi = impulsi
    except Exception:  # noqa: BLE001 — senza impulsi la chat funziona
        LOGGER.exception("Impulsi non disponibili")
        impulsi = None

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

    # --- FASE 6: ponte, azioni, pianificatore (tutti opzionali) ---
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

    # --- finestra ---
    from isola_ui import _costruisci_finestra

    controllore: Controllore = pezzi["controllore"]
    controllore.avvia()

    # FASE 6: il ponte gira in un thread suo, con la cadenza della
    # finestra originale (2500 ms). Non tocca i widget.
    pezzi["ciclo_ponte"].avvia()
    print(f"  ponte    : {'attivo' if pezzi['ponte'] else 'assente'}"
          f"  (ogni {INTERVALLO_PONTE_S} s)")

    finestra = _costruisci_finestra(controllore)
    print(f"  finestra : {finestra.title()}  (tick ogni {TICK_MS} ms)")
    # Diagnosi markup: se grassetto/italico non si vedono in chat, la
    # riga qui sotto dice perche' (famiglia senza varianti -> fallback).
    _mk = getattr(finestra, "markup", None)
    if isinstance(_mk, dict):
        print(f"  markup    : famiglia={_mk.get('base')} "
              f"dim={_mk.get('size')} "
              f"grassetto={'SI' if _mk.get('bold') else 'NO'}"
              f"(risolto={_mk.get('peso')}) "
              f"italic={'SI' if _mk.get('italic') else 'NO'}"
              f"(risolto={_mk.get('slant')})"
              + ("  [famiglia senza varianti: usato il font di sistema]"
                 if _mk.get("fallback") else ""))
    print("=" * 62)
    print()

    try:
        finestra.mainloop()
    finally:
        pezzi["ciclo_ponte"].chiudi()
        controllore.chiudi()
        pezzi["conversazione"].chiudi()
        pezzi["memoria"].chiudi()
        pezzi["llm"].stop()
        print("Isola arrestata.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
