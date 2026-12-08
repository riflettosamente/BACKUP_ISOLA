"""
isola_ui.py — Interfaccia di Isola CustomTkinter (recupero Finestra)
version: 0.19.1

RIPRISTINA l'esperienza visiva della vecchia IsolaThoughtWindow
(81 metodi, 2168 righe) dentro la nuova architettura, SENZA
duplicare il motore ne' la memoria.

DUE classi, e la separazione e' VOLUTA:

  Controllore   NESSUN widget, NESSUN Tkinter. Logica di
                coordinazione + accesso in sola lettura agli
                archivi del motore. Testabile a schermo spento.
  Finestra      CustomTkinter. Disegna e delega. Non decide nulla.

PANNELLI RECUPERATI dalla vecchia finestra (sez. 3069-3255):
  header + pallino di stato            indicatore operativo
  TONALITA'    icona, nome, barra peso  EMOTION_WEIGHT
  CATEGORIA    icona, nome, % + delta   get_category_stream_stats
  PROVENIENZA  9 badge on/warn/off      dict provenance (5o elemento)
  CASA         riga ISOLA + riga EMI    HOUSE_ROOMS (EMI e' cliccabile)
  AZIONE       stato, testo, progresso  action_engine.current_view()
  status label                         invariato

PANNELLI NUOVI (richiesti dall'utente, non presenti nella vecchia):
  INTUIZIONI   per stato (AVAILABLE / RESTING / ARCHIVED)
  DESIDERI     isola_stato_interiore.txt + tracce DESIDERIO
  MEMORIA      conteggi SQLite + archivi JSONL

MODALITA': non e' nel tuple di generate_thought_via_lm_studio
  (ritorna 5 elementi, senza modalita'). Viene letta dall'ultimo
  record di isola_thoughts.jsonl.

STATI REALI DELLE INTUIZIONI (dal motore, non inventati):
  AVAILABLE  -> creata, mai usata  (il tool OWUI la chiama UNEXPLORED)
  RESTING    -> usata, in riposo (cooldown 30 min)
  ARCHIVED   -> chiusa
  NOTA: il tool OWUI cerca "UNEXPLORED"/"RESTING"; il motore scrive
  "AVAILABLE"/"RESTING"/"ARCHIVED". UNEXPLORED non viene mai scritto:
  AVAILABLE e' il suo equivalente reale.

NON si riusa IsolaThoughtWindow. Si riutilizzano solo i COSTANTI
del motore (colori, icone, stanze) e i suoi metodi di calcolo,
chiamati come sono.

FASE 5b del progetto Isola CustomTkinter.
Vedere ANALISI_riutilizzo_cervello.txt v1.11.0+.
"""

from __future__ import annotations

import json
import logging
import queue
import re
import random
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Optional

from isola_cognizione import Cognizione
# FASE 4-B: le costanti del nucleo arrivano dal modulo nostro, non da MOTORE
from isola_cognitive_engine import (
    DEFAULT_ROOM,
    EMOTION_ICON,
    EMOTION_WEIGHT,
    HOUSE_ROOM_NAMES,
    HOUSE_ROOMS,
    INTUITION_COLOR,
    INTUITION_ICON,
    room_chat_label,
    spezza_in_blocchi,
)
from isola_conversazione import Conversazione
from isola_llm import PRIORITA_INTERPRETE
from isola_memoria import Memoria

LOGGER = logging.getLogger("isola.ui")

# Costanti del nucleo: ora importate da isola_cognitive_engine (FASE 4-B).
# Prima erano riferimenti al motore originale; la parita' con l'originale
# e' verificata dal test (stessi valori, nessuna divergenza).

# Inversa di HOUSE_ROOM_NAMES: etichetta -> id (per leggere il file
# isola_stato_corporeo.txt, che scrive le etichette, non gli id).
_ID_PER_LABEL = {v: k for k, v in HOUSE_ROOM_NAMES.items()}

# Badge di provenienza, nell'ordine della vecchia finestra.
CHIAVI_PROVENIENZA = (
    "dna", "chat", "visione", "web", "memoria",
    "traccia", "azione", "tema", "corpo",
)

# Stati che il motore scrive davvero nelle intuizioni.
STATI_INTUIZIONE = ("AVAILABLE", "RESTING", "ARCHIVED")

# Stessa finestra del motore originale (_schedule_next_thought).
PAUSA_PENSIERO_MS = (90_000, 180_000)
ATTESA_RIPOSO_MS = 8_000
TICK_MS = 500
# Ogni quanti tick si aggiornano i pannelli laterali.
TICK_PANNELLI = 6          # ~3 s

# Animazione del pensiero (SEZ-03): rivelazione a blocchi.
ANIMAZIONE_VEL_MS = 16         # ms fra un passo e l'altro
ANIMAZIONE_PASSO = 4           # caratteri rivelati per passo
ANIMAZIONE_PAUSA_MS = 320      # pausa breve (fra un pensiero e l'altro)

# --- RITMO DEL PENSIERO, adattato dal motore originale (isola_pensiero.pyw) ---
# Il vecchio mostrava un blocco alla volta, lo faceva apparire con una
# dissolvenza a 5 colori e lo teneva ferma per il tempo di leggerlo.
# Qui lo stesso ritmo, con una differenza voluta: il testo RESTA nel
# pannello (SEZ-03 e' anche un archivio), quindi la dissolvenza e' solo
# in ingresso e non si svuota mai l'area.
FADE_COLORI = ("#351b3d", "#5a2d66", "#9950ab", "#d8abed", "#f3e8fa")
FADE_MS = 130                    # ms per gradino di dissolvenza
LUNGHEZZA_FRASE = 160            # caratteri massimi per blocco di frasi
PAUSA_FINE_PENSIERO_MS = 1500    # fra la fine di un pensiero e il prossimo
# Quanto si riprova quando Isola sta scrivendo in chat: il pensiero NON
# va avanti, resta dov'e' (nessun testo perdo) e riprende alla fine.
ATTESA_SCRITTURA_MS = 200

# --- SINTESI DEI DESIDERI (opzione B, provata a v1.19.0) ---
# Il modello esprime in PRIMA PERSONA cio' che Isola vuole, non cio' che
# ha capito: la nota di progresso (traccia_nota) descrive il lavoro
# cognitivo, non il desiderio. Una chiamata per traccia, poi cache.
SINTESI_FILE = "isola_desideri_sintesi.json"   # {id: {sintesi, data}}
SINTESI_TEMPERATURE = 0.2
SINTESI_MAX_TOKEN = 80
SINTESI_RIGHE = 4                              # voci (x2 righe) nel pannello
SINTESI_TENTATIVI = 3                          # max prove per traccia, a sessione

# --- SCHEDA DESIDERIO (SEZ-09, rifinimento visivo) ---
# Scheda per desiderio dentro il contenitore a schede: sintesi in primo
# piano, date su righe separate con icona e testo secondario.
# Colori: si riusa la palette (FUMETTO_ISOLA per lo sfondo della scheda,
# ACCENTO per le icone, MUTED per il testo secondario, TESTO_CHIARO per
# la sintesi) — nessun colore nuovo.
DESIDERIO_RAGGIO = 10        # angoli arrotondati
DESIDERIO_PAD = 8            # spaziatura interna ed esterna
DESIDERIO_LARGHEZZA = 280    # wrap del testo nel pannello destro
ICONA_NASCITA = "◈"
ICONA_AGGIORNATA = "↻"
ICONA_DETTA = "♪"

# Sentinella: nessun pensiero e' stato MOSTRATO ancora. Serve a
# distinguere "nessun pensiero" (fallback sull'ultimo record consentito)
# da "pensiero mostrato SENZA provenienza" (tutti i dot OFF, NO fallback:
# altrimenti si mostrerebbe la provenienza del pensiero precedente).
_NESSUN_PENSIERO = object()
SINTESI_PROMPT = """Sei un editor fedele. Ricevi un pensiero scritto in prima persona da Isola ed estrarre UNA SOLA frase che esprima cio' che Isola DESIDERA in quel momento.
REGOLE
- Prima persona, come Isola: "Vorrei...", "Voglio...", "Mi piacerebbe..."
- Esprimi il DESIDERIO, non cio' che ha capito, non il progresso cognitivo, non una descrizione della scena.
- Massimo 30 parole. Niente virgolette, niente markdown, niente spiegazioni.
- Se nel testo non emerge un desiderio identificabile, rispondi esattamente: NESSUN DESIDERIO
Rispondi solo con la frase."""


def _data_leggibile(valore: Any) -> str:
    """ISO -> 'GG-MM-AAAA HH:MM'; mancante -> '—' (mai inventato)."""
    if not valore:
        return "—"
    try:
        return datetime.fromisoformat(str(valore)).strftime("%d-%m-%Y %H:%M")
    except (ValueError, TypeError):
        return "—"


def pausa_lettura(n_car: int) -> int:
    """Quanto resta ferma una frase.

    Formula del motore originale: min(max(9000, len*80), 20000) = 9-20 s.
    Su blocchi corti (una frase) sarebbe troppo: qui si scala a
    2,5-9 s, sempre proporzionale alla lunghezza.
    """
    return min(max(2500, int(n_car) * 45), 9000)


def split_blocchi(testo: str, max_chars: int = 300) -> list[str]:
    """Stesso splitter del motore originale, ora in isola_cognitive_engine."""
    return spezza_in_blocchi(testo, max_chars)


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


def json_loads(testo: str) -> dict:
    import json

    return json.loads(testo)


# ---------------------------------------------------------------------------
# MARKUP: il prompt chiede a Isola di usare grassetto e italico, e lei
# risponde con la sintassi markdown (*corsivo*, **grassetto**). Il widget
# di testo NON la interpreta: senza queste funzioni gli asterischi si
# vedono letterali in chat.
# ---------------------------------------------------------------------------
_MARKUP = re.compile(r"(\*\*\*.+?\*\*\*|\*\*.+?\*\*|__.+?__|\*[^*\n]+?\*)",
                     re.DOTALL)


def _segmenti(testo):
    """Testo markdown -> [(contenuto, tag)]; i delimitatori spariscono."""
    out = []
    for pezzo in _MARKUP.split(testo or ""):
        if not pezzo:
            continue
        if pezzo.startswith("***") and pezzo.endswith("***") and len(pezzo) >= 7:
            out.append((pezzo[3:-3], "mBI"))
        elif pezzo.startswith("**") and pezzo.endswith("**") and len(pezzo) >= 5:
            out.append((pezzo[2:-2], "mB"))
        elif pezzo.startswith("__") and pezzo.endswith("__") and len(pezzo) >= 5:
            out.append((pezzo[2:-2], "mI"))
        elif pezzo.startswith("*") and pezzo.endswith("*") and len(pezzo) >= 3:
            out.append((pezzo[1:-1], "mI"))
        else:
            out.append((pezzo, None))
    return out


def _lunghezza(segmenti):
    return sum(len(t) for t, _ in segmenti)


def _tk_text(widget):
    """Il tk.Text sottostante a un CTkTextbox (nome variabile per versione)."""
    for attr in ("textbox", "_textbox"):
        figlio = getattr(widget, attr, None)
        if figlio is not None and figlio is not widget and hasattr(figlio, "insert"):
            return figlio
    return widget


