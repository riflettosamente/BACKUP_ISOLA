"""
isola_finestra_qt.py — la finestra di Isola in Qt (PySide6)
version: 1.0.0

1.0.0 — TAB AZIONI A DECISIONE SINGOLA
  Mostra solo obiettivo e frase completa di Gemma, senza fasi,
  passaggi, numerazioni o contatori. Il motore conserva i passi
  esclusivamente per eseguirli e aggiornare la posizione.
  _set_stanza registra il cambio stanza reale di Emi per la percezione.

0.8.1 — SCRITTURA ATOMICA DELLA POSIZIONE (docs/VERIFICA.md, A1)
  scrivi_posizione() scrive isola_stato_corporeo.txt con temp + fsync +
  os.replace, lo stesso schema di isola_memoria. Prima write_text
  troncava prima di scrivere: un lettore su un thread diverso poteva
  vedere un file vuoto e tornare "posizione_sconosciuta".
  Nessun cambi alle regole di componi_stato() ne alla matrice.

Migrazione della UI: stessi pannelli, stessi servizi, stesso Controllore
(isola_controllore.py). Nessun nuovo motore, nessuna architettura nuova:
si leggono gli stessi metodi del Controllore e gli stessi archivi.

0.3.0 — SOLO LAYOUT GRAFICO (portato in 0.4.0), allineato al mockup "Ardesia e ambra"
(lo stesso di isola_ui v0.8.0):
  - palette PROPRIA della finestra Qt (costanti QT_*): non legge piu' i
    colori da isola_ui, dove TESTO e' il fondo delle aree di testo e non
    il colore del testo (con isola_ui 0.8.0 il testo risultava invisibile);
  - un solo foglio di stile (QSS) per oggetto, niente stili sparsi;
  - header ISOLA / Motore Cognitivo con pallino di stato a destra;
  - card arrotondate con titolo ambra; colonne laterali elastiche fra un
    minimo e un massimo, la chat prende lo spazio che resta;
  - provenienza e stanze come pillole con bordo e pallino, che vanno a
    capo da sole (FlowLayout);
  - chat a fumetti (Isola a sinistra, Tu a destra, max 72% di larghezza);
  - tab Intuizioni/Desideri/Memoria a tutta larghezza (segmentate);
  - intuizioni e desideri come schede scure con striscia colorata;
  - memoria in righe chiave/valore;
  - i messaggi di servizio (_mostra_stato) vanno nella status bar in
    basso: prima finivano in SEZ-01 e venivano sovrascritti dal tick.
  La logica (Controllore, posizione, intuizioni, desideri, chiusura) e'
  invariata.

PANNELLI (parita' con la versione CustomTkinter)
  SEZ-00 header      SEZ-01 stato       SEZ-02 modalita'
  SEZ-03 pensieri    SEZ-04 provenienza (9 dot)  SEZ-05/06 casa (EMI cliccabile)
  SEZ-07 azioni      SEZ-11 chat         SEZ-08/09/10 intuizioni/desideri/memoria
  SEZ-12 status bar

THREAD E CALLBACK
  I callback del Controllore girano su thread propri: emettono Signal
  (connessione automatica cross-thread) e lo slot tocca il widget SOLO
  dal thread GUI.

AVVIO
    Questo modulo NON ha una entrada propria: isola_customtkinter.pyw
    costruisce i servizi (costruisci()) e chiama avvia_applicazione().
    Cosi' di Controllore, memoria, conversazione, LLM e ponte esiste
    UNA sola istanza.

    0.7.0 — TAB AZIONE NELLA COLONNA DESTRA: il pannello AZIONE (SEZ-07)
    viene spostato dalla colonna sinistra alla colonna laterale destra
    come nuovo TAB accanto a INTUIZIONI, DESIDERI e MEMORIA, con spazio
    verticale dedicato per mostrare stato, origine (richiesta di Emi o
    iniziativa autonoma di Isola), obiettivo e l'elenco completo dei
    passaggi con avanzamento. Nessuna duplicazione del motore ne'
    modifica alla logica di esecuzione.
    0.6.1 — MARKUP DEI FUMETTI: i delimitatori spariscono SEMPRE, anche
    senza isola_ui (parser locale) e anche a meta' animazione; blocchi
    segmentati una volta sola e condivisi fra fumetto e scrittura.
    0.6.0 — ANIMAZIONI CHAT / PENSIERI E ASSI:
    - chat: scrittura progressiva dei fumetti a blocchi (_prossima_risposta,
      _scrivi_fumetto), indicatore «Isola sta scrivendo», formattazione
      grassetto/corsivo e scorrimento automatico;
    - pensieri: rivelazione progressiva frase per frase (spezza_frasi) con
      pausa_lettura tra una frase e la successiva, sostituzione del solo
      pensiero precedente all'arrivo del nuovo;
    - coordinamento: i pensieri attendono se sta_scrivendo, chat_attiva o
      _chat_animando sono attivi, riprendendo dal punto esatto;
    - assi TONALITA' e CATEGORIA sincronizzate con l'ultimo pensiero.
    0.5.0 — TAB MEMORIA: etichette umane, tre gruppi (MEMORIA
    CONVERSAZIONALE / ARCHIVIO COGNITIVO / STATO INTERIORE) e sezione
    INTUZIONI PER STATO in tre righe. Nessun dizionario a schermo, gli
    stati a zero restano visibili. statistiche_memoria() NON toccato.
    0.4.0 — UI definitiva: la finestra CustomTkinter non viene piu'
    creata ne' importata; isola_finestra_qt.py (la prima versione Qt)
    e' stato rimosso perche' sostituito da questo file.
"""

from __future__ import annotations

import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from PySide6.QtCore import QEvent, QPoint, QRect, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QFrame, QGridLayout, QHBoxLayout, QLabel,
    QLayout, QLineEdit, QMainWindow, QPushButton, QScrollArea,
    QSizePolicy, QStackedWidget, QTextEdit, QVBoxLayout, QWidget,
)

import isola_ui as _ui
from isola_cognitive_engine import (
    EMOTION_ICON,
    EMOTION_WEIGHT,
    HOUSE_ROOMS,
    HOUSE_ROOM_NAMES,
    INTUITION_COLOR,
    INTUITION_ICON,
)


def _c(nome: str, predefinito: Any) -> Any:
    return getattr(_ui, nome, predefinito)


# --- ritmo e regole: condivisi con isola_ui ---
TICK_MS = _c("TICK_MS", 500)
TICK_PANNELLI = _c("TICK_PANNELLI", 6)
ANIM_VEL_MS = _c("ANIMAZIONE_VEL_MS", 16)
ANIM_PASSO = _c("ANIMAZIONE_PASSO", 4)
ANIM_PAUSA_MS = _c("ANIMAZIONE_PAUSA_MS", 320)
ATTESA_SCRITTURA_MS = _c("ATTESA_SCRITTURA_MS", 200)
LUNGHEZZA_FRASE = _c("LUNGHEZZA_FRASE", 160)
ANIMA_RISPOSTE = _c("ANIMA_RISPOSTE", True)
MOSTRA_TONALITA_PENSIERI = _c("MOSTRA_TONALITA_PENSIERI", False)
MAX_SCHEDE_INTUIZIONI = _c("MAX_SCHEDE_INTUIZIONI", 12)
SINTESI_RIGHE = _c("SINTESI_RIGHE", 4)
CHIAVI_PROVENIENZA = _c("CHIAVI_PROVENIENZA",
                        ("dna", "chat", "visione", "web", "memoria",
                         "traccia", "azione", "tema", "corpo"))
ICONA_NASCITA = _c("ICONA_NASCITA", "◈")
ICONA_AGGIORNATA = _c("ICONA_AGGIORNATA", "↻")
ICONA_DETTA = _c("ICONA_DETTA", "♪")
STATI_INTUIZIONE = _c("STATI_INTUIZIONE",
                      ("AVAILABLE", "RESTING", "ARCHIVED"))
GEOMETRIA = _c("GEOMETRIA", "1480x940")

# --- palette "Ardesia e ambra": PROPRIA della finestra Qt ---
QT_BG = "#0f1216"           # fondo finestra
QT_PANEL = "#161b21"        # card
QT_AREA = "#1d232b"         # aree di testo dentro le card
QT_LINEA = "#222932"        # separatori
QT_BORDO = "#2a323c"        # bordi pillole spente, binari
QT_TESTO = "#e9eef3"        # testo principale
QT_MUTED = "#8792a0"        # testo secondario
QT_OFF = "#6b7684"          # spento
QT_PUNTO_OFF = "#47515d"    # pallino delle pillole spente
QT_ON = "#5eb3d6"           # provenienza attiva
QT_ON_BG = "#1d3442"
QT_WARN = "#e0a84e"
QT_WARN_BG = "#3a2e1a"
QT_ACCENTO = "#e0a84e"      # ambra: titoli, stanza attuale, Invia
QT_ACCENTO_HOVER = "#c8913a"
QT_ACCENTO_BG = "#3a2e1a"
QT_VERDE = "#7cd4a0"
QT_TAB_SEL = "#2b3a4a"
QT_FUMETTO_TU = "#2b3a4a"
QT_FUMETTO_ISOLA = "#1f2730"
QT_SCHEDA = "#1d232b"

COLONNA_SX = 500            # larghezza massima della colonna sinistra
COLONNA_SX_MIN = 400        # ...e minima, quando la finestra e' stretta
COLONNA_DX = 370            # larghezza massima del pannello a tab
COLONNA_DX_MIN = 300
CHAT_MIN = 380              # la chat non scende sotto questa larghezza
FUMETTO_LARGHEZZA = 0.72    # frazione massima della larghezza della chat

FONT_UI = ["Segoe UI", "Noto Sans", "Helvetica Neue", "Arial"]
FONT_MONO = ["IBM Plex Mono", "Cascadia Mono", "Consolas", "DejaVu Sans Mono"]
_FAM_UI = ", ".join(f'"{f}"' for f in FONT_UI)
_FAM_MONO = ", ".join(f'"{f}"' for f in FONT_MONO)

# ---------------------------------------------------------------------
# Pannello MEMORIA: le chiavi di statistiche_memoria() diventano nomi
# comprensibili. Solo traduzione e descrizione: nessun valore aggiunto,
# nessun conteggio inventato, nessun nuovo archivio.
# ---------------------------------------------------------------------
GRUPPI_MEMORIA = (
    ("MEMORIA CONVERSAZIONALE", (
        ("messaggi", "Messaggi conversazionali",
         "battute di Isola ed Emi conservate in SQLite"),
    )),
    ("ARCHIVIO COGNITIVO", (
        ("pensieri", "Pensieri archiviati",
         "pensieri autonomi nel flusso interiore (JSONL)"),
        ("intuizioni", "Intuizioni totali",
         "intuizioni nate dai pensieri, di ogni stato"),
        ("desideri", "Desideri non archiviati",
         "intuizioni con categoria DESIDERIO ancora aperte"),
    )),
    ("STATO INTERIORE", (
        ("tracce_aperte", "Tracce nello stato interiore",
         "dubbi e direzioni che Isola tiene aperti"),
    )),
)

# le tre righe di INTUZIONI PER STATO: lo zero resta visibile
STATI_MEMORIA = (
    ("AVAILABLE", "DISPONIBILI", QT_VERDE),
    ("RESTING", "A RIPOSO (RESTING)", QT_ACCENTO),
    ("ARCHIVED", "ARCHIVIATE", QT_OFF),
)

# stato -> (colore del gruppo, titolo del gruppo), come il mockup
STILE_STATO_QT = {
    "AVAILABLE": (QT_VERDE, "DISPONIBILI"),
    "RESTING": (QT_ACCENTO, "A RIPOSO"),
    "ARCHIVED": (QT_OFF, "ARCHIVIATE"),
}

# funzioni condivise con la UI esistenti (mai duplicate)
SINTESI_INTUIZIONE = getattr(_ui, "sintesi_intuizione", lambda _i, t: t)
DATA_LEGGIBILE = getattr(_ui, "_data_leggibile", lambda _v: "—")
PAUSA_LETTURA = getattr(
    _ui, "pausa_lettura",
    lambda n: min(max(2500, int(n) * 45), 9000))
def _segmenti_locali(testo) -> list:
    """Piano B autonomo: stesso parser di isola_ui._segmenti.

    Serve perche' il default precedente restituiva il testo GREZZO con
    tag None: in quel caso gli asterischi restavano visibili nel
    fumetto. Qui i delimitatori spariscono sempre, anche senza isola_ui.
    Regole: ***t*** e '''t''' -> mBI, **t** -> mB, __t__ -> mI, *t* -> mI.
    """
    import re as _re

    pattern = _re.compile(
        r"(\*\*\*.+?\*\*\*|\*\*.+?\*\*|__.+?__|\*[^*\n]+\*)", _re.DOTALL)
    out: list[tuple[str, Optional[str]]] = []
    for pezzo in pattern.split(str(testo or "")):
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


