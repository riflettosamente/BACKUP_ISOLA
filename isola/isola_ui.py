"""
isola_ui.py — Interfaccia di Isola CustomTkinter (recupero Finestra)
version: 0.26.0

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
import os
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
# FASE 1 — gate di presenza: un solo lettore delle posizioni
from isola_posizioni import avviso_blocco, leggi_presenza
from isola_controllore import (
    ATTESA_RIPOSO_MS, PAUSA_PENSIERO_MS, SINTESI_FILE,
    SINTESI_MAX_TOKEN, SINTESI_PROMPT, SINTESI_TEMPERATURE,
    SINTESI_TENTATIVI, STATI_INTUIZIONE, _leggi_jsonl,
    Controllore,
)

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


TICK_MS = 500
# Ogni quanti tick si aggiornano i pannelli laterali.
TICK_PANNELLI = 6          # ~3 s

# Animazione del pensiero (SEZ-03): rivelazione a blocchi.
ANIMAZIONE_VEL_MS = 16         # ms fra un passo e l'altro
ANIMAZIONE_PASSO = 4           # caratteri rivelati per passo
ANIMAZIONE_PAUSA_MS = 320      # pausa breve (fra un pensiero e l'altro)

# --- RITMO DEL PENSIERO, adattato dal motore originale (isola_pensiero.pyw) ---
# Il vecchio mostrava un blocco alla volta con una dissolvenza a5
# colori. FASE 6: la dissolvenza e' stata RIMOSSA — il testo appare
# carattere per carattere e, a paragrafo finito, resta a colore pieno
# e leggibile finche' non arriva quello nuovo sotto. Qui resta il
# ritmo: pausa di lettura, velocita' e caratteri per passo INVARIATI.
LUNGHEZZA_FRASE = 160            # caratteri massimi per blocco di frasi
PAUSA_FINE_PENSIERO_MS = 1500    # fra la fine di un pensiero e il prossimo
# Quanto si riprova quando Isola sta scrivendo in chat: il pensiero NON
# va avanti, resta dov'e' (nessun testo perdo) e riprende alla fine.
ATTESA_SCRITTURA_MS = 200

SINTESI_RIGHE = 4                              # voci (x2 righe) nel pannello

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

# ---------------- SINTESI DELLE INTUIZIONI (SEZ-08) ------------------
# Estrattiva e deterministica: calcolata UNA volta per intuizione, poi
# in cache. NESSUN taglio a meta' battuta: la frase finisce sempre a un
# punto. Se non si costruisce una sintesi attendibile si restituisce il
# testo ORIGINALE intero. Non tocca il motore ne' gli archivi.
SINTESI_INTUIZIONE_MAX = 200
_SINTESI_INTUIZIONI = {}

# =====================================================================
# PROVA EMOJI — TEMPORANEA, da rimuovere dopo il collaudo.
# Si attiva SOLO con ISOLA_PROVA_EMOJI=1 all'avvio: con l'env assente
# non viene eseguito nessun codice di questo blocco e la chat resta
# esattamente com'e'. Nessuna dipendenza, nessuna immagine.
# =====================================================================
PROVA_EMOJI = os.environ.get("ISOLA_PROVA_EMOJI") == "1"

# I due gruppi stanno in fumetti SEPARATI per poter giudicare a occhio
# quale rende in colori e quale no.
TESTO_EMOJI_SEMPLICI = (
    "Prova emoji — gruppo A (singole): 😀 ❤️ 😂 🌹 🎨 🏡 🍕 🥰"
)
TESTO_EMOJI_COMPLESSE = (
    "Prova emoji — gruppo B (ZWJ, tonalita' di pelle, bandiera): "
    "👨‍👩‍👧‍👦 👋🏻 👍🏽 🇮🇹"
)


def diagnostica_emoji() -> str:
    """Riepilogo tecnico: versioni e font. Stampilato in console."""
    righe = []
    try:
        import platform
        import sys
        righe.append(f"Python  {platform.python_version()}  ({sys.platform})")
    except Exception as e:  # noqa: BLE001
        righe.append(f"Python  errore: {e}")
    try:
        import tkinter
        righe.append(f"Tcl/Tk  {tkinter.TclVersion} / {tkinter.TkVersion}")
    except Exception as e:  # noqa: BLE001
        righe.append(f"Tcl/Tk  non disponibile: {e}")
    try:
        import customtkinter
        righe.append(f"CustomTkinter  {customtkinter.__version__}")
    except Exception as e:  # noqa: BLE001
        righe.append(f"CustomTkinter  non disponibile: {e}")
    try:
        import tkinter.font as tkfont
        famiglie = {str(f).casefold() for f in tkfont.families()}
        ok_font = "segoe ui emoji" in famiglie
        righe.append("Segoe UI Emoji  "
                     + ("TROVATO" if ok_font else "ASSENTE"))
        if not ok_font:
            altri = sorted(f for f in famiglie if "emoji" in f)[:5]
            righe.append("altri font con 'emoji': "
                         + (", ".join(altri) if altri else "nessuno"))
    except Exception as e:  # noqa: BLE001
        righe.append(f"Segoe UI Emoji  non verificabile: {e}")
    prova = TESTO_EMOJI_SEMPLICI + TESTO_EMOJI_COMPLESSE
    righe.append(f"prova: {len(prova)} caratteri, "
                 f"{sum(1 for c in prova if ord(c) > 0xFFFF)} oltre U+FFFF, "
                 f"{prova.count(chr(0x200D))} ZWJ, "
                 f"{prova.count(chr(0xFE0F))} VS16")
    return "\n".join(righe)


def _mostra_prova_emoji(finestra) -> None:
    """TEMPORANEA: riepilogo in console + due fumetti con le emoji."""
    try:
        print("\n=== PROVA EMOJI (temporanea) ===")
        for riga in diagnostica_emoji().splitlines():
            print("  " + riga)
        print("=== fine riepilogo ===", flush=True)
    except Exception:  # noqa: BLE001 — la prova non deve rompere l'avvio
        print("  riepilogo non disponibile", flush=True)
    try:
        from isola_emoji_prototipo import disegna_fumetto

        # A) gruppo SEMPLICI con il prototipo PNG
        corpo_a = finestra._aggiungi_riga("Isola", TESTO_EMOJI_SEMPLICI)
        n_a = disegna_fumetto(corpo_a) if corpo_a is not None else 0
        # B) gruppo COMPLESSO (ZWJ, tonalita', bandiera) con il prototipo
        corpo_b = finestra._aggiungi_riga("Isola", TESTO_EMOJI_COMPLESSE)
        n_b = disegna_fumetto(corpo_b) if corpo_b is not None else 0
        # C) CONTROLLO: lo stesso testo SENZA PNG, per il confronto
        finestra.after(1800, lambda: finestra._aggiungi_risposta(
            "Controllo (senza PNG): " + TESTO_EMOJI_SEMPLICI))
        print(f"  emoji sostituite con PNG: {n_a} + {n_b}"
              "  (0 = nessun PNG disponibile, fumetti in testo)",
              flush=True)
    except Exception:  # noqa: BLE001
        print("  prototipo PNG non disponibile: fumetti in testo",
              flush=True)
        finestra._aggiungi_risposta(TESTO_EMOJI_SEMPLICI)


def _frasi_complete(testo: str) -> list:
    """Battute con il delimitatore finale (mai un taglio a meta')."""
    parti, buf = [], ""
    for ch in testo:
        buf += ch
        if ch in ".!?…":
            if buf.strip():
                parti.append(buf.strip())
            buf = ""
    if buf.strip():
        parti.append(buf.strip())
    return parti


def sintesi_intuizione(tid: str, testo: str) -> str:
    """Sintesi breve e fedele: calcolata UNA volta, poi in cache.

    Regole:
      - la frase e' SEMPRE completa: ci si ferma solo a fine battuta;
      - se nessuna battuta completa entra nel limite, si restituisce il
        testo ORIGINALE, senza tagliarlo;
      - un testo corto e' gia' la sintesi: non viene toccato.
    """
    chiave = str(tid or "")
    if chiave and chiave in _SINTESI_INTUIZIONI:
        return _SINTESI_INTUIZIONI[chiave]
    originale = " ".join((testo or "").split())
    if not originale:
        return ""
    if len(originale) <= SINTESI_INTUIZIONE_MAX:
        sintesi = originale
    else:
        scelti, tot = [], 0
        for battuta in _frasi_complete(originale):
            if tot + len(battuta) + 1 > SINTESI_INTUIZIONE_MAX:
                break
            scelti.append(battuta)
            tot += len(battuta) + 1
        # nessuna battuta completa entra nel limite -> testo originale
        sintesi = " ".join(scelti) if scelti else originale
    if chiave:
        _SINTESI_INTUIZIONI[chiave] = sintesi
    return sintesi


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
            # FASE 7: NESSUN default. Il caricamento dal file (o
            # _carica_stato_corporeo) riempie la posizione: se non c'e',
            # resta None (ignoto). Un "soggiorno" qui diventerebbe una
            # posizione fisica al primo click.
            self.stanza_isola = None
            self.stanza_emi = None
            self.stanze_isola: dict[str, Any] = {}
            self.stanze_emi: dict[str, Any] = {}

        def _set_stanza(self, chi: str, room_id: str) -> None:
            """Click su EMI (o ISOLA): dichiara la posizione.

            FASE 2: PRIMA si riallinea la memoria al file, POI si
            applica il click. Senza, un click su EMI riscriverebbe la
            posizione di Isola con un valore vecchio della UI (la
            rilegge solo ogni ~3 s) e annullerebbe uno spostamento
            appena fatto dal motore delle azioni.

            FASE 3b — attivita' REALI di Emi: un click sulla stanza
            gia' occupata non genera evento e non riscrive nulla. Solo
            un cambiamento effettivo diventa evento ambientale
            (provenienza + momento), da cui nasce la percezione
            sonora. Nessun movimento viene simulato.
            """
            self._carica_stato_corporeo()
            precedente = (self.stanza_emi if chi == "emi"
                          else self.stanza_isola)
            if room_id == precedente:
                return                      # nessun cambiamento: zitto
            if chi == "emi":
                try:
                    from isola_posizioni import registra_spostamento_emi

                    registra_spostamento_emi(precedente, room_id)
                except Exception:  # noqa: BLE001
                    LOGGER.debug("evento ambientale non registrato",
                                 exc_info=True)
                # la posizione di Emi resta al SISTEMA: non entra in
                # nessun testo destinato a Gemma
                self.stanza_emi = room_id
            else:
                self.stanza_isola = room_id
            self._disegna_casa()
            self._aggiorna_stato_corporeo(chi)

        def _disegna_casa(self) -> None:
            """Disegna le due righe di stanze della SEZ-05.

            FASE 2 — caso limite 3: attuale None = posizione IGNOTA
            (frase assente dal file o etichetta non riconosciuta). In
            quel caso NESSUNA pillola viene evidenziata: la UI non deve
            mai far sembrare nota una stanza che il file non registra.
            """
            for chi, attuale in (
                ("isola", self.stanza_isola), ("emi", self.stanza_emi)
            ):
                gruppo = getattr(self, f"stanze_{chi}")
                ignoto = attuale is None
                for room_id, badge in gruppo.items():
                    self._stile_pillola(
                        badge,
                        (not ignoto) and room_id == attuale,
                        ACCENTO, ACCENTO_BG,
                    )

        def _aggiorna_stato_corporeo(self, chi: str = "") -> None:
            """Riscrive isola_stato_corporeo.txt SENZA inventare nulla.

            FASE 2 — tre regole:
              1. si RILEGGE il file: la posizione di chi non ha cliccato
                 viene presa dal file, mai dalla memoria della UI (che
                 si aggiorna solo ogni ~3 s e altrimenti sovrascriverebbe)
              2. una frase si scrive solo se esiste gia' nel file OPPURE
                 e' quella su cui si e' cliccato: nessun default, mai
              3. la frase di stato (la terza) viene CONSERVATA com'e'

            CHIAMATO SOLO da un click dell'utente: se si scrivesse
            all'avvio, le posizioni di default sarebbero uno stato
            INVENTATO, non reale.
            """
            import re as _re
            try:
                percorso = (
                    Path(self.ctrl.cognizione.uploads_dir)
                    / "isola_stato_corporeo.txt"
                )
            except (TypeError, ValueError):
                return
            try:
                letto = (percorso.read_text(encoding="utf-8",
                                             errors="replace")
                         if percorso.exists() else "")
            except OSError:
                letto = ""

            m_isola = _re.search(r"Isola si trova in ([^.]+)\.", letto)
            m_emi = _re.search(r"Emi si trova in ([^.]+)\.", letto)
            m_stato = _re.search(r"(Non sta compiendo[^.]*\.)", letto)

            # room_chat_label(None) tornerebbe la STANZA PREDEFINITA:
            # con la posizione ignota non la si chiama, altrimenti si
            # inventerebbe proprio qui (FASE 2, caso limite 3).
            if chi == "emi":
                # Emi dichiara la SUA posizione: quella di Isola resta
                # quella del file (fonte del motore azioni)
                etichetta_emi = (room_chat_label(self.stanza_emi)
                                 if self.stanza_emi else "")
                etichetta_isola = m_isola.group(1).strip() if m_isola else ""
            else:
                etichetta_isola = (room_chat_label(self.stanza_isola)
                                   if self.stanza_isola else "")
                etichetta_emi = m_emi.group(1).strip() if m_emi else ""

            parti = []
            if etichetta_isola:
                parti.append(f"Isola si trova in {etichetta_isola}.")
            if etichetta_emi:
                parti.append(f"Emi si trova in {etichetta_emi}.")
            if m_stato:
                parti.append(m_stato.group(1).strip())
            if not parti:
                return                      # niente da dire: non si inventa

            try:
                percorso.write_text(" ".join(parti), encoding="utf-8")
            except OSError:
                LOGGER.exception("Scrittura stato corporeo fallita")
                return

            # memoria e matrice si riallineano al file appena scritto,
            # cosi' stato visualizzato == file == matrice
            self._carica_stato_corporeo()
            self._allinea_matrice(_ID_PER_LABEL.get(etichetta_isola),
                                  _ID_PER_LABEL.get(etichetta_emi))

        def _allinea_matrice(self, id_isola: Any, id_emi: Any) -> None:
            """FASE 2: isola_azione_stato.json coerente col file.

            Aggiorna SOLO i due campi di posizione (room, emi_room).
            Un campo per cui la posizione non e' registrata NON viene
            scritto: la matrice non deve inventare piu' del file.
            """
            import json as _json
            try:
                percorso = (
                    Path(self.ctrl.cognizione.uploads_dir)
                    / "isola_azione_stato.json"
                )
                try:
                    dati = (_json.loads(percorso.read_text(
                                encoding="utf-8", errors="replace"))
                            if percorso.exists() else {})
                except (OSError, ValueError, TypeError):
                    dati = {}
                if not isinstance(dati, dict):
                    dati = {}
                cambiato = False
                # CASO LIMITE (FASE 2): una posizione non piu' presente
                # nel file NON deve restare in matrice come ATTUALE.
                # Se non e' registrata, il campo si elimina: la matrice
                # non puo' presentare come verificata una posizione
                # sconosciuta.
                if id_isola:
                    if dati.get("room") != id_isola:
                        dati["room"] = id_isola
                        cambiato = True
                elif "room" in dati:
                    del dati["room"]
                    cambiato = True
                if id_emi:
                    if dati.get("emi_room") != id_emi:
                        dati["emi_room"] = id_emi
                        cambiato = True
                elif "emi_room" in dati:
                    del dati["emi_room"]
                    cambiato = True
                if not cambiato:
                    return
                percorso.write_text(_json.dumps(dati, ensure_ascii=False),
                                    encoding="utf-8")
            except OSError:
                LOGGER.exception("Matrice azione non allineata")

        def _carica_stato_corporeo(self) -> None:
            """All'avvio (e a ogni tick) recupera le posizioni dal file.

            FASE 2 — caso limite 3: se la frase MANCA dal file, se il
            file non esiste o se l'etichetta non e' riconosciuta, la
            posizione diventa realmente IGNOTA (None). Non si conserva
            il valore precedente: altrimenti la UI terrebbe una stanza
            obsoleta che _allinea_matrice() reinserirebbe in room /
            emi_room, vanificando la cancellazione dei campi ignoti.
            Nessuna stanza predefinita: ignoto resta ignoto.
            """
            try:
                percorso = (
                    Path(self.ctrl.cognizione.uploads_dir)
                    / "isola_stato_corporeo.txt"
                )
                if not percorso.exists():
                    # nessun file: entrambe le posizioni sono ignote
                    self.stanza_isola = None
                    self.stanza_emi = None
                    self._disegna_casa()
                    return
                testo = percorso.read_text(encoding="utf-8", errors="replace")
                for etichetta, chi in (("Isola", "isola"), ("Emi", "emi")):
                    import re as _re

                    m = _re.search(
                        rf"{etichetta} si trova in ([^.]+)\.", testo
                    )
                    # frase assente o etichetta non riconosciuta -> None
                    id_stanza = (_ID_PER_LABEL.get(m.group(1).strip())
                                 if m else None)
                    setattr(self, f"stanza_{chi}", id_stanza)
                self._disegna_casa()
            except OSError:
                # FASE 2 — lettura FALLITA: le posizioni non sono
                # verificabili. Restare col valore vecchio significherebbe
                # presentare come nota una posizione che non si puo'
                # leggere: entrambe diventano IGNOTE e la visualizzazione
                # passa a stato sconosciuto (nessuna pillola accesa).
                self.stanza_isola = None
                self.stanza_emi = None
                self._disegna_casa()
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
                # FASE 2 — commento aggiornato: se il file manca o non e'
                # leggibile, le posizioni diventano IGNOTE (None), NON
                # restano quelle vecchie. Poi la matrice viene riallineata
                # alle posizioni EFFETTIVAMENTE lette: un campo assente o
                # non verificabile viene eliminato, mai riempito con un
                # valore precedente della UI.
                self._carica_stato_corporeo()
                self._allinea_matrice(self.stanza_isola, self.stanza_emi)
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
            # FASE 5: sintesi breve e fedele, calcolata UNA volta e
            # conservata in cache. NESSUN taglio a 260 caratteri: la
            # frase e' sempre completa, e se non si costruisce una
            # sintesi attendibile si mostra il testo originale INTERO.
            testo = sintesi_intuizione(
                str(r.get("id") or ""),
                " ".join(str(r.get("intuition_desire") or "").split()))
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
            # SOLO IL PENSIERO PRESENTE: quando ne arriva uno nuovo i
            # pendenti vengono scartati dalla finestra, cosi' non si
            # rivede mai una coda storica. L'ARCHIVIO non c'entra: i
            # pensieri restano integralmente nei .jsonl, che li scrive
            # il motore cognitivo (qui non si tocca nessun file).
            self._coda_mostra.clear()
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
            # Isola sta scrivendo in chat (thread) O la risposta sta
            # ancora scorrendo in animazione: in entrambi i casi il
            # pensiero aspetta in coda. FASE 4b — senza il controllo su
            # _chat_animando il pensiero ripartiva durante le pause tra
            # frasi e blocchi, quando il thread era gia' finito.
            if (self.ctrl.sta_scrivendo
                    or self.ctrl.cognizione.chat_attiva
                    or self._chat_animando):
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
                # SEZ-03 senza cronologia: il pensiero che stava per
                # essere sostituito sparisce, resta solo quello nuovo.
                tb.delete("1.0", "end")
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
            # Isola sta scrivendo O la risposta sta ancora scorrendo in
            # animazione: ci si ferma DOVE SI E' (indice e posizione
            # restano nei parametri) e si riprende appena la chat ha
            # finito davvero. Nessun testo perduto. FASE 4b.
            if (self.ctrl.sta_scrivendo
                    or self.ctrl.cognizione.chat_attiva
                    or self._chat_animando):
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
                # FASE 6 — ANIMAZIONE LINEARE: niente dissolvenza. Il
                # paragrafo resta COMPLETAMENTE visibile e leggibile e,
                # dopo la pausa di lettura (INVARIATA), il successivo
                # viene aggiunto sotto con lo stesso effetto macchina da
                # scrivere. Velocita', pause e caratteri per passo non
                # cambiano: tolti solo il fade e i suoi cambi di colore.
                self.after(
                    pausa_lettura(totale),
                    lambda: self._rivela_blocco(blocchi, indice + 1, 0))
            else:
                self.after(ANIMAZIONE_VEL_MS,
                           lambda: self._rivela_blocco(blocchi, indice, fine))

    finestra = Finestra(controllore)
    # PROVA EMOJI — TEMPORANEA (env ISOLA_PROVA_EMOJI=1): si accende da
    # sola dopo l'avvio, usando i fumetti esistenti. Con l'env assente
    # qui non succede nulla.
    if PROVA_EMOJI:
        finestra.after(900, lambda: _mostra_prova_emoji(finestra))
    return finestra