def _configura_markup(widget) -> dict:
    """Crea i tag mB/mI/mBI e VERIFICA che le varianti esistano davvero.

    Perche' e' necessario:
      Tk non fallisce se la famiglia non ha il bold/italic: fa un
      fallback SILENZIOSO sul regular e il testo resta identico. E'
      esattamente il sintomo "grassetto/italico non si vedono in chat".
      Con actual() si legge il peso/slant REALMENTE risolti e, se
      mancano, si passa a una famiglia di sistema che li ha sempre.

    Ritorna {'base', 'bold', 'italic', 'fallback'} per la diagnosi
    d'avvio. In caso di errore totale tutti i campi sono falsi.
    """
    info = {"base": "?", "size": 0, "bold": False, "italic": False,
            "fallback": False, "peso": "?", "slant": "?"}
    try:
        import tkinter.font as tkfont

        tb = _tk_text(widget)
    except Exception:  # noqa: BLE001
        return info

    # --- 1) famiglia e dimensione REALI del widget ---
    # cget("font") su un CTkTextbox ritorna un DESCRITTORE Tcl del tipo
    # "{Segoe UI} -17 {normal roman  }", non un nome di famiglia.
    # Passarlo a Font(font=..., weight=...) non fa cio' che ci si
    # aspetta: si risolve senza errore ma resta "normal" -> e' il
    # motivo per cui grassetto/italico non si vedevano.
    # Chiedere invece actual("family")/actual("size") dà il nome pulito.
    famiglia, dimensione = None, None
    try:
        valore = tb.cget("font")
        base = tkfont.Font(font=valore) if valore else tkfont.Font()
        famiglia = str(base.actual("family") or "").strip() or None
        try:
            dimensione = int(base.actual("size"))
        except (TypeError, ValueError):
            dimensione = None
    except Exception:  # noqa: BLE001
        famiglia, dimensione = None, None

    def _famiglia_di_sistema() -> str | None:
        try:
            return str(tkfont.Font(font="TkDefaultFont").actual("family")
                       or "").strip() or None
        except Exception:  # noqa: BLE001
            return None

    def _nuovo(fam: str | None, **opzioni) -> Any:
        """Font con family/size ESPLICITI: mai font= + override."""
        kwargs = dict(opzioni)
        if fam:
            kwargs["family"] = fam
        if dimensione is not None:
            kwargs["size"] = dimensione
        return tkfont.Font(**kwargs)

    def _ha(font, chiave: str, atteso: str) -> bool:
        """True se Tk ha davvero risolto quella proprieta'."""
        for prova in (
            lambda: font.actual(chiave),
            lambda: (font.actual() or {}).get(chiave),
        ):
            try:
                valore = prova()
                if isinstance(valore, str) and valore.strip().lower() == atteso:
                    return True
            except Exception:  # noqa: BLE001
                continue
        return False

    def _registra(tag: str, chiave: str, atteso: str, campo: str,
                  **opzioni) -> bool:
        try:
            font = _nuovo(famiglia, **opzioni)
            if not _ha(font, chiave, atteso):
                # la famiglia del widget non ha la variante: si prova
                # con quella di sistema, che ce l'ha sempre
                font = _nuovo(_famiglia_di_sistema(), **opzioni)
                info["fallback"] = True
            tb.tag_configure(tag, font=font)
            risultato = _ha(font, chiave, atteso)
            info[campo] = risultato
            try:
                info["peso" if campo == "bold" else "slant"] = str(
                    font.actual(chiave))
            except Exception:  # noqa: BLE001
                pass
            return risultato
        except Exception:  # noqa: BLE001
            return False

    info["bold"] = _registra("mB", "weight", "bold", "bold", weight="bold")
    info["italic"] = _registra("mI", "slant", "italic", "italic",
                               slant="italic")
    try:
        fbi = _nuovo(famiglia, weight="bold", slant="italic")
        if not (_ha(fbi, "weight", "bold") and _ha(fbi, "slant", "italic")):
            fbi = _nuovo(_famiglia_di_sistema(),
                         weight="bold", slant="italic")
        tb.tag_configure("mBI", font=fbi)
    except Exception:  # noqa: BLE001
        pass

    info["base"] = famiglia or "TkDefaultFont"
    info["size"] = dimensione if dimensione is not None else 0
    return info


def _inserisci_markup(widget, testo: str) -> None:
    """Scrive un testo intero applicando grassetto/italico."""
    tb = _tk_text(widget)
    for dentro, tag in _segmenti(testo):
        if tag:
            tb.insert("end", dentro, tag)
        else:
            tb.insert("end", dentro)


def _inserisci_intervallo(widget, segmenti, pos: int, fine: int) -> None:
    """Scrive solo la parte fra pos e fine (spazi piatti), applicando il
    tag di ciascun segmento toccato. Serve all'animazione, che rivela il
    testo in pezzi da ANIMAZIONE_PASSO caratteri."""
    tb = _tk_text(widget)
    cursore = 0
    for dentro, tag in segmenti:
        inizio, lung = cursore, len(dentro)
        cursore += lung
        if lung == 0 or inizio + lung <= pos or inizio >= fine:
            continue
        a = max(inizio, pos) - inizio
        b = min(inizio + lung, fine) - inizio
        pezzo = dentro[a:b]
        if pezzo:
            if tag:
                tb.insert("end", pezzo, tag)
            else:
                tb.insert("end", pezzo)


def spezza_frasi(testo: str, max_lung: int = LUNGHEZZA_FRASE) -> list[str]:
    """FRASI, non paragrafi: e' il pezzo che mancava.

    Il motore originale usa _split_into_blocks(max_chars=300): un
    pensiero e' di solito UN paragrafo piu' corto di 300 caratteri, e
    quindi restava un blocco solo -> "proposto tutto in una volta".
    Qui la soglia e' bassa (LUNGHEZZA_FRASE) e le frasi vengono sempre
    separate; due o tre frasi corte restano unite se stanno sotto la
    soglia, cosi' un pensiero non diventa una raffica di flash.
    """
    pulito = str(testo or "").strip()
    if not pulito:
        return []
    paragrafi = [p.strip() for p in re.split(r"\n\s*\n", pulito) if p.strip()]
    blocchi: list[str] = []
    for paragrafo in paragrafi or [pulito]:
        frasi = [s for s in re.split(r"(?<=[.!?…])\s+", paragrafo) if s]
        if not frasi:
            blocchi.append(paragrafo)
            continue
        buffer = ""
        for frase in frasi:
            if not buffer:
                buffer = frase
            elif len(buffer) + 1 + len(frase) <= max_lung:
                buffer = f"{buffer} {frase}"
            else:
                blocchi.append(buffer)
                buffer = frase
        if buffer:
            blocchi.append(buffer)
    return blocchi or [pulito]


def _prepara_blocchi(testo) -> list:
    """Testo -> blocchi segmentati per il markup.

    Prima la logica del motore spezza in blocchi, poi ciascun blocco
    viene segmentato: l'animazione rivela il testo PIATTO e applica i
    tag man mano che cresce.
    """
    out = []
    for blocco in split_blocchi(testo):
        segmenti = _segmenti(blocco)
        if segmenti:
            out.append(segmenti)
    return out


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
        self._thread: Optional[threading.Thread] = None
        self._thread_invio: Optional[threading.Thread] = None

        # --- da dove parte il prossimo pensiero (vedi _prossimo_trigger) ---
        self._primo_pensiero = True      # primo della sessione -> CONTESTO CORPOREO
        self._ripresa_dopo_chat = False  # dopo che Emi ha finito -> CONTESTO CORPOREO

        # --- avanzamento azioni (PARTE AC sez.89): scadenza del passo ---
        self._azione_scadenza = 0.0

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
        # eventi significativi nella cronologia di Isola
        if evento.event_type == "EPISODE_COMPLETED":
            self._mostra_risposta(f"✓ {evento.display}")
        elif evento.event_type == "WAITING_EMI":
            self._mostra_risposta(str(evento.display))
        elif evento.event_type == "STEP_COMPLETED":
            self._mostra_risposta(f"✓ {evento.display}")

    def tick(self) -> bool:
        if self._chiuso.is_set():
            return False
        # --- AZIONI: avanzano SEMPRE, anche mentre Isola scrive ---
        try:
            self._avanza_azioni()
        except Exception:  # noqa: BLE001
            LOGGER.exception("Avanzamento azioni fallito")
        # --- ISOLA STA SCRIVENDO: niente pensieri e niente impulsi.
        # Prima dei controlli di riposo, perche' chat_attiva si spegne
        # dopo 8 s anche se la risposta e' ancora in corso.
        if self.sta_scrivendo:
            return False
        # --- DESIDERI (fase 1): se e' arrivato un pensiero nuovo, si
        # valuta se e' un desiderio da esprimere in chat.
        # passaggio() legge il file SOLO se e' cambiato (stat): il costo
        # a ogni tick e' trascurabile. Mentre Emi scrive non si pubblica.
        _imp = getattr(self, "impulsi", None)
        if _imp is not None and not self.cognizione.chat_attiva:
            try:
                _imp.passaggio()
            except Exception:  # noqa: BLE001 — mai far morire il ciclo
                LOGGER.exception("Impulsi: passaggio fallito")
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
        if time.monotonic() < self._prossimo_pensiero:
            return False
        self._in_corso.set()
        self._thread = threading.Thread(
            target=self._genera, daemon=True, name="isola-pensiero"
        )
        self._thread.start()
        return True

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
    def invia(self, testo: str) -> dict[str, Any]:
        testo = (testo or "").strip()
        if not testo:
            return {"eseguito": False, "motivo": "messaggio vuoto"}
        self.segnala_attivita_chat()
        esito = self.conversazione.rispondi(testo)
        if esito.get("eseguito"):
            self._mostra_risposta(esito.get("risposta", ""))
        return esito

    def invia_in_thread(self, testo: str) -> None:
        if self._thread_invio and self._thread_invio.is_alive():
            return
        self.segnala_attivita_chat()
        self._thread_invio = threading.Thread(
            target=self._invia_sotto, args=(testo,), daemon=True
        )
        self._thread_invio.start()

    def _invia_sotto(self, testo: str) -> None:
        try:
            esito = self.conversazione.rispondi(testo)
            if esito.get("eseguito"):
                self._mostra_risposta(esito.get("risposta", ""))
            else:
                self._mostra_stato(f"Chat: {esito.get('motivo', 'errore')}")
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


# =========================================================================
# Finestra
# =========================================================================
# ------------------------------------------------------------------
# Corpo tipografico. Cambiando questi numeri si riscalda TUTTA
# l'interfaccia: ogni font del modulo riferisce queste costanti.
# ------------------------------------------------------------------
F_TITOLO = 22      # "ISOLA"
F_SOTTOTITOLO = 16 # "Motore Cognitivo"
F_NOME = 16        # nome di tonalita' / categoria
F_SEZIONE = 12     # intestazioni di sezione
F_BADGE = 13       # pillole di provenienza / stanze
F_ETICHETTA = 12   # etichette piccole ("Tonalita'", "Categoria")
F_TESTO = 14       # testo corrente (azione, pannelli, chat)
F_ICONA = 17       # icone delle due assi
F_MONO = 13        # etichetta di stato monospaziata
COLONNA_SX = 500   # larghezza fissa della colonna sinistra
COLONNA_DX = 370   # larghezza fissa del pannello a tab (archivi)
GEOMETRIA = "1480x940"   # dimensione iniziale della finestra

# Famiglie. Se un font non e' installato Tk ripiega da solo su quello
# di sistema, senza errori. Segoe UI c'e' su ogni Windows.
FONT_UI = "Segoe UI"
FONT_MONO = "IBM Plex Mono"

# Mostra gli ID di sezione ("SEZ-01 · ") nei titoli: utile mentre si
# sviluppa, rumore per chi usa Isola.
DEBUG_UI = False

# Palette "Ardesia e ambra": fondo neutro grigio-blu, cosi' i colori
# emotivi del motore (tonalita', categoria) sono gli unici a spiccare.
BG = "#0f1216"            # fondo finestra
PANEL = "#161b21"         # card
TESTO = "#1d232b"         # aree di testo dentro le card
LINEA = "#222932"         # separatori
TRACCIA = "#2a323c"       # binario delle barre, bordi pillole spente
ON = "#5eb3d6"            # attivo (provenienza)
ON_BG = "#1d3442"         # fondo pillola attiva
OFF = "#6b7684"           # spento
MUTED = "#8792a0"         # testo secondario
ACCENTO = "#e0a84e"       # ambra: titoli, stanza attuale, Invia
ACCENTO_HOVER = "#c8913a"
ACCENTO_BG = "#3a2e1a"    # fondo pillola stanza attuale
TESTO_CHIARO = "#e9eef3"  # testo principale
SELEZIONE_TAB = "#2b3a4a" # tab selezionata
PUNTO_OFF = "#47515d"     # pallino delle pillole spente
VERDE = "#7cd4a0"         # "disponibili", pallino "in ascolto"