SEGMENTI = getattr(_ui, "_segmenti", _segmenti_locali)
LUNGHEZZA = getattr(_ui, "_lunghezza",
                    lambda seg: sum(len(t) for t, _ in seg))
SPEZZA_FRASI = getattr(
    _ui, "spezza_frasi",
    lambda t, max_lung=LUNGHEZZA_FRASE: [str(t).strip()] if str(t or "").strip() else [])
PREPARA_BLOCCHI = getattr(
    _ui, "_prepara_blocchi",
    lambda t: [SEGMENTI(b) for b in SPEZZA_FRASI(t) if SEGMENTI(b)])


def _blocchi_markup(testo) -> list:
    """Testo -> [[(pezzo, tag)], ...] con gli a capo ORIGINALI conservati.

    0.9.1 — non passa piu' da PREPARA_BLOCCHI: quello strip i paragrafi
    (re.split su blank line + .strip()) e, nelle frasi piu' lunghe dei
    300 caratteri, rifonde i pezzi con uno SPAZIO — quindi i ritorni a
    capo di Gemma sparivano e la scrittura del fumetto compensava
    inserendo \\n\\n ARTIFICIALI fra blocchi consecutivi (spazi vuoti
    che nel testo originale non c'erano).

    Ora il testo viene spezzato solo dove e' spezzato davvero:
      1) ai paragrafi, con il separatore ATTACCATO in coda al blocco;
      2) alle frasi oltre i 300 caratteri, per tagli sull'ORIGINALE:
         l'unione dei pezzi e' il testo di partenza, carattere per
         carattere (nessuna aggiunta, nessuna rimozione).
    Le righe vuote si scartano; il markup (*grassetto*, *corsivo*) resta
    gestito da SEGMENTI come prima.
    """
    import re                                    # locale: il modulo viene
    grezzo = str(testo or "")                    # estratto a parte dai
    if not grezzo.strip():                       # test statici
        return []

    # 1) paragrafi, con il separatore originale in coda al blocco
    parti = re.split(r"(\n[ \t]*\n)", grezzo)
    paragrafi: list[str] = []
    for i in range(0, len(parti), 2):
        blocco = parti[i]
        if i + 1 < len(parti):
            blocco += parti[i + 1]               # "\n\n" originale
        if blocco.strip():
            paragrafi.append(blocco)

    # 2) frasi lunghe: tagli sull'originale, mai riscritture
    def _spezza(paragrafo: str, max_chars: int = 300) -> list[str]:
        if len(paragrafo) <= max_chars:
            return [paragrafo]
        pezzi, resto = [], paragrafo
        while len(resto) > max_chars:
            finestra, taglio = resto[:max_chars], None
            for i, ch in enumerate(finestra):
                if ch in ".!?…" and (i + 1 >= len(finestra)
                                     or finestra[i + 1].isspace()):
                    taglio = i + 1
            if taglio is None or taglio < max_chars // 2:
                taglio = max_chars              # nessuna frase: taglio netto
            pezzi.append(resto[:taglio])
            resto = resto[taglio:]
        if resto:
            pezzi.append(resto)
        return pezzi

    out: list[list] = []
    for paragrafo in paragrafi:
        for pezzo in _spezza(paragrafo):
            segmenti = SEGMENTI(pezzo)
            if segmenti:
                out.append(segmenti)
    if not out:
        out = [s for s in (SEGMENTI(x) for x in SPEZZA_FRASI(grezzo)) if s]
    return out


def _fetta_segmenti(segmenti: list, pos: int,
                    fine: int) -> list[tuple[str, Optional[str]]]:
    """Estrae la porzione [pos, fine) preservando il tag di ogni segmento."""
    out: list[tuple[str, Optional[str]]] = []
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
            out.append((pezzo, tag))
    return out


def _html_da_segmenti(segmenti: list) -> str:
    """Converte [(pezzo, tag)] in HTML minimale per QLabel (b/i/br),
    unendo i frammenti consecutivi con lo stesso tag."""
    import html as _html
    uniti: list[tuple[str, Optional[str]]] = []
    for pezzo, tag in segmenti:
        if not pezzo:
            continue
        if uniti and uniti[-1][1] == tag:
            uniti[-1] = (uniti[-1][0] + pezzo, tag)
        else:
            uniti.append((pezzo, tag))
    parti: list[str] = []
    for pezzo, tag in uniti:
        esc = _html.escape(pezzo).replace("\n", "<br>")
        if tag == "mBI":
            parti.append(f"<b><i>{esc}</i></b>")
        elif tag == "mB":
            parti.append(f"<b>{esc}</b>")
        elif tag == "mI":
            parti.append(f"<i>{esc}</i>")
        else:
            parti.append(esc)
    return "".join(parti)


QSS = f"""
QMainWindow, QWidget#radice {{ background: {QT_BG}; }}
QWidget {{ color: {QT_TESTO}; font-family: {_FAM_UI}; font-size: 14px; }}
QLabel {{ background: transparent; }}

/* header e status bar */
QFrame#testa {{ background: {QT_BG}; border-bottom: 1px solid {QT_LINEA}; }}
QLabel#titolo_app {{ font-size: 22px; font-weight: 700; letter-spacing: 1px; }}
QLabel#sottotitolo {{ font-size: 17px; color: {QT_MUTED}; }}
QLabel#stato_testo {{ font-family: {_FAM_MONO}; font-size: 13px;
                     color: {QT_MUTED}; }}
QFrame#barra {{ background: {QT_BG}; border-top: 1px solid {QT_LINEA}; }}
QLabel#barra_testo {{ color: {QT_MUTED}; font-size: 12px; font-style: italic; }}

/* card */
QFrame#card {{ background: {QT_PANEL}; border-radius: 10px; }}
QLabel#titolo_card {{ color: {QT_ACCENTO}; font-size: 12px; font-weight: 700;
                     letter-spacing: 1px; }}
QLabel#nota_card {{ color: {QT_MUTED}; font-size: 12px; font-style: italic; }}
QLabel#etichetta {{ color: {QT_MUTED}; font-size: 12px; }}
QLabel#valore {{ color: {QT_TESTO}; font-size: 14px; }}
QLabel#chi {{ color: {QT_TESTO}; font-size: 13px; font-weight: 600; }}

QTextEdit#area {{ background: {QT_AREA}; border: none; border-radius: 8px;
                  padding: 10px; color: {QT_TESTO};
                  selection-background-color: {QT_TAB_SEL}; }}
QScrollArea {{ background: transparent; border: none; }}
QWidget#fondo_chat {{ background: {QT_AREA}; border-radius: 8px; }}
QWidget#fondo_lista {{ background: transparent; }}

/* pillole */
QFrame#pillola {{ border: 1px solid {QT_BORDO}; border-radius: 12px;
                  background: transparent; }}
QFrame#pillola QLabel#pill_testo {{ color: {QT_OFF}; font-size: 13px; }}
QFrame#pillola QLabel#pill_punto {{ color: {QT_PUNTO_OFF}; font-size: 9px; }}
QFrame#pillola[stato="on"] {{ background: {QT_ON_BG}; border-color: {QT_ON_BG}; }}
QFrame#pillola[stato="on"] QLabel#pill_testo {{ color: {QT_TESTO}; }}
QFrame#pillola[stato="on"] QLabel#pill_punto {{ color: {QT_ON}; }}
QFrame#pillola[stato="warn"] {{ background: {QT_WARN_BG}; border-color: {QT_WARN_BG}; }}
QFrame#pillola[stato="warn"] QLabel#pill_testo {{ color: {QT_TESTO}; }}
QFrame#pillola[stato="warn"] QLabel#pill_punto {{ color: {QT_WARN}; }}
QFrame#pillola[stato="casa"] {{ background: {QT_ACCENTO_BG}; border-color: {QT_ACCENTO_BG}; }}
QFrame#pillola[stato="casa"] QLabel#pill_testo {{ color: {QT_TESTO}; }}
QFrame#pillola[stato="casa"] QLabel#pill_punto {{ color: {QT_ACCENTO}; }}
QFrame#pillola[cliccabile="true"]:hover {{ border-color: {QT_ACCENTO}; }}

/* fumetti */
QLabel#fumetto_isola {{ background: {QT_FUMETTO_ISOLA}; border-radius: 12px;
                        padding: 10px 14px; }}
QLabel#fumetto_tu {{ background: {QT_FUMETTO_TU}; border-radius: 12px;
                     padding: 10px 14px; }}
QLabel#vuoto {{ color: {QT_OFF}; font-style: italic; }}

/* invio */
QLineEdit#campo {{ background: {QT_AREA}; border: 1px solid {QT_BORDO};
                   border-radius: 8px; padding: 0 14px; color: {QT_TESTO};
                   selection-background-color: {QT_TAB_SEL}; }}
QLineEdit#campo:focus {{ border-color: {QT_ACCENTO}; }}
QPushButton#invia {{ background: {QT_ACCENTO}; color: #1a1408; border: none;
                     border-radius: 8px; padding: 10px 28px; font-weight: 700; }}
QPushButton#invia:hover {{ background: {QT_ACCENTO_HOVER}; }}

/* tab segmentate */
QFrame#segmenti {{ background: {QT_AREA}; border-radius: 9px; }}
QPushButton#segmento {{ background: transparent; border: none; border-radius: 7px;
                        color: {QT_MUTED}; padding: 7px 0; font-size: 13px; }}
QPushButton#segmento:hover {{ color: {QT_TESTO}; }}
QPushButton#segmento:checked {{ background: {QT_TAB_SEL}; color: {QT_TESTO};
                                font-weight: 700; }}

/* schede intuizioni / desideri / memoria */
QLabel#gruppo {{ font-size: 12px; font-weight: 700; letter-spacing: 1px; }}
QFrame#scheda {{ background: {QT_SCHEDA}; border-radius: 6px; }}
QLabel#scheda_testo {{ color: {QT_TESTO}; }}
QLabel#scheda_testo[spenta="true"] {{ color: {QT_MUTED}; }}
QLabel#scheda_date {{ color: {QT_MUTED}; font-family: {_FAM_MONO}; font-size: 11px; }}
QLabel#nota_lista {{ color: {QT_OFF}; font-size: 12px; font-style: italic; }}
QLabel#mem_chiave {{ color: {QT_MUTED}; }}
QLabel#mem_valore {{ color: {QT_TESTO}; font-family: {_FAM_MONO}; }}

/* barre di scorrimento sottili */
QScrollBar:vertical {{ background: transparent; width: 8px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {QT_BORDO}; border-radius: 3px;
                               min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {QT_OFF}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical
    {{ height: 0; background: none; }}
"""


def _ripolisci(w: QWidget) -> None:
    """Riapplica il QSS dopo aver cambiato una proprieta' dinamica."""
    st = w.style()
    st.unpolish(w)
    st.polish(w)
    for figlio in w.findChildren(QWidget):
        st.unpolish(figlio)
        st.polish(figlio)


class FlowLayout(QLayout):
    """Layout che manda a capo i widget quando finisce la riga
    (esempio ufficiale Qt, ridotto)."""

    def __init__(self, parent: Optional[QWidget] = None,
                 spazio_h: int = 6, spazio_v: int = 6) -> None:
        super().__init__(parent)
        self._voci: list = []
        self._sh, self._sv = spazio_h, spazio_v
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item) -> None:              # noqa: N802 (Qt)
        self._voci.append(item)

    def count(self) -> int:
        return len(self._voci)

    def itemAt(self, i):                          # noqa: N802 (Qt)
        return self._voci[i] if 0 <= i < len(self._voci) else None

    def takeAt(self, i):                          # noqa: N802 (Qt)
        return self._voci.pop(i) if 0 <= i < len(self._voci) else None

    def expandingDirections(self):                # noqa: N802 (Qt)
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:          # noqa: N802 (Qt)
        return True

    def heightForWidth(self, w: int) -> int:      # noqa: N802 (Qt)
        return self._disponi(QRect(0, 0, w, 0), prova=True)

    def setGeometry(self, rect) -> None:          # noqa: N802 (Qt)
        super().setGeometry(rect)
        self._disponi(rect, prova=False)

    def sizeHint(self) -> QSize:                  # noqa: N802 (Qt)
        return self.minimumSize()

    def minimumSize(self) -> QSize:               # noqa: N802 (Qt)
        s = QSize()
        for v in self._voci:
            s = s.expandedTo(v.minimumSize())
        return s

    def _disponi(self, rect, prova: bool) -> int:
        x, y, alto = rect.x(), rect.y(), 0
        for v in self._voci:
            hint = v.sizeHint()
            nx = x + hint.width() + self._sh
            if nx - self._sh > rect.right() and alto > 0:
                x, y = rect.x(), y + alto + self._sv
                nx = x + hint.width() + self._sh
                alto = 0
            if not prova:
                v.setGeometry(QRect(QPoint(x, y), hint))
            x = nx
            alto = max(alto, hint.height())
        return y + alto - rect.y()


class Pillola(QFrame):
    """Pillola con bordo e pallino: stato "off" / "on" / "warn" / "casa"."""

    cliccata = Signal()

    def __init__(self, testo: str, cliccabile: bool = False) -> None:
        super().__init__()
        self.setObjectName("pillola")
        self.setProperty("stato", "off")
        self.setProperty("cliccabile", "true" if cliccabile else "false")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 3, 10, 3)
        lay.setSpacing(5)
        self._punto = QLabel("●")
        self._punto.setObjectName("pill_punto")
        self._testo = QLabel(testo)
        self._testo.setObjectName("pill_testo")
        lay.addWidget(self._punto)
        lay.addWidget(self._testo)
        self._cliccabile = cliccabile
        if cliccabile:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

    def imposta(self, stato: str) -> None:
        if self.property("stato") != stato:
            self.setProperty("stato", stato)
            _ripolisci(self)

    def mousePressEvent(self, event) -> None:     # noqa: N802 (Qt)
        if self._cliccabile and event.button() == Qt.MouseButton.LeftButton:
            self.cliccata.emit()
        super().mousePressEvent(event)


# =====================================================================
# SCRITTURA DELLA POSIZIONE — specchio delle regole di isola_ui
# (FASE 2/3): nessun default, nessuna sovrascrittura, matrice allineata.
# Funzione PURA sulle stringhe: testabile senza finestra.
# =====================================================================
def componi_stato(letto: str, chi: str, stanza_nuova: str) -> str:
    """Nuovo contenuto di isola_stato_corporeo.txt.

    Regole (uguali a isola_ui._aggiorna_stato_corporeo):
      - la posizione di chi NON ha cliccato viene presa DAL FILE;
      - una frase si scrive solo se esiste nel file o e' quella cliccata;
      - la frase di stato (la terza) viene conservata;
      - nessuna stanza predefinita: un valore mancante resta fuori.
    """
    import re

    m_isola = re.search(r"Isola si trova in ([^.]+)\.", letto or "")
    m_emi = re.search(r"Emi si trova in ([^.]+)\.", letto or "")
    m_stato = re.search(r"(Non sta compiendo[^.]*\.)", letto or "")
    if chi == "emi":
        etichetta_emi = (stanza_nuova or "").strip()
        etichetta_isola = m_isola.group(1).strip() if m_isola else ""
    else:
        etichetta_isola = (stanza_nuova or "").strip()
        etichetta_emi = m_emi.group(1).strip() if m_emi else ""

    parti = []
    if etichetta_isola:
        parti.append(f"Isola si trova in {etichetta_isola}.")
    if etichetta_emi:
        parti.append(f"Emi si trova in {etichetta_emi}.")
    if m_stato:
        parti.append(m_stato.group(1).strip())
    return " ".join(parti)


def scrivi_posizione(uploads_dir, chi: str, stanza_nuova: str) -> str:
    """Scrive il file di posizione e allinea la matrice. Ritorna il testo."""
    import json
    import re

    percorso = Path(uploads_dir) / "isola_stato_corporeo.txt"
    try:
        letto = percorso.read_text(encoding="utf-8", errors="replace") \
            if percorso.exists() else ""
    except OSError:
        letto = ""
    nuovo = componi_stato(letto, chi, stanza_nuova)
    if not nuovo:
        return letto                      # niente da dire: non si inventa
    # --- scrittura ATOMICA (stesso schema di isola_memoria) ---
    # write_text tronca PRIMA di scrivere: i lettori su altri thread
    # vedevano un file vuoto e tornavano "posizione_sconosciuta"
    # (docs/VERIFICA.md, A1).
    tmp = percorso.parent / f".{percorso.name}.tmp"
    try:
        with open(tmp, "w", encoding="utf-8", newline="") as handle:
            handle.write(nuovo)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, percorso)
    except OSError:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        return letto

    try:
        mp = Path(uploads_dir) / "isola_azione_stato.json"
        dati = {}
        if mp.exists():
            dati = json.loads(mp.read_text(encoding="utf-8", errors="replace"))
        if not isinstance(dati, dict):
            dati = {}
        id_per_label = {v: k for k, v in HOUSE_ROOM_NAMES.items()}
        cambiato = False
        for trovato, campo in (
                (re.search(r"Isola si trova in ([^.]+)\.", nuovo), "room"),
                (re.search(r"Emi si trova in ([^.]+)\.", nuovo), "emi_room")):
            valore = trovato.group(1).strip() if trovato else ""
            id_stanza = id_per_label.get(valore)
            if id_stanza:
                if dati.get(campo) != id_stanza:
                    dati[campo] = id_stanza
                    cambiato = True
            elif campo in dati:
                del dati[campo]            # posizione non verificata
                cambiato = True
        if cambiato:
            mp.write_text(json.dumps(dati, ensure_ascii=False),
                          encoding="utf-8")
    except Exception:  # noqa: BLE001 — la matrice non blocca la UI
        pass
    return nuovo