# Fumetti della chat (SEZ-11), come nel mockup: due toni di ardesia,
# l'ambra resta solo al pulsante Invia.
FUMETTO_TU = "#2b3a4a"        # i tuoi messaggi: ardesia azzurrata
FUMETTO_TU_TESTO = TESTO_CHIARO
FUMETTO_ISOLA = "#1f2730"     # Isola: ardesia, appena sopra il fondo chat
FUMETTO_ISOLA_TESTO = TESTO_CHIARO
MOSTRA_ORARIO_FUMETTI = False # True: "Tu · 16:58" sopra ogni fumetto
FUMETTO_LARGHEZZA = 0.72      # frazione massima della larghezza della chat
FUMETTO_RAGGIO = 12
FUMETTO_MARGINE = 12          # border_spacing interno del fumetto
# CTkTextbox mette il tk.Text a max(raggio, margine) dal bordo
_FUMETTO_INSET = max(FUMETTO_RAGGIO, FUMETTO_MARGINE)
ANIMA_RISPOSTE = True         # le risposte di Isola si scrivono a blocchi

# Schede delle intuizioni (SEZ-08), raggruppate per stato come nel
# mockup: stato -> (colore del gruppo, titolo del gruppo)
STILE_STATO_INTUIZIONE = {
    "AVAILABLE": (VERDE, "DISPONIBILI"),
    "RESTING": (ACCENTO, "A RIPOSO"),
    "ARCHIVED": (OFF, "ARCHIVIATE"),
}
# Colore della striscia a sinistra di ogni scheda:
#   "categoria"  colore della categoria (INTUITION_COLOR del motore)
#   "stato"      colore del gruppo, identico al mockup
STRISCIA_PER = "categoria"
MAX_SCHEDE_INTUIZIONI = 12

# Pensieri (SEZ-03): "14:02  testo", come nel mockup.
MOSTRA_TONALITA_PENSIERI = False  # True: "14:02  Viscerale ·  testo"
SEGNAPOSTO_INVIO = "Scrivi a Isola…"