# =====================================================================
# FINESTRA QT
# =====================================================================
class FinestraQt(QMainWindow):
    """Stessi pannelli della versione CustomTkinter, sopra lo stesso
    Controllore. I callback emettono Signal: i widget vengono toccati
    SOLO dal thread GUI."""

    segnale_pensiero = Signal(str, str, str, str, object)  # emozione, colore, testo, categoria, provenienza
    segnale_chat = Signal(str)                             # battuta di Isola
    segnale_stato = Signal(str)                            # riga di servizio

    def __init__(self, controllore: Any) -> None:
        super().__init__()
        self.ctrl = controllore
        self._provenienza_mostrata: Any = None
        self._mostra_archiviate = False           # come _mostra_chiuse
        self._tick_n = 0
        self._chiuso = False
        self._fumetti: list = []

        # --- code di animazione (pensieri e chat) ---
        self._coda_mostra: list = []
        self._animando = False
        self._attesa_pensiero = False
        self._ultima_categoria = ""
        self._assini: dict[str, str] = {}
        self._coda_chat: list[str] = []
        self._chat_animando = False
        self._indicatore: Optional[QLabel] = None

        self.setWindowTitle("Isola // Motore Cognitivo (Qt)")
        larghezza, altezza = (str(GEOMETRIA).split("x") + ["940"])[:2]
        self.resize(int(larghezza), int(altezza))
        self.setMinimumSize(1180, 720)
        self.setStyleSheet(QSS)

        # callback: dal thread del Controllore al thread GUI
        self.segnale_pensiero.connect(self._aggiungi_pensiero)
        self.segnale_chat.connect(self._su_chat)
        self.segnale_stato.connect(self._su_stato)
        controllore._mostra_pensiero = self._cb_pensiero
        controllore._mostra_risposta = self._cb_chat
        controllore._mostra_stato = self._cb_stato

        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(ANIM_VEL_MS)
        self._anim_colore = QT_TESTO

        self._costruisci()

        self._timer = QTimer(self)
        self._timer.setInterval(TICK_MS)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    def after(self, ms: int, fn: Any) -> None:
        """Pianifica `fn` tra `ms` ms sul thread GUI (come after in Tk)."""
        if self._chiuso:
            return
        QTimer.singleShot(max(0, int(ms)), fn)

    # ------------------------------------------------------------------
    # CHIUSURA — stessa della shell CustomTkinter
    # ------------------------------------------------------------------
    def spegni(self) -> None:
        """Ferma timer e Controllore. Idempotente: chiamata anche da
        closeEvent, quindi su chiusura anomala non resta nulla attivo."""
        if self._chiuso:
            return
        self._chiuso = True
        for t in (getattr(self, "_timer", None),
                  getattr(self, "_anim_timer", None)):
            try:
                if t is not None:
                    t.stop()
            except Exception:  # noqa: BLE001
                pass
        try:
            self.ctrl.chiudi()
        except Exception:  # noqa: BLE001
            pass

    def closeEvent(self, event) -> None:          # noqa: N802 (Qt)
        self.spegni()
        super().closeEvent(event)

    # ------------------------------------------------------------------
    # callback (chiamati dai thread del Controllore) -> Signal
    # ------------------------------------------------------------------
    def _cb_pensiero(self, emozione: str, colore: str, testo: str,
                     categoria: str = "", provenienza: Any = None) -> None:
        # Provenienza, emozione e categoria viaggiano CON il pensiero
        # fino a quando viene effettivamente mostrato a schermo.
        self.segnale_pensiero.emit(
            str(emozione or ""),
            str(colore or QT_TESTO),
            str(testo or ""),
            str(categoria or ""),
            provenienza,
        )

    def _cb_chat(self, testo: str) -> None:
        self.segnale_chat.emit(str(testo or ""))

    def _cb_stato(self, testo: str) -> None:
        self.segnale_stato.emit(str(testo or ""))

    # ------------------------------------------------------------------
    # SEZ-01/02 — TONALITA' e CATEGORIA (riferimento: isola_ui
    # _aggiorna_assi). Nessun valore inventato: tutto dal record.
    # ------------------------------------------------------------------
    @staticmethod
    def _stile_barra_asse(colore: str, riempimento: float,
                          larghezza_tot: int) -> str:
        """Stile QSS della barra proporzionale (0.0 -> vuota, >0 -> riempita)."""
        r = min(1.0, max(0.0, float(riempimento)))
        if r <= 0.0:
            return f"background: {QT_BORDO}; border-radius: 2px;"
        larghezza = max(2, int(max(10, larghezza_tot) * r))
        if r >= 0.999:
            return (f"background: {colore}; border-radius: 2px; "
                    f"min-width: {larghezza}px;")
        s1 = f"{r:.3f}"
        s2 = f"{min(1.0, r + 0.001):.3f}"
        return (
            f"background: qlineargradient(x1:0, y1:0, x2:1, y2:0, "
            f"stop:0 {colore}, stop:{s1} {colore}, "
            f"stop:{s2} {QT_BORDO}, stop:1 {QT_BORDO}); "
            f"border-radius: 2px; min-width: {larghezza}px;"
        )

    def _aggiorna_assi(self, emozione: Optional[str] = None,
                       categoria: Optional[str] = None,
                       colore: Optional[str] = None) -> None:
        """TONALITA' + CATEGORIA dall'ultimo pensiero (senza inventare dati)."""
        if emozione is None and categoria is None:
            # Mostra soltanto i dati del pensiero attualmente visualizzato.
            # Lo storico resta disponibile altrove, ma non alimenta lo STATO.
            assini = getattr(self, "_assini", None) or {}
            emozione = assini.get("emozione", "")
            categoria = assini.get("categoria", "")
            colore = assini.get("colore", "")

        emozione = (emozione or "").strip()
        categoria = (categoria or "").strip()
        colore = (colore or "").strip() or QT_TESTO
        if not emozione and not categoria:
            # nessun record: le due barre si azzerano, il nome resta "—"
            for chiave in ("emozione", "categoria"):
                a = self._asse.get(chiave)
                if a is not None:
                    a["icona"].setText("·")
                    a["nome"].setText("—")
                    a["nome"].setStyleSheet(f"color: {QT_TESTO};")
                    a["barra"].setStyleSheet(
                        f"background: {QT_BORDO}; border-radius: 2px;")
                    a["barra"].setToolTip("")
            return

        # TONALITA': icona, nome, colore, barra = peso/15 (come isola_ui)
        a = self._asse.get("emozione")
        if a is not None:
            if emozione:
                a["icona"].setText(
                    str(EMOTION_ICON.get(emozione, ("·", "·"))[0]))
                a["nome"].setText(emozione.upper())
                a["nome"].setStyleSheet(f"color: {colore};")
                peso = EMOTION_WEIGHT.get(emozione, 1) * 3
                riempimento = min(1.0, max(0.0, peso / 15.0))
                a["barra"].setStyleSheet(
                    self._stile_barra_asse(colore, riempimento,
                                           a["barra"].width()))
                a["barra"].setToolTip(f"peso: {peso}/15")
            else:
                a["icona"].setText("·")
                a["nome"].setText("—")
                a["barra"].setStyleSheet(
                    f"background: {QT_BORDO}; border-radius: 2px;")

        # CATEGORIA: icona, nome, colore, % + tendenza
        c = self._asse.get("categoria")
        if c is not None:
            if categoria:
                c["icona"].setText(
                    str(INTUITION_ICON.get(categoria, ("·", "·"))[0]))
                c_col = INTUITION_COLOR.get(categoria, "#7b6681")
                c["nome"].setText(categoria.upper())
                c["nome"].setStyleSheet(f"color: {c_col};")
                percentuale = ""
                riempimento = 0.0
                try:
                    # la stessa statistica della vecchia finestra: %
                    # sui recenti + delta sui 100 precedenti
                    pct, trend, _d = self.ctrl.cognizione \
                        .get_category_stream_stats(categoria)
                    percentuale = f"  {pct:.0f}% {trend}"
                    riempimento = min(1.0, max(0.0, pct / 100.0))
                except Exception:  # noqa: BLE001 — niente dati, barra vuota
                    riempimento = 0.0
                c["barra"].setStyleSheet(
                    self._stile_barra_asse(c_col, riempimento,
                                           c["barra"].width()))
                if percentuale:
                    c["nome"].setText(categoria.upper() + percentuale)
            else:
                c["icona"].setText("·")
                c["nome"].setText("—")
                c["barra"].setStyleSheet(
                    f"background: {QT_BORDO}; border-radius: 2px;")

    def _su_pensiero(self, colore: str, emozione: str, testo: str,
                     categoria: str = "", provenienza: Any = None) -> None:
        """Compatibilita': inoltra al percorso animato a frasi."""
        self._aggiungi_pensiero(emozione, colore, testo, categoria,
                                provenienza)

    def _su_chat(self, testo: str) -> None:
        """Arrivo di una risposta di Isola: toglie l'indicatore e avvia
        la scrittura progressiva del fumetto."""
        self._togli_indicatore()
        if not (testo or "").strip():
            return
        if ANIMA_RISPOSTE:
            self._coda_chat.append(testo)
            if not self._chat_animando:
                self._prossima_risposta()
        else:
            self._aggiungi_fumetto(testo, tu=False)

    def _su_stato(self, testo: str) -> None:
        # SEZ-12: i messaggi di servizio vanno nella status bar
        self.barra.setText(str(testo))

    # ------------------------------------------------------------------
    # costruzione
    # ------------------------------------------------------------------
    def _costruisci(self) -> None:
        centrale = QWidget()
        centrale.setObjectName("radice")
        self.setCentralWidget(centrale)
        root = QVBoxLayout(centrale)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # --- SEZ-00 header ---
        testa = QFrame()
        testa.setObjectName("testa")
        lt = QHBoxLayout(testa)
        lt.setContentsMargins(24, 16, 28, 16)
        lt.setSpacing(10)
        self.etichetta_titolo = QLabel("ISOLA")
        self.etichetta_titolo.setObjectName("titolo_app")
        sotto = QLabel("Motore Cognitivo")
        sotto.setObjectName("sottotitolo")
        lt.addWidget(self.etichetta_titolo)
        lt.addWidget(sotto)
        lt.addStretch()
        self.spia = QLabel("●")
        self.spia.setStyleSheet(f"color: {QT_VERDE}; font-size: 12px;")
        self.etichetta_versione = QLabel("in ascolto")
        self.etichetta_versione.setObjectName("stato_testo")
        lt.addWidget(self.spia)
        lt.addWidget(self.etichetta_versione)
        root.addWidget(testa)

        corpo_w = QWidget()
        corpo = QHBoxLayout(corpo_w)
        corpo.setContentsMargins(16, 14, 16, 14)
        corpo.setSpacing(14)
        root.addWidget(corpo_w, 1)

        # --- colonna SINISTRA (larghezza fissa)
        sx_w = QWidget()
        sx_w.setMinimumWidth(COLONNA_SX_MIN)
        sx_w.setMaximumWidth(COLONNA_SX)
        sinistra = QVBoxLayout(sx_w)
        sinistra.setContentsMargins(0, 0, 0, 0)
        sinistra.setSpacing(12)
        corpo.addWidget(sx_w, 5)

        # SEZ-01/02 stato + modalita' in una card
        stato_w = QWidget()
        g = QGridLayout(stato_w)
        g.setContentsMargins(0, 2, 0, 0)
        g.setHorizontalSpacing(14)
        g.setVerticalSpacing(6)
        e1 = QLabel("Stato")
        e1.setObjectName("etichetta")
        self.etichetta_stato = QLabel("—")
        self.etichetta_stato.setObjectName("valore")
        e2 = QLabel("Modalità")
        e2.setObjectName("etichetta")
        self.etichetta_modalita = QLabel("—")
        self.etichetta_modalita.setObjectName("valore")
        g.addWidget(e1, 0, 0)
        g.addWidget(self.etichetta_stato, 0, 1)
        g.addWidget(e2, 1, 0)

        # --- FASE assi (SEZ-01/02): TONALITA' e CATEGORIA --------------
        # L'ultimo pensiero le porta con se': qui si mostrano. Se non
        # c'e' record, si mostra "—" senza inventare valori.
        self._asse = {}
        for titolo, chiave, riga in (("Tonalità", "emozione", 2),
                                     ("Categoria", "categoria", 4)):
            e = QLabel(titolo)
            e.setObjectName("etichetta")
            g.addWidget(e, riga, 0)

            sotto = QWidget()
            s_lay = QVBoxLayout(sotto)
            s_lay.setContentsMargins(0, 0, 0, 0)
            s_lay.setSpacing(3)
            testa = QHBoxLayout()
            testa.setSpacing(6)
            icona = QLabel("·")
            icona.setFont(QFont("Segoe UI Emoji", 14))
            icona.setObjectName("valore")
            testa.addWidget(icona)
            nome = QLabel("—")
            nome.setFont(QFont("Segoe UI", 11, QFont.Weight.Bold))
            nome.setObjectName("valore")
            testa.addWidget(nome)
            testa.addStretch()
            s_lay.addLayout(testa)
            barra = QFrame()
            barra.setFixedHeight(4)
            barra.setStyleSheet(
                f"background: {QT_BORDO}; border-radius: 2px;")
            barra.setSizePolicy(QSizePolicy.Policy.Expanding,
                                QSizePolicy.Policy.Fixed)
            s_lay.addWidget(barra)
            g.addWidget(sotto, riga, 1)
            self._asse[chiave] = {"icona": icona, "nome": nome,
                                  "barra": barra}
        g.addWidget(self.etichetta_modalita, 1, 1)
        g.setColumnStretch(1, 1)
        sinistra.addWidget(self._sezione("STATO", stato_w))

        # SEZ-03 pensieri
        self.area_pensieri = QTextEdit()
        self.area_pensieri.setObjectName("area")
        self.area_pensieri.setReadOnly(True)
        self.area_pensieri.setPlaceholderText("…")
        sinistra.addWidget(self._sezione("PENSIERI DI ISOLA",
                                         self.area_pensieri, espandi=True),
                           1)

        # SEZ-04 provenienza: 9 pillole con pallino
        self._dot: dict[str, Pillola] = {}
        prov = QWidget()
        flow = FlowLayout(prov, 6, 6)
        for chiave in CHIAVI_PROVENIENZA:
            p = Pillola(chiave)
            flow.addWidget(p)
            self._dot[chiave] = p
        sinistra.addWidget(self._sezione("PROVENIENZA", prov))

        # SEZ-05/06 casa
        self._righe_casa = QVBoxLayout()
        self._righe_casa.setContentsMargins(0, 2, 0, 0)
        self._righe_casa.setSpacing(8)
        self._pillole: dict[str, dict] = {"isola": {}, "emi": {}}
        casa = QWidget()
        casa.setLayout(self._righe_casa)
        sinistra.addWidget(self._sezione("POSIZIONE", casa))

        # SEZ-07 azione: spostata nella colonna destra come TAB ("Azione").
        # Le due etichette restano istanziate per piena compatibilita'.
        self.etichetta_azione = QLabel("Nessuna azione fisica in corso.")
        self.etichetta_azione.setObjectName("valore")
        self.etichetta_azione.setWordWrap(True)
        self.etichetta_azione_stato = QLabel("")
        self.etichetta_azione_stato.setObjectName("nota_card")
        self._firma_azione: Any = None

        # --- colonna CENTRALE: chat a fumetti (SEZ-11)
        centro_card = QFrame()
        centro_card.setObjectName("card")
        centro = QVBoxLayout(centro_card)
        centro.setContentsMargins(14, 14, 14, 14)
        centro.setSpacing(12)
        tit = QLabel("CHAT")
        tit.setObjectName("titolo_card")
        centro.addWidget(tit)

        self.area_chat = QScrollArea()
        self.area_chat.setWidgetResizable(True)
        self.area_chat.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        fondo = QWidget()
        fondo.setObjectName("fondo_chat")
        self._lay_chat = QVBoxLayout(fondo)
        self._lay_chat.setContentsMargins(16, 16, 16, 16)
        self._lay_chat.setSpacing(12)
        self._etichetta_vuota = QLabel(
            "Nessun messaggio. Scrivi a Isola qui sotto.")
        self._etichetta_vuota.setObjectName("vuoto")
        self._etichetta_vuota.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._lay_chat.addWidget(self._etichetta_vuota)
        self._lay_chat.addStretch()
        self.area_chat.setWidget(fondo)
        self.area_chat.viewport().installEventFilter(self)
        self.area_chat.verticalScrollBar().rangeChanged.connect(
            self._scorri_in_fondo)
        centro.addWidget(self.area_chat, 1)

        riga_invio = QHBoxLayout()
        riga_invio.setSpacing(12)
        self.campo = QLineEdit()
        self.campo.setObjectName("campo")
        self.campo.setPlaceholderText(_c("SEGNAPOSTO_INVIO",
                                         "Scrivi a Isola…"))
        self.campo.setFixedHeight(48)
        self.campo.returnPressed.connect(self._invia)
        btn = QPushButton("Invia")
        btn.setFixedHeight(48)
        btn.setObjectName("invia")
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.clicked.connect(self._invia)
        riga_invio.addWidget(self.campo, 1)
        riga_invio.addWidget(btn)
        centro.addLayout(riga_invio)
        centro_card.setMinimumWidth(CHAT_MIN)
        corpo.addWidget(centro_card, 6)

        # --- colonna DESTRA: tab segmentate
        dx_card = QFrame()
        dx_card.setObjectName("card")
        dx_card.setMinimumWidth(COLONNA_DX_MIN)
        dx_card.setMaximumWidth(COLONNA_DX)
        dx = QVBoxLayout(dx_card)
        dx.setContentsMargins(12, 12, 12, 12)
        dx.setSpacing(12)
        segmenti = QFrame()
        segmenti.setObjectName("segmenti")
        ls = QHBoxLayout(segmenti)
        ls.setContentsMargins(3, 3, 3, 3)
        ls.setSpacing(2)
        self.tab = QStackedWidget()
        self._gruppo_tab = QButtonGroup(self)
        self.lista_intuizioni = self._lista()
        self.lista_desideri = self._lista()
        self.lista_memoria = self._lista()
        self.lista_azione = self._lista()
        for i, (nome, pagina) in enumerate((
                ("Intuizioni", self.lista_intuizioni),
                ("Desideri", self.lista_desideri),
                ("Memoria", self.lista_memoria),
                ("Azione", self.lista_azione))):
            b = QPushButton(nome)
            b.setObjectName("segmento")
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            self._gruppo_tab.addButton(b, i)
            ls.addWidget(b, 1)
            self.tab.addWidget(pagina)
        self._gruppo_tab.button(0).setChecked(True)
        self._gruppo_tab.idClicked.connect(self.tab.setCurrentIndex)
        dx.addWidget(segmenti)
        dx.addWidget(self.tab, 1)
        corpo.addWidget(dx_card, 4)

        # --- SEZ-12 status
        barra_f = QFrame()
        barra_f.setObjectName("barra")
        lb = QHBoxLayout(barra_f)
        lb.setContentsMargins(24, 8, 24, 10)
        self.barra = QLabel("pronto")
        self.barra.setObjectName("barra_testo")
        lb.addWidget(self.barra)
        root.addWidget(barra_f)

        self._costruisci_pillole()
        self._aggiorna_pannelli(forza=True)

    def _sezione(self, titolo: str, contenuto: QWidget,
                 espandi: bool = False,
                 nota: Optional[QLabel] = None) -> QFrame:
        """Card con titolo ambra in maiuscolo (le SEZ-* della CTk)."""
        box = QFrame()
        box.setObjectName("card")
        lay = QVBoxLayout(box)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(10)
        riga = QHBoxLayout()
        et = QLabel(titolo)
        et.setObjectName("titolo_card")
        riga.addWidget(et)
        riga.addStretch()
        if nota is not None:
            riga.addWidget(nota)
        lay.addLayout(riga)
        lay.addWidget(contenuto, 1 if espandi else 0)
        return box

    def _lista(self) -> QScrollArea:
        """Pagina scorrevole per una tab; il layout sta in widget()._lay."""
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        w = QWidget()
        w.setObjectName("fondo_lista")
        lay = QVBoxLayout(w)
        lay.setContentsMargins(2, 4, 6, 4)
        lay.setSpacing(8)
        lay.addStretch()
        w._lay = lay
        area.setWidget(w)
        return area

    @staticmethod
    def _svuota(lay) -> None:
        while lay.count():
            item = lay.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

    def _scheda(self, testo: str, striscia: str, date: str = "",
                spenta: bool = False) -> QFrame:
        """Scheda scura con striscia colorata a sinistra."""
        f = QFrame()
        f.setObjectName("scheda")
        h = QHBoxLayout(f)
        h.setContentsMargins(0, 0, 12, 0)
        h.setSpacing(11)
        barra = QFrame()
        barra.setFixedWidth(3)
        barra.setStyleSheet(f"background: {striscia}; border-radius: 1px;")
        h.addWidget(barra)
        v = QVBoxLayout()
        v.setContentsMargins(0, 10, 0, 10)
        v.setSpacing(4)
        t = QLabel(testo)
        t.setObjectName("scheda_testo")
        t.setWordWrap(True)
        # In una QScrollArea il testo lungo deve potersi restringere alla
        # larghezza disponibile, altrimenti il sizeHint puo' tagliare
        # il contenuto sul bordo destro invece di mandarlo a capo.
        t.setMinimumWidth(0)
        t.setSizePolicy(QSizePolicy.Policy.Ignored,
                        QSizePolicy.Policy.Preferred)
        t.setTextFormat(Qt.TextFormat.PlainText)
        if spenta:
            t.setProperty("spenta", "true")
        v.addWidget(t)
        if date:
            d = QLabel(date)
            d.setObjectName("scheda_date")
            d.setWordWrap(True)
            v.addWidget(d)
        h.addLayout(v, 1)
        return f

    def _titolo_gruppo(self, testo: str, colore: str) -> QLabel:
        et = QLabel(testo)
        et.setObjectName("gruppo")
        et.setStyleSheet(f"color: {colore};")
        return et

    def _costruisci_pillole(self) -> None:
        """Le stanze per riga: ISOLA (sola lettura) e EMI (cliccabile)."""
        for chi, etichetta in (("isola", "Isola"), ("emi", "Emi")):
            riga = QHBoxLayout()
            riga.setSpacing(10)
            et = QLabel(etichetta)
            et.setObjectName("chi")
            et.setFixedWidth(40)
            et.setAlignment(Qt.AlignmentFlag.AlignLeft
                            | Qt.AlignmentFlag.AlignTop)
            et.setContentsMargins(0, 3, 0, 0)
            riga.addWidget(et)
            contenitore = QWidget()
            flow = FlowLayout(contenitore, 6, 6)
            for room_id, room_label, _kw in HOUSE_ROOMS:
                p = Pillola(room_label, cliccabile=(chi == "emi"))
                if chi == "emi":     # Isola si muove col motore azioni
                    p.cliccata.connect(
                        lambda r=room_id: self._set_stanza("emi", r))
                self._pillole[chi][room_id] = p
                flow.addWidget(p)
            riga.addWidget(contenitore, 1)
            self._righe_casa.addLayout(riga)

    # ------------------------------------------------------------------
    # chat a fumetti + indicatore + scrittura progressiva
    # ------------------------------------------------------------------
    @staticmethod
    def _aggiorna_testo_fumetto(f: QLabel) -> None:
        """Applica il testo visibile finora al fumetto (con eventuale markup)."""
        if getattr(f, "_usa_html", False):
            f.setText(_html_da_segmenti(getattr(f, "_segmenti_visibili", [])))
        else:
            f.setText(getattr(f, "_testo_visibile", ""))

    def _aggiungi_fumetto(self, testo: str, tu: bool,
                          anima: bool = False) -> Optional[QLabel]:
        if not testo:
            return None
        self._etichetta_vuota.hide()
        f = QLabel()
        f.setObjectName("fumetto_tu" if tu else "fumetto_isola")
        f.setWordWrap(True)
        f.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse)

        # Il markup si risolve QUI, una volta sola: da qui in poi il
        # fumetto non contiene piu' delimitatori, nemmeno durante
        # l'animazione (si rivelano segmenti gia' senza * e __).
        blocchi = _blocchi_markup(testo)
        usa_html = any(tag is not None for b in blocchi for _, tag in b)
        # 0.9.1 — i blocchi contengono gia' i separatori originali:
        # concatenarli con "" ricostruisce il testo di Gemma per intero.
        testo_pieno = "".join(t for b in blocchi for t, _ in b) or testo
        f._testo_pieno = testo_pieno
        f._usa_html = usa_html
        f._segmenti_visibili = []
        f._testo_visibile = ""
        f.setTextFormat(
            Qt.TextFormat.RichText if usa_html else Qt.TextFormat.PlainText)
        if not anima:
            # 0.9.1 — come sopra: nessun "\n\n" artificiale fra blocchi.
            for b in blocchi:
                for pezzo, tag in b:
                    f._segmenti_visibili.append((pezzo, tag))
                    f._testo_visibile += pezzo
            if not f._segmenti_visibili:
                f._segmenti_visibili.append((testo, None))
                f._testo_visibile = testo
            self._aggiorna_testo_fumetto(f)

        riga = QHBoxLayout()
        riga.setContentsMargins(0, 0, 0, 0)
        if tu:
            riga.addStretch()
            riga.addWidget(f)
        else:
            riga.addWidget(f)
            riga.addStretch()
        # inserito prima dell'eventuale indicatore e dello stretch finale
        coda = 2 if self._indicatore is not None else 1
        pos_ins = max(0, self._lay_chat.count() - coda)
        self._lay_chat.insertLayout(pos_ins, riga)
        self._fumetti.append(f)
        self._dimensiona_fumetto(f)      # ora eredita il QSS della finestra
        self._scorri_in_fondo()
        return f

    def _dimensiona_fumetto(self, f: QLabel) -> None:
        """Larghezza = testo pieno su una riga, al massimo il 72% della chat.
        Altezza = testo visibile finora, cresce man mano che si scrive."""
        f.ensurePolished()               # metrica con il font del QSS
        testo_largo = getattr(f, "_testo_pieno", None) or f.text() or " "
        testo_alto = getattr(f, "_testo_visibile", None)
        if testo_alto is None:
            testo_alto = f.text()
        righe = (testo_largo or " ").split("\n")
        metrica = f.fontMetrics()
        ideale = max(metrica.horizontalAdvance(r) for r in righe) + 28 + 6
        largo = max(60, min(ideale, self._larghezza_fumetto()))
        f.setFixedWidth(largo)
        testo = metrica.boundingRect(
            QRect(0, 0, max(20, largo - 28 - 6), 100000),
            int(Qt.TextFlag.TextWordWrap), testo_alto or " ")
        f.setFixedHeight(testo.height() + 20 + 4)   # padding 10+10

    def _larghezza_fumetto(self) -> int:
        return max(120, int(self.area_chat.viewport().width()
                            * FUMETTO_LARGHEZZA))

    def _scorri_in_fondo(self, _min: int = 0,
                         massimo: Optional[int] = None) -> None:
        barra = self.area_chat.verticalScrollBar()
        barra.setValue(barra.maximum() if massimo is None else massimo)

    def eventFilter(self, oggetto, evento) -> bool:  # noqa: N802 (Qt)
        if (oggetto is self.area_chat.viewport()
                and evento.type() == QEvent.Type.Resize):
            for f in self._fumetti:
                self._dimensiona_fumetto(f)
        return super().eventFilter(oggetto, evento)

    # ---------- indicatore "Isola sta scrivendo" ----------
    def _mostra_indicatore(self) -> None:
        if self._indicatore is not None:
            return
        self._etichetta_vuota.hide()
        ind = QLabel("Isola sta scrivendo")
        ind.setObjectName("nota_card")
        ind.passo = 0
        self._lay_chat.insertWidget(max(0, self._lay_chat.count() - 1), ind)
        self._indicatore = ind
        self._anima_indicatore()
        self._scorri_in_fondo()

    def _anima_indicatore(self) -> None:
        ind = self._indicatore
        if ind is None or self._chiuso or self.ctrl._chiuso.is_set():
            return
        ind.passo = (getattr(ind, "passo", 0) + 1) % 4
        ind.setText("Isola sta scrivendo" + " ·" * ind.passo)
        self.after(400, self._anima_indicatore)

    def _togli_indicatore(self) -> None:
        if self._indicatore is not None:
            try:
                self._lay_chat.removeWidget(self._indicatore)
                self._indicatore.deleteLater()
            except Exception:  # noqa: BLE001
                pass
            self._indicatore = None

    # ---------- animazione delle risposte in chat ----------
    def _prossima_risposta(self) -> None:
        if self._chiuso or self.ctrl._chiuso.is_set():
            self._chat_animando = False
            return
        if not self._coda_chat:
            self._chat_animando = False
            return
        self._chat_animando = True
        testo = self._coda_chat.pop(0)
        # stessi blocchi segmentati del fumetto: l'animazione rivela
        # pezzi senza delimitatori, mai la stringa grezza
        blocchi = _blocchi_markup(testo)
        if not blocchi:
            self._prossima_risposta()
            return
        fumetto = self._aggiungi_fumetto(testo, tu=False, anima=True)
        if fumetto is None:
            self._chat_animando = False
            return
        self._scrivi_fumetto(fumetto, blocchi, 0, 0)

    def _scrivi_fumetto(self, fumetto: QLabel, blocchi: list,
                        indice: int, pos: int) -> None:
        if self._chiuso or self.ctrl._chiuso.is_set():
            self._chat_animando = False
            return
        if indice >= len(blocchi):
            self.after(ANIM_PAUSA_MS, self._prossima_risposta)
            return
        segmenti = blocchi[indice]
        totale = LUNGHEZZA(segmenti)
        fine = min(totale, pos + ANIM_PASSO)
        try:
            # 0.9.1 — NESSUN separatore artificiale fra blocchi: i paragrafi
            # e gli a capo originali viaggiano dentro i blocchi (vedi
            # _blocchi_markup), quindi qui si scrive solo il testo.
            for pezzo, tag in _fetta_segmenti(segmenti, pos, fine):
                fumetto._segmenti_visibili.append((pezzo, tag))
                fumetto._testo_visibile += pezzo
            self._aggiorna_testo_fumetto(fumetto)
            prima = fumetto.height()
            self._dimensiona_fumetto(fumetto)
            if fumetto.height() != prima:
                self._scorri_in_fondo()
        except Exception:  # noqa: BLE001 — fumetto distrutto, finestra chiusa
            self._chat_animando = False
            return
        if fine >= totale:
            self.after(ANIM_PAUSA_MS,
                       lambda: self._scrivi_fumetto(fumetto, blocchi,
                                                    indice + 1, 0))
        else:
            self.after(ANIM_VEL_MS,
                       lambda: self._scrivi_fumetto(fumetto, blocchi,
                                                    indice, fine))

    # ------------------------------------------------------------------
    # posizione (regole identiche a isola_ui: nessun default)
    # ------------------------------------------------------------------
    def _set_stanza(self, chi: str, room_id: str) -> None:
        """Click su EMI: dichiara la posizione, con le regole FASE 2/3.

        `room_id` e' l'ID della stanza (chiave di HOUSE_ROOMS). Nel file
        di posizione va l'ETICHETTA CANONICA (HOUSE_ROOM_NAMES): per
        "camera" e "giardino" i due valori differiscono, e senza la
        conversione il file finirebbe con un nome non valido.
        """
        etichetta = HOUSE_ROOM_NAMES.get(room_id, "")
        if not etichetta:
            return                      # id sconosciuto: nessuna scrittura
        try:
            uploads = Path(self.ctrl.cognizione.uploads_dir)
            precedente_emi = ""
            if str(chi or "").strip().lower() == "emi":
                from isola_posizioni import leggi_presenza
                precedente_emi = leggi_presenza(uploads).emi or ""
            scrivi_posizione(uploads, chi, etichetta)
            if str(chi or "").strip().lower() == "emi":
                from isola_posizioni import registra_spostamento_emi
                registra_spostamento_emi(precedente_emi, etichetta)
        except Exception:  # noqa: BLE001
            return
        self._aggiorna_pannelli(forza=True)

    def _invia(self) -> None:
        testo = self.campo.text().strip()
        if not testo:
            return
        self.campo.clear()
        self._aggiungi_fumetto(testo, tu=True)
        self._mostra_indicatore()
        self.ctrl.invia_in_thread(testo)

    # ------------------------------------------------------------------
    # ANIMAZIONE DEL PENSIERO (SEZ-03) — frase per frase + pausa_lettura
    # ------------------------------------------------------------------
    def _inserisci_testo_pensiero(self, pezzo: str,
                                  tag: Optional[str] = None) -> None:
        if not pezzo:
            return
        cur = self.area_pensieri.textCursor()
        cur.movePosition(QTextCursor.MoveOperation.End)
        fmt = QTextCharFormat()
        fmt.setForeground(QColor(self._anim_colore))
        if tag in ("mB", "mBI"):
            fmt.setFontWeight(QFont.Weight.Bold)
        if tag in ("mI", "mBI"):
            fmt.setFontItalic(True)
        cur.insertText(pezzo, fmt)
        self.area_pensieri.setTextCursor(cur)

    def _inserisci_intervallo_pensiero(self, segmenti: list,
                                       pos: int, fine: int) -> None:
        for pezzo, tag in _fetta_segmenti(segmenti, pos, fine):
            self._inserisci_testo_pensiero(pezzo, tag)

    def _aggiungi_pensiero(
        self, emozione: str, colore: str, testo: str,
        categoria: str = "", provenienza: Any = None,
    ) -> None:
        """Accoda il pensiero spezzato in frasi (come in isola_ui).

        SOLO IL PENSIERO PRESENTE: eventuali pendenti vengono scartati
        dalla finestra cosi' non si accumula una coda storica.
        """
        blocchi = [SEGMENTI(f) for f in SPEZZA_FRASI(testo or "")]
        if not blocchi:
            return
        ora = datetime.now().strftime("%H:%M")
        intestazione = (ora, emozione)
        self._coda_mostra.clear()
        self._coda_mostra.append(
            (intestazione, blocchi, colore or QT_TESTO, provenienza))
        self._ultima_categoria = categoria or ""
        if not self._animando and not self._attesa_pensiero:
            self._prossimo_pensiero()

    def _prossimo_pensiero(self) -> None:
        """Preleva il pensiero dalla coda e ne avvia la rivelazione."""
        self._attesa_pensiero = False
        if self._chiuso or self.ctrl._chiuso.is_set():
            self._animando = False
            return
        if not self._coda_mostra:
            self._animando = False
            # Nessun pensiero presente: non mostrare i metadati
            # dell'ultimo record storico come se fossero ancora attivi.
            self._assini = {}
            self._ultima_categoria = ""
            self._provenienza_mostrata = None
            self._aggiorna_pannelli()      # azzera assi, modalita' e provenienza
            return
        # COORDINAMENTO: se Isola sta scrivendo in chat (thread), se la
        # chat e' attiva o se una risposta sta ancora scorrendo nel
        # fumetto (_chat_animando), il pensiero attende in coda senza
        # andare perduto.
        if (self.ctrl.sta_scrivendo
                or self.ctrl.cognizione.chat_attiva
                or self._chat_animando):
            self._attesa_pensiero = True
            self.after(ATTESA_SCRITTURA_MS, self._prossimo_pensiero)
            return
        self._animando = True
        (ora, emozione), blocchi, colore, provenienza = (
            self._coda_mostra.pop(0))
        self._provenienza_mostrata = provenienza
        categoria = getattr(self, "_ultima_categoria", "")
        self._assini = {
            "emozione": emozione or "",
            "categoria": categoria or "",
            "colore": colore or QT_TESTO,
        }
        try:
            # SEZ-03 senza cronologia: il pensiero precedente sparisce
            # e resta solo quello presente.
            self.area_pensieri.clear()
            cur = self.area_pensieri.textCursor()
            fmt_ora = QTextCharFormat()
            fmt_ora.setFontFamilies(FONT_MONO)
            fmt_ora.setForeground(QColor(QT_OFF))
            cur.insertText(f"{ora}   ", fmt_ora)
            if MOSTRA_TONALITA_PENSIERI and emozione:
                tono = QTextCharFormat()
                tono.setForeground(QColor(colore or QT_MUTED))
                tono.setFontWeight(QFont.Weight.DemiBold)
                cur.insertText(f"{emozione} · ", tono)
            self.area_pensieri.setTextCursor(cur)
            self._anim_colore = QT_TESTO
            self._aggiorna_assi(emozione, categoria, colore)
            self._aggiorna_provenienza()
            self._imposta_spia()
        except Exception:  # noqa: BLE001
            self._animando = False
            return
        self.after(ANIM_PAUSA_MS,
                   lambda: self._rivela_blocco(blocchi, 0, 0))

    def _rivela_blocco(self, blocchi: list, indice: int, pos: int) -> None:
        if self._chiuso or self.ctrl._chiuso.is_set():
            self._animando = False
            return
        # COORDINAMENTO: se inizia una chat durante il pensiero, ci si
        # ferma DOVE SI E' (blocchi, indice, pos invariati) e si
        # riprende appena la chat ha finito davvero. Nessun testo perso.
        if (self.ctrl.sta_scrivendo
                or self.ctrl.cognizione.chat_attiva
                or self._chat_animando):
            self.after(ATTESA_SCRITTURA_MS,
                       lambda: self._rivela_blocco(blocchi, indice, pos))
            return
        if indice >= len(blocchi):
            try:
                self.area_pensieri.moveCursor(QTextCursor.MoveOperation.End)
            except Exception:  # noqa: BLE001
                pass
            self.after(ANIM_PAUSA_MS, self._prossimo_pensiero)
            return

        segmenti = blocchi[indice]
        totale = LUNGHEZZA(segmenti)
        fine = min(totale, pos + ANIM_PASSO)
        try:
            self._inserisci_intervallo_pensiero(segmenti, pos, fine)
        except Exception:  # noqa: BLE001
            self._animando = False
            return

        if fine >= totale:
            try:
                self._inserisci_testo_pensiero("\n", None)
            except Exception:  # noqa: BLE001
                self._animando = False
                return
            # Frase completata: resta visibile e leggibile a colore
            # pieno per pausa_lettura(totale), poi la frase successiva
            # viene aggiunta sotto con lo stesso effetto macchina da scrivere.
            self.after(
                PAUSA_LETTURA(totale),
                lambda: self._rivela_blocco(blocchi, indice + 1, 0))
        else:
            self.after(ANIM_VEL_MS,
                       lambda: self._rivela_blocco(blocchi, indice, fine))

    def _tick(self) -> None:
        try:
            self.ctrl.tick()
            for pacco in self.ctrl.svuota_pensieri():
                try:
                    emozione, colore, testo, categoria, provenienza = pacco
                except (TypeError, ValueError):
                    continue
                self._cb_pensiero(emozione, colore, testo, categoria,
                                  provenienza)
            # se il thread di invio e' terminato senza risposta, toglie
            # l'indicatore "Isola sta scrivendo"
            invio = getattr(self.ctrl, "_thread_invio", None)
            if (self._indicatore is not None
                    and not (invio and invio.is_alive())
                    and not self._chat_animando):
                self._togli_indicatore()
        except Exception:  # noqa: BLE001 — il ciclo della finestra vive
            pass
        self._tick_n += 1
        if self._tick_n % TICK_PANNELLI == 0:
            self._aggiorna_pannelli()

    # ------------------------------------------------------------------
    # pannelli: stessi dati e stesse regole della versione CTk
    # ------------------------------------------------------------------
    def _aggiorna_pannelli(self, forza: bool = False) -> None:
        for passo in (self._aggiorna_stato, self._aggiorna_assi,
                      self._aggiorna_provenienza,
                      self._aggiorna_azione, self._aggiorna_casa,
                      self._aggiorna_intuizioni, self._aggiorna_desideri,
                      self._aggiorna_memoria):
            try:
                passo()
            except Exception:  # noqa: BLE001 — un pannello non blocca gli altri
                pass

    def _imposta_spia(self) -> None:
        """Pallino dell'header: pensando / in chat / in ascolto."""
        try:
            s = self.ctrl.stato()
        except Exception:  # noqa: BLE001
            s = {}
        if s.get("pensiero_in_corso"):
            colore, testo = QT_ACCENTO, "pensando"
        elif s.get("chat_attiva"):
            colore, testo = QT_ON, "in chat"
        else:
            colore, testo = QT_VERDE, "in ascolto"
        self.spia.setStyleSheet(f"color: {colore}; font-size: 12px;")
        self.etichetta_versione.setText(testo)

    def _aggiorna_stato(self) -> None:
        try:
            s = self.ctrl.stato()
        except Exception:  # noqa: BLE001
            return
        parti = []
        if s.get("chat_attiva"):
            parti.append("chat attiva")
        if s.get("pensiero_in_corso"):
            parti.append("pensiero in corso")
        parti.append(f"in coda {s.get('in_coda', 0)}")
        if s.get("proiezione_attiva"):
            parti.append("proiezione attiva")
        self.etichetta_stato.setText("  ·  ".join(parti) or "—")
        self._imposta_spia()
        # SEZ-02: la modalita' appartiene al solo pensiero visualizzato.
        # Non recuperare la modalita' dell'ultimo record quando Isola e' a riposo.
        if self._animando:
            try:
                modalita = self.ctrl.ultima_modalita()
            except Exception:  # noqa: BLE001
                modalita = ""
        else:
            modalita = ""
        self.etichetta_modalita.setText(modalita or "—")

    def _aggiorna_provenienza(self) -> None:
        prov = self._provenienza_mostrata
        for chiave in CHIAVI_PROVENIENZA:
            pillola = self._dot.get(chiave)
            if pillola is None:
                continue
            valore = str((prov or {}).get(chiave, "off")) if isinstance(
                prov, dict) else "off"
            pillola.imposta(valore if valore in ("on", "warn") else "off")

    # ------------------------------------------------------------------
    # SEZ-07 TAB AZIONE (richieste di Emi + attivita' autonome di Isola)
    # ------------------------------------------------------------------
    def _aggiorna_azione(self, forza: bool = False) -> None:
        """Aggiorna il TAB AZIONE (SEZ-07) e le etichette di stato.

        Legge in sola lettura da self.ctrl.azioni (current_view + episode)
        senza duplicare il motore delle azioni ne' alterarne la logica.
        Mostra sia le azioni richieste da Emi sia le attivita' autonome
        di Isola, con obiettivo, stato e l'elenco completo dei passaggi.
        """
        azioni = getattr(self.ctrl, "azioni", None)
        lay = (self.lista_azione.widget()._lay
               if getattr(self, "lista_azione", None) is not None else None)
        if azioni is None:
            self.etichetta_azione_stato.setText("modulo assente")
            self.etichetta_azione.setText("Nessuna azione fisica in corso.")
            if lay is not None and (forza or getattr(self, "_firma_azione", None) != ("assente",)):
                self._firma_azione = ("assente",)
                self._svuota(lay)
                lay.addWidget(self._titolo_gruppo("STATO ATTIVITÀ", QT_OFF))
                lay.addWidget(self._riga_memoria(
                    "Modulo azioni non collegato",
                    "Nessuna azione fisica in corso.",
                    "modulo assente", QT_OFF))
                lay.addStretch()
            return
        try:
            vista = azioni.current_view()
        except Exception:  # noqa: BLE001
            self.etichetta_azione_stato.setText("errore")
            if lay is not None and (forza or getattr(self, "_firma_azione", None) != ("errore",)):
                self._firma_azione = ("errore",)
                self._svuota(lay)
                lay.addWidget(self._titolo_gruppo("STATO ATTIVITÀ", QT_WARN))
                lay.addWidget(self._riga_memoria(
                    "Errore di lettura",
                    "impossibile interrogare il motore delle azioni",
                    "errore", QT_WARN))
                lay.addStretch()
            return

        stato = str(vista.get("status") or "NESSUNA_AZIONE")
        display_raw = str(vista.get("display")
                          or "Nessuna azione fisica in corso.")
        corrente = int(vista.get("progress_current") or 0)
        totale = int(vista.get("progress_total") or 0)
        display = (f"[{corrente}/{totale}]  {display_raw}"
                   if totale else display_raw)
        stato_leggibile = stato.replace("_", " ").lower()
        self.etichetta_azione_stato.setText(stato_leggibile)
        self.etichetta_azione.setText(display)

        if lay is None:
            return

        episodio = getattr(azioni, "episode", None)
        episodio = episodio if isinstance(episodio, dict) else {}
        piano = list(episodio.get("plan") or [])
        completati_progressivi = list(episodio.get("completed_steps") or [])
        progressivo = bool(vista.get("staged") or episodio.get("staged"))
        fase_numero = int(vista.get("phase_number") or episodio.get("phase_number") or 0)
        obiettivo_fase = str(vista.get("phase_goal") or episodio.get("phase_goal") or "").strip()
        requester = str(episodio.get("requester") or "emi").strip().lower()

        # RIORGANIZZAZIONE AFK (0.9.0) — blocco compatto che SOSTITUISCE
        # la decisione precedente: nessun accumulo di passi o cronologie.
        # Le azioni richieste da Emi non entrano in questo ramo e
        # mantengono la vista attuale.
        afk = getattr(self.ctrl, "afk", None)
        episodio_afk = str(episodio.get("type") or "") == "AFK"
        if isinstance(afk, dict) and (episodio_afk or not episodio):
            decisione = ("attività condivisa"
                         if str(afk.get("decisione")) == "condivisa"
                         else "tempo libero")
            attivita_afk = str(afk.get("attivita") or "nessuna attività")
            frase_afk = str(afk.get("frase") or "").strip()
            stato_afk = str(afk.get("stato") or stato_leggibile)
            self.etichetta_azione_stato.setText(stato_afk)
            self.etichetta_azione.setText(frase_afk or attivita_afk)
            if lay is None:
                return
            firma_afk = ("afk", decisione, attivita_afk, frase_afk, stato_afk)
            if forza or getattr(self, "_firma_azione", None) != firma_afk:
                self._firma_azione = firma_afk
                self._svuota(lay)
                lay.addWidget(self._titolo_gruppo(
                    "DECISIONE AUTONOMA (AFK)", QT_ON))
                lay.addWidget(self._riga_memoria(
                    "Decisione", decisione, stato_afk, QT_OFF))
                lay.addWidget(self._riga_memoria(
                    "Attività scelta", attivita_afk,
                    str(afk.get("quando") or ""), QT_OFF))
                lay.addWidget(self._riga_memoria(
                    "Isola", frase_afk or "—", "", QT_ACCENTO))
                lay.addStretch()
            return

        # TAB AZIONI a decisione singola: mostra soltanto l'attività
        # scelta da Gemma. I passi restano nel motore per l'esecuzione,
        # ma non diventano una cronologia o una lista di fasi nella UI.
        obiettivo = str(vista.get("goal") or episodio.get("goal") or "").strip()
        frase = str(episodio.get("frase") or "").strip()
        if stato in ("COMPLETATO", "ANNULLATO"):
            frase = str(episodio.get("final_display") or frase or obiettivo).strip()
        if not frase:
            frase = obiettivo or display_raw
        autonoma = requester != "emi"
        origine = "Iniziativa autonoma di Isola" if autonoma else "Richiesta di Emi"
        self.etichetta_azione.setText(frase)
        firma_unica = (
            "decisione_unica", vista.get("episode_id"), stato,
            obiettivo, frase, origine,
        )
        if not forza and getattr(self, "_firma_azione", None) == firma_unica:
            return
        self._firma_azione = firma_unica
        self._svuota(lay)
        if stato == "IN_CORSO":
            col_stato = QT_ACCENTO
        elif stato == "IN_ATTESA_DI_EMI":
            col_stato = QT_WARN
        elif stato == "COMPLETATO":
            col_stato = QT_VERDE
        elif stato == "ANNULLATO":
            col_stato = QT_OFF
        else:
            col_stato = QT_OFF
        lay.addWidget(self._titolo_gruppo("ATTIVITÀ", col_stato))
        if stato == "NESSUNA_AZIONE" and not obiettivo:
            lay.addWidget(self._scheda(
                "Nessuna attività fisica in corso.", QT_OFF,
                "In attesa di Emi o di una decisione autonoma di Isola.",
                spenta=True))
        else:
            lay.addWidget(self._riga_memoria(
                obiettivo or origine, origine, stato_leggibile, col_stato))
            lay.addWidget(self._scheda(
                frase, col_stato,
                "Decisione di Isola" if autonoma else "Attività scelta da Isola"))
        lay.addStretch()
        return

        richiesta = str(episodio.get("richiesta") or "").strip()
        obiettivo = str(vista.get("goal") or episodio.get("goal") or "").strip()
        idx_corr = int(episodio.get("current_index") or 0)
        step_started = bool(episodio.get("step_started"))

        firma = (
            stato, vista.get("episode_id"), obiettivo, display_raw,
            corrente, totale, requester, richiesta, idx_corr, step_started,
            progressivo, fase_numero,
            tuple(str((p or {}).get("display") or (p or {}).get("testo") or "")
                  for p in completati_progressivi + piano if isinstance(p, dict)),
        )
        if not forza and getattr(self, "_firma_azione", None) == firma:
            return
        self._firma_azione = firma
        self._svuota(lay)

        if stato == "IN_CORSO":
            col_stato = QT_ACCENTO
        elif stato in ("IN_ATTESA_DI_EMI", "IN_ATTESA_DI_DECISIONE"):
            col_stato = QT_WARN
        elif stato == "COMPLETATO":
            col_stato = QT_VERDE
        else:
            col_stato = QT_OFF

        lay.addWidget(self._titolo_gruppo(
            f"ATTIVITÀ  ·  {stato.replace('_', ' ')}", col_stato))

        if stato == "NESSUNA_AZIONE" and not piano and not obiettivo:
            lay.addWidget(self._scheda(
                "Nessuna azione fisica in corso.",
                QT_OFF,
                "in attesa di richieste di Emi o iniziative autonome di Isola",
                spenta=True))
            lay.addStretch()
            return

        autonoma = requester != "emi"
        origine_titolo = ("Iniziativa autonoma di Isola"
                          if autonoma else "Richiesta di Emi")
        if richiesta and not autonoma:
            desc_origine = f"{origine_titolo} — «{richiesta}»"
        else:
            desc_origine = origine_titolo
        if progressivo:
            completati_visibili = len(completati_progressivi) + idx_corr
            valore_prog = (
                f"{completati_visibili} passaggi completati"
                + (f" · fase {fase_numero}" if fase_numero else " · in attesa della prima fase")
            )
        else:
            valore_prog = f"{corrente}/{totale}" if totale else stato_leggibile
        lay.addWidget(self._riga_memoria(
            obiettivo or origine_titolo,
            desc_origine,
            valore_prog,
            col_stato))

        # Scheda dell'azione / passo attuale
        lay.addWidget(self._scheda(
            display,
            col_stato,
            f"stato: {stato_leggibile}"))

        # In modalità progressiva mostriamo soltanto ciò che è stato
        # completato e la fase appena decisa. Le fasi future non esistono
        # ancora e quindi non vengono anticipate nell'interfaccia.
        if progressivo:
            if completati_progressivi or piano:
                lay.addSpacing(6)
                # 0.9.2 — niente intestazione tecnica "PASSAGGI
                # REGISTRATI": i passaggi completati si presentano da soli
                # con il loro testo e i loro dettagli.
                for i, p in enumerate(completati_progressivi, start=1):
                    if not isinstance(p, dict):
                        continue
                    testo_p = str(p.get("display") or p.get("testo") or "").strip()
                    meta = p.get("meta")
                    meta = meta if isinstance(meta, dict) else {}
                    dettagli = [
                        str(meta.get("intent") or "").strip(),
                        (f"→ {meta.get('luogo')}" if meta.get("intent") == "muovi"
                         and meta.get("luogo") else str(meta.get("luogo") or "").strip()),
                        str(meta.get("oggetto") or "").strip(),
                        "completato",
                    ]
                    dettagli = [x for x in dettagli if x]
                    lay.addWidget(self._scheda(
                        f"✓  {i}. {testo_p or f'Passo {i}'}",
                        QT_VERDE, "  ·  ".join(dettagli)))
            if piano:
                lay.addSpacing(6)
                titolo_fase = f"FASE {fase_numero}  ·  {len(piano)} passaggi decisi"
                if obiettivo_fase:
                    titolo_fase += f"  ·  {obiettivo_fase}"
                lay.addWidget(self._titolo_gruppo(titolo_fase, QT_MUTED))
                in_attesa_emi = stato == "IN_ATTESA_DI_EMI"
                for i, p in enumerate(piano, start=1):
                    if not isinstance(p, dict):
                        continue
                    testo_p = str(p.get("display") or p.get("testo") or "").strip()
                    meta = p.get("meta")
                    meta = meta if isinstance(meta, dict) else {}
                    dettagli = [
                        str(meta.get("intent") or "").strip(),
                        (f"→ {meta.get('luogo')}" if meta.get("intent") == "muovi"
                         and meta.get("luogo") else str(meta.get("luogo") or "").strip()),
                        str(meta.get("oggetto") or "").strip(),
                        "in attesa di Emi" if in_attesa_emi else (
                            "completato" if i <= idx_corr else
                            "in corso" if i == idx_corr + 1 else "in questa fase"),
                    ]
                    dettagli = [x for x in dettagli if x]
                    completato = i <= idx_corr
                    lay.addWidget(self._scheda(
                        f"{'✓' if completato else '▶' if i == idx_corr + 1 else '·'}  "
                        f"{testo_p or f'Passo {i}'}",
                        QT_VERDE if completato else (
                            QT_WARN if in_attesa_emi else
                            QT_ACCENTO if i == idx_corr + 1 else QT_BORDO),
                        "  ·  ".join(dettagli),
                        spenta=not completato and i != idx_corr + 1))
            elif stato == "IN_ATTESA_DI_DECISIONE":
                lay.addWidget(self._scheda(
                    "Fase conclusa. Isola deve decidere come proseguire.",
                    QT_WARN,
                    "Nessun passaggio futuro è stato ancora pianificato."))
        elif piano:
            lay.addSpacing(6)
            lay.addWidget(self._titolo_gruppo(
                f"PASSAGGI  ·  {corrente}/{len(piano)}", QT_MUTED))
            in_attesa_emi = stato == "IN_ATTESA_DI_EMI"
            concluso = stato == "COMPLETATO"
            annullato = stato == "ANNULLATO"
            for i, p in enumerate(piano, start=1):
                if not isinstance(p, dict):
                    continue
                testo_p = str(p.get("display")
                              or p.get("testo") or "").strip() or f"Passo {i}"
                meta = p.get("meta")
                meta = meta if isinstance(meta, dict) else {}
                intent = str(meta.get("intent") or "").strip()
                luogo = str(meta.get("luogo") or "").strip()
                oggetto = str(meta.get("oggetto") or "").strip()

                if concluso or i <= idx_corr:
                    simbolo = "✓"
                    et_passo = "completato"
                    col_p = QT_VERDE
                    spento = False
                elif not annullato and i == idx_corr + 1:
                    simbolo = "⏸" if in_attesa_emi else "▶"
                    et_passo = ("in attesa di Emi"
                                if in_attesa_emi else "in corso")
                    col_p = QT_WARN if in_attesa_emi else QT_ACCENTO
                    spento = False
                else:
                    simbolo = "·"
                    et_passo = "annullato" if annullato else "in coda"
                    col_p = QT_BORDO
                    spento = True

                dettagli = []
                if intent:
                    dettagli.append(intent)
                if luogo:
                    dettagli.append(f"→ {luogo}" if intent == "muovi" else luogo)
                if oggetto:
                    dettagli.append(oggetto)
                dettagli.append(et_passo)
                lay.addWidget(self._scheda(
                    f"{simbolo}  {i}. {testo_p}",
                    col_p,
                    "  ·  ".join(dettagli),
                    spenta=spento))

        lay.addStretch()

    def _aggiorna_casa(self) -> None:
        try:
            from isola_posizioni import leggi_presenza
            p = leggi_presenza(self.ctrl.cognizione.uploads_dir)
        except Exception:  # noqa: BLE001
            return
        # nessuna posizione ignota evidenziata (regola FASE 7)
        id_per_label = {str(v).lower(): k for k, v in HOUSE_ROOM_NAMES.items()}
        for chi, valore in (("isola", p.isola), ("emi", p.emi)):
            id_stanza = id_per_label.get(str(valore or "").strip().lower())
            for room_id, pillola in self._pillole.get(chi, {}).items():
                attivo = id_stanza is not None and room_id == id_stanza
                pillola.imposta("casa" if attivo else "off")

    # ------------------------------------------------------------------
    # SEZ-08 INTUIZIONI — stesse regole della CTk
    # ------------------------------------------------------------------
    def _aggiorna_intuizioni(self, forza: bool = False) -> None:
        """Stati REALI AVAILABLE / RESTING / ARCHIVED, nessun invento.

        Il testo mostrato e' la SINTESI in cache (FASE5): se manca si usa
        l'originale COMPLETO, mai tagliato. Le archiviate restano chiuse
        finche' non si clicca sul titolo.
        """
        try:
            records = self.ctrl.intuizioni()
        except Exception:  # noqa: BLE001
            return
        lay = self.lista_intuizioni.widget()._lay
        self._svuota(lay)

        gruppi: dict[str, list] = {s: [] for s in STATI_INTUIZIONE}
        for r in reversed(records):            # la piu' recente in alto
            stato = str(r.get("status") or "AVAILABLE")
            gruppi.setdefault(stato, []).append(r)
        if not any(gruppi.values()):
            vuoto = QLabel("(nessuna intuizione)")
            vuoto.setObjectName("nota_lista")
            lay.addWidget(vuoto)
            lay.addStretch()
            return

        rimaste = MAX_SCHEDE_INTUIZIONI
        primo = True
        for stato, voci in gruppi.items():
            if not voci:
                continue
            colore, titolo = STILE_STATO_QT.get(stato, (QT_MUTED, stato))
            archiviate = stato == "ARCHIVED"
            testo_titolo = f"{titolo}  ·  {len(voci)}"
            if archiviate:
                testo_titolo += "   ▾" if self._mostra_archiviate else "   ▸"
            if not primo:
                lay.addSpacing(8)
            primo = False
            et = self._titolo_gruppo(testo_titolo, colore)
            if archiviate:
                et.setCursor(Qt.CursorShape.PointingHandCursor)
                et.mousePressEvent = self._alterna_archiviate
            lay.addWidget(et)
            if archiviate and not self._mostra_archiviate:
                continue
            for r in voci[:max(0, rimaste)]:
                tid = str(r.get("id") or "")
                originale = " ".join(
                    str(r.get("intuition_desire") or "").split())
                testo = SINTESI_INTUIZIONE(tid, originale) or originale
                lay.addWidget(self._scheda(testo or "(senza testo)", colore,
                                           spenta=archiviate))
                rimaste -= 1
        lay.addStretch()

    def _alterna_archiviate(self, _event=None) -> None:
        """Clic sul titolo ARCHIVIATE: apre/chiude il gruppo (come CTk)."""
        self._mostra_archiviate = not self._mostra_archiviate
        self._aggiorna_intuizioni(forza=True)

    # ------------------------------------------------------------------
    # SEZ-09 DESIDERI — stesse regole della CTk
    # ------------------------------------------------------------------
    def _aggiorna_desideri(self) -> None:
        """Sintesi, esclusioni, dedup, date, contatori — come la CTk.

        Finche' la sintesi non c'e' la riga e' in ATTESA (o esclusa): non
        viene attribuito ad Isola un desiderio non verificato.
        """
        try:
            records = self.ctrl.desideri()
        except Exception:  # noqa: BLE001
            return
        lay = self.lista_desideri.widget()._lay
        self._svuota(lay)

        in_attesa = 0
        esclusi = 0
        accodati: list = []
        visti: set = set()
        voci: list = []
        for r in reversed(records):
            tid = str(r.get("id") or "")
            fonte = " ".join(str(r.get("intuition_desire") or "").split())
            try:
                sintesi = self.ctrl.sintesi_di(tid) if tid else ""
            except Exception:  # noqa: BLE001
                sintesi = ""
            if not sintesi and tid:
                try:
                    if self.ctrl.desiderio_escluso(tid):
                        esclusi += 1
                        continue
                except Exception:  # noqa: BLE001
                    pass
                if fonte:
                    accodati.append((tid, fonte))
                in_attesa += 1
                continue
            if not sintesi:
                in_attesa += 1
                continue
            chiave = sintesi.casefold()
            if chiave in visti:                # dedup, come la CTk
                continue
            visti.add(chiave)
            date = [
                (ICONA_NASCITA, f"nata {DATA_LEGGIBILE(r.get('timestamp'))}"),
                (ICONA_AGGIORNATA,
                 "aggiornata " + DATA_LEGGIBILE(
                     r.get("updated_at") or r.get("last_used_at"))),
            ]
            if r.get("voiced_at"):
                date.append((ICONA_DETTA,
                             f"detta {DATA_LEGGIBILE(r.get('voiced_at'))}"))
            voci.append((sintesi, date))
        if accodati:
            try:
                self.ctrl.chiedi_sintesi(accodati)   # in background, non blocca
            except Exception:  # noqa: BLE001
                pass

        if not voci and not in_attesa and not esclusi:
            nessuno = QLabel("(nessun desiderio aperto)")
            nessuno.setObjectName("nota_lista")
            lay.addWidget(nessuno)
            lay.addStretch()
            return

        if voci:
            lay.addWidget(self._titolo_gruppo(
                f"APERTI  ·  {len(voci)}", QT_ACCENTO))
        for testo, date in voci[:SINTESI_RIGHE]:
            riga_date = "   ".join(f"{ic} {txt}" for ic, txt in date)
            lay.addWidget(self._scheda(testo, QT_ACCENTO, riga_date))
        if in_attesa or esclusi:
            parti = []
            if in_attesa:
                parti.append(f"sintesi in elaborazione ({in_attesa})")
            if esclusi:
                parti.append(f"esclusi dal modello ({esclusi})")
            nota = QLabel("  ·  ".join(parti))
            nota.setObjectName("nota_lista")
            nota.setWordWrap(True)
            lay.addWidget(nota)
        lay.addStretch()

    # ------------------------------------------------------------------
    # SEZ-10 MEMORIA
    # ------------------------------------------------------------------
    def _riga_memoria(self, nome: str, descrizione: str, valore: Any,
                      striscia: str = QT_BORDO) -> QFrame:
        """Una riga del pannello MEMORIA: nome, descrizione, conteggio.

        Nessun dizionario Python a schermo: solo testo leggibile e un
        numero a destra, nello stile gia' usato dalle schede.
        """
        f = QFrame()
        f.setObjectName("scheda")
        h = QHBoxLayout(f)
        h.setContentsMargins(0, 0, 12, 0)
        h.setSpacing(10)
        banda = QFrame()
        banda.setFixedWidth(3)
        banda.setStyleSheet(f"background: {striscia}; border-radius: 2px;")
        h.addWidget(banda)
        colonna = QVBoxLayout()
        colonna.setSpacing(1)
        et = QLabel(str(nome))
        et.setObjectName("scheda_testo")
        et.setWordWrap(True)
        et.setMinimumWidth(0)
        et.setSizePolicy(QSizePolicy.Policy.Ignored,
                         QSizePolicy.Policy.Preferred)
        colonna.addWidget(et)
        if descrizione:
            ds = QLabel(str(descrizione))
            ds.setObjectName("scheda_date")
            ds.setWordWrap(True)
            ds.setMinimumWidth(0)
            ds.setSizePolicy(QSizePolicy.Policy.Ignored,
                             QSizePolicy.Policy.Preferred)
            colonna.addWidget(ds)
        h.addLayout(colonna, 1)
        num = QLabel(str(valore))
        num.setObjectName("mem_valore")
        num.setAlignment(Qt.AlignmentFlag.AlignRight
                         | Qt.AlignmentFlag.AlignVCenter)
        h.addWidget(num)
        return f

    def _aggiorna_memoria(self) -> None:
        """MEMORIA in gruppi leggibili: nessuna chiave tecnica, nessun
        dizionario a schermo, e gli stati a zero restano visibili.

        I valori vengono TUTTI da statistiche_memoria(): qui si traducono
        soltanto in nomi e descrizioni. Una chiave che il Controllore
        aggiunge e che non ha nome noto viene comunque mostrata, col suo
        nome tecnico — mai nascosta.
        """
        try:
            stats = self.ctrl.statistiche_memoria()
        except Exception:  # noqa: BLE001
            return
        lay = self.lista_memoria.widget()._lay
        self._svuota(lay)
        if not stats:
            vuoto = QLabel("(nessun dato)")
            vuoto.setObjectName("nota_lista")
            lay.addWidget(vuoto)
            lay.addStretch()
            return

        mostrate = set()
        for titolo, voci in GRUPPI_MEMORIA:
            lay.addWidget(self._titolo_gruppo(titolo, QT_ACCENTO))
            for chiave, nome, descrizione in voci:
                if chiave not in stats:
                    continue          # assente: non si inventa un 0
                mostrate.add(chiave)
                lay.addWidget(self._riga_memoria(nome, descrizione,
                                                 stats.get(chiave)))

        # INTUZIONI PER STATO: tre righe distinte, colore del gruppo
        per_stato = stats.get("per_stato")
        mostrate.add("per_stato")
        if isinstance(per_stato, dict):
            lay.addSpacing(4)
            lay.addWidget(self._titolo_gruppo("INTUZIONI PER STATO",
                                              QT_MUTED))
            visti = set()
            for stato, nome, colore in STATI_MEMORIA:
                visti.add(stato)
                lay.addWidget(self._riga_memoria(
                    nome, "intuizioni in questo stato",
                    per_stato.get(stato, 0), colore))
            # stati presenti nell'archivio ma non previsti: mostrati,
            # non nascosti ne' trasformati in stati inventati
            for stato in sorted(k for k in per_stato if k not in visti):
                lay.addWidget(self._riga_memoria(
                    str(stato), "stato non previsto nell'interfaccia",
                    per_stato.get(stato, 0), QT_OFF))
        elif per_stato is not None:
            # una forma inattesa non finisce in un dizionario a schermo
            lay.addWidget(self._riga_memoria("per_stato",
                                             "valore non riconosciuto",
                                             "—"))

        # chiavi aggiunte dal Controllore dopo questa versione: visibili
        altre = [k for k in stats if k not in mostrate]
        if altre:
            lay.addSpacing(4)
            lay.addWidget(self._titolo_gruppo("ALTRI CONTEGGI", QT_MUTED))
            for k in altre:
                valore = stats.get(k)
                if isinstance(valore, (dict, list, tuple, set)):
                    valore = len(valore)      # mai un contenitore a schermo
                lay.addWidget(self._riga_memoria(
                    str(k).replace("_", " ").capitalize(),
                    "chiave non etichettata", valore))
        lay.addStretch()