def _mescola(colore: str, verso: str, t: float) -> str:
    """Sposta 'colore' verso 'verso' di t (0..1). Serve a tingere il
    fondo delle schede col colore della categoria. Se il colore non e'
    #rrggbb (es. un nome Tk) si usa 'verso' cosi' com'e'."""
    try:
        a = [int(colore.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
        b = [int(verso.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    except (ValueError, AttributeError):
        return verso
    if len(colore.lstrip("#")) != 6:
        return verso
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))


def _costruisci_finestra(controllore: Controllore):
    """Crea la finestra. customtkinter viene importato SOLO qui."""
    import customtkinter as ctk

    class Finestra(ctk.CTk):
        """Recupero dell'esperienza della vecchia Finestra di Pensiero."""

        def __init__(self, ctrl: Controllore) -> None:
            super().__init__()
            self.ctrl = ctrl
            self.title("Isola // Motore Cognitivo")
            self.geometry(GEOMETRIA)
            self.minsize(1020, 680)
            ctk.set_appearance_mode("dark")

            # stato delle stanze: vive QUI, come nella vecchia finestra.
            # Nessun valore di default inventato: si parte dal file.
            self._gruppi_stanze()

            # coda di animazione dei pensieri (vedi _aggiungi_pensiero)
            self._coda_mostra: list = []
            # provenienza (on/warn/off) del pensiero che si sta mostrando;
            # la sentinella distingue "mai mostrato" da "mostrato senza"
            self._provenienza_mostrata: Any = _NESSUN_PENSIERO
            self._animando = False

            # chat a fumetti (vedi _aggiungi_riga). Coda e flag SEPARATI
            # da quelli dei pensieri: le due animazioni non si toccano.
            self._fumetti: list = []
            self._arrivi_chat: "queue.Queue[tuple[str, str]]" = queue.Queue()
            self._coda_chat: list = []
            self._chat_animando = False
            self._indicatore = None
            self._ridimensiona_id = None

            self._costruisci_layout()
            self._carica_stato_corporeo()

            ctrl._mostra_risposta = self._aggiungi_risposta
            ctrl._mostra_pensiero = self._aggiungi_pensiero
            ctrl._mostra_stato = self._aggiorna_stato

            self._tick_pannelli = 0
            self.protocol("WM_DELETE_WINDOW", self._chiudi)
            self.after(TICK_MS, self._tick)
            self._aggiorna_pannelli()

        # ------------------------------------------------------------------
        # LAYOUT A TRE COLONNE  (grid sulla finestra, cosi' ogni fascia
        # ha il suo spazio garantito e nessuna viene schiacciata)
        #
        #   riga 0  header                         SEZ-00
        #   riga 2  corpo:
        #             colonna SINISTRA (fissa)     SEZ-01..07
        #             colonna CENTRALE (cresce)    SEZ-11 chat
        #             colonna DESTRA (fissa)       SEZ-08/09/10 a tab
        #   riga 4  status                         SEZ-12
        # ------------------------------------------------------------------
        def _costruisci_layout(self) -> None:
            self.sezioni: dict[str, Any] = {}
            self.configure(fg_color=BG)
            self.grid_columnconfigure(0, weight=1)
            self.grid_rowconfigure(2, weight=1)       # solo il corpo cresce

            self._costruisci_header()                 # SEZ-00 (riga 0)
            self._separatore(riga=1)

            corpo = ctk.CTkFrame(self, fg_color=BG, corner_radius=0)
            corpo.grid(row=2, column=0, sticky="nsew", padx=14, pady=12)
            corpo.grid_rowconfigure(0, weight=1)
            corpo.grid_columnconfigure(1, weight=1)   # solo la chat cresce

            # --- COLONNA SINISTRA: larghezza fissa ---
            sinistra = ctk.CTkFrame(corpo, fg_color=BG, corner_radius=0,
                                    width=COLONNA_SX)
            sinistra.grid(row=0, column=0, sticky="ns", padx=(0, 12))
            sinistra.pack_propagate(False)

            self._sez_stato(sinistra)                    # SEZ-01 + SEZ-02
            self._sez_pensieri(sinistra)                 # SEZ-03  (expand)
            self._sez_provenienza(sinistra)              # SEZ-04
            self._sez_posizione(sinistra)                # SEZ-05 + SEZ-06
            self._sez_azione(sinistra)                   # SEZ-07

            # --- COLONNA CENTRALE: la chat ---
            centro = ctk.CTkFrame(corpo, fg_color=BG, corner_radius=0)
            centro.grid(row=0, column=1, sticky="nsew")
            self._sez_chat(centro)                       # SEZ-11

            # --- COLONNA DESTRA: archivi a tab ---
            destra = ctk.CTkFrame(corpo, fg_color=BG, corner_radius=0,
                                  width=COLONNA_DX)
            destra.grid(row=0, column=2, sticky="ns", padx=(12, 0))
            destra.pack_propagate(False)
            self._costruisci_pannelli(destra)            # SEZ-08/09/10

            self._separatore(riga=3)
            self._costruisci_status()                    # SEZ-12 (riga 4)

        # ---------------- mattoncini comuni ----------------
        def _font(self, size: int, weight: str = "normal",
                  slant: str = "roman", family: str = FONT_UI) -> Any:
            return ctk.CTkFont(family=family, size=size,
                               weight=weight, slant=slant)

        def _separatore(self, riga: int) -> None:
            ctk.CTkFrame(self, height=1, fg_color=LINEA, corner_radius=0
                         ).grid(row=riga, column=0, sticky="ew")

        def _area_testo(self, parent, **kw) -> Any:
            """CTkTextbox con lo stile comune delle aree di testo."""
            opzioni = dict(
                wrap="word", fg_color=TESTO, text_color=TESTO_CHIARO,
                corner_radius=8, border_width=0,
                font=self._font(F_TESTO),
                scrollbar_button_color=TRACCIA,
                scrollbar_button_hover_color=OFF,
            )
            opzioni.update(kw)
            return ctk.CTkTextbox(parent, **opzioni)

        def _pillola(self, parent, testo: str, cursor: str = "") -> Any:
            """Badge a pillola come nel mockup: bordo sottile e pallino.

            E' un CTkFrame con due label (pallino + testo), cosi' il
            pallino prende il colore e il testo resta chiaro. Spento di
            default, vedi _stile_pillola; i clic si legano con _al_clic.
            """
            badge = ctk.CTkFrame(
                parent, fg_color="transparent", corner_radius=12,
                border_width=1, border_color=TRACCIA, height=26,
            )
            badge._punto = ctk.CTkLabel(
                badge, text="●", text_color=PUNTO_OFF, width=8, height=20,
                font=self._font(F_BADGE - 4),
            )
            badge._punto.pack(side="left", padx=(10, 4), pady=2)
            badge._testo = ctk.CTkLabel(
                badge, text=testo, text_color=OFF, height=20,
                font=self._font(F_BADGE),
            )
            badge._testo.pack(side="left", padx=(0, 10), pady=2)
            if cursor:
                for w in (badge, badge._punto, badge._testo):
                    w.configure(cursor=cursor)
            return badge

        def _al_clic(self, badge, funzione: Callable) -> None:
            for w in (badge, badge._punto, badge._testo):
                w.bind("<Button-1>", lambda _e: funzione(), add="+")

        def _stile_pillola(self, badge, attivo: bool,
                           colore: str, fondo: str) -> None:
            try:
                badge.configure(
                    fg_color=fondo if attivo else "transparent",
                    border_color=fondo if attivo else TRACCIA,
                )
                badge._punto.configure(text_color=colore if attivo else PUNTO_OFF)
                badge._testo.configure(text_color=TESTO_CHIARO if attivo else OFF)
            except Exception:  # noqa: BLE001
                pass

        def _stato_pillola(self, badge, stato: str) -> None:
            """ON / OFF / WARN per i dot di provenienza (SEZ-04).

            ON   -> fonte usata in QUESTO pensiero
            OFF  -> fonte non usata (o non registrata: un dato assente
                    NON viene presentato come fonte utilizzata)
            WARN -> fonte disponibile ma non utilizzata davvero: ambra,
                    NON viene mostrata come accesa.
            """
            if stato == "on":
                self._stile_pillola(badge, True, ON, ON_BG)
            elif stato == "warn":
                try:
                    badge.configure(fg_color="transparent",
                                    border_color=ACCENTO)
                    badge._punto.configure(text_color=ACCENTO)
                    badge._testo.configure(text_color=ACCENTO)
                except Exception:  # noqa: BLE001
                    pass
            else:
                self._stile_pillola(badge, False, ON, ON_BG)

        def _intestazione(self, parent, sid: str, testo: str,
                          espandi: bool = False) -> Any:
            """Card comune: fondo PANEL, angoli tondi, titolo ambra.

            La riga del titolo resta in frame.testa, cosi' una sezione
            puo' aggiungere qualcosa a destra (es. lo stato dell'azione).
            """
            frame = ctk.CTkFrame(parent, fg_color=PANEL, corner_radius=10)
            frame.pack(fill="both" if espandi else "x", expand=espandi,
                       pady=(0, 10))
            testa = ctk.CTkFrame(frame, fg_color="transparent", corner_radius=0)
            testa.pack(fill="x", padx=16, pady=(12, 6))
            titolo = f"{sid}  ·  {testo}" if DEBUG_UI else testo
            ctk.CTkLabel(
                testa, text=titolo, text_color=ACCENTO, anchor="w",
                font=self._font(F_SEZIONE, "bold"),
            ).pack(side="left")
            frame.testa = testa
            self.sezioni[sid] = frame
            return frame

        # ---------------- header ----------------
        def _costruisci_header(self) -> None:
            banda = ctk.CTkFrame(self, fg_color=BG, corner_radius=0)
            banda.grid(row=0, column=0, sticky="ew")
            self.sezioni["SEZ-00"] = banda
            ctk.CTkLabel(
                banda, text="ISOLA", text_color=TESTO_CHIARO,
                font=self._font(F_TITOLO, "bold"),
            ).pack(side="left", padx=(24, 8), pady=16)
            ctk.CTkLabel(
                banda, text="Motore Cognitivo", text_color=MUTED,
                font=self._font(F_SOTTOTITOLO),
            ).pack(side="left", pady=(20, 14))
            self.etichetta_stato = ctk.CTkLabel(
                banda, text="Avvio…", text_color=MUTED,
                font=self._font(F_MONO, family=FONT_MONO),
            )
            self.etichetta_stato.pack(side="right", padx=(0, 24))
            ctk.CTkLabel(
                banda, text="●", text_color=VERDE,
                font=self._font(F_MONO),
            ).pack(side="right", padx=(0, 6))

        # ---------------- colonna sinistra ----------------
        def _riga_asse(self, parent, riga: int, etichetta: str) -> dict:
            """Etichetta piccola + icona, nome e barra di un asse."""
            ctk.CTkLabel(
                parent, text=etichetta, text_color=MUTED, anchor="w",
                font=self._font(F_ETICHETTA),
            ).grid(row=riga, column=0, columnspan=3, sticky="w")
            icona = ctk.CTkLabel(parent, text="·", text_color=MUTED, width=20,
                                 font=self._font(F_ICONA))
            icona.grid(row=riga + 1, column=0, sticky="w")
            nome = ctk.CTkLabel(parent, text="—", text_color=MUTED, width=180,
                                anchor="w", font=self._font(F_NOME, "bold"))
            nome.grid(row=riga + 1, column=1, sticky="w", padx=(4, 12))
            barra = ctk.CTkProgressBar(parent, height=8, corner_radius=4,
                                       fg_color=TRACCIA, progress_color=MUTED)
            barra.grid(row=riga + 1, column=2, sticky="ew")
            barra.set(0)
            return {"icona": icona, "nome": nome, "barra": barra}

        def _sez_stato(self, parent) -> None:
            """SEZ-01 + SEZ-02 — tonalita' e categoria nella stessa card."""
            frame = self._intestazione(parent, "SEZ-01", "STATO")
            self.sezioni["SEZ-02"] = frame
            griglia = ctk.CTkFrame(frame, fg_color="transparent", corner_radius=0)
            griglia.pack(fill="x", padx=16, pady=(0, 14))
            griglia.columnconfigure(2, weight=1)
            self._asse = {
                "emozione": self._riga_asse(griglia, 0, "Tonalità"),
                "categoria": self._riga_asse(griglia, 2, "Categoria"),
            }

        def _sez_pensieri(self, parent) -> None:
            frame = self._intestazione(parent, "SEZ-03", "PENSIERI DI ISOLA",
                                       espandi=True)
            self.area_pensieri = self._area_testo(frame, state="disabled")
            self.area_pensieri.pack(fill="both", expand=True,
                                    padx=12, pady=(0, 12))
            # salvato per la diagnosi d'avvio: dice se grassetto/italico
            # sono davvero disponibili (vedi _configura_markup)
            self.markup = _configura_markup(self.area_pensieri)
            # orario monospaziato e grigio; le righe che vanno a capo e i
            # blocchi successivi restano allineati DOPO l'orario
            import tkinter.font as tkfont
            tb = _tk_text(self.area_pensieri)
            mono = self._font(F_MONO, family=FONT_MONO)
            rientro = tkfont.Font(font=mono).measure("00:00  ")
            tb.configure(padx=12, pady=10, spacing3=8)
            tb.tag_configure("ora", foreground=OFF, font=mono)
            tb.tag_configure("tonalita", font=self._font(F_ETICHETTA, "bold"))
            tb.tag_configure("pensiero_primo", lmargin1=0, lmargin2=rientro)
            tb.tag_configure("pensiero_segue", lmargin1=rientro,
                             lmargin2=rientro)
            tb.tag_lower("pensiero_primo")
            tb.tag_lower("pensiero_segue")

        def _righe_pillole(self, parent, n_righe: int) -> list:
            """Righe impilate in cui le pillole scorrono da sinistra."""
            righe = []
            for _ in range(n_righe):
                riga = ctk.CTkFrame(parent, fg_color="transparent",
                                    corner_radius=0)
                riga.pack(fill="x", pady=2)
                righe.append(riga)
            return righe

        def _sez_provenienza(self, parent) -> None:
            """SEZ-04 — i 9 badge a pillola, su due righe."""
            frame = self._intestazione(parent, "SEZ-04", "PROVENIENZA")
            contenitore = ctk.CTkFrame(frame, fg_color="transparent",
                                       corner_radius=0)
            contenitore.pack(fill="x", padx=12, pady=(0, 12))
            per_riga = 5
            righe = self._righe_pillole(
                contenitore, -(-len(CHIAVI_PROVENIENZA) // per_riga))
            self.badge_provenienza: dict[str, Any] = {}
            for i, chiave in enumerate(CHIAVI_PROVENIENZA):
                badge = self._pillola(righe[i // per_riga], chiave)
                badge.pack(side="left", padx=(0, 6))
                self.badge_provenienza[chiave] = badge

        def _sez_posizione(self, parent) -> None:
            """SEZ-05 + SEZ-06 — Isola ed Emi nella stessa card.

            Le stanze vanno a capo ogni stanze_per_riga. EMI e' cliccabile.
            """
            frame = self._intestazione(parent, "SEZ-05", "POSIZIONE")
            self.sezioni["SEZ-06"] = frame
            stanze_per_riga = 5
            for chi, etichetta in (("isola", "Isola"), ("emi", "Emi")):
                blocco = ctk.CTkFrame(frame, fg_color="transparent",
                                      corner_radius=0)
                blocco.pack(fill="x", padx=16,
                            pady=(0, 6 if chi == "isola" else 12))
                ctk.CTkLabel(
                    blocco, text=etichetta, text_color=TESTO_CHIARO,
                    width=50, anchor="nw", font=self._font(F_BADGE, "bold"),
                ).pack(side="left", anchor="n", pady=4)
                colonna = ctk.CTkFrame(blocco, fg_color="transparent",
                                       corner_radius=0)
                colonna.pack(side="left", fill="x", expand=True)
                righe = self._righe_pillole(
                    colonna, -(-len(HOUSE_ROOMS) // stanze_per_riga))
                gruppo = getattr(self, f"stanze_{chi}")
                for i, (room_id, room_label, _kw) in enumerate(HOUSE_ROOMS):
                    badge = self._pillola(
                        righe[i // stanze_per_riga], room_label,
                        cursor="hand2" if chi == "emi" else "",
                    )
                    badge.pack(side="left", padx=(0, 6))
                    gruppo[room_id] = badge
                    if chi == "emi":
                        self._al_clic(badge,
                                      lambda r=room_id: self._set_stanza("emi", r))

        def _sez_azione(self, parent) -> None:
            """SEZ-07 — stato (a destra del titolo) e testo dell'azione."""
            frame = self._intestazione(parent, "SEZ-07", "AZIONE")
            self.etichetta_azione_stato = ctk.CTkLabel(
                frame.testa, text="· nessuna azione", text_color=MUTED,
                font=self._font(F_ETICHETTA, slant="italic"),
            )
            self.etichetta_azione_stato.pack(side="right")
            self.etichetta_azione = ctk.CTkLabel(
                frame, text="Nessuna azione fisica in corso.",
                text_color=MUTED, anchor="nw", justify="left",
                wraplength=COLONNA_SX - 40, font=self._font(F_TESTO),
            )
            self.etichetta_azione.pack(fill="x", padx=16, pady=(0, 14))

        # ---------------- colonna centrale ----------------
        def _sez_chat(self, parent) -> None:
            frame = self._intestazione(parent, "SEZ-11", "CHAT", espandi=True)
            frame.pack_configure(pady=0)
            # Stesso nome di prima, ma ora e' un CTkScrollableFrame che
            # contiene una riga (CTkFrame) per ogni fumetto.
            self.area_conversazione = ctk.CTkScrollableFrame(
                frame, fg_color=TESTO, corner_radius=8,
                scrollbar_button_color=TRACCIA,
                scrollbar_button_hover_color=OFF,
            )
            self.area_conversazione.pack(fill="both", expand=True, padx=12)
            self.area_conversazione.grid_columnconfigure(0, weight=1)
            # quando la chat cambia larghezza, i fumetti si riadattano
            # (sul canvas, non sul frame interno: quello cambia anche in
            # altezza a ogni fumetto aggiunto)
            self._larghezza_chat = 0
            try:
                tela = self.area_conversazione._parent_canvas
            except AttributeError:
                tela = self.area_conversazione
            tela.bind("<Configure>", self._programma_ridimensiona, add="+")
            self._vuoto_chat = ctk.CTkLabel(
                self.area_conversazione,
                text="Nessun messaggio. Scrivi a Isola qui sotto.",
                text_color=OFF, font=self._font(F_TESTO, slant="italic"),
            )
            self._vuoto_chat.grid(row=0, column=0, pady=40)

            riga_invio = ctk.CTkFrame(frame, fg_color="transparent",
                                      corner_radius=0)
            riga_invio.pack(fill="x", padx=12, pady=12)
            self.campo_testo = self._area_testo(
                riga_invio, height=60, border_width=1, border_color=TRACCIA,
                corner_radius=10, border_spacing=8,
            )
            self.campo_testo.pack(side="left", fill="both", expand=True,
                                  padx=(0, 12))
            self.pulsante_invio = ctk.CTkButton(
                riga_invio, text="Invia", width=100, height=38,
                corner_radius=10, command=self._invia,
                fg_color=ACCENTO, hover_color=ACCENTO_HOVER, text_color=BG,
                font=self._font(F_TESTO + 1, "bold"),
            )
            self.pulsante_invio.pack(side="right")
            self.campo_testo.bind("<Control-Return>", lambda _e: self._invia())
            # segnaposto "Scrivi a Isola…" (CTkTextbox non ce l'ha)
            self._segnaposto = False
            self.campo_testo.bind("<FocusIn>", lambda _e: self._togli_segnaposto(),
                                  add="+")
            self.campo_testo.bind("<FocusOut>", lambda _e: self._metti_segnaposto(),
                                  add="+")
            self._metti_segnaposto()

        def _metti_segnaposto(self) -> None:
            if self.campo_testo.get("1.0", "end").strip():
                return
            self._segnaposto = True
            self.campo_testo.configure(text_color=MUTED)
            self.campo_testo.insert("1.0", SEGNAPOSTO_INVIO)

        def _togli_segnaposto(self) -> None:
            if not self._segnaposto:
                return
            self._segnaposto = False
            self.campo_testo.delete("1.0", "end")
            self.campo_testo.configure(text_color=TESTO_CHIARO)

        def _gruppi_stanze(self) -> None:
            self.stanza_isola = DEFAULT_ROOM
            self.stanza_emi = DEFAULT_ROOM
            self.stanze_isola: dict[str, Any] = {}
            self.stanze_emi: dict[str, Any] = {}

        def _set_stanza(self, chi: str, room_id: str) -> None:
            """Click su EMI: dichiara la sua posizione, come prima."""
            if chi == "emi":
                self.stanza_emi = room_id
            else:
                self.stanza_isola = room_id
            self._disegna_casa()
            self._aggiorna_stato_corporeo()

        def _disegna_casa(self) -> None:
            for chi, attuale in (
                ("isola", self.stanza_isola), ("emi", self.stanza_emi)
            ):
                gruppo = getattr(self, f"stanze_{chi}")
                for room_id, badge in gruppo.items():
                    self._stile_pillola(badge, room_id == attuale,
                                        ACCENTO, ACCENTO_BG)

        def _aggiorna_stato_corporeo(self) -> None:
            """Riscrive isola_stato_corporeo.txt nel formato originale.

            E' lo stesso file che legge la Function di OWUI e il motore
            (modalita' flash): mantenendolo, la chat continua a sapere
            dove si trova Isola.

            CHIAMATO SOLO da un click dell'utente: se si scrivesse
            all'avvio, le posizioni di default sarebbero uno stato
            INVENTATO, non reale.
            """
            try:
                testo = (
                    f"Isola si trova in {room_chat_label(self.stanza_isola)}. "
                    f"Emi si trova in {room_chat_label(self.stanza_emi)}. "
                    "Non sta compiendo alcuna azione fisica."
                )
                percorso = (
                    Path(self.ctrl.cognizione.uploads_dir)
                    / "isola_stato_corporeo.txt"
                )
                percorso.write_text(testo, encoding="utf-8")
            except OSError:
                LOGGER.exception("Scrittura stato corporeo fallita")

        def _carica_stato_corporeo(self) -> None:
            """All'avvio recupera le posizioni dal file, se esiste."""
            try:
                percorso = (
                    Path(self.ctrl.cognizione.uploads_dir)
                    / "isola_stato_corporeo.txt"
                )
                if not percorso.exists():
                    return
                testo = percorso.read_text(encoding="utf-8", errors="replace")
                for etichetta, chi in (("Isola", "isola"), ("Emi", "emi")):
                    import re as _re

                    m = _re.search(
                        rf"{etichetta} si trova in ([^.]+)\.", testo
                    )
                    if m:
                        id_stanza = _ID_PER_LABEL.get(m.group(1).strip())
                        if id_stanza:
                            setattr(
                                self,
                                f"stanza_{chi}" if chi == "isola"
                                else "stanza_emi",
                                id_stanza,
                            )
                self._disegna_casa()
            except OSError:
                pass
        # ---------------- colonna destra ----------------
        def _costruisci_pannelli(self, parent) -> None:
            """SEZ-08/09/10 — intuizioni, desideri, memoria in tab.

            Intuizioni e DESIDERI sono elenchi di schede (CTkScrollableFrame
            in self.pannelli[chi]); Memoria resta un CTkTextbox scritto
            da _scrivi.
            """
            # Barra delle tab a tutta larghezza, come nel mockup (il
            # CTkTabview la centra e la stringe sul testo).
            cornice = ctk.CTkFrame(parent, fg_color=PANEL, corner_radius=10)
            cornice.pack(fill="both", expand=True)
            self._schede: dict[str, Any] = {}

            def mostra(titolo: str) -> None:
                for nome, f in self._schede.items():
                    if nome == titolo:
                        f.pack(fill="both", expand=True, padx=8, pady=(4, 8))
                    else:
                        f.pack_forget()

            titoli = ("Intuizioni", "Desideri", "Memoria")
            barra = ctk.CTkSegmentedButton(
                cornice, values=list(titoli), command=mostra,
                dynamic_resizing=False, height=34, corner_radius=8,
                fg_color=TESTO, selected_color=SELEZIONE_TAB,
                selected_hover_color=SELEZIONE_TAB,
                unselected_color=TESTO, unselected_hover_color=TRACCIA,
                text_color=TESTO_CHIARO, font=self._font(F_BADGE, "bold"),
            )
            barra.pack(fill="x", padx=12, pady=(12, 6))
            self._barra_schede = barra
            self.pannelli: dict[str, Any] = {}
            for sid, chi, titolo in (
                ("SEZ-08", "intuizioni", "Intuizioni"),
                ("SEZ-09", "desideri", "Desideri"),
                ("SEZ-10", "memoria", "Memoria"),
            ):
                scheda = ctk.CTkFrame(cornice, fg_color="transparent",
                                      corner_radius=0)
                self._schede[titolo] = scheda
                self.sezioni[sid] = scheda
                if chi == "intuizioni":
                    self.pannelli[chi] = self._costruisci_intuizioni(scheda)
                    continue
                if chi == "desideri":
                    self.pannelli[chi] = self._costruisci_desideri(scheda)
                    continue
                testo = self._area_testo(
                    scheda, state="disabled",
                    font=self._font(F_TESTO, family=FONT_MONO)
                    if chi == "memoria" else self._font(F_TESTO),
                )
                testo.pack(fill="both", expand=True, padx=4, pady=(4, 0))
                self.pannelli[chi] = testo
            barra.set("Intuizioni")
            mostra("Intuizioni")

        # ---------------- status ----------------
        def _costruisci_status(self) -> None:
            banda = ctk.CTkFrame(self, fg_color=BG, corner_radius=0)
            banda.grid(row=4, column=0, sticky="ew")
            self.sezioni["SEZ-12"] = banda
            self.etichetta_status = ctk.CTkLabel(
                banda, text="Avvio interfaccia...", text_color=MUTED,
                anchor="w", font=self._font(F_SEZIONE + 1, slant="italic"),
            )
            self.etichetta_status.pack(fill="x", padx=24, pady=(6, 8))
        # ---------------- aggiornamento ----------------
        def _tick(self) -> None:
            if self.ctrl._chiuso.is_set():
                return
            try:
                # --- PENSIERO AUTONOMO: la FINESTRA pubblica il focus ---
                # E' l'unico posto che puo' saperlo (Tkinter): il motore
                # non importa tkinter (opzione B) e quindi riceve solo un
                # booleano. focus_displayof() -> None quando nessuna
                # nostra finestra ha il primo piano (Emi e' altrove).
                try:
                    self.ctrl.cognizione.pubblica_stato_finestra(
                        self.focus_displayof() is not None
                    )
                except Exception:  # noqa: BLE001
                    pass
                self.ctrl.tick()
                for pacchetto in self.ctrl.svuota_pensieri():
                    self._aggiungi_pensiero(*pacchetto)
                self._smaltisci_chat()
                self._tick_pannelli += 1
                if self._tick_pannelli % TICK_PANNELLI == 0:
                    self._aggiorna_pannelli()
            except Exception:  # noqa: BLE001
                LOGGER.exception("Errore nel ciclo della finestra")
            self.after(TICK_MS, self._tick)

        def _aggiorna_pannelli(self) -> None:
            """Aggiorna TUTTI i pannelli dallo stato reale dei componenti."""
            try:
                # posizione: il file puo' essere cambiato da un'AZIONE (non
                # solo dal click su EMI) -> si rilegge qui (PARTE AC sez.91).
                # Idempotente: se il file manca, esce e tiene lo stato.
                self._carica_stato_corporeo()
                self._aggiorna_assi()
                self._aggiorna_provenienza()
                self._aggiorna_azione()
                self._aggiorna_intuizioni()
                self._aggiorna_desideri()
                self._aggiorna_memoria()
            except Exception:  # noqa: BLE001
                LOGGER.exception("Aggiornamento pannelli fallito")

        def _aggiorna_assi(self) -> None:
            """TONALITA' + CATEGORIA dall'ultimo pensiero."""
            records = self.ctrl.pensieri(limite=1)
            if not records:
                return
            ultimo = records[0]
            emozione = str(ultimo.get("emotion") or "Riflessione")
            categoria = str(ultimo.get("category") or "SCONOSCIUTA")
            colore = str(ultimo.get("color") or MUTED)

            a = self._asse["emozione"]
            a["icona"].configure(text=EMOTION_ICON.get(emozione, ("·", "·"))[0])
            a["nome"].configure(text=emozione.upper(), text_color=colore)
            peso = EMOTION_WEIGHT.get(emozione, 1) * 3
            a["barra"].configure(progress_color=colore)
            a["barra"].set(min(1.0, peso / 15.0))

            c = self._asse["categoria"]
            c["icona"].configure(text=INTUITION_ICON.get(categoria, ("·", "·"))[0])
            c_col = INTUITION_COLOR.get(categoria, "#7b6681")
            c["nome"].configure(text=categoria.upper(), text_color=c_col)
            try:
                # la stessa statistica che usava la vecchia finestra:
                # percentuale sui recenti + delta rispetto ai 100 precedenti
                pct, trend, _diff = self.ctrl.cognizione.get_category_stream_stats(
                    categoria
                )
                c["barra"].configure(progress_color=c_col)
                c["barra"].set(min(1.0, pct / 100.0))
                c["nome"].configure(text=f"{categoria.upper()}  {pct:.0f}% {trend}")
            except Exception:  # noqa: BLE001
                c["barra"].set(0)

        def _aggiorna_provenienza(self) -> None:
            """I 9 dot riflettono il record del pensiero VISUALIZZATO.

            Fonte: "provenienza" (on/warn/off) salvata nel JSONL dal
            motore — NON piu' i booleani di "sources", che non contengono
            dna/web/traccia/azione/tema e costringevano a indovinare
            (dna e tema sempre accesi, web/traccia/azione sempre spenti).
            Se il pensiero non ha quel campo (record vecchi), tutti i dot
            restano OFF: un dato non registrato NON e' una fonte usata.
            """
            provenienza = self._provenienza_mostrata
            if provenienza is _NESSUN_PENSIERO:
                # NESSUN pensiero mostrato ancora: il fallback sull'ultimo
                # record e' consentito (non c'e' nessun altro pensiero a
                # cui i dot potrebbero appartenere)
                records = self.ctrl.pensieri(limite=1)
                if not records:
                    return
                provenienza = records[0].get("provenienza") or {}
            if not isinstance(provenienza, dict):
                # pensiero CORRENTE mostrato SENZA provenienza (es. un
                # pensiero "Troncato"/"Vuoto"): tutti i dot OFF e NESSUN
                # fallback — altrimenti si mostrerebbe la provenienza del
                # pensiero precedente, non di quello sullo schermo.
                provenienza = {}
            for chiave, badge in self.badge_provenienza.items():
                valore = str(provenienza.get(chiave) or "off").lower()
                if valore not in ("on", "warn", "off"):
                    valore = "off"
                self._stato_pillola(badge, valore)

        def _aggiorna_azione(self) -> None:
            azioni = getattr(self.ctrl, "azioni", None)
            if azioni is None:
                self.etichetta_azione_stato.configure(text="· modulo assente")
                return
            try:
                vista = azioni.current_view()
            except Exception:  # noqa: BLE001
                self.etichetta_azione_stato.configure(text="· errore")
                return
            stato = str(vista.get("status") or "NESSUNA_AZIONE")
            self.etichetta_azione_stato.configure(
                text=f"· {stato}",
                text_color=MUTED if stato == "NESSUNA_AZIONE" else ACCENTO,
            )
            display = str(vista.get("display") or "")
            corrente = vista.get("progress_current") or 0
            totale = vista.get("progress_total") or 0
            if totale:
                display = f"[{corrente}/{totale}]  {display}"
            self.etichetta_azione.configure(
                text=display or "Nessuna azione fisica in corso."
            )

        # ------------------------------------------------------------------
        # INTUIZIONI A SCHEDE  (SEZ-08), raggruppate come nel mockup
        #
        #   DISPONIBILI · 2        titolo verde
        #   ┃ Collegare luce...    scheda piatta, striscia colorata
        #   A RIPOSO · 1           titolo ambra
        #   ARCHIVIATE · 1  ▾      grigio; un clic chiude/apre il gruppo
        #
        # La striscia prende il colore della categoria (INTUITION_COLOR
        # del motore) o quello del gruppo: vedi STRISCIA_PER.
        # Gli stati sono quelli scritti davvero nel file.
        # Le schede si ricostruiscono SOLO se i dati cambiano: il tick
        # passa ogni ~3 s e ridisegnare ogni volta farebbe sfarfallare.
        # ------------------------------------------------------------------
        def _costruisci_intuizioni(self, scheda) -> Any:
            elenco = ctk.CTkScrollableFrame(
                scheda, fg_color="transparent", corner_radius=0,
                scrollbar_button_color=TRACCIA,
                scrollbar_button_hover_color=OFF,
            )
            elenco.pack(fill="both", expand=True, padx=0)
            elenco.grid_columnconfigure(0, weight=1)
            # le archiviate si aprono/chiudono dal loro titolo
            self._mostra_chiuse = ctk.BooleanVar(value=True)
            self._firma_intuizioni = None
            return elenco

        def _alterna_chiuse(self) -> None:
            self._mostra_chiuse.set(not self._mostra_chiuse.get())
            self._aggiorna_intuizioni(forza=True)

        def _aggiorna_intuizioni(self, forza: bool = False) -> None:
            """Stati REALI: AVAILABLE / RESTING / ARCHIVED.

            NOTA: il tool OWUI li chiama UNEXPLORED / RESTING /
            EXPLORED; il motore scrive AVAILABLE. NON si inventa
            nessuno stato: si mostra quello che e' nel file.
            """
            elenco = self.pannelli["intuizioni"]
            records = self.ctrl.intuizioni()
            chiuse = self._mostra_chiuse.get()

            gruppi: dict[str, list] = {st: [] for st in STATI_INTUIZIONE}
            for r in reversed(records):              # la piu' recente in alto
                stato = str(r.get("status") or "AVAILABLE")
                gruppi.setdefault(stato, []).append(r)

            firma = (chiuse,) + tuple(
                (st, tuple((r.get("category"), r.get("intuition_desire"))
                           for r in gruppi[st][:MAX_SCHEDE_INTUIZIONI]),
                 len(gruppi[st]))
                for st in gruppi
            )
            if firma == self._firma_intuizioni and not forza:
                return
            self._firma_intuizioni = firma

            for figlio in elenco.winfo_children():
                figlio.destroy()
            if not any(gruppi.values()):
                ctk.CTkLabel(
                    elenco, text="Nessuna intuizione.",
                    text_color=OFF, font=self._font(F_TESTO, slant="italic"),
                ).grid(row=0, column=0, pady=30)
                return

            riga = 0
            rimaste = MAX_SCHEDE_INTUIZIONI
            for stato, voci in gruppi.items():
                if not voci:
                    continue
                colore, titolo = STILE_STATO_INTUIZIONE.get(
                    stato, (MUTED, stato))
                archiviate = stato == "ARCHIVED"
                testo_titolo = f"{titolo}  ·  {len(voci)}"
                if archiviate:
                    testo_titolo += "  ▾" if chiuse else "  ▸"
                etichetta = ctk.CTkLabel(
                    elenco, text=testo_titolo, text_color=colore, anchor="w",
                    font=self._font(F_SEZIONE, "bold"),
                    cursor="hand2" if archiviate else "",
                )
                etichetta.grid(row=riga, column=0, sticky="w",
                               padx=6, pady=(4 if riga == 0 else 14, 6))
                if archiviate:
                    etichetta.bind("<Button-1>",
                                   lambda _e: self._alterna_chiuse())
                riga += 1
                if archiviate and not chiuse:
                    continue
                for r in voci[:max(0, rimaste)]:
                    self._scheda_intuizione(elenco, riga, r, colore)
                    riga += 1
                    rimaste -= 1

        def _scheda_intuizione(self, parent, riga: int, r: dict,
                               colore_gruppo: str = MUTED) -> None:
            stato = str(r.get("status") or "AVAILABLE")
            categoria = str(r.get("category") or "?")
            testo = " ".join(str(r.get("intuition_desire") or "").split())
            if len(testo) > 260:
                testo = testo[:259].rstrip() + "…"
            chiusa = stato == "ARCHIVED"

            col_cat = INTUITION_COLOR.get(categoria, "#7b6681")
            striscia = col_cat if STRISCIA_PER == "categoria" else colore_gruppo
            if chiusa:
                striscia = _mescola(striscia, TESTO, 0.45)   # spenta
                col_cat = _mescola(col_cat, TESTO, 0.45)

            # scheda piatta (fondo TESTO) + striscia verticale
            scheda = ctk.CTkFrame(parent, fg_color=TESTO, corner_radius=8)
            scheda.grid(row=riga, column=0, sticky="ew", padx=(2, 6),
                        pady=(0, 8))
            ctk.CTkFrame(scheda, fg_color=striscia, width=3, height=1,
                         corner_radius=0
                         ).pack(side="left", fill="y", padx=(0, 0), pady=8)
            interna = ctk.CTkFrame(scheda, fg_color="transparent",
                                   corner_radius=0)
            interna.pack(side="left", fill="both", expand=True)
            if STRISCIA_PER == "categoria":
                icona = INTUITION_ICON.get(categoria, ("◇", "◇"))[0]
                ctk.CTkLabel(
                    interna, text=f"{icona} {categoria.lower()}",
                    text_color=col_cat, anchor="w", height=16,
                    font=self._font(F_ETICHETTA - 1),
                ).pack(fill="x", padx=12, pady=(8, 0))
            ctk.CTkLabel(
                interna, text=testo or "(senza testo)",
                text_color=OFF if chiusa else TESTO_CHIARO,
                anchor="w", justify="left",
                wraplength=COLONNA_DX - 90,
                font=self._font(F_TESTO),
            ).pack(fill="x", padx=12,
                   pady=(2 if STRISCIA_PER == "categoria" else 10, 10))

        # ---------------- SEZ-09: DESIDERI A SCHEDE ----------------
        def _costruisci_desideri(self, parent) -> Any:
            """Contenitore a schede di SEZ-09 (una scheda per desiderio).

            Il testo prodotto resta anche in self._testo_desideri: serve
            ai test e alla diagnostica, e non dipende dal rendering.
            """
            contenitore = ctk.CTkScrollableFrame(
                parent, fg_color="transparent", corner_radius=0)
            contenitore.pack(fill="both", expand=True, padx=2, pady=(2, 6))
            self._testo_desideri = ""
            # stato del rendering: serve per NON ridisegnare se nulla e'
            # cambiato (il tick gira ogni3 s: ridisegnare sempre = lampeggio)
            self._firma_desideri: Any = None
            self._schede_desideri: list[dict] = []
            self._nota_desideri: list[Any] = []
            self._ridisegni = 0
            return contenitore

        def _svuota_schede(self, contenitore: Any) -> None:
            try:
                for figlio in list(contenitore.winfo_children()):
                    figlio.destroy()
            except Exception:  # noqa: BLE001 — widget gia' distrutto
                pass
            self._schede_desideri = []
            self._nota_desideri = []

        def _riga_data(self, parent, icona: str, testo: str) -> None:
            """Una data su una riga: icona ambra + testo secondario."""
            riga = ctk.CTkFrame(parent, fg_color="transparent",
                                corner_radius=0)
            riga.pack(fill="x", pady=(0, 1))
            ctk.CTkLabel(riga, text=icona, text_color=ACCENTO,
                         font=self._font(F_ETICHETTA), width=16,
                         anchor="w").pack(side="left")
            etichetta = ctk.CTkLabel(riga, text=testo, text_color=MUTED,
                                     font=self._font(F_ETICHETTA),
                                     anchor="w")
            etichetta.pack(side="left")
            return etichetta        # riferimento per l'aggiornamento al posto

        def _aggiungi_scheda(self, parent, sintesi: str,
                            date: list[tuple[str, str]]) -> dict:
            """Scheda di un desiderio: sintesi in primo piano, poi le date.

            Ritorna il record {sintesi, date, etichette}: i riferimenti
            ai widget servono per aggiornare le date SENZA ridisegnare.
            """
            scheda = ctk.CTkFrame(parent, fg_color=FUMETTO_ISOLA,
                                  corner_radius=DESIDERIO_RAGGIO)
            scheda.pack(fill="x", padx=DESIDERIO_PAD, pady=DESIDERIO_PAD)
            # barretta ambra discreta a sinistra
            ctk.CTkFrame(scheda, width=3, fg_color=ACCENTO,
                         corner_radius=2).pack(
                side="left", fill="y", padx=(8, 0), pady=8)
            corpo = ctk.CTkFrame(scheda, fg_color="transparent",
                                 corner_radius=0)
            corpo.pack(fill="both", expand=True,
                       padx=(6, DESIDERIO_PAD + 2), pady=(9, 9))
            # SINTESI — in primo piano, leggibile
            ctk.CTkLabel(corpo, text=sintesi, text_color=TESTO_CHIARO,
                         font=self._font(F_TESTO + 1), anchor="w",
                         justify="left",
                         wraplength=DESIDERIO_LARGHEZZA).pack(fill="x")
            # DATE — una riga ciascuna, icona ambra + testo secondario
            etichette = []
            for icona, voce in date:
                etichette.append(self._riga_data(corpo, icona, voce))
            record = {"sintesi": sintesi, "date": date,
                      "etichette": etichette}
            self._schede_desideri.append(record)
            return record

        def _aggiungi_nota(self, parent, testo: str) -> Any:
            """Riga di servizio (attesa/esclusi): testo secondario.

            Ritorna l'etichetta: la lista la tiene il chiamante, cosi'
            le note si possono aggiornare al posto.
            """
            etichetta = ctk.CTkLabel(parent, text=testo, text_color=MUTED,
                                     font=self._font(F_ETICHETTA),
                                     anchor="w", justify="left")
            etichetta.pack(fill="x", padx=DESIDERIO_PAD, pady=(2, 0))
            return etichetta

        def _aggiorna_nota(self, parent, coda: list[str]) -> None:
            """Aggiorna le note al posto; le ricrea SOLO se il numero
            e' cambiato (cosi' non lampeggia il pannello)."""
            etichette = getattr(self, "_nota_desideri", None) or []
            if len(etichette) == len(coda):
                for etichetta, testo in zip(etichette, coda):
                    try:
                        etichetta.configure(text=testo)
                    except Exception:  # noqa: BLE001
                        pass
                return
            for etichetta in etichette:
                try:
                    etichetta.destroy()
                except Exception:  # noqa: BLE001
                    pass
            self._nota_desideri = [self._aggiungi_nota(parent, testo)
                                   for testo in coda]

        def _aggiorna_desideri(self) -> None:
            """Desideri autentici ancora aperti: sintesi + date.

            FONTI (nessun'altra):
              - self.ctrl.desideri() -> solo tracce NON ARCHIVED con
                category oppure category_free == DESIDERIO
              - TESTO: SOLO la SINTESI LLM (una per traccia, cacheata),
                una frase in PRIMA PERSONA su cio' che Isola DESIDERA.
                Prompt provato su6 tracce reali:6/6 in prima persona,
                6/6 fedeli alla fonte (v1.19.0).
                FINCHE' LA SINTESI NON C'E' non si mette nulla al suo
                posto: la dicitura e' "sintesi in elaborazione". NON si
                usa la nota di progresso (traccia_nota): descrive il
                LAVORO COGNITIVO, non il desiderio, e attribuirebbe a
                Isola un desiderio non verificato.
                Se il modello dichiara NESSUN DESIDERIO, la traccia e'
                ESCLUSA dal pannello e non viene riprovata.
              - DATE: nascita = timestamp; aggiornata = updated_at (in
                sua assenza last_used_at); "detta" = voiced_at se
                presente. Mancante -> "—", MAI inventata.
            NON si usa isola_stato_interiore.txt (contiene anche pensieri
            e stati che non sono desideri).
            Le sintesi mancanti vengono richieste in BACKGROUND (una alla
            volta, priorita' piu' bassa): qui non si blocca mai.
            Ordine: dalla piu' recente.
            """
            widget = self.pannelli["desideri"]
            voci: list[tuple[str, str]] = []
            in_attesa = 0
            esclusi = 0
            accodati: list[tuple[str, str]] = []
            visti: set[str] = set()

            for r in reversed(self.ctrl.desideri()):
                tid = str(r.get("id") or "")
                fonte = " ".join(str(r.get("intuition_desire") or "").split())
                sintesi = self.ctrl.sintesi_di(tid) if tid else ""
                if not sintesi and tid:
                    if self.ctrl.desiderio_escluso(tid):
                        # il modello ha dichiarato NESSUN DESIDERIO:
                        # non si mostra, non si riprova
                        esclusi += 1
                        continue
                    if fonte:
                        # da chiedere al modello (una volta, poi cache)
                        accodati.append((tid, fonte))
                    # NESSUN ripiego sulla nota di progresso: finche' la
                    # sintesi non c'e', NON si attribuisce a Isola un
                    # desiderio non verificato
                    in_attesa += 1
                    continue
                if not sintesi:
                    in_attesa += 1
                    continue
                # niente etichetta [CATEGORIA]: la scheda parla da sola
                chiave = sintesi.casefold()
                if chiave in visti:
                    continue
                visti.add(chiave)
                date: list[tuple[str, str]] = [
                    (ICONA_NASCITA,
                     f"nata {_data_leggibile(r.get('timestamp'))}"),
                    (ICONA_AGGIORNATA,
                     f"aggiornata {_data_leggibile(r.get('updated_at') or r.get('last_used_at'))}"),
                ]
                if r.get("voiced_at"):
                    date.append((ICONA_DETTA,
                                 f"detta {_data_leggibile(r.get('voiced_at'))}"))
                voci.append((sintesi, date))

            # richiede le sintesi mancanti: NON blocca (worker separato)
            if accodati:
                self.ctrl.chiedi_sintesi(accodati)

            # ---------------- render: STABILE, senza lampeggio ----------------
            # Il tick gira ogni3 s: se nulla e' cambiato NON si tocca
            # nessun widget. Prima si distruggeva e ricreava tutto a ogni
            # passaggio -> il pannello lampeggiava.
            scelte = voci[:SINTESI_RIGHE]
            coda: list[str] = []
            if not voci:
                # nessuna sintesi pronta: si dice, non si inventa
                coda.append("sintesi in elaborazione…"
                            if in_attesa else "(nessun desiderio aperto)")
            else:
                if in_attesa:
                    coda.append(f"sintesi in elaborazione ({in_attesa})")
                if esclusi:
                    coda.append(f"({esclusi} senza desiderio verificato)")

            firma = (tuple((s, tuple(d)) for s, d in scelte), tuple(coda))
            if firma == getattr(self, "_firma_desideri", None):
                # identico all'ultimo ridisegno: NESSUN widget toccato
                return

            parti: list[str] = []
            for s, d in scelte:
                parti.append(s)
                parti.extend(voce for _, voce in d)
            testo_nuovo = "\n".join(parti + coda)

            vecchie = getattr(self, "_schede_desideri", None) or []
            if (vecchie and len(vecchie) == len(scelte)
                    and all(rec["sintesi"] == s
                            for rec, (s, _) in zip(vecchie, scelte))):
                # stesse schede, solo le DATE sono cambiate: si
                # aggiornano le etichette AL POStO, nessun widget
                # viene ricreato -> niente lampeggio
                for rec, (_s, date) in zip(vecchie, scelte):
                    for etichetta, (_icona, voce) in zip(rec["etichette"],
                                                         date):
                        try:
                            etichetta.configure(text=voce)
                        except Exception:  # noqa: BLE001
                            pass
                self._aggiorna_nota(widget, coda)
            else:
                # struttura cambiata (nuove sintesi, esclusioni): si
                # ridisegna UNA volta, poi resta fermo
                self._svuota_schede(widget)
                self._ridisegni += 1
                for s, d in scelte:
                    self._aggiungi_scheda(widget, s, d)
                self._nota_desideri = [self._aggiungi_nota(widget, testo)
                                       for testo in coda]

            # testo piatto per test e diagnostica (non dipende dal rendering)
            self._testo_desideri = testo_nuovo
            self._firma_desideri = firma

        def _aggiorna_memoria(self) -> None:
            widget = self.pannelli["memoria"]
            s = self.ctrl.statistiche_memoria()
            if not s:
                self._scrivi(widget, "(memoria non disponibile)")
                return
            per = s.get("per_stato", {})
            righe = [
                f"messaggi     {s['messaggi']}",
                f"pensieri     {s['pensieri']}",
                f"intuizioni   {s['intuizioni']} "
                f"(disp {per.get('AVAILABLE', 0)} · "
                f"riposo {per.get('RESTING', 0)} · "
                f"chiuse {per.get('ARCHIVED', 0)})",
                f"desideri     {s['desideri']}",
                f"tracce aperte {s['tracce_aperte']}",
            ]
            self._scrivi(widget, "\n".join(righe))

        def _scrivi(self, widget: Any, testo: str) -> None:
            try:
                widget.configure(state="normal")
                widget.delete("1.0", "end")
                widget.insert("end", testo)
                widget.configure(state="disabled")
            except Exception:  # noqa: BLE001
                pass

        # ---------------- azioni ----------------
        def _invia(self) -> None:
            if self._segnaposto:
                return
            testo = self.campo_testo.get("1.0", "end").strip()
            if not testo:
                return
            self.campo_testo.delete("1.0", "end")
            self._aggiungi_riga("Tu", testo)
            self.ctrl.invia_in_thread(testo)
            self._mostra_indicatore()

        def _chiudi(self) -> None:
            self.ctrl.chiudi()
            self.destroy()

        def _aggiorna_stato(self, testo: str) -> None:
            try:
                self.etichetta_stato.configure(text=testo)
                self.etichetta_status.configure(text=testo)
            except Exception:  # noqa: BLE001
                pass

        # ------------------------------------------------------------------
        # CHAT A FUMETTI  (SEZ-11)
        #
        # Ogni messaggio e' una riga del CTkScrollableFrame:
        #
        #   riga (CTkFrame, larga quanto la chat)
        #     meta    "Tu · 16:58"       piccolo, mono, sul lato del fumetto
        #     corpo   CTkTextbox         il fumetto vero e proprio
        #
        # Il fumetto e' un CTkTextbox senza scrollbar e non un CTkLabel:
        # cosi' resta il grassetto/italico di _inserisci_markup e il testo
        # si puo' selezionare e copiare. La sua altezza viene calcolata
        # dalle righe visualizzate (_adatta_fumetto).
        #
        # THREAD: _aggiungi_risposta arriva dal thread di invio del
        # Controllore. Tk non e' thread-safe, quindi da li' si mette solo
        # in coda; i widget li crea _tick, nel thread principale.
        # ------------------------------------------------------------------
        def _aggiungi_riga(self, chi: str, testo: str,
                           anima: bool = False) -> Any:
            """Aggiunge un fumetto e lo restituisce.

            Stessa firma di prima (chi, testo): chi la chiamava non cambia.
            anima=True crea il fumetto vuoto e lo scrive a blocchi.
            """
            if threading.current_thread() is not threading.main_thread():
                self._arrivi_chat.put((chi, testo))
                return None
            if self._vuoto_chat is not None:
                self._vuoto_chat.destroy()
                self._vuoto_chat = None

            mio = chi == "Tu"
            lato = "e" if mio else "w"
            fondo = FUMETTO_TU if mio else FUMETTO_ISOLA
            colore = FUMETTO_TU_TESTO if mio else FUMETTO_ISOLA_TESTO

            riga = ctk.CTkFrame(self.area_conversazione,
                                fg_color="transparent", corner_radius=0)
            riga.grid(row=len(self._fumetti) + 1, column=0, sticky="ew",
                      padx=8, pady=(14 if not self._fumetti else 12, 0))
            if MOSTRA_ORARIO_FUMETTI:
                ctk.CTkLabel(
                    riga, text=f"{chi}  ·  {time.strftime('%H:%M')}",
                    text_color=MUTED, height=16,
                    font=self._font(F_ETICHETTA, family=FONT_MONO),
                ).pack(anchor=lato, padx=6)

            corpo = ctk.CTkTextbox(
                riga, wrap="word", fg_color=fondo, text_color=colore,
                corner_radius=FUMETTO_RAGGIO, border_width=0,
                border_spacing=FUMETTO_MARGINE, activate_scrollbars=False,
                font=self._font(F_TESTO), width=120, height=30,
            )
            corpo.pack(anchor=lato, pady=(2 if MOSTRA_ORARIO_FUMETTI else 0, 0))
            _configura_markup(corpo)
            corpo.testo_pieno = testo        # serve a ricalcolare la larghezza
            if not anima:
                _inserisci_markup(corpo, testo)
            corpo.configure(state="disabled")
            # quando il tk.Text riceve la sua larghezza reale (anche piu'
            # tardi, dopo il giro del geometry manager) si ricontano le righe
            _tk_text(corpo).bind(
                "<Configure>",
                lambda _e, c=corpo: self.after_idle(self._adatta_altezza, c),
                add="+")

            self._fumetti.append(corpo)
            if self._indicatore is not None:   # resta sempre in fondo
                self._indicatore.grid_configure(row=len(self._fumetti) + 1)
            self._adatta_fumetto(corpo)
            self._scorri_in_fondo()
            return corpo

        def _aggiungi_risposta(self, testo: str) -> None:
            """Callback del Controllore (ctrl._mostra_risposta)."""
            if threading.current_thread() is not threading.main_thread():
                self._arrivi_chat.put(("Isola", testo))
                return
            self._togli_indicatore()
            if ANIMA_RISPOSTE:
                self._coda_chat.append(testo)
                if not self._chat_animando:
                    self._prossima_risposta()
            else:
                self._aggiungi_riga("Isola", testo)

        def _smaltisci_chat(self) -> None:
            """Chiamata da _tick: porta le risposte del thread nella UI."""
            while True:
                try:
                    chi, testo = self._arrivi_chat.get_nowait()
                except queue.Empty:
                    break
                if chi == "Isola":
                    self._aggiungi_risposta(testo)
                else:
                    self._aggiungi_riga(chi, testo)
            # invio fallito (il Controllore ha scritto solo nello stato):
            # il thread e' finito senza risposta, l'indicatore se ne va
            invio = self.ctrl._thread_invio
            if self._indicatore is not None and not (invio and invio.is_alive()):
                self._togli_indicatore()

        # ---------- misura dei fumetti ----------
        def _scala(self, widget) -> float:
            try:
                return float(widget._get_widget_scaling())
            except Exception:  # noqa: BLE001
                return 1.0

        def _larghezza_massima(self) -> int:
            """Larghezza massima di un fumetto, in pixel NON scalati."""
            area = self.area_conversazione
            try:
                pixel = area._parent_canvas.winfo_width()
            except Exception:  # noqa: BLE001
                pixel = area.winfo_width()
            if pixel <= 1:                     # finestra non ancora disegnata
                pixel = 640
            return max(160, int(pixel / self._scala(area) * FUMETTO_LARGHEZZA))

        def _adatta_fumetto(self, corpo) -> None:
            """Larghezza: quella del testo, fino a FUMETTO_LARGHEZZA.
            Altezza: righe visualizzate x interlinea."""
            try:
                import tkinter.font as tkfont

                tb = _tk_text(corpo)
                scala = self._scala(corpo)
                font = tkfont.Font(font=tb.cget("font"))
                testo = "".join(t for t, _ in _segmenti(corpo.testo_pieno))
                naturale = max((font.measure(r) for r in testo.split("\n")),
                               default=0)
                # margini: border_spacing + padding interno del tk.Text
                extra = 2 * _FUMETTO_INSET + 14
                larghezza = min(int(naturale / scala) + extra,
                                self._larghezza_massima())
                larghezza = max(larghezza, 60)
                if corpo.cget("width") != larghezza:
                    corpo.configure(width=larghezza)
                self._adatta_altezza(corpo)
            except Exception:  # noqa: BLE001
                LOGGER.exception("Misura del fumetto fallita")

        def _adatta_altezza(self, corpo) -> None:
            if not corpo.winfo_exists():
                return
            tb = _tk_text(corpo)
            corpo.update_idletasks()
            try:
                # -update: forza Tk a ricalcolare l'a capo con la
                # larghezza appena impostata (altrimenti conta le righe
                # "vecchie" e l'ultima viene tagliata)
                # fino a "end" (non "end-1c"): count conta i confini fra
                # righe, quindi solo cosi' esce il numero di righe vere
                n = int(tb.tk.call(tb._w, "count", "-update",
                                   "-displaylines", "1.0", "end"))
            except Exception:  # noqa: BLE001
                n = None
            n = max(1, int(n or 1))
            import tkinter.font as tkfont

            interlinea = tkfont.Font(font=tb.cget("font")).metrics("linespace")
            altezza = int(n * interlinea / self._scala(corpo)) \
                + 2 * _FUMETTO_INSET + 6
            if corpo.cget("height") != altezza:
                corpo.configure(height=altezza)

        def _programma_ridimensiona(self, _evento=None) -> None:
            """<Configure> arriva a raffica: si ricalcola una volta sola,
            e solo se e' cambiata la larghezza."""
            if _evento is not None:
                if _evento.width == self._larghezza_chat:
                    return
                self._larghezza_chat = _evento.width
            if self._ridimensiona_id is not None:
                self.after_cancel(self._ridimensiona_id)
            self._ridimensiona_id = self.after(120, self._ridimensiona_fumetti)

        def _ridimensiona_fumetti(self) -> None:
            self._ridimensiona_id = None
            for corpo in self._fumetti:
                self._adatta_fumetto(corpo)

        def _scorri_in_fondo(self) -> None:
            def _giu():
                try:
                    self.area_conversazione._parent_canvas.yview_moveto(1.0)
                except Exception:  # noqa: BLE001
                    pass
            self.after_idle(_giu)
            self.after(60, _giu)   # dopo che il canvas ha ricalcolato l'area

        # ---------- indicatore "Isola sta scrivendo" ----------
        def _mostra_indicatore(self) -> None:
            if self._indicatore is not None:
                return
            self._indicatore = ctk.CTkLabel(
                self.area_conversazione, text="Isola sta scrivendo",
                text_color=MUTED, anchor="w",
                font=self._font(F_ETICHETTA, slant="italic"),
            )
            self._indicatore.grid(row=len(self._fumetti) + 1, column=0,
                                  sticky="w",
                                  padx=16, pady=(10, 8))
            self._indicatore.passo = 0
            self._anima_indicatore()
            self._scorri_in_fondo()

        def _anima_indicatore(self) -> None:
            ind = self._indicatore
            if ind is None or self.ctrl._chiuso.is_set():
                return
            ind.passo = (ind.passo + 1) % 4
            ind.configure(text="Isola sta scrivendo" + " ·" * ind.passo)
            self.after(400, self._anima_indicatore)

        def _togli_indicatore(self) -> None:
            if self._indicatore is not None:
                self._indicatore.destroy()
                self._indicatore = None

        # ---------- animazione delle risposte ----------
        # Stessa logica (e stesse costanti) dell'animazione dei pensieri,
        # ma con coda e flag propri: un pensiero che si sta scrivendo in
        # SEZ-03 e una risposta che si scrive in chat vanno in parallelo.
        def _prossima_risposta(self) -> None:
            if not self._coda_chat:
                self._chat_animando = False
                return
            self._chat_animando = True
            testo = self._coda_chat.pop(0)
            blocchi = _prepara_blocchi(testo)
            if not blocchi:
                self._prossima_risposta()
                return
            corpo = self._aggiungi_riga("Isola", testo, anima=True)
            self._scrivi_fumetto(corpo, blocchi, 0, 0)

        def _scrivi_fumetto(self, corpo, blocchi: list,
                            indice: int, pos: int) -> None:
            if self.ctrl._chiuso.is_set():
                self._chat_animando = False
                return
            if indice >= len(blocchi):
                self.after(ANIMAZIONE_PAUSA_MS, self._prossima_risposta)
                return
            segmenti = blocchi[indice]
            totale = _lunghezza(segmenti)
            fine = min(totale, pos + ANIMAZIONE_PASSO)
            try:
                corpo.configure(state="normal")
                if pos == 0 and indice > 0:
                    _tk_text(corpo).insert("end", "\n\n")
                _inserisci_intervallo(corpo, segmenti, pos, fine)
                corpo.configure(state="disabled")
                prima = corpo.cget("height")
                self._adatta_altezza(corpo)
                if corpo.cget("height") != prima:
                    self._scorri_in_fondo()
            except Exception:  # noqa: BLE001 — fumetto distrutto, finestra chiusa
                self._chat_animando = False
                return
            if fine >= totale:
                self.after(ANIMAZIONE_PAUSA_MS,
                           lambda: self._scrivi_fumetto(corpo, blocchi,
                                                        indice + 1, 0))
            else:
                self.after(ANIMAZIONE_VEL_MS,
                           lambda: self._scrivi_fumetto(corpo, blocchi,
                                                        indice, fine))

        # ------------------------------------------------------------------
        # ANIMAZIONE DEL PENSIERO  (SEZ-03)
        #
        # Il pensiero non appare tutto insieme: si rivelaa a blocchi, e
        # dentro ogni blocco si scrive progressivamente, come nella
        # vecchia Finestra di Pensiero (type_text_animated).
        # I pensieri che arrivano durante un'animazione aspettano in
        # coda: non si sovrappongono mai.
        # ------------------------------------------------------------------
        def _aggiungi_pensiero(
            self, emozione: str, colore: str, testo: str,
            categoria: str, provenienza: Any = None,
        ) -> None:
            # FRASI e non blocchi da 300 caratteri (vedi spezza_frasi):
            # ogni frase si rivela, si illumina e resta ferma per un
            # tempo di lettura, come nel motore originale.
            blocchi = [_segmenti(f) for f in spezza_frasi(testo or "")]
            if not blocchi:
                return
            # "14:02  " davanti al pensiero, come nel mockup. Tonalita',
            # categoria e modalita' si leggono gia' nella card STATO.
            intestazione = (time.strftime("%H:%M"), emozione)
            # la provenienza viaggia CON il pensiero: i dot di SEZ-04
            # devono riferirsi allo stesso record che si sta mostrando
            self._coda_mostra.append(
                (intestazione, blocchi, colore, provenienza))
            if not self._animando:
                self._prossimo_pensiero()

        def _prossimo_pensiero(self) -> None:
            """Preleva il pensiero dalla coda e ne avvia la rivelazione."""
            if not self._coda_mostra:
                self._animando = False
                self._aggiorna_pannelli()      # assi + provenienza
                return
            # Isola sta scrivendo in chat: il pensiero aspetta in coda
            if self.ctrl.sta_scrivendo or self.ctrl.cognizione.chat_attiva:
                self.after(ATTESA_SCRITTURA_MS, self._prossimo_pensiero)
                return
            self._animando = True
            (ora, emozione), blocchi, colore, provenienza = (
                self._coda_mostra.pop(0))
            # i dot mostrano la provenienza di QUESTO pensiero
            self._provenienza_mostrata = provenienza
            try:
                tb = _tk_text(self.area_pensieri)
                self.area_pensieri.configure(state="normal")
                tb.mark_set("inizio_pensiero", "end-1c")
                tb.mark_gravity("inizio_pensiero", "left")
                tb.insert("end", f"{ora}  ", ("ora",))
                if MOSTRA_TONALITA_PENSIERI and emozione:
                    tag = f"tonalita_{len(self._coda_mostra)}_{ora}"
                    tb.tag_configure(tag, foreground=colore or MUTED)
                    tb.insert("end", f"{emozione} · ", ("tonalita", tag))
                self.area_pensieri.see("end")
                self.area_pensieri.configure(state="disabled")
            except Exception:  # noqa: BLE001
                LOGGER.exception("Intestazione del pensiero non mostrata")
                self._animando = False
                return
            self.after(ANIMAZIONE_PAUSA_MS,
                       lambda: self._rivela_blocco(blocchi, 0, 0))

        def _rivela_blocco(self, blocchi: list, indice: int, pos: int) -> None:
            if self.ctrl._chiuso.is_set():
                self._animando = False
                return
            # Isola sta scrivendo: ci si ferma DOVE SI E' (pos invariato)
            # e si riprende quando la chat ha finito. Nessun testo perduto.
            if self.ctrl.sta_scrivendo or self.ctrl.cognizione.chat_attiva:
                self.after(ATTESA_SCRITTURA_MS,
                           lambda: self._rivela_blocco(blocchi, indice, pos))
                return
            if indice >= len(blocchi):
                try:
                    self.area_pensieri.see("end")
                except Exception:
                    pass
                self.after(ANIMAZIONE_PAUSA_MS, self._prossimo_pensiero)
                return

            segmenti = blocchi[indice]
            totale = _lunghezza(segmenti)
            if pos == 0:
                try:
                    tb = _tk_text(self.area_pensieri)
                    tb.mark_set("inizio_blocco", "end-1c")
                    tb.mark_gravity("inizio_blocco", "left")
                except Exception:
                    pass

            fine = min(totale, pos + ANIMAZIONE_PASSO)
            try:
                self.area_pensieri.configure(state="normal")
                _inserisci_intervallo(self.area_pensieri, segmenti, pos, fine)
                self.area_pensieri.see("end")
                self.area_pensieri.configure(state="disabled")
            except Exception:
                self._animando = False
                return

            if fine >= totale:
                try:
                    tb = _tk_text(self.area_pensieri)
                    self.area_pensieri.configure(state="normal")
                    inizio = "inizio_pensiero" if indice == 0 else "inizio_blocco"
                    # marca la FINE della frase PRIMA di andare a capo:
                    # la dissolvenza deve toccare solo quella frase
                    tb.mark_set("fine_blocco", "end-1c")
                    tb.mark_gravity("fine_blocco", "right")
                    tb.tag_add("pensiero_primo" if indice == 0
                               else "pensiero_segue", inizio, "end-1c")
                    tb.insert("end", "\n")
                    self.area_pensieri.configure(state="disabled")
                except Exception:
                    self._animando = False
                    return
                # dissolvenza IN (5 colori x 130 ms) e poi la pausa di
                # lettura: e' il ritmo del motore originale
                self._dissolvenza(
                    0, totale,
                    lambda: self._rivela_blocco(blocchi, indice + 1, 0))
            else:
                self.after(ANIMAZIONE_VEL_MS,
                           lambda: self._rivela_blocco(blocchi, indice, fine))

        def _dissolvenza(self, gradino: int, n_car: int, prossimo: Any) -> None:
            """Dissolvenza IN di una frase, come nel motore originale.

            5 colori, 130 ms a gradino, poi la frase resta ferma per il
            tempo di leggerla (pausa_lettura). Il colore va in un tag
            'fade' che si rimuove a ogni gradino: i tag mB/mI del
            grassetto/italico restano intatti perché impostano il FONT,
            non il colore.
            """
            if self.ctrl._chiuso.is_set():
                self._animando = False
                return
            # stessa pausa della rivelazione: la dissolvenza non avanza
            # mentre Isola sta scrivendo in chat
            if self.ctrl.sta_scrivendo or self.ctrl.cognizione.chat_attiva:
                self.after(ATTESA_SCRITTURA_MS,
                           lambda: self._dissolvenza(gradino, n_car, prossimo))
                return
            try:
                tb = _tk_text(self.area_pensieri)
                tb.tag_remove("fade", "1.0", "end")
                tb.tag_add("fade", "inizio_blocco", "fine_blocco")
                tb.tag_configure(
                    "fade",
                    foreground=FADE_COLORI[min(gradino, len(FADE_COLORI) - 1)],
                )
            except Exception:  # noqa: BLE001 — pensiero o finestra spariti
                self._animando = False
                return
            if gradino < len(FADE_COLORI) - 1:
                self.after(FADE_MS,
                           lambda: self._dissolvenza(gradino + 1, n_car,
                                                     prossimo))
                return
            # frase al massimo di luminosita': si ferma finche non e'
            # stata letta, poi si passa alla successiva
            self.after(pausa_lettura(n_car), prossimo)

    return Finestra(controllore)