# =====================================================================
# AVVIO — stessa chiusura della shell CustomTkinter
# =====================================================================
def spegni_rieppilogo(pezzi: dict, controllore: Any) -> None:
    """Chiusura delle risorse, nella STESSA ordine della shell.

    ponte -> Controllore -> conversazione -> memoria -> gestore LLM.
    Idempotente: la finestra la chiama anche su chiusura anomala.
    """
    for nome, metodo in (("ciclo_ponte", "chiudi"),
                         (None, "chiudi"),
                         ("conversazione", "chiudi"),
                         ("memoria", "chiudi"),
                         ("llm", "stop")):
        oggetto = controllore if nome is None else pezzi.get(nome)
        if oggetto is None:
            continue
        try:
            getattr(oggetto, metodo)()
        except Exception:  # noqa: BLE001 — la chiusura prosegue comunque
            pass


def avvia_applicazione(pezzi: dict, argv: Optional[list] = None) -> int:
    """Apre la finestra Qt SUI PEZZI GIA' COSTRUITI dalla shell.

    Non costruisce nessun servizio: `costruisci()` di
    isola_customtkinter.pyw resta l'UNICO punto di creazione, quindi di
    Controllore, memoria, conversazione, LLM e ponte esiste UNA sola
    istanza. L'entry point di Isola e' isola_customtkinter.pyw.
    """
    argv = list(argv if argv is not None else [sys.argv[0]])
    app = QApplication.instance() or QApplication(argv)
    app.setApplicationName("Isola")
    controllore = pezzi["controllore"]
    finestra = FinestraQt(controllore)      # installa i callback _mostra_*
    finestra.show()

    try:
        controllore.avvia()
    except Exception:  # noqa: BLE001
        pass
    ciclo = pezzi.get("ciclo_ponte")
    if ciclo is not None:
        try:
            ciclo.avvia()
        except Exception:  # noqa: BLE001
            pass

    try:
        # exec() torna quando l'ultima finestra e' chiusa (anche in
        # modo anomalo): da qui in poi si chiude tutto, come la shell.
        codice = app.exec()
    finally:
        try:
            finestra.spegni()               # timer + Controllore
        except Exception:  # noqa: BLE001
            pass
        spegni_rieppilogo(pezzi, controllore)
        print("Isola arrestata.")
    return int(codice or 0)


# Nessuna entrada propria: Isola si avvia con
#     python isola_customtkinter.pyw
# che costruisce i servizi e chiama avvia_applicazione(pezzi).
