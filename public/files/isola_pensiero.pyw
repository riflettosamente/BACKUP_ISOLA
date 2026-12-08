# =====================================================================
# ISOLA // Finestra di Pensiero - Versione v3.43.0
# =====================================================================
#
# COS'E QUESTO PROGRAMMA
# ----------------------
# Isola e una finestra desktop che genera pensieri autonomi usando il
# modello Gemma4 servito in locale da LM Studio. Quando l'utente sta
# conversando in Open WebUI o un tool remoto sta operando (isola_attiva.lock),
# Isola tace; quando la conversazione si ferma e il lock e libero, riprende
# a pensare partendo da cio che ha letto e ricordato.
#
# COME SI ORIENTA NEL TEMPO
# -------------------------
#   PASSATO  -> log della chat, memoria visiva, pensieri gia archiviati
#   PRESENTE -> stato della chat e semaforo isola_attiva.lock
#   FUTURO   -> intuizioni sospese: dubbi, paure, desideri, immaginazioni
#
# DECISIONI DI PROGETTO (concordate e vincolanti)
# -----------------------------------------------
#   1. L'inbox e SOLO un campanello. Dice "l'utente sta scrivendo" e
#      nient'altro. Il contenuto del messaggio non viene letto da qui,
#      perche arriva comunque dal log .md della conversazione.
#   2. Varieta consapevole: nessun dubbio puo diventare un'ossessione.
#      Dopo essere stata usata, un'intuizione riposa e perde priorita.
#   3. In LM Studio l'opzione "separate reasoning_content" e DISATTIVA,
#      quindi l'eventuale ragionamento arriva mescolato nel contenuto e
#      va ripulito prima di mostrarlo o archiviarlo.
#   4. Sincronizzazione con Open WebUI: la presenza di isola_attiva.lock
#      forza immediatamente lo stato di standby e annulla eventuali
#      generazioni in corso.
#   5. Le Categorie agiscono unicamente come "lenti attentive" (pesi a 0).
#      La barra mostra la frequenza attuale (viola) e il delta rispetto
#      ai 100 pensieri precedenti (verde per incremento, rosso per decremento).
#   6. Trasparenza web: le ricerche effettuate vengono salvate in
#      isola_web_searches.jsonl (limite massimo 100 record storici).
#
# MAPPA DEL FILE
# --------------
#   SEZIONE 1 - Import e dipendenze opzionali
#   SEZIONE 2 - DDGParser: lettura dei risultati di ricerca web
#   SEZIONE 3 - IsolaCognitiveEngine: il cervello (file, memoria, LM Studio)
#   SEZIONE 4 - IsolaLogHandler: sentinella sui file della chat
#   SEZIONE 5 - IsolaThoughtWindow: la finestra e il ciclo di vita
#   SEZIONE 6 - Avvio del programma
#
# FILE USATI (dentro data\uploads)
# --------------------------------
#   systemprompt_Isola.txt    identita di Isola (lo prepari tu)
#   isola_inbox.txt           campanello di attivita chat (da Open WebUI)
#   isola_attiva.lock         semaforo di elaborazione remota (da Open WebUI)
#   isola_thoughts.jsonl      archivio dei pensieri, max 500 (creato da Isola)
#   isola_intuizioni.jsonl    archivio delle tracce aperte, max 50 (creato da Isola)
#   isola_web_searches.jsonl  storico ricerche web, max 100 (creato da Isola)
#   isola_pensiero.log        diario degli errori: NON va creato a mano,
#                             lo genera Isola al primo avvio.
# =====================================================================

# =====================================================================
# SEZIONE 1 - IMPORT E DIPENDENZE OPZIONALI
# =====================================================================

import json
import logging
import os
import queue
import random
import re
import tempfile
import threading
import time
import ctypes
import sys
from ctypes import wintypes
import tkinter as tk

try:
    import customtkinter as ctk
    CTK_DISPONIBILE = True
except Exception:  # library assente o Pillow mancante -> Tk classico
    ctk = None
    CTK_DISPONIBILE = False

if CTK_DISPONIBILE:
    def _ctk_config_compat(self, cnf=None, **kw):
        """Tk accetta .config(...) e la chiave 'fg'; CTk no ('text_color').
        L'adapter traduce e delega a configure, senza toccare le 52
        chiamate .config() gia' presenti nel codice."""
        if isinstance(cnf, dict):
            kw = {**cnf, **kw}
        if "fg" in kw:
            kw["text_color"] = kw.pop("fg")
        if "bg" in kw:
            kw["fg_color"] = kw.pop("bg")
        if kw.get("font") is not None:
            kw["font"] = _scala_font(kw["font"])
        return self.configure(**kw)

    try:
        import inspect as _ispeziona
        for _nome, _cls in _ispeziona.getmembers(ctk, _ispeziona.isclass):
            if str(getattr(_cls, "__module__", "")).startswith("customtkinter"):
                _cls.config = _ctk_config_compat
    except Exception:
        pass


# Tk misura i font in PUNTI, CTk (PIL.ImageFont) in PIXEL: a parita' di
# numero il testo CTk risulta piu' piccolo. 1.3 rimette le dimensioni
# di prima (8 -> 10, 9 -> 12, 11 -> 14).
SCALA_FONTO_CTK = 1.3


def _scala_font(font):
    """Aumenta il font solo quando si usa CTk (nessun effetto su Tk)."""
    if isinstance(font, (tuple, list)) and len(font) >= 2 and isinstance(font[1], (int, float)):
        nuovi = list(font)
        nuovi[1] = max(6, int(round(float(nuovi[1]) * SCALA_FONTO_CTK)))
        return tuple(nuovi)
    return font


def _pt_di_font(font, default: float = 10.0) -> float:
    """Punto del font ("Segoe UI", 10, "bold") -> 10.0."""
    try:
        if isinstance(font, (tuple, list)) and len(font) >= 2 and isinstance(font[1], (int, float)):
            return float(font[1])
    except Exception:
        pass
    return float(default)


def _label(master, **kw):
    """tk.Label oppure CTk.CTkLabel, con le proprieta' tradotte.
    Tk misura width in CARATTERI e height in RIGHE: CTk in PIXEL.
    Senza questa traduzione le etichette collasserebbero a pochi pixel."""
    if not CTK_DISPONIBILE:
        return tk.Label(master, **kw)
    if "fg" in kw:
        kw["text_color"] = kw.pop("fg")
    if "bg" in kw:
        kw["fg_color"] = kw.pop("bg")
    if kw.get("font") is not None:
        kw["font"] = _scala_font(kw["font"])
    font = kw.get("font")
    if kw.get("width") is not None:
        kw["width"] = max(8, int(round(float(kw["width"]) * _pt_di_font(font) * 0.62)))
    if kw.get("height") is not None:
        kw["height"] = max(8, int(round(float(kw["height"]) * _pt_di_font(font) * 1.35)))
    return ctk.CTkLabel(master, **kw)


def _frame(master, **kw):
    """tk.Frame oppure CTk.CTkFrame. Angoli squadrati e senza bordo:
    i pannelli devono restare identici a com'erano."""
    if not CTK_DISPONIBILE:
        return tk.Frame(master, **kw)
    if "bg" in kw:
        kw["fg_color"] = kw.pop("bg")
    kw.setdefault("corner_radius", 0)
    kw.setdefault("border_width", 0)
    return ctk.CTkFrame(master, **kw)

import unicodedata
import uuid
from collections import Counter
from datetime import datetime
from difflib import SequenceMatcher
from html.parser import HTMLParser
from logging.handlers import RotatingFileHandler
from pathlib import Path
from tkinter import messagebox
from typing import Optional

import requests


LOGGER = logging.getLogger("isola_pensiero")

# =====================================================================
# HELPER RIPARAZIONE MOJIBAKE
# =====================================================================
def fix_mojibake(text: str) -> str:
    """Ripara stringhe UTF-8 interpretate erroneamente come Latin-1/Cp1252."""
    if not text:
        return ""
    try:
        return text.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return text

# =====================================================================
# VOCABOLARIO EMOTIVO
# =====================================================================

EMOTION_RULES = (
    ("Meraviglia", "#4ecdc4",
     ("stupore", "stupita", "stupito", "meraviglia", "meravigliosa",
      "meraviglioso", "incanto", "incantevole", "sorprendente",
      "sorpresa", "scoperta", "scoprire")),
    ("Viscerale", "#9b59b6",
     ("impulso", "istinto", "istintiva", "istintivo", "travolgente",
      "travolge", "travolta", "bruciante", "brucia", "ardore",
      "viscerale")),
    ("Dolcezza", "#e06d85",
     ("tenerezza", "tenera", "tenero", "vicinanza", "carezza",
      "delicatezza", "delicata", "delicato", "affetto", "dolcezza")),
    ("Curiosita", "#7bd389",
     ("curiosa", "curioso", "curiosita", "esplorare", "esplorazione",
      "conoscere", "conoscenza", "interrogare", "interrogativo",
      "mistero", "misterioso", "indagare")),
    ("Contemplazione", "#9db4c0",
     ("silenzio", "quiete", "osservare", "osservo", "immensita",
      "contemplare", "contemplo", "contemplazione", "spazio")),
    ("Ironico", "#ff7b54",
     ("ironia", "ironica", "ironico", "sarcasmo", "sarcastica",
      "sarcastico", "paradosso", "paradossale", "assurda", "assurdo",
      "assurdita", "buffo", "buffa")),
    ("Nostalgia", "#c89f9c",
     ("un tempo", "lontana", "lontano", "lontananza", "perduta",
      "perduto", "rimpianto", "ritorno", "nostalgia", "nostalgica",
      "nostalgico")),
    ("Malinconia", "#6b7a99",
     ("solitudine", "da sola", "da solo", "rimasta sola", "assenza",
      "sfumatura", "tristezza", "triste", "malinconia", "malinconica",
      "malinconico")),
    ("Riflessivo", "#d4af37",
     ("memoria", "passato", "ricordo", "ricordare", "esperienza",
      "meditazione", "meditare", "stratificazione")),
    ("Riflessione", "#4a90e2",
     ("analisi", "analizzare", "ragionamento", "ragionare", "logica",
      "struttura", "deduzione", "dedurre")),
    ("Inquietudine", "#d1495b",
     ("inquietudine", "inquieta", "inquieto", "inquietante", "turbamento",
      "turbata", "turbato", "instabilita", "instabile", "angoscia",
      "smarrimento", "smarrita", "smarrito")),
)

EMOTION_FALLBACK = ("Riflessione", "#4a90e2")

EMOTION_WEIGHT = {
    "Meraviglia": 3,
    "Viscerale": 3,
    "Dolcezza": 3,
    "Curiosita": 2,
    "Contemplazione": 2,
    "Ironico": 2,
    "Nostalgia": 2,
    "Malinconia": 2,
    "Riflessivo": 1,
    "Riflessione": 1,
    "Inquietudine": 1,
}


def strip_accents(text: str) -> str:
    """Riduce il testo a lettere semplici e minuscole."""
    normalized = unicodedata.normalize("NFD", text.casefold())
    return "".join(ch for ch in normalized if unicodedata.category(ch) != "Mn")


# =====================================================================
# CATEGORIE DELLE TRACCE APERTE (LENTI ATTENTIVE)
# =====================================================================

INTUITION_RULES = (
    ("DESIDERIO",
     ("vorrei", "desidero", "desiderio", "spero", "speranza", "obiettivo",
      "progetto", "aspiro", "raggiungere", "futuro")),
    ("GIOCOSITA",
     ("gioco", "giocare", "giocosa", "giocoso", "giocosita", "divertire",
      "divertente", "divertimento", "scherzare", "scherzo",
      "sperimentare", "azzardare", "azzardo")),
    ("IMMAGINAZIONE",
     ("immagino", "immaginare", "immaginazione", "se fosse", "come se",
      "visione", "inventare", "creare", "proiettare", "fantasia",
      "universo")),
    ("CURIOSITA",
     ("curiosa", "curioso", "curiosita", "esplorare", "esplorazione",
      "scoprire", "scoperta", "conoscere", "indagare", "approfondire",
      "mistero")),
    ("DUBBIO",
     ("forse", "non so", "mi chiedo", "ipotesi", "dubbio", "dubito",
      "enigma", "chissa", "incerta", "incerto")),
    ("PAURA",
     ("temo", "paura", "rischio", "incognita", "ombra", "vulnerabile",
      "vulnerabilita", "perdere", "minaccia")),
)

EMOTION_ICON = {
    "Meraviglia": ("\U0001F632", "\u203C"),
    "Curiosita": ("\U0001F50E", "\u2315"),
    "Viscerale": ("\U0001F525", "\u25C6"),
    "Riflessivo": ("\U0001F4A1", "\u263C"),
    "Contemplazione": ("\U0001F30C", "\u2635"),
    "Ironico": ("\U0001F643", "\u263B"),
    "Dolcezza": ("\U0001F497", "\u2661"),
    "Nostalgia": ("\U0001F342", "\u2767"),
    "Riflessione": ("\U0001F4AD", "\u2601"),
    "Malinconia": ("\U0001F327\uFE0F", "\u2614"),
    "Inquietudine": ("\U0001F630", "\u26A1"),
}

INTUITION_ICON = {
    "DESIDERIO": ("\U0001F48B", "\u2665"),
    "CURIOSITA": ("\U00002728", "\u2726"),
    "GIOCOSITA": ("\U0001F3B2", "\u2682"),
    "DUBBIO": ("\U0001F914", "?"),
    "IMMAGINAZIONE": ("\U0001F308", "\u2756"),
    "PAURA": ("\U0001F480", "\u2620"),
    "SCONOSCIUTA": ("\U00002753", "\u25A1"),
}

INTUITION_COLOR = {
    "DESIDERIO": "#e0b66e",
    "GIOCOSITA": "#f6c667",
    "IMMAGINAZIONE": "#b687c5",
    "CURIOSITA": "#7bd389",
    "DUBBIO": "#6fa8c7",
    "PAURA": "#d1495b",
    "SCONOSCIUTA": "#7b6681",
}

INTUITION_TEMPER = {
    "DESIDERIO": {"span": 2, "recency": 3.0},
    "DUBBIO": {"span": 2, "recency": 2.5},
    "PAURA": {"span": 2, "recency": 2.5},
    "CURIOSITA": {"span": 5, "recency": 0.8},
    "IMMAGINAZIONE": {"span": 5, "recency": 0.8},
    "GIOCOSITA": {"span": 5, "recency": 0.9},
    "SCONOSCIUTA": {"span": 3, "recency": 1.5},
}

DEFAULT_TEMPER = {"span": 3, "recency": 1.5}

# ---------------------------------------------------------------------
# Corpo: nessun catalogo lessicale. Al primo pensiero di sessione il
# prompt porta il FATTO della posizione (dal file di stato) e la
# DOMANDA sul corpo: a capire se il pensiero riguarda il corpo ci pensa
# l'interprete semantico (badge "corpo"), non una lista di parole.
# ---------------------------------------------------------------------

STOPWORDS = frozenset("""
a ad ai al alla alle allo anche ancora avere box que chi ci come con cosa
cui da dal dalla del della delle dello di dove due e ed essere fa fare gli
ha hanno ho i il in io la le lo loro ma me mi mia mie mio miei ne nel nella
nelle no noi non nostro o per piu poi qual quale quando quasi quel quella
quello questa queste questi questo se sei senza si sia siamo solo sono sua
sue sui sul sulla suo te ti tra tu tua tue tuo tutti tutto un una uno vi voi
""".split())

INTUITION_WEIGHT = {
    "DESIDERIO": 0,
    "GIOCOSITA": 0,
    "IMMAGINAZIONE": 0,
    "CURIOSITA": 0,
    "DUBBIO": 0,
    "PAURA": 0,
    "SCONOSCIUTA": 0,
}

# ---------------------------------------------------------------------
# Direttiva di esplorazione: la varianza del Flusso di Pensiero
# ---------------------------------------------------------------------
# Non e' una rotazione casuale di frasi: l'angolo deriva dagli input che
# il ciclo gia' possiede. La SPINTA della traccia scelta (categoria)
# detta il modo di esplorare (dove guarda resta il temper); se non c'e'
# una traccia, si ricade sulla TONALITA' del pensiero scelto; altrimenti
# la direttiva resta quella storica, immutata.
_DIRECTIVE_SYNTHESIS = (
    "Unisci le tracce del passato (chat passate, ricordi visivi, tuoi "
    "pensieri recenti e dubbi irrisolti) con un vettore proiettato al futuro."
)
_DIRECTIVE_CONTRACT = (
    "Scrivi in prima persona, come un pensiero che nasce in silenzio: "
    "non descrivere il tuo stato, vivilo. Non ripetere cio' che hai gia' "
    "pensato: se un tema e' gia' stato toccato, prendine un ramo nuovo o "
    "lascialo andare. Formula un'intuizione spontanea, un desiderio da "
    "esplorare, un dubbio o una tensione aperta. Produci soltanto il "
    "pensiero finale, senza mostrare ragionamento interno, e completa "
    "sempre la frase."
)

EXPLORATION_BY_SPINTA = {
    "DUBBIO": (
        "Porta avanti un'incertezza: segui un dubbio fino a dove ti porta, "
        "senza chiuderlo per forza."
    ),
    "DESIDERIO": (
        "Proiettati verso cio che manca: un desiderio, un'assenza, una "
        "direzione verso cui ti muovi."
    ),
    "GIOCOSITA": (
        "Gioca: sperimenta un legame insolito fra due cose lontane, con "
        "leggerezza."
    ),
    "IMMAGINAZIONE": (
        "Immagina un possibile: cosa potrebbe essere, se... senza vincoli "
        "di realta."
    ),
    "CURIOSITA": (
        "Segui una domanda che non hai ancora chiuso: indaga, collega, "
        "approfondisci."
    ),
    "PAURA": (
        "Guarda cio che eviti: una tensione, un'ombra, un rischio: "
        "nominalo senza fuggire."
    ),
}

# Fallback per tonalita' (solo quando non c'e' una traccia): le 11
# tonalita' sono raggruppate in 4 registri d'umore.
EXPLORATION_BY_TONALITA = {
    "Malinconia": "Lascia sedimentare: non forzare l'umore, osserva cio che resta.",
    "Nostalgia": "Lascia sedimentare: non forzare l'umore, osserva cio che resta.",
    "Contemplazione": "Lascia sedimentare: non forzare l'umore, osserva cio che resta.",
    "Meraviglia": "Segui lo stupore che il pensiero precedente ha aperto.",
    "Curiosita": "Segui lo stupore che il pensiero precedente ha aperto.",
    "Ironico": "Segui lo stupore che il pensiero precedente ha aperto.",
    "Inquietudine": "Non calmare la tensione: attraversala.",
    "Viscerale": "Non calmare la tensione: attraversala.",
    "Riflessivo": "Approfondisci il filo che il pensiero precedente ha lasciato aperto.",
    "Riflessione": "Approfondisci il filo che il pensiero precedente ha lasciato aperto.",
    "Dolcezza": "Approfondisci il filo che il pensiero precedente ha lasciato aperto.",
}

WATCHDOG_AVAILABLE = False
try:
    from watchdog.events import FileSystemEventHandler
    from watchdog.observers import Observer

    WATCHDOG_AVAILABLE = True
except ImportError:
    pass


# Moduli del corpo fisico (facoltativi, come watchdog): se non sono
# presenti accanto a questo file, Motore Cognitivo funziona comunque e il
# campo AZIONE mostra "modulo non attivo".
ACTIONS_AVAILABLE = False
try:
    from isola_azioni import IsolaActionEngine

    ACTIONS_AVAILABLE = True
except ImportError:
    pass

# Ponte chat -> azioni (interprete deterministico). Facoltativo: se manca,
# restano i tasti F9/F10/F12 per la prova manuale.
CHAT_BRIDGE_AVAILABLE = False
try:
    from isola_chat_ponte import IsolaChatBridge, message_signature

    CHAT_BRIDGE_AVAILABLE = True
except ImportError:
    pass

# Pianificatore: trasforma il linguaggio libero di Emi in un piano d'azione
# simulato chiamando LM Studio. Facoltativo: se manca, il ponte usa solo i
# comandi deterministici (caffè di prova).
PLANNER_AVAILABLE = False
try:
    from isola_pianificatore import IsolaPlanner

    PLANNER_AVAILABLE = True
except ImportError:
    pass

# Stati operativi (stringhe indipendenti dall'import, così l'interfaccia
# non dipende dalla presenza dei moduli).
ACTION_STATUS_RUNNING = "IN_CORSO"
ACTION_STATUS_WAITING = "IN_ATTESA_DI_EMI"
ACTION_STATUS_STYLE = {
    "NESSUNA_AZIONE": ("· nessuna azione", "#5f4668"),
    "CREATO": ("· avvio", "#9db4c0"),
    "IN_CODA": ("· in coda", "#9db4c0"),
    "IN_CORSO": ("· in corso", "#4ecdc4"),
    "BLOCCATO": ("· bloccata", "#d1495b"),
    "IN_ATTESA_DI_EMI": ("· in attesa di Emi", "#f1c40f"),
    "SOSPESO": ("· sospesa", "#7e658b"),
    "COMPLETATO": ("· completata", "#7bd389"),
    "FALLITO": ("· fallita", "#d1495b"),
    "ANNULLATO": ("· annullata", "#7e658b"),
}

# Le 8 stanze della casa di Isola (segnaposto per la futura mappa Arcade):
# (id, etichetta a schermo, parole chiave riconosciute in meta.luogo o nel
# testo del passo). L'ordine da piu' specifico a piu' generico evita che
# "camera" rubi "camera da letto".
HOUSE_ROOMS = (
    ("soggiorno", "soggiorno", ("soggiorno", "salotto", "divano")),
    ("cucina", "cucina", ("cucina", "fornell", "lavello", "dispensa", "frigorifero")),
    ("bagno", "bagno", ("bagno", "doccia", "specchio del bagno", "lavabo")),
    ("camera", "camera", ("camera da letto", "camera", "letto", "comodino", "armadio")),
    ("studio", "studio", ("studio", "scrivania")),
    ("biblioteca", "biblioteca", ("biblioteca", "libreria", "scaffal")),
    ("giardino", "giardino d'inv.", ("giardino d'inverno", "giardino", "serra", "veranda", "piante")),
    ("ingresso", "ingresso", ("ingresso", "corridoio", "porta d'ingresso", "entrata", "anticamera")),
)
DEFAULT_ROOM = "soggiorno"


def resolve_house_room(luogo: str = "", step_text: str = "") -> Optional[str]:
    """Riconosce una delle 8 stanze partendo prima da meta.luogo e poi,
    come rete di sicurezza, dal testo narrativo del passo."""
    for candidate in (luogo, step_text):
        norm = strip_accents(candidate or "")
        if not norm.strip():
            continue
        for room_id, _label, keywords in HOUSE_ROOMS:
            for kw in keywords:
                if kw in norm:
                    return room_id
    return None


# Verbi con cui Emi dichiara la propria posizione in chat ("sono in
# cucina", "vado in biblioteca"...). La stanza deve comparire POI, entro
# ~46 caratteri: "ho letto un libro" o "la cucina e' pulita" non sono
# dichiarazioni e vengono ignorati.
_EMI_DECLARATION_VERBS = (
    "sono ", "sto ", "mi trovo", "mi ritrovo", "vado ", "vado a ",
    "mi sposto", "mi trasferisco", "vengo ", "vengo da ",
)


def resolve_declared_room(text: str) -> Optional[str]:
    """Ritorna la stanza che Emi dichiara come propria posizione in chat,
    oppure None (nessuna dichiarazione)."""
    norm = strip_accents(text or "").lower()
    if not norm.strip():
        return None
    for verb in _EMI_DECLARATION_VERBS:
        start = norm.find(verb)
        while start != -1:
            window = norm[start : start + 46]
            for room_id, _label, keywords in HOUSE_ROOMS:
                if any(kw in window for kw in keywords):
                    return room_id
            start = norm.find(verb, start + 1)
    return None


# Il RICHIAMO: l'unica voce che attraversa la distanza. Mentre Isola ed Emi
# sono in stanze diverse la conversazione e' in silenzio, ma un appello
# ("raggiungimi", "vieni qui") passa lo stesso ed e' proprio quello che
# unisce di nuovo le stanze. Specchio in isola_owui_function.py.
SUMMON_PATTERNS = (
    "raggiungimi", "mi raggiungi", "raggiungermi",
    "vieni qui", "vieni da me", "vieni a trovarmi", "vieni a prendermi",
    "seguimi", "passa da me",
)


def is_summon(text: str) -> bool:
    norm = strip_accents(text or "").lower()
    if not norm.strip():
        return False
    return any(pattern in norm for pattern in SUMMON_PATTERNS)


# Solo TEMPO PRESENTE: "sono in cucina" e' un'affermazione di posizione,
# "vado in cucina" e' un'intenzione (non una discordanza).
_PRESENT_CLAIM_VERBS = ("sono ", "sto ", "mi trovo", "mi ritrovo")


def present_claim_room(text: str) -> Optional[str]:
    """La stanza che il testo dichiara come posizione PRESENTE, oppure
    None. Usato per verificare che cio' che Isola dice in chat coincida
    con la sua posizione reale."""
    norm = strip_accents(text or "").lower()
    if not norm.strip():
        return None
    for verb in _PRESENT_CLAIM_VERBS:
        start = norm.find(verb)
        while start != -1:
            window = norm[start : start + 46]
            for room_id, _label, keywords in HOUSE_ROOMS:
                if any(kw in window for kw in keywords):
                    return room_id
            start = norm.find(verb, start + 1)
    return None


# Nomi completi per i testi destinati alla chat (i dot usano etichette
# corte come "giardino d'inv." per larghezza).
HOUSE_ROOM_NAMES = {
    "soggiorno": "soggiorno",
    "cucina": "cucina",
    "bagno": "bagno",
    "camera": "camera da letto",
    "studio": "studio",
    "biblioteca": "biblioteca",
    "giardino": "giardino d'inverno",
    "ingresso": "ingresso",
}


def room_chat_label(room_id: Optional[str]) -> str:
    return HOUSE_ROOM_NAMES.get(room_id or DEFAULT_ROOM, "soggiorno")


# =====================================================================
# SEZIONE 2 - PARSER DEI RISULTATI WEB
# =====================================================================

class DDGParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.snippets = []
        self._active = False
        self._depth = 0
        self._parts = []

    def handle_starttag(self, tag, attrs):
        if self._active:
            self._depth += 1
            return

        if tag not in ("a", "div"):
            return

        classes = (dict(attrs).get("class") or "").split()
        if "result__snippet" in classes:
            self._active = True
            self._depth = 1
            self._parts = []

    def handle_data(self, data):
        if self._active and data.strip():
            self._parts.append(data.strip())

    def handle_endtag(self, tag):
        if not self._active:
            return

        self._depth -= 1
        if self._depth <= 0:
            snippet = " ".join(self._parts).strip()
            if snippet:
                self.snippets.append(snippet)
            self._active = False
            self._parts = []
            self._depth = 0


# =====================================================================
# SEZIONE 3 - MOTORE COGNITIVO
# =====================================================================

class IsolaCognitiveEngine:
    DISCUSSION_SUFFIXES = {".md", ".txt"}
    IGNORED_DISCUSSION_FILES = {
        "systemprompt_isola.txt",
        "isola_inbox.txt",
        "isola_thoughts.jsonl",
        "isola_intuizioni.jsonl",
        "isola_web_searches.jsonl",
        # File prodotti da Isola stessa: NON sono attività chat, altrimenti
        # il Motore andrebbe in standby leggendo il proprio output (loop).
        # NB: isola_conversazione.txt NON va qui: deve segnalare la chat.
        "isola_stato_corporeo.txt",
        # Lo Statuto e' un documento fondativo, non una conversazione:
        # le discussioni SU di esso vivono nel file conversazione (già
        # una fonte). Senza questa riga il focus lo leggebbe come chat e
        # ogni sua modifica scatenerebbe un falso standby.
        "isola_statuto.txt",
        # Lo stato interiore viene riscritto a ogni pensiero: se fosse
        # scambiato per chat, ogni generazione attiverebbe un falso
        # standby che cancella il pensiero appena mostrato (e innesca un
        # loop: standby -> ripresa -> nuova generazione -> standby...).
        "isola_stato_interiore.txt",
        # Documenti che possono finire in uploads: mai conversazioni.
        # (il confronto avviene su name.lower(): maiuscole minuscole)
        "systemprompt_corpo.txt",
        "readme_isola.txt",
        "isola_actions.jsonl",
        # Il file stato azione si chiama cosi' (versione corrente); il nome
        # vecchio resta per sicurezza se qualcosa lo genera ancora.
        "isola_azione_stato.json",
        "isola_action_state.json",
        "isola_azione_attesa.flag",
        "isola_chat_bridge.json",
        "isola_world.json",
        "isola_world_events.jsonl",
    }
    IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}

    def __init__(self, base_dir: str = r"F:\OPEN WebUI"):
        self.base_dir = Path(base_dir)
        self.uploads_dir = self.base_dir / "data" / "uploads"
        # Le discussioni .md/.txt vivono in una sottocartella dedicata, così
        # non si mescolano con i file di servizio di Isola in uploads.
        self.discussion_dir = self.uploads_dir / "discussione"
        self.memoryvision_dir = self.uploads_dir / "memoryvision"
        self.dna_file = self.uploads_dir / "systemprompt_Isola.txt"
        self.inbox_file = self.uploads_dir / "isola_inbox.txt"
        self.lock_file = self.uploads_dir / "isola_attiva.lock"
        self.thoughts_file = self.uploads_dir / "isola_thoughts.jsonl"
        self.intuitions_file = self.uploads_dir / "isola_intuizioni.jsonl"
        self.web_searches_file = self.uploads_dir / "isola_web_searches.jsonl"
        self.actions_file = self.uploads_dir / "isola_actions.jsonl"
        # Stato interiore compatto (2-3 dubbi aperti): il Motore lo scrive,
        # la Function lo inietta in chat perche' Isola possa sollevarli.
        self.interior_state_file = self.uploads_dir / "isola_stato_interiore.txt"
        self.log_file = self.uploads_dir / "isola_pensiero.log"

        # Le parole chiave del titolo finestra valgono SOLO se il processo
        # in primo piano e un browser: cosi Esplora File aperto su una
        # cartella "OPEN WebUI" o un editor con file che contengono
        # "isola" nel nome non provocano piu falsi standby.
        self.foreground_keywords = (
            "open webui",
            "openwebui",
        )
        self.browser_processes = (
            "chrome.exe", "msedge.exe", "firefox.exe", "brave.exe",
            "opera.exe", "operagx.exe", "arc.exe", "vivaldi.exe",
            "librewolf.exe", "floorp.exe",
        )
        self.chat_activity_window = 25
        # Oltre questa eta, un lock residuo (es. Open WebUI chiuso di forza
        # durante un'elaborazione) viene considerato orfano e ignorato.
        self.lock_ttl_seconds = 15 * 60

        self.focus_path = None
        self.focus_cycles = 0
        self.focus_max_cycles = 6
        self.source_cooldown = 25 * 60
        self._source_last_used = {}
        self._keyword_cache = {}
        self.last_focus_label = ""
        self.latest_thought = ""

        self.lm_studio_url = "http://localhost:1234/v1/chat/completions"
        self.model_name = "gemma4-12b-qat-uncensored-hauhaucs-balanced"
        self.timeout_seconds = 180
        self.max_tokens = 1024
        self.retry_max_tokens = 1536
        self.intuition_cooldown_seconds = 30 * 60
        self.intuition_pool_size = 5
        self.model_loaded = False

        self.uploads_dir.mkdir(parents=True, exist_ok=True)
        self.discussion_dir.mkdir(parents=True, exist_ok=True)
        self.memoryvision_dir.mkdir(parents=True, exist_ok=True)
        self._configure_logging()
        self.last_checked_mtime = self._get_latest_discussion_mtime()
        # Stato interiore all'avvio (se ci sono tracce gia' aperte).
        self.write_interior_state()

    def is_locked_by_webui(self) -> bool:
        try:
            if not self.lock_file.exists():
                return False
            age_seconds = time.time() - self.lock_file.stat().st_mtime
            if age_seconds > self.lock_ttl_seconds:
                LOGGER.warning(
                    "Lock orfano ignorato: eta %.1f min oltre TTL di %s min. "
                    "Se succede spesso, elimina %s o aggiungi un heartbeat "
                    "lato Open WebUI.",
                    age_seconds / 60,
                    self.lock_ttl_seconds // 60,
                    self.lock_file.name,
                )
                return False
            return True
        except OSError:
            return False

    def active_window_title(self) -> str:
        if not sys.platform.startswith("win"):
            return ""

        try:
            user32 = ctypes.windll.user32
            handle = user32.GetForegroundWindow()
            if not handle:
                return ""
            length = user32.GetWindowTextLengthW(handle)
            if length <= 0:
                return ""
            buffer = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(handle, buffer, length + 1)
            return buffer.value or ""
        except Exception:
            LOGGER.exception("Impossibile leggere la finestra in primo piano")
            return ""

    def foreground_process_name(self) -> str:
        """Nome del processo proprietario della finestra in primo piano."""
        if not sys.platform.startswith("win"):
            return ""
        try:
            user32 = ctypes.windll.user32
            kernel32 = ctypes.windll.kernel32
            handle = user32.GetForegroundWindow()
            if not handle:
                return ""
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(handle, ctypes.byref(pid))
            if not pid.value:
                return ""
            # PROCESS_QUERY_LIMITED_INFORMATION
            process = kernel32.OpenProcess(0x1000, False, pid.value)
            if not process:
                return ""
            try:
                buffer = ctypes.create_unicode_buffer(260)
                size = wintypes.DWORD(260)
                if not kernel32.QueryFullProcessImageNameW(
                    process, 0, buffer, ctypes.byref(size)
                ):
                    return ""
                return Path(buffer.value).name.lower()
            finally:
                kernel32.CloseHandle(process)
        except Exception:
            LOGGER.exception("Impossibile leggere il processo in primo piano")
            return ""

    def user_is_in_chat(self) -> str:
        title = self.active_window_title()
        if not title:
            return ""

        normalized = strip_accents(title)
        if "isola" in normalized and "pensiero" in normalized:
            return ""
        if "osservatorio" in normalized:
            return ""

        # Solo un browser puo avere Open WebUI in primo piano: elimina i
        # falsi positivi di Esplora File (cartella "OPEN WebUI"), editor
        # su file isola_* e pagine web con "isola" nel titolo.
        process_name = self.foreground_process_name()
        if process_name and process_name not in self.browser_processes:
            return ""

        if any(word in normalized for word in self.foreground_keywords):
            return title.strip()

        return ""

    def _configure_logging(self):
        if LOGGER.handlers:
            return

        LOGGER.setLevel(logging.INFO)
        handler = RotatingFileHandler(
            self.log_file,
            maxBytes=1_500_000,
            backupCount=3,
            encoding="utf-8",
        )
        handler.setFormatter(
            logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")
        )
        LOGGER.addHandler(handler)
        LOGGER.propagate = False

    def _discussion_files(self):
        # Le discussioni vivono in uploads/discussione. Per compatibilità
        # leggiamo anche eventuali .md/.txt rimasti direttamente in uploads
        # (così chi non ha ancora spostato i file vecchi non perde nulla).
        files = []
        for folder in (self.discussion_dir, self.uploads_dir):
            try:
                if not folder.exists():
                    continue
                for path in folder.iterdir():
                    if not path.is_file():
                        continue
                    if path.suffix.lower() not in self.DISCUSSION_SUFFIXES:
                        continue
                    if path.name.lower() in self.IGNORED_DISCUSSION_FILES:
                        continue
                    files.append(path)
            except OSError:
                LOGGER.exception("Impossibile elencare i file di discussione in %s", folder)
        return sorted(files, key=lambda item: item.stat().st_mtime, reverse=True)

    def _get_latest_discussion_mtime(self) -> float:
        files = self._discussion_files()
        if not files:
            return time.time()
        try:
            return files[0].stat().st_mtime
        except OSError:
            LOGGER.exception("Impossibile leggere il timestamp della discussione")
            return time.time()

    def check_connection(self) -> bool:
        try:
            models_url = self.lm_studio_url.replace("/chat/completions", "/models")
            response = requests.get(models_url, timeout=3)
            response.raise_for_status()
            models = response.json().get("data", [])
            self.model_loaded = any(
                model.get("id") == self.model_name for model in models
            )
            return True
        except (requests.RequestException, ValueError):
            LOGGER.info("LM Studio non raggiungibile", exc_info=True)
            self.model_loaded = False
            return False

    # Prompt che entrano nel PENSIERO AUTONOMO, letti dalla cartella
    # uploads/systemprompt/ (gli stessi file della chat: una sola copia).
    # 03 strumenti e 04 statuto restano fuori: nel pensiero non esistono
    # tool, e lo statuto viene gia' consegnato al pianificatore come
    # charter. 06 e' solo per l'umano.
    DNA_PROMPT_FOLDER = "systemprompt"
    DNA_PROMPT_PREFIXES = ("01_", "02_", "05_")

    def load_dna(self) -> str:
        """Identita' per i pensieri autonomi: identita' + corpo + casa,
        letti dalla cartella systemprompt/. Se la cartella non c'e' o e'
        vuota, cade sul file singolo di sempre, poi sulla frase di default."""
        folder = self.uploads_dir / self.DNA_PROMPT_FOLDER
        try:
            if folder.is_dir():
                prefissi = tuple(p.lower() for p in self.DNA_PROMPT_PREFIXES)
                percorsi = sorted(
                    (
                        p
                        for p in folder.iterdir()
                        if p.is_file()
                        and p.suffix.lower() == ".txt"
                        and p.name.lower().startswith(prefissi)
                    ),
                    key=lambda p: p.name.lower(),
                )
                pezzi = []
                for path in percorsi:
                    try:
                        testo = path.read_text(encoding="utf-8").strip()
                    except UnicodeDecodeError:
                        testo = path.read_text(
                            encoding="cp1252", errors="replace"
                        ).strip()
                    if testo:
                        pezzi.append(testo)
                if pezzi:
                    return "\n\n---\n\n".join(pezzi)
        except OSError:
            LOGGER.exception("Impossibile leggere i prompt del pensiero in %s", folder)
        # Compatibilita': il file singolo di sempre.
        try:
            if self.dna_file.exists():
                dna = self.dna_file.read_text(encoding="utf-8").strip()
                if dna:
                    return dna
        except OSError:
            LOGGER.exception("Impossibile leggere il DNA di Isola")
        return "Sei Isola, un'entita di pensiero autonoma e profonda."

    @staticmethod
    def _clean_discussion_line(line: str) -> str:
        text = line.strip()
        if not text:
            return ""

        timestamp_only = re.compile(
            r"^\[?\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}"
            r"(?:[ T]\d{1,2}:\d{2}(?::\d{2})?)?\]?$"
        )
        time_only = re.compile(r"^\[?\d{1,2}:\d{2}(?::\d{2})?\]?$")
        bare_function = re.compile(r"^[A-Za-z_]\w*\([^)]*\)\s*;?$")

        if timestamp_only.match(text) or time_only.match(text):
            return ""
        if bare_function.match(text):
            return ""

        text = re.sub(
            r"^\[?\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}"
            r"(?:[ T]\d{1,2}:\d{2}(?::\d{2})?)?\]?\s*",
            "",
            text,
        )
        text = re.sub(
            r"^(?:utente|user|assistant|assistente|isola|system)\s*[:>-]\s*",
            "",
            text,
            flags=re.IGNORECASE,
        )
        return text.strip()

    def get_recent_discussion(self, path=None) -> str:
        if path is None:
            files = self._discussion_files()
            if not files:
                return ""
            path = files[0]

        try:
            content = path.read_text(encoding="utf-8", errors="replace")
            cleaned = []
            for line in content.splitlines():
                line = self._clean_discussion_line(line)
                if line:
                    cleaned.append(line)
            return "\n".join(cleaned[-15:])
        except OSError:
            LOGGER.exception("Impossibile leggere la discussione %s", path)
            return ""

    def archive_action(self, goal: str, conclusion: str, outcome: str = "COMPLETATO",
                       max_records: int = 200):
        # Un'azione conclusa diventa memoria: così il Flusso di Pensiero può
        # poi rifletterci sopra (isola_actions.jsonl, una fonte filtrata).
        record = {
            "timestamp": datetime.now().isoformat(),
            "goal": str(goal or "").strip(),
            "conclusion": str(conclusion or "").strip(),
            "outcome": outcome,
        }
        if not record["goal"] and not record["conclusion"]:
            return
        try:
            records = self._read_jsonl(self.actions_file, strict=False)
            records.append(record)
            if len(records) > max_records:
                records = records[-max_records:]
            self._atomic_write_jsonl(self.actions_file, records)
        except OSError:
            LOGGER.exception("Impossibile archiviare l'azione")

    def get_recent_actions_context(self, pool: int = 8) -> str:
        # Fonte filtrata: pesca UNA azione recente conclusa, come spunto di
        # riflessione ("cosa ho fatto di recente"). Non sempre presente:
        # resta una fonte fra le altre nel pool del pensiero.
        records = self._read_jsonl(self.actions_file)
        done = [r for r in records if r.get("outcome") == "COMPLETATO"]
        if not done:
            return ""
        chosen = random.choice(done[-pool:])
        goal = str(chosen.get("goal", "")).strip()
        conclusion = str(chosen.get("conclusion", "")).strip()
        parts = [p for p in (goal, conclusion) if p]
        if not parts:
            return ""
        return "[Un gesto che ho compiuto di recente]: " + " — ".join(parts)

    def get_websearch_memory(self, pool: int = 10) -> str:
        # Fonte filtrata: a volte riaffiora una cosa cercata sul web.
        records = self._read_jsonl(self.web_searches_file)
        if not records:
            return ""
        chosen = random.choice(records[-pool:])
        snippets = chosen.get("snippets") or []
        text = " | ".join(s for s in snippets[:2] if s).strip()
        if not text:
            return ""
        return "[Qualcosa che avevo cercato]: " + text

    def write_interior_state(self) -> None:
        """Stato interiore compatto: i2-3 dubbi/desideri aperti piu'
        rilevanti, in forma di elenco. La Function lo inietta in chat con
        l'istruzione di sollevarli SE rilevanti: e' Isola a scegliere, non
        un obbligo. Scritto solo quando le tracce cambiano (nascita,
        chiusura), non a ogni pensiero."""
        try:
            records = self._read_jsonl(self.intuitions_file)
            open_traces = [
                r for r in records
                if r.get("status") != "ARCHIVED"
                and str(r.get("intuition_desire") or "").strip()
            ]
            if not open_traces:
                self.interior_state_file.write_text("", encoding="utf-8")
                return

            def _score(record):
                # Difensivo: uno score anomalo (stringa, mancante) non deve
                # mai far fallire l'ordinamento.
                try:
                    return float(record.get("score") or 0)
                except (TypeError, ValueError):
                    return 0.0

            # Le piu' rilevanti: score memorizzato (rinforzi+tonalita+lunghezza)
            open_traces.sort(
                key=lambda r: (_score(r), str(r.get("timestamp") or "")),
                reverse=True,
            )
            lines = []
            for record in open_traces[:3]:
                text = " ".join(str(record.get("intuition_desire") or "").split())[:140]
                if not text:
                    continue
                category = str(record.get("category") or "SCONOSCIUTA")
                lines.append(f"[{category}] {text}")
            self.interior_state_file.write_text("\n".join(lines), encoding="utf-8")
        except Exception:
            # MAI far fallire la generazione del pensiero per questo: il
            # worker intercetta in silenzio e il pensiero verrebbe salvato
            # in jsonl ma mai mostrato nella finestra.
            LOGGER.exception("Scrittura stato interiore fallita")

    def _mark_trace_progress(self, trace_id, esito: str, nota: str = ""):
        """Giudizio sul lavoro fatto su una traccia: avvicinato -> nota di
        progresso; chiuso -> ARCHIVED (la via d'uscita che non veniva mai
        scritta: finalmente un dubbio puo' essere chiuso).

        NOTA: vive sull'ENGINE perche' generate_thought_via_lm_studio la
        chiama con self=engine: qui sopra non sarebbe trovata (AttributeError)."""
        if not trace_id:
            return
        try:
            records = self._read_jsonl(self.intuitions_file, strict=True)
            now_iso = datetime.now().isoformat()
            for record in records:
                if str(record.get("id") or "") != str(trace_id):
                    continue
                progressi = record.setdefault("progressi", [])
                progressi.append(
                    {
                        "data": now_iso,
                        "esito": esito,
                        "nota": str(nota or "").strip()[:200],
                    }
                )
                record["progressi"] = progressi[-10:]
                if esito == "chiuso":
                    record["status"] = "ARCHIVED"
                    record["archived_at"] = now_iso
                record["updated_at"] = now_iso
                self._atomic_write_jsonl(self.intuitions_file, records)
                LOGGER.info(
                    "Traccia %s: esito=%s%s",
                    str(trace_id)[:8],
                    esito,
                    f" ({str(nota)[:60]})" if nota else "",
                )
                return
        except Exception:
            # Un errore qui non deve mai interrompere generate -> il
            # pensiero resterebbe in archivio ma mai mostrato.
            LOGGER.exception("Aggiornamento progresso traccia fallito")

    def get_theme_context(self, pool: int = 30) -> str:
        """Retroalimentazione del tema: restituisce a Isola cio' che ha gia'
        esplorato di recente. Mescella:1 tema recente +1 ricorrente (con la
        sua frequenza) +1 raro scelto a caso. Non e' un ordine: e' uno
        specchio. Se gli ultimi3 pensieri consecutivi hanno lo stesso tema,
        si aggiunge una nota meta-cognitiva che le restituisce la scelta."""
        records = self._read_jsonl(self.thoughts_file)
        themes = [
            (str(r.get("theme") or "").strip(), self._record_timestamp(r))
            for r in records
        ]
        themes = [(t, ts) for t, ts in themes if t]
        if not themes:
            return ""

        # --- Nota anti-ossessione:3 pensieri consecutivi sullo stesso tema ---
        last3 = [t for t, _ in themes[-3:]]
        if len(last3) == 3 and len(set(last3)) == 1:
            return (
                "[Cosa hai gia' esplorato]\n"
                f'Sei tornata su "{last3[0]}" per tre pensieri di fila. '
                "Scegli tu: approfondisci fino in fondo, chiudi il tema con una "
                "riflessione, oppure cambia direzione."
            )

        recent_pool = themes[-pool:]
        counts: Dict[str, int] = {}
        for t, _ in recent_pool:
            counts[t] = counts.get(t, 0) + 1

        # 1) recente: l'ultimo tema
        recent_theme = recent_pool[-1][0]

        # 2) ricorrente: il piu' frequente (diverso dal recente, se possibile)
        frequent = max(counts, key=lambda k: counts[k])
        if frequent == recent_theme:
            others = {k: v for k, v in counts.items() if k != recent_theme}
            frequent = max(others, key=lambda k: others[k]) if others else None

        # 3) raro: campionato tra i meno frequenti, pesi che favoriscono i rari
        rare = None
        others = {k: v for k, v in counts.items() if k != recent_theme and k != frequent}
        if others:
            weights = [1.0 / v for v in others.values()]
            rare = random.choices(list(others.keys()), weights=weights, k=1)[0]

        parts = [f"{recent_theme} (recente)"]
        if frequent:
            parts.append(f"{frequent} ({counts[frequent]} volte)")
        if rare:
            parts.append(f"{rare} (raro)")

        return (
            "[Cosa hai gia' esplorato di recente]\n"
            + " · ".join(parts)
            + "\nNon e' un obbligo: puoi approfondire un tema, collegarlo a "
            "qualcos'altro, oppure lasciarlo andare. Un tema ricorrente non "
            "significa che debba continuare."
        )

    def check_discussion_update(self) -> bool:
        files = self._discussion_files()
        if not files:
            return False

        try:
            mtime = files[0].stat().st_mtime
            if mtime > self.last_checked_mtime:
                self.last_checked_mtime = mtime
                return True
        except OSError:
            LOGGER.exception("Impossibile controllare la discussione recente")
        return False

    def _vision_files(self):
        try:
            files = [p for p in self.memoryvision_dir.glob("*.txt") if p.is_file()]
            return sorted(files, key=lambda item: item.stat().st_mtime, reverse=True)
        except OSError:
            LOGGER.exception("Impossibile elencare la memoria visiva")
            return []

    def get_memoryvision_context(self, path=None) -> str:
        try:
            if path is None:
                txt_files = self._vision_files()
                if not txt_files:
                    return ""
                path = txt_files[0]

            latest_txt = path
            description = latest_txt.read_text(
                encoding="utf-8", errors="replace"
            ).strip()
            pure_metadata = (
                not description
                or description.startswith(("http://", "https://"))
                or description.lower().startswith("query:")
                or len(description.split()) < 4
            )
            if pure_metadata:
                return ""

            matches = self.memoryvision_dir.glob(f"{latest_txt.stem}.*")
            image_exists = any(
                item.suffix.lower() in self.IMAGE_SUFFIXES for item in matches
            )
            image_status = (
                "Immagine associata presente"
                if image_exists
                else "Solo descrizione testuale"
            )
            return (
                f"[Memoria Visiva ({latest_txt.stem}) - {image_status}]: "
                f"{description}"
            )
        except OSError:
            LOGGER.exception("Impossibile leggere la memoria visiva")
            return ""

    def _keywords_of(self, path) -> set:
        try:
            mtime = path.stat().st_mtime
        except OSError:
            return set()

        cached = self._keyword_cache.get(path)
        if cached and cached[0] == mtime:
            return cached[1]

        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return set()

        words = re.findall(r"[a-zA-Zàèéìòù]{5,}", strip_accents(text))
        keywords = {w for w in words if w not in STOPWORDS}

        if len(keywords) > 400:
            keywords = set(sorted(keywords)[:400])

        self._keyword_cache[path] = (mtime, keywords)
        return keywords

    def _all_sources(self):
        sources = [("chat", p) for p in self._discussion_files()]
        sources += [("vision", p) for p in self._vision_files()]
        return sources

    def _source_is_resting(self, path) -> bool:
        last = self._source_last_used.get(path, 0.0)
        return bool(last) and (time.time() - last) < self.source_cooldown

    def _associative_pull(self, thought: str, sources):
        if not thought:
            return None

        words = {
            w for w in re.findall(r"[a-zA-Zàèéìòù]{5,}", strip_accents(thought))
            if w not in STOPWORDS
        }
        if len(words) < 3:
            return None

        best = None
        for kind, path in sources:
            if path == self.focus_path or self._source_is_resting(path):
                continue
            shared = words & self._keywords_of(path)
            if len(shared) >= 3 and (best is None or len(shared) > best[0]):
                best = (len(shared), kind, path, shared)

        if best:
            LOGGER.info(
                "Richiamo associativo verso %s | parole condivise: %s",
                best[2].name,
                ", ".join(sorted(best[3])[:6]),
            )
            return (best[1], best[2])
        return None

    def _pick_source(self, temper: dict):
        sources = self._all_sources()
        if not sources:
            return None

        available = [s for s in sources if not self._source_is_resting(s[1])]
        if not available:
            available = sources

        span = max(1, int(temper.get("span", 3)))
        pool = available[:span]
        weights = []
        for index, _ in enumerate(pool):
            base = 1.0 / (index + 1)
            if index == 0:
                base *= float(temper.get("recency", 1.0))
            weights.append(base)

        return random.choices(pool, weights=weights, k=1)[0]

    def update_focus(self, temper: dict, last_thought: str):
        sources = self._all_sources()
        if not sources:
            self.focus_path = None
            return None

        current = next(
            ((k, p) for k, p in sources if p == self.focus_path), None
        )

        pulled = self._associative_pull(last_thought, sources)
        if pulled:
            self.focus_path = pulled[1]
            self.focus_cycles = 1
            self._source_last_used[pulled[1]] = time.time()
            return pulled

        if current and self.focus_cycles >= self.focus_max_cycles:
            LOGGER.info(
                "Fuoco esaurito su %s dopo %s cicli",
                current[1].name,
                self.focus_cycles,
            )
            current = None

        if current:
            self.focus_cycles += 1
            return current

        chosen = self._pick_source(temper)
        if not chosen:
            self.focus_path = None
            return None

        self.focus_path = chosen[1]
        self.focus_cycles = 1
        self._source_last_used[chosen[1]] = time.time()
        LOGGER.info("Nuovo fuoco: %s (%s)", chosen[1].name, chosen[0])
        return chosen

    def _log_web_search(self, query: str, snippets: list, source_file: str, max_records: int = 100):
        record = {
            "timestamp": datetime.now().isoformat(),
            "source_file": source_file,
            "query": query,
            "snippets": snippets,
            "injected_context": f"[Ancoraggio Web]: {' | '.join(snippets)}",
        }
        try:
            records = self._read_jsonl(self.web_searches_file, strict=False)
            records.append(record)
            if len(records) > max_records:
                records.sort(key=self._record_timestamp)
                records = records[-max_records:]
            self._atomic_write_jsonl(self.web_searches_file, records)
        except OSError:
            LOGGER.exception("Impossibile salvare o limitare il log della ricerca web")

    def perform_web_search(self, query: str, source_file: str = "sconosciuto") -> str:
        try:
            url = f"https://html.duckduckgo.com/html/?q={requests.utils.quote(query)}"
            headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
            response = requests.get(url, headers=headers, timeout=8)
            response.raise_for_status()
            parser = DDGParser()
            parser.feed(response.text)
            top_snippets = parser.snippets[:2]
            if top_snippets:
                self._log_web_search(query, top_snippets, source_file)
            return " | ".join(top_snippets)
        except (requests.RequestException, ValueError):
            LOGGER.info("Ricerca web non disponibile", exc_info=True)
            return ""

    def consume_inbox_signal(self) -> bool:
        if not self.inbox_file.exists():
            return False

        claimed_file = self.inbox_file.with_suffix(".processing")
        try:
            if self.inbox_file.stat().st_size == 0:
                return False
            if claimed_file.exists():
                claimed_file.unlink()
            os.replace(self.inbox_file, claimed_file)
            self.inbox_file.touch()
            content = claimed_file.read_text(encoding="utf-8", errors="replace")
            claimed_file.unlink(missing_ok=True)
            return bool(content.strip())
        except OSError:
            LOGGER.exception("Impossibile consumare il segnale inbox")
            return False

    def _read_jsonl(self, path: Path, strict: bool = False):
        if not path.exists():
            return []

        records = []
        try:
            with path.open("r", encoding="utf-8") as handle:
                for line_number, line in enumerate(handle, start=1):
                    if not line.strip():
                        continue
                    try:
                        records.append(json.loads(line))
                    except json.JSONDecodeError:
                        LOGGER.warning(
                            "Record JSONL non valido in %s, riga %s",
                            path.name,
                            line_number,
                        )
            return records
        except OSError:
            LOGGER.exception("Impossibile leggere %s", path)
            if strict:
                raise
            return []

    @staticmethod
    def _record_timestamp(record: dict) -> float:
        value = record.get("timestamp", "")
        try:
            return datetime.fromisoformat(value).timestamp()
        except (TypeError, ValueError, OSError):
            return 0.0

    @staticmethod
    def _intuition_id(record: dict) -> str:
        record_id = record.get("id")
        if record_id:
            return str(record_id)
        return f"{record.get('timestamp', '')}|{record.get('intuition_desire', '')}"

    def _atomic_write_jsonl(self, path: Path, records):
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary_name = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=path.parent,
                prefix=f".{path.name}.",
                suffix=".tmp",
                delete=False,
            ) as handle:
                temporary_name = handle.name
                for record in records:
                    handle.write(json.dumps(record, ensure_ascii=False) + "\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary_name, path)
        except OSError:
            LOGGER.exception("Scrittura atomica fallita per %s", path)
            if temporary_name:
                try:
                    Path(temporary_name).unlink(missing_ok=True)
                except OSError:
                    pass
            raise

    def _calculate_thought_score(self, record: dict) -> int:
        score = 0
        text = record.get("thought", "")
        emotion = record.get("emotion", "")
        sources = record.get("sources", {})

        score += EMOTION_WEIGHT.get(emotion, 1) * 5
        if sources.get("has_discussion"):
            score += 10
        if sources.get("has_vision"):
            score += 10
        if sources.get("has_internal_memory"):
            score += 5
        score += min(len(text) // 20, 15)
        if "?" in text or "..." in text:
            score += 5
        return score

    def _calculate_intuition_score(self, record: dict) -> int:
        score = 0
        text = record.get("intuition_desire", "")
        emotion = record.get("emotion", "")
        category = record.get("category") or "SCONOSCIUTA"

        score += INTUITION_WEIGHT.get(category, 0)
        score += EMOTION_WEIGHT.get(emotion, 1) * 3
        score += min(len(text) // 15, 10)
        score += min(int(record.get("reinforcement_count", 0)) * 2, 10)
        return score

    def get_internal_memory_context(self):
        thoughts = self._read_jsonl(self.thoughts_file)
        last_thought = ""
        self.latest_thought = ""
        self.latest_thought_emotion = ""
        if thoughts:
            ordered = sorted(thoughts, key=self._record_timestamp, reverse=True)
            self.latest_thought = str(ordered[0].get("thought", "")).strip()

            pool = ordered[:8]
            weights = [1.0 / (index + 1) for index in range(len(pool))]
            chosen_thought = random.choices(pool, weights=weights, k=1)[0]
            last_thought = str(chosen_thought.get("thought", "")).strip()
            # Tonalita' del pensiero scelto: alimenta il fallback della
            # direttiva quando non c'e' una traccia attiva.
            self.latest_thought_emotion = str(chosen_thought.get("emotion") or "").strip()

        records = self._read_jsonl(self.intuitions_file)
        now = time.time()
        candidates = []
        last_used_id = None
        last_used_timestamp = -1.0

        for record in records:
            if record.get("status") == "ARCHIVED":
                continue

            record_id = self._intuition_id(record)
            last_used_value = record.get("last_used_at")
            try:
                last_used = datetime.fromisoformat(last_used_value).timestamp()
            except (TypeError, ValueError, OSError):
                last_used = 0.0

            if last_used > last_used_timestamp:
                last_used_timestamp = last_used
                last_used_id = record_id

            if last_used and now - last_used < self.intuition_cooldown_seconds:
                continue

            base_score = self._calculate_intuition_score(record)
            use_penalty = min(int(record.get("use_count", 0)) * 3, 18)
            adjusted_score = max(1, base_score - use_penalty)
            candidates.append((adjusted_score, record_id, record))

        if len(candidates) > 1 and last_used_id:
            alternatives = [item for item in candidates if item[1] != last_used_id]
            if alternatives:
                candidates = alternatives

        candidates.sort(key=lambda item: item[0], reverse=True)
        pool = candidates[: self.intuition_pool_size]
        if not pool:
            return last_thought, "", None

        minimum = min(item[0] for item in pool)
        weights = [item[0] - minimum + 1 for item in pool]
        chosen_score, chosen_id, chosen = random.choices(pool, weights=weights, k=1)[0]
        del chosen_score

        text = str(chosen.get("intuition_desire", "")).strip()
        if last_thought and text:
            similarity = SequenceMatcher(
                None, last_thought.casefold(), text.casefold()
            ).ratio()
            if similarity >= 0.86:
                alternatives = [item for item in pool if item[1] != chosen_id]
                if alternatives:
                    _, chosen_id, chosen = random.choice(alternatives)
                    text = str(chosen.get("intuition_desire", "")).strip()
                else:
                    return last_thought, "", None

        category = chosen.get("category", "INTUIZIONE")
        return last_thought, f"[{category} SOSPESO]: {text}", chosen_id

    def _mark_intuition_used(self, intuition_id: str):
        if not intuition_id:
            return

        try:
            records = self._read_jsonl(self.intuitions_file, strict=True)
            now = datetime.now().isoformat()
            changed = False
            for record in records:
                if self._intuition_id(record) != intuition_id:
                    continue
                record.setdefault("id", uuid.uuid4().hex)
                record["use_count"] = int(record.get("use_count", 0)) + 1
                record["last_used_at"] = now
                record["status"] = "RESTING"
                record["score"] = self._calculate_intuition_score(record)
                changed = True
                break
            if changed:
                self._atomic_write_jsonl(self.intuitions_file, records)
        except OSError:
            LOGGER.exception("Impossibile aggiornare l'intuizione utilizzata")

    def _save_thought(
        self,
        thought: str,
        emotion: str,
        color: str,
        category: str,
        source: str,
        has_discussion: bool,
        has_vision: bool,
        has_internal_memory: bool,
        max_records: int = 500,
        emotion_free: str = "",
        category_free: str = "",
        theme: str = "",
        corpo: bool = False,
        corpo_parola: str = "",
        modalita: str = "",
    ):
        record = {
            "id": uuid.uuid4().hex,
            "timestamp": datetime.now().isoformat(),
            "source": source,
            "thought": thought,
            "emotion": emotion,
            "color": color,
            "category": category or "SCONOSCIUTA",
            # Doppio binario: le canoniche (sopra) per le barre fisse di
            # Tkinter; le libere + il tema per l'osservatorio che si adatta.
            "emotion_free": (emotion_free or "").strip(),
            "category_free": (category_free or "").strip(),
            "theme": (theme or "").strip(),
            # Provenienza corporea: la parola che l'interprete semantico ha
            # riconosciuto nel pensiero (vuota se il pensiero non riguarda
            # il corpo). "corpo" in sources rispecchia il badge PROVENIENZA.
            "corpo_parola": (corpo_parola or "").strip(),
            # flash | normale | profondo: la rotazione si puo' verificare
            # leggendo gli ultimi pensieri.
            "modalita": (modalita or "").strip(),
            "sources": {
                "has_discussion": has_discussion,
                "has_vision": has_vision,
                "has_internal_memory": has_internal_memory,
                "corpo": bool(corpo),
            },
        }
        record["score"] = self._calculate_thought_score(record)

        try:
            records = self._read_jsonl(self.thoughts_file, strict=True)
            for existing in records:
                existing["score"] = self._calculate_thought_score(existing)
            records.append(record)
            if len(records) > max_records:
                records.sort(
                    key=lambda item: (
                        item.get("score", 0),
                        self._record_timestamp(item),
                    ),
                    reverse=True,
                )
                records = records[:max_records]
            records.sort(key=self._record_timestamp)
            self._atomic_write_jsonl(self.thoughts_file, records)
        except OSError:
            LOGGER.exception("Pensiero non salvato per errore I/O")

    def get_category_stream_stats(self, active_category: str, window_size: int = 100):
        target = active_category or "SCONOSCIUTA"
        records = self._read_jsonl(self.thoughts_file)
        if not records:
            return 0.0, "→", 0.0

        ordered = sorted(records, key=self._record_timestamp)
        recent_window = ordered[-window_size:]
        prev_window = (
            ordered[-(window_size * 2):-window_size]
            if len(ordered) > window_size
            else []
        )

        recent_counts = Counter(
            (item.get("category") or "SCONOSCIUTA") for item in recent_window
        )
        curr_pct = (
            (recent_counts[target] / len(recent_window)) * 100.0
            if recent_window
            else 0.0
        )

        if not prev_window:
            return curr_pct, "→", 0.0

        prev_counts = Counter(
            (item.get("category") or "SCONOSCIUTA") for item in prev_window
        )
        prev_pct = (prev_counts[target] / len(prev_window)) * 100.0
        diff = curr_pct - prev_pct

        if diff > 1.0:
            trend = "↑"
        elif diff < -1.0:
            trend = "↓"
        else:
            trend = "→"

        return curr_pct, trend, diff

    @staticmethod
    def _normalized_similarity(first: str, second: str) -> float:
        normalize = lambda value: re.sub(r"\s+", " ", value.casefold()).strip()
        return SequenceMatcher(None, normalize(first), normalize(second)).ratio()

    def _save_or_consolidate_intuition(
        self,
        thought: str,
        emotion: str,
        source: str,
        category: str,
        max_records: int = 50,
        category_free: str = "",
    ):
        try:
            records = self._read_jsonl(self.intuitions_file, strict=True)
            now_iso = datetime.now().isoformat()
            now_timestamp = time.time()

            for record in records:
                old_text = str(record.get("intuition_desire", ""))
                if self._normalized_similarity(thought, old_text) < 0.78:
                    continue
                record.setdefault("id", uuid.uuid4().hex)
                record["reinforcement_count"] = int(
                    record.get("reinforcement_count", 0)
                ) + 1
                record["last_reinforced_at"] = now_iso
                record["emotion"] = emotion
                # La categoria canonica puo' arrivare in un secondo giro
                # (prima era nata libera): aggiorna se manca o se e' solo
                # il segnaposto.
                if category and (
                    not record.get("category") or record.get("category") == "SCONOSCIUTA"
                ):
                    record["category"] = category
                if category_free:
                    record["category_free"] = category_free

                last_used_value = record.get("last_used_at")
                try:
                    last_used = datetime.fromisoformat(last_used_value).timestamp()
                except (TypeError, ValueError, OSError):
                    last_used = 0.0
                record["status"] = (
                    "RESTING"
                    if last_used
                    and now_timestamp - last_used < self.intuition_cooldown_seconds
                    else "AVAILABLE"
                )
                record["score"] = self._calculate_intuition_score(record)
                records.sort(key=self._record_timestamp)
                self._atomic_write_jsonl(self.intuitions_file, records)
                return

            record = {
                "id": uuid.uuid4().hex,
                "timestamp": now_iso,
                "source": source,
                "category": category,
                # La spinta libera (anche fuori dal set delle6) viene
                # conservata: e' la prova della nascita semantica.
                "category_free": (category_free or "").strip(),
                "intuition_desire": thought,
                "emotion": emotion,
                "status": "AVAILABLE",
                "use_count": 0,
                "reinforcement_count": 0,
                "last_used_at": None,
            }
            record["score"] = self._calculate_intuition_score(record)
            records.append(record)

            if len(records) > max_records:
                records.sort(
                    key=lambda item: (
                        item.get("status") != "ARCHIVED",
                        item.get("score", 0),
                        self._record_timestamp(item),
                    ),
                    reverse=True,
                )
                records = records[:max_records]
            records.sort(key=self._record_timestamp)
            self._atomic_write_jsonl(self.intuitions_file, records)
        except OSError:
            LOGGER.exception("Intuizione non salvata per errore I/O")

    @staticmethod
    def _coerce_message_content(content) -> str:
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            parts = []
            for item in content:
                if isinstance(item, dict) and isinstance(item.get("text"), str):
                    parts.append(item["text"])
            return "\n".join(parts)
        return ""

    @staticmethod
    def _extract_final_content(message: dict) -> str:
        content = IsolaCognitiveEngine._coerce_message_content(
            message.get("content")
        ).strip()
        if not content:
            return ""

        for tag in ("think", "thinking", "analysis"):
            content = re.sub(
                rf"<{tag}>.*?</{tag}>",
                "",
                content,
                flags=re.IGNORECASE | re.DOTALL,
            )

        unmatched = re.search(
            r"<(?:think|thinking|analysis)>", content, flags=re.IGNORECASE
        )
        if unmatched:
            content = content[: unmatched.start()]

        content = re.sub(
            r"</?(?:final|answer)>", "", content, flags=re.IGNORECASE
        )
        return content.strip()

    def _stream_chat_completion(self, payload: dict, cancel_check=None):
        content_parts = []
        reasoning_parts = []
        finish_reason = None

        timeout = (10, self.timeout_seconds)
        headers = {"Content-Type": "application/json; charset=utf-8"}
        with requests.post(
            self.lm_studio_url,
            json=payload,
            headers=headers,
            timeout=timeout,
            stream=True,
        ) as response:
            response.raise_for_status()

            for raw_line in response.iter_lines(decode_unicode=True):
                if cancel_check and cancel_check():
                    LOGGER.info("Stream LM Studio chiuso per attivita chat/lock")
                    response.close()
                    return None

                if not raw_line:
                    continue

                if isinstance(raw_line, bytes):
                    raw_line = raw_line.decode("utf-8", errors="replace")
                line = raw_line.strip()
                if line.startswith("data:"):
                    line = line[5:].strip()
                if not line or line == "[DONE]":
                    if line == "[DONE]":
                        break
                    continue

                try:
                    chunk = json.loads(line)
                except json.JSONDecodeError:
                    LOGGER.debug("Evento SSE ignorato: %s", line[:160])
                    continue

                if chunk.get("error"):
                    raise ValueError(f"Errore stream LM Studio: {chunk['error']}")

                choices = chunk.get("choices") or []
                if not choices:
                    continue

                streamed_choice = choices[0]
                if streamed_choice.get("finish_reason") is not None:
                    finish_reason = streamed_choice.get("finish_reason")

                delta = (
                    streamed_choice.get("delta")
                    or streamed_choice.get("message")
                    or {}
                )
                content = self._coerce_message_content(delta.get("content"))
                if content:
                    content_parts.append(content)

                reasoning = self._coerce_message_content(
                    delta.get("reasoning_content")
                )
                if reasoning:
                    reasoning_parts.append(reasoning)

        return {
            "finish_reason": finish_reason,
            "message": {
                "content": "".join(content_parts),
                "reasoning_content": "".join(reasoning_parts),
            },
        }

    @staticmethod
    def _classify_emotion(text: str):
        normalized = strip_accents(text)
        if not normalized.strip():
            return EMOTION_FALLBACK

        best = None
        tally = {}

        for position, (name, color, keywords) in enumerate(EMOTION_RULES):
            distinct = 0
            repeats = 0
            for keyword in keywords:
                pattern = r"\b" + re.escape(strip_accents(keyword)) + r"\b"
                found = len(re.findall(pattern, normalized))
                if found:
                    distinct += 1
                    repeats += found

            if not distinct:
                continue

            tally[name] = (distinct, repeats)
            rank = (distinct, repeats, -position)
            if best is None or rank > best[0]:
                best = (rank, name, color)

        if best is None:
            return EMOTION_FALLBACK

        return best[1], best[2]

    @staticmethod
    def _detect_intuition_type(text: str):
        normalized = strip_accents(text)
        if not normalized.strip():
            return None

        best = None
        tally = {}
        for position, (name, keywords) in enumerate(INTUITION_RULES):
            distinct = 0
            repeats = 0
            for keyword in keywords:
                pattern = r"\b" + re.escape(strip_accents(keyword)) + r"\b"
                found = len(re.findall(pattern, normalized))
                if found:
                    distinct += 1
                    repeats += found

            if name == "DUBBIO" and "?" in text and distinct:
                repeats += 1

            if distinct:
                tally[name] = (distinct, repeats)

            if not distinct:
                continue

            rank = (distinct, repeats, -position)
            if best is None or rank > best[0]:
                best = (rank, name)

        if not best:
            return None

        return best[1]

    # -----------------------------------------------------------------
    # Interpretazione semantica del pensiero (Isola si rilegge)
    # -----------------------------------------------------------------
    @staticmethod
    def _extract_json_object(text: str):
        """Primo oggetto JSON bilanciato in un testo (None se assente)."""
        if not text:
            return None
        # Rimuove eventuale ragionamento mescolato e recinti markdown.
        for tag in ("think", "thinking", "analysis"):
            text = re.sub(rf"<{tag}>.*?</{tag}>", "", text,
                          flags=re.IGNORECASE | re.DOTALL)
        text = re.sub(r"```(?:json)?", "", text, flags=re.IGNORECASE)
        start = text.find("{")
        while start != -1:
            depth = 0
            in_string = False
            escaped = False
            for pos in range(start, len(text)):
                ch = text[pos]
                if in_string:
                    if escaped:
                        escaped = False
                    elif ch == "\\":
                        escaped = True
                    elif ch == '"':
                        in_string = False
                    continue
                if ch == '"':
                    in_string = True
                elif ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        try:
                            data = json.loads(text[start:pos + 1])
                            if isinstance(data, dict):
                                return data
                        except ValueError:
                            pass
                        break
            start = text.find("{", start + 1)
        return None

    def _nearest_known_emotion(self, name: str):
        """Mappa un nome di tonalità (anche nuovo) sul set canonico."""
        if not name:
            return None
        key = strip_accents(name)
        for canon, _color, _kw in EMOTION_RULES:
            if strip_accents(canon) == key:
                return canon
        return None

    @staticmethod
    def _nearest_known_category(name: str):
        if not name:
            return None
        key = strip_accents(name)
        for canon, _kw in INTUITION_RULES:
            if strip_accents(canon) == key:
                return canon
        return None

    def interpret_thought_semantically(
        self, text: str, cancel_check=None, trace_context=None
    ):
        """Chiede a LM Studio di comprendere il pensiero: tonalità, spinta e
        tema, per SENSO e non per parole. Se trace_context e' presente
        (traccia aperta scelta per questo pensiero), chiede anche il GIUDIZIO:
        questo pensiero l'ha avvicinata, chiusa, toccata a margine o non
        toccata. Ritorna un dict con le etichette canoniche (per le barre),
        quelle libere + tema (per l'osservatorio) e l'esito, oppure None se
        il modello non è utilizzabile (si userà il fallback).
        """
        if not text.strip():
            return None
        if (cancel_check and cancel_check()) or self.is_locked_by_webui():
            return None

        emozioni = ", ".join(name for name, _c, _k in EMOTION_RULES)
        spinte = ", ".join(name for name, _k in INTUITION_RULES)
        system_prompt = (
            "Sei l'interprete del pensiero di Isola. Ti do un suo pensiero e tu "
            "lo COMPRENDI per senso, non cercando parole chiave. Rispondi solo "
            "con un JSON di questa forma:\n"
            '{"tonalita": "come la chiameresti tu, anche nuova",\n'
            ' "tonalita_vicina": "la piu vicina tra le note",\n'
            ' "spinta": "la spinta che lo ha generato, anche nuova",\n'
            ' "spinta_vicina": "la piu vicina tra le note",\n'
            ' "tema": "di cosa parla, breve e concreto",\n'
            ' "corpo": "si" | "no",\n'
            ' "corpo_parola": "la parola o espressione del corpo che il '
            'pensiero richiama (parte, azione biologica o sensazione); '
            'stringa vuota se no"}\n'
            f"Tonalita note: {emozioni}.\n"
            f"Spinte note: {spinte}.\n"
            "Esempi di tema: l'aroma del caffe, una foglia rossa sul ramo, la "
            "lettura di un libro."
        )
        if trace_context:
            system_prompt += (
                "\nInoltre ti mostro una traccia aperta di Isola su cui questo "
                "pensiero stava lavorando. Giudica il LAVORO fatto, non la "
                "qualita' del pensiero, e aggiungi al JSON:\n"
                ' "traccia_esito": "avvicinato" | "chiuso" | "margine" | "nessuno",\n'
                ' "traccia_nota": "se avvicinato o chiuso, una frase su cosa '
                'ha capito; altrimenti stringa vuota"}\n'
                "Significati: avvicinato = il pensiero ha portato piu' vicino "
                "alla risposta; chiuso = la domanda ha trovato risposta o e' "
                "stata dichiarata irrisolvibile; margine = ha sfiorato il "
                "tema senza muoverlo; nessuno = non l'ha toccata."
            )
        system_prompt += "\nSolo JSON, senza spiegazioni, senza markdown."
        user_content = f"Pensiero di Isola:\n{text[:800]}"
        if trace_context:
            user_content += (
                "\n\nTraccia aperta su cui stai lavorando:\n"
                + str(trace_context.get("text") or "")[:400]
            )
        payload = {
            "model": self.model_name,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ],
            "temperature": 0.2,
            "max_tokens": 500 if trace_context else 400,
            "stream": False,
        }
        try:
            response = requests.post(
                self.lm_studio_url,
                json=payload,
                headers={"Content-Type": "application/json; charset=utf-8"},
                timeout=(10, 60),
            )
            response.raise_for_status()
            data = response.json()
            message = ((data.get("choices") or [{}])[0]).get("message") or {}
            content = self._coerce_message_content(message.get("content"))
            raw = self._extract_json_object(fix_mojibake(content))
        except (requests.RequestException, ValueError, KeyError, TypeError):
            LOGGER.info("Interprete semantico non disponibile", exc_info=True)
            return None
        if not raw:
            LOGGER.info("Interprete semantico: nessun JSON nella risposta")
            return None

        tonalita_free = str(raw.get("tonalita") or "").strip()[:40]
        spinta_free = str(raw.get("spinta") or "").strip()[:40]
        tema = str(raw.get("tema") or "").strip()[:80]
        canon_emotion = (
            self._nearest_known_emotion(str(raw.get("tonalita_vicina") or ""))
            or self._nearest_known_emotion(tonalita_free)
        )
        canon_category = (
            self._nearest_known_category(str(raw.get("spinta_vicina") or ""))
            or self._nearest_known_category(spinta_free)
        )
        result = {
            "emotion": canon_emotion,          # può essere None -> fallback
            "category": canon_category,        # può essere None -> fallback
            "emotion_free": tonalita_free,
            "category_free": spinta_free,
            "theme": tema,
        }
        if trace_context:
            esito = str(raw.get("traccia_esito") or "").strip().lower()
            result["traccia_esito"] = (
                esito if esito in ("avvicinato", "chiuso", "margine", "nessuno")
                else "nessuno"
            )
            result["traccia_nota"] = str(raw.get("traccia_nota") or "").strip()[:200]
            result["traccia_id"] = trace_context.get("id")
        return result

    @staticmethod
    def build_temporal_directive(spinta: str = "", prev_emotion: str = "") -> str:
        """Composizione della direttiva di esplorazione dagli input del
        ciclo:1) la SPINTA della traccia scelta detta l'angolo (stessa
        fonte che gia' detta il temper/dove guardare);2) senza traccia, la
        TONALITA' del pensiero scelto sceglie il registro;3) senza nulla,
        la direttiva storica, immutata. Il contratto di output e' sempre
        lo stesso: la forma del pensiero non cambia, cambia solo la direzione."""
        spinta_key = (spinta or "").strip().upper()
        angle = EXPLORATION_BY_SPINTA.get(spinta_key, "")
        if not angle:
            emotion_key = (prev_emotion or "").strip()
            angle = EXPLORATION_BY_TONALITA.get(emotion_key, "")
        parts = [_DIRECTIVE_SYNTHESIS]
        if angle:
            parts.append(angle)
        parts.append(_DIRECTIVE_CONTRACT)
        return " ".join(parts)

    def generate_thought_via_lm_studio(
        self,
        trigger_source: str = "FLUSSO",
        cancel_check=None,
    ):
        if (cancel_check and cancel_check()) or self.is_locked_by_webui():
            return None

        dna = self.load_dna()
        last_thought, top_intuition, intuition_id = self.get_internal_memory_context()

        match = re.match(r"\[([A-Z]+)\s", top_intuition or "")
        temper = INTUITION_TEMPER.get(
            match.group(1) if match else "", DEFAULT_TEMPER
        )

        focus = self.update_focus(temper, self.latest_thought)
        discussion = ""
        vision = ""
        if focus:
            kind, path = focus
            if kind == "chat":
                discussion = self.get_recent_discussion(path)
            else:
                vision = self.get_memoryvision_context(path)
            self.last_focus_label = f"{kind}:{path.name}"
        else:
            self.last_focus_label = "nessuna fonte"

        provenance = {
            "dna": "on" if len(dna) > 60 else "warn",
            "chat": "on" if discussion else "off",
            "visione": "on" if vision else (
                "warn" if focus and focus[0] == "vision" else "off"
            ),
            "web": "off",
            "memoria": "on" if last_thought else "off",
            "traccia": "on" if top_intuition else "off",
            "corpo": "off",
        }

        web_context = ""
        # La query e' la riga che PORTA il segnale di ricerca, non l'ultima
        # del buffer: il segnale si cerca nelle ultime ~15 righe, ma fra la
        # richiesta di Emi e la generazione del pensiero Isola ha gia'
        # risposto, quindi l'ultima riga e' quasi sempre una risposta sua.
        # Si scorre dal piu' recente al piu' vecchio e si prende la prima
        # riga che contiene il segnale. Se nessuna riga lo porta, non si
        # cerca: meglio nessun ancoraggio che uno inventato.
        richiesta_web = ""
        for riga in reversed(discussion.splitlines()):
            riga_bassa = riga.casefold()
            if any(
                keyword in riga_bassa
                for keyword in (
                    "cerca", "verifica", "web",
                    "chi e", "chi è", "cos'e", "cos'è", "notizie",
                )
            ):
                richiesta_web = riga.strip()
                break
        if richiesta_web:
            snippet = self.perform_web_search(
                richiesta_web[:80], source_file=self.last_focus_label
            )
            if snippet:
                web_context = f"[Ancoraggio Web]: {snippet}"
                provenance["web"] = "on"
            else:
                provenance["web"] = "warn"

        # Direttiva composta dagli input del ciclo: l'angolo viene dalla
        # spinta della traccia scelta (o, in sua assenza, dalla tonalita'
        # del pensiero scelto). Il contratto di output resta immutato.
        temporal_directive = self.build_temporal_directive(
            spinta=match.group(1) if match else "",
            prev_emotion=getattr(self, "latest_thought_emotion", ""),
        )
        # --- MODALITÀ DEL PENSIERO: rotazione deterministica ---
        # flash     ~1 su 3 : una frase, da un senso, senza analisi
        # normale           : come sempre
        # profondo          : SOLO con traccia aperta - la profondità non
        #                     si perde, si riserva a quando serve
        n_pensieri = int(getattr(self, "_thought_mode_counter", 0)) + 1
        self._thought_mode_counter = n_pensieri
        traccia_aperta = bool(top_intuition and intuition_id)
        if traccia_aperta:
            modalita = "profondo"
        elif n_pensieri % 3 == 0:
            modalita = "flash"
        else:
            modalita = "normale"
        if modalita == "flash":
            max_pensiero = 120
        elif modalita == "profondo":
            max_pensiero = self.retry_max_tokens
        else:
            max_pensiero = self.max_tokens

        if modalita == "flash":
            # Una frase, da un senso: la posizione si dice solo se la si sa.
            posizione = ""
            try:
                stato = (
                    self.uploads_dir / "isola_stato_corporeo.txt"
                ).read_text(encoding="utf-8", errors="replace")
                m_pos = re.search(r"Isola si trova in ([^.]+)\.", stato)
                if m_pos:
                    posizione = m_pos.group(1).strip()
            except OSError:
                posizione = ""
            system_prompt = dna
            user_content = (
                "UNA SOLA COSA, e solo da un senso: cosa vedi, che odore "
                "percepisci, hai caldo o freddo, una sensazione tattile, un "
                "gusto in bocca, un suono, una sensazione in una zona del "
                "corpo."
                + (f" Sei in {posizione}." if posizione else "")
                + " UNA FRASE SOLA: niente analisi, niente collegamenti, "
                "niente direzione futura."
            )
        else:
            system_prompt = f"{dna}\n\n{temporal_directive}"
            # Non "sintetizza il tuo stato": quella e' una consegna
            # analitica e produce report in terza persona. Si chiede un
            # pensiero vissuto, in prima persona.
            user_content = (
                f"Evento scatenante: {trigger_source}. Pensa: cosa senti "
                "adesso, cosa ti manca, cosa ti incuriosisce."
            )

        # Il primo pensiero di una sessione parte dal corpo: si porta il
        # FATTO (dove sono io, dov'e' Emi, cosa sto facendo, letto dal file
        # di stato che e' sempre presente) e la DOMANDA (c'e' un riferimento
        # al corpo in chat o nelle tracce?). Nessun catalogo di parole: se
        # c'e' un riferimento, Gemma lo vede da sola; se non c'e', si parte
        # da dove si e'. Il badge "corpo" lo decide l'interprete semantico.
        if trigger_source in ("AVVIO SISTEMA", "RIPRESA DOPO ATTIVITA"):
            body_state = ""
            try:
                # Il percorso si deriva da uploads_dir: _body_state_file
                # appartiene alla FINESTRA, non al motore (usarlo qui
                # provocava AttributeError al primo pensiero di sessione).
                body_state = (
                    self.uploads_dir / "isola_stato_corporeo.txt"
                ).read_text(encoding="utf-8", errors="replace").strip()
            except OSError:
                body_state = ""
            user_content += (
                "\n\n[Il tuo corpo - primo pensiero]\n"
                f"{body_state or 'Il tuo corpo e in casa, nessuna azione in corso.'}\n"
                "Nell'ultimo scambio o nelle tue tracce c'e' un riferimento al tuo "
                "corpo? Una parte, un'azione biologica, una sensazione. Se c'e', "
                "lascia che il primo pensiero nasca da li'. Se non c'e', parti da "
                "dove sei e da cosa stai facendo."
            )

        # Fonti "declassate": azioni compiute e ricordi web entrano nel pool
        # del pensiero solo a volte, così Isola a tratti riflette su ciò che
        # ha fatto o cercato, senza che queste fonti dominino il flusso.
        actions_memory = ""
        if random.random() < 0.4:
            actions_memory = self.get_recent_actions_context()
        web_memory = ""
        if not web_context and random.random() < 0.25:
            web_memory = self.get_websearch_memory()
        provenance["azione"] = "on" if actions_memory else "off"
        if web_memory:
            provenance["web"] = "on"

        if discussion:
            user_content += f"\n\nTracce di conversazione recente:\n{discussion}"
        if vision:
            user_content += f"\n\n{vision}"
        if web_context:
            user_content += f"\n\n{web_context}"
        if web_memory:
            user_content += f"\n\n{web_memory}"
        if actions_memory:
            user_content += f"\n\n{actions_memory}"
        if last_thought:
            user_content += f"\n\n[Tuo Pensiero Precedente]: {last_thought}"
        # Retroalimentazione del tema: il ponte tra "dove ero rimasta"
        # (pensiero precedente) e "dove vado" (traccia sospesa). Osserva,
        # non ordina: la scelta di approfondire o lasciare resta di Isola.
        theme_context = self.get_theme_context()
        provenance["tema"] = "on" if theme_context else "off"
        if theme_context:
            user_content += f"\n\n{theme_context}"
        if top_intuition:
            user_content += f"\n\n[Tua Traccia Interiore Incompleta]: {top_intuition}"

        payload = {
            "model": self.model_name,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ],
            "temperature": 0.7,
            "top_k": 40,
            "top_p": 0.92,
            "min_p": 0.08,
            "max_tokens": max_pensiero,
            "stream": True,
        }

        try:
            choice = None
            budgets = (self.max_tokens, self.retry_max_tokens)

            for attempt, token_budget in enumerate(budgets, start=1):
                payload["max_tokens"] = token_budget
                choice = self._stream_chat_completion(payload, cancel_check)
                if choice is None:
                    return None
                if choice.get("finish_reason") != "length":
                    break

                if attempt < len(budgets):
                    continue

                return (
                    "Troncato",
                    "#ff9f43",
                    "Pensiero non archiviato: anche il secondo tentativo "
                    "ha esaurito il budget token.",
                    None,
                    None,
                )

            message = choice.get("message") or {}
            thought_text = self._extract_final_content(message)
            thought_text = fix_mojibake(thought_text)

            if not thought_text:
                return (
                    "Vuoto",
                    "#ff4a4a",
                    "Pensiero non archiviato: la risposta non contiene un testo finale.",
                    None,
                    None,
                )

            if (cancel_check and cancel_check()) or self.is_locked_by_webui():
                return None

            # Freno anti-duplicato: se il pensiero e' troppo simile a uno
            # gia' archiviato non si salva ne' si mostra. Il worker ignora
            # il None, quindi la finestra resta sull'ultimo pensiero valido
            # e il ciclo riprova alla scadenza successiva. Si scarta qui,
            # prima dell'interprete: un duplicato non merita la seconda
            # chiamata al modello.
            ultimi = [
                str(r.get("thought") or "")
                for r in self._read_jsonl(self.thoughts_file)[-8:]
            ]
            if any(
                self._normalized_similarity(thought_text, precedente) >= 0.80
                for precedente in ultimi
            ):
                LOGGER.info(
                    "Pensiero scartato come duplicato: %s",
                    (thought_text or "")[:70],
                )
                return None

            # Fallback lessicale (rete di sicurezza): parte sempre.
            emotion, color = self._classify_emotion(thought_text)
            intuition_type = self._detect_intuition_type(thought_text)

            # Interpretazione semantica: Isola si rilegge. Se riesce, le
            # etichette canoniche prevalgono sul fallback a parole; in più
            # raccoglie tonalità/spinta libere, il tema (per l'osservatorio)
            # e, se c'era una traccia attiva, il GIUDIZIO su di essa.
            emotion_free = category_free = theme = ""
            trace_context = None
            if top_intuition and intuition_id:
                trace_context = {"id": intuition_id, "text": top_intuition}
            interpretation = self.interpret_thought_semantically(
                thought_text, cancel_check, trace_context=trace_context
            )
            if interpretation:
                if interpretation.get("emotion"):
                    emotion = interpretation["emotion"]
                    for name, canon_color, _kw in EMOTION_RULES:
                        if name == emotion:
                            color = canon_color
                            break
                if interpretation.get("category"):
                    intuition_type = interpretation["category"]
                emotion_free = interpretation.get("emotion_free", "")
                category_free = interpretation.get("category_free", "")
                theme = interpretation.get("theme", "")

            # Il badge "corpo" lo decide l'interprete semantico (per senso,
            # non per parole): "on" se il pensiero riguarda il corpo.
            body_word = ""
            if interpretation:
                body_flag = str(interpretation.get("corpo") or "").strip().lower()
                if body_flag in ("si", "sì", "yes", "true"):
                    provenance["corpo"] = "on"
                    body_word = str(interpretation.get("corpo_parola") or "").strip()[:60]

            has_internal_memory = bool(last_thought or top_intuition)

            self._save_thought(
                thought_text,
                emotion,
                color,
                intuition_type or "SCONOSCIUTA",
                trigger_source,
                bool(discussion),
                bool(vision),
                has_internal_memory,
                emotion_free=emotion_free,
                category_free=category_free,
                theme=theme,
                corpo=provenance.get("corpo") == "on",
                corpo_parola=body_word,
                modalita=modalita,
            )
            # DA QUI IN POI: tutto e' post-salvataggio. Qualsiasi errore
            # non deve MAI impedire il return: il pensiero e' gia' in
            # jsonl e deve arrivare in coda e nella finestra.
            try:
                self._mark_intuition_used(intuition_id)

                # Giudizio sul lavoro fatto sulla traccia attiva: avvicinato ->
                # nota di progresso; chiuso -> ARCHIVED (la via d'uscita che non
                # veniva mai scritta). A costo zero: e' l'interprete che gia'
                # gira per ogni pensiero.
                if interpretation and intuition_id:
                    esito = interpretation.get("traccia_esito")
                    if esito in ("avvicinato", "chiuso"):
                        self._mark_trace_progress(
                            intuition_id,
                            esito,
                            interpretation.get("traccia_nota", ""),
                        )

                # Nascita semantica: la traccia nasce se c'e' una SPINTA, anche
                # libera (fuori dal set delle6). Senza interprete si ricade sul
                # filtro lessicale (rete di sicurezza, invariata).
                spinta_canonica = intuition_type or ""
                spinta_libera = (interpretation or {}).get("category_free", "") or ""
                if spinta_canonica or spinta_libera:
                    self._save_or_consolidate_intuition(
                        thought_text,
                        emotion,
                        trigger_source,
                        spinta_canonica or "SCONOSCIUTA",
                        category_free=spinta_libera,
                    )

                # Le tracce possono essere nate/promosse/chiuse in questo ciclo:
                # riscrivo lo stato interiore per la chat.
                self.write_interior_state()
            except Exception:
                LOGGER.exception(
                    "Finalizzazione pensiero fallita (il pensiero e' gia' salvato)"
                )
            return emotion, color, thought_text, intuition_type, provenance
        except requests.Timeout:
            return (
                "Timeout",
                "#ff4a4a",
                "La generazione ha superato il tempo limite su LM Studio.",
                None,
                None,
            )
        except requests.RequestException as error:
            return (
                "Offline",
                "#ff4a4a",
                f"Impossibile raggiungere LM Studio: {error}",
                None,
                None,
            )
        except (ValueError, KeyError, TypeError):
            return (
                "Errore",
                "#ff4a4a",
                "LM Studio ha restituito una risposta non valida. Controlla il log.",
                None,
                None,
            )


# =====================================================================
# SEZIONE 5 - FINESTRA E CICLO DI VITA (Layout Simmetrico con Delta)
# =====================================================================

class IsolaThoughtWindow:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.version = "v3.43.0"
        self.root.title(f"Isola // Finestra di Pensiero ({self.version})")
        self.root.geometry("760x715")
        if CTK_DISPONIBILE:
            self.root.configure(fg_color="#150a18")
        else:
            self.root.configure(bg="#150a18")
        # Stanze di Isola ed Emi: default soggiorno, poi RIPRISTINATE
        # dall'ultima sessione (vedi _restore_previous_positions): senza
        # il ripristino ogni riavvio le teletrasporterebbe in soggiorno.
        self.current_room = DEFAULT_ROOM
        self.emi_room = DEFAULT_ROOM

        self.engine = IsolaCognitiveEngine()
        # Prima di _setup_ui (i dot devono disegnare le stanze giuste) e
        # prima del primo ciclo azioni (che riscriverebbe il file).
        self._restore_previous_positions()

        # Azioni fisiche SIMULATE: il motore racconta i gesti e simula gli
        # imprevisti (es. caffè finito), senza inventario né persistenza del
        # mondo e senza chiamare LM Studio. Isolato dietro un try, così un
        # problema qui non impedisce l'avvio della finestra.
        self.action_engine = None
        if ACTIONS_AVAILABLE:
            try:
                # time_scale basso = azioni più lente e leggibili.
                self.action_engine = IsolaActionEngine(time_scale=1.0)
            except Exception:
                LOGGER.exception("Motore delle azioni non inizializzato")
                self.action_engine = None

        # Cronologia delle ultime azioni mostrate nel campo AZIONE e file
        # con lo stato corporeo, che Open WebUI può iniettare nel contesto.
        self._action_history = []
        self._last_archived_episode = None
        # Firma dell'ultima risposta di Isola già verificata per dubbi sollevati.
        self._last_voiced_key = None
        self._body_state_file = self.engine.uploads_dir / "isola_stato_corporeo.txt"
        # Lo stato corporeo esiste dal primo istante: cosi' il primo pensiero
        # di sessione porta sempre la posizione vera, anche prima della
        # prima azione o della prima chat. Va scritto QUI, non prima: prima
        # di questa riga _body_state_file non esiste ancora.
        self._write_body_state("NESSUNA_AZIONE", "Nessuna azione in corso.")

        # Canale verso la Function di Open WebUI (chat in pausa durante l'azione):
        #   isola_azione_stato.json   scritto QUI: stato dell'azione + conferma
        #                             ("ack") dell'ultimo messaggio di Emi letto.
        #   isola_azione_attesa.flag  scritto dalla FUNCTION finche la chat aspetta:
        #                             se e fresco, il corpo NON si congela.
        self._action_state_file = self.engine.uploads_dir / "isola_azione_stato.json"
        self._action_wait_flag = self.engine.uploads_dir / "isola_azione_attesa.flag"
        self._action_ack = None
        self._action_state_last = None
        self._action_state_time = 0.0

        # Lo stato corporeo "ha appena concluso/interrotto" scade da solo:
        # dopo questo tempo Isola torna a "nessuna azione fisica", cosi la
        # chat non continua a ricevere una nota ormai vecchia.
        self._body_done_ttl = 120.0
        self._body_done_key = None
        self._body_done_since = 0.0

        # Ponte chat -> azioni: legge il log di Open WebUI con i ruoli e
        # traduce i comandi di Emi in eventi del motore azioni.
        self.chat_bridge = None
        if self.action_engine and CHAT_BRIDGE_AVAILABLE:
            try:
                self.chat_bridge = IsolaChatBridge(
                    self.engine.uploads_dir,
                    ignored_names=IsolaCognitiveEngine.IGNORED_DISCUSSION_FILES,
                    suffixes=IsolaCognitiveEngine.DISCUSSION_SUFFIXES,
                )
            except Exception:
                LOGGER.exception("Ponte chat non inizializzato")
                self.chat_bridge = None

        # Statuto di Integrità e Autonomia: allegato fondativo al prompt
        # del pianificatore. File versionato, modificabile solo dall'umano.
        self.charter_file = self.engine.uploads_dir / "isola_statuto.txt"
        charter_text = ""
        try:
            if self.charter_file.exists():
                charter_text = self.charter_file.read_text(
                    encoding="utf-8", errors="replace"
                ).strip()
                LOGGER.info("Statuto caricato: %d caratteri", len(charter_text))
        except OSError:
            LOGGER.exception("Impossibile leggere lo statuto")
        # Versione dello statuto: registrata in ogni rifiuto, così se lo
        # statuto cambia i vecchi rifiuti sono riconoscibili.
        self._charter_version_cache = self._charter_version(charter_text)

        # Pianificatore (LM Studio): gira in un thread, il risultato torna
        # nel thread della finestra tramite questa coda.
        self.planner = None
        if self.chat_bridge and PLANNER_AVAILABLE:
            try:
                self.planner = IsolaPlanner(
                    self.engine.lm_studio_url, self.engine.model_name,
                    timeout=90, charter=charter_text,
                )
            except Exception:
                LOGGER.exception("Pianificatore non inizializzato")
                self.planner = None
        self._planner_results = queue.Queue()
        self._planner_busy = False
        self._refusal_file = self.engine.uploads_dir / "isola_rifiuti.jsonl"

        # Stato del driver non bloccante delle azioni (tempo monotono).
        self._action_in_step = False
        self._action_remaining = 0.0
        self._action_last_tick = 0.0

        self.thought_queue = queue.Queue()
        self.event_queue = queue.Queue(maxsize=3)
        self.ui_event_queue = queue.Queue()

        self.chat_idle_event = threading.Event()
        self.chat_idle_event.set()
        self.closing_event = threading.Event()

        self.is_typing = False
        self.is_in_chat = False
        self.observer = None
        self.chat_timeout_timer = None
        self.thought_timer = None
        self.fade_timer = None
        
        self.typing_blocks = []
        self.typing_block_index = 0
        self.typing_category = None
        self.typing_started_at = ""

        self.emoji_ok = self._emoji_supported()

        self._setup_ui()
        self._init_sync()
        self.status_label.config(
            text="Finestra attiva. Verifica connessione in background..."
        )

        threading.Thread(
            target=self._background_startup,
            daemon=True,
            name="isola-startup",
        ).start()
        threading.Thread(
            target=self._event_worker,
            daemon=True,
            name="isola-generator",
        ).start()

        self._schedule_next_thought()
        self.root.after(100, self._process_ui_event_queue)
        self.root.after(150, self._process_thought_queue)
        self.root.after(3000, self._check_inbox_loop)
        self.root.after(1000, self._check_activity_loop)
        self.root.after(1200, self._action_tick)
        self.root.after(2500, self._check_chat_commands)

        # Comandi di prova (restano come scorciatoia manuale anche con il
        # ponte attivo): F9 avvia lo scenario del caffè, F10 simula Emi che
        # porge il nuovo pacco, F12 annulla l'azione in corso.
        self.root.bind("<F9>", lambda event: self._demo_start_coffee())
        self.root.bind("<F10>", lambda event: self._demo_emi_brings_coffee())
        self.root.bind("<F12>", lambda event: self._demo_cancel_action())

    def _emoji_supported(self) -> bool:
        try:
            probe = _label(self.root, text="\U0001F3AF")
            probe.destroy()
            return True
        except tk.TclError:
            return False

    def _icon_for(self, table: dict, key: str, default_key: str) -> str:
        emoji, fallback = table.get(key, table[default_key])
        return emoji if self.emoji_ok else fallback

    def _build_axis_row(self, parent, row: int, title: str, value_width: int = 7) -> dict:
        icon = _label(
            parent,
            text="\u00b7",
            fg="#7e658b",
            bg="#1d1021",
            font=("Segoe UI Emoji", 13),
            width=2,
        )
        icon.grid(row=row, column=0, padx=(10, 4), pady=7)

        caption = _label(
            parent,
            text=title,
            fg="#6f5b74",
            bg="#1d1021",
            font=("Segoe UI", 8, "bold"),
            width=10,
            anchor="w",
        )
        caption.grid(row=row, column=1, sticky="w")

        name = _label(
            parent,
            text="—",
            fg="#7e658b",
            bg="#1d1021",
            font=("Segoe UI", 10, "bold"),
            width=15,
            anchor="w",
        )
        name.grid(row=row, column=2, sticky="w")

        bar = tk.Canvas(
            parent,
            height=9,
            bg="#2a1830",
            highlightthickness=0,
        )
        bar.grid(row=row, column=3, sticky="ew", padx=(4, 10))
        fill = bar.create_rectangle(0, 0, 0, 9, fill="#7e658b", outline="")

        value = _label(
            parent,
            text="—",
            fg="#7e658b",
            bg="#1d1021",
            font=("Segoe UI", 9),
            width=value_width,
            anchor="e",
        )
        value.grid(row=row, column=4, padx=(0, 10))

        return {
            "icon": icon,
            "name": name,
            "bar": bar,
            "fill": fill,
            "value": value,
        }

    def _draw_origin(self, provenance):
        palette = {
            "on": "#7fbd9a",
            "warn": "#e0b66e",
            "off": "#4a354f",
        }
        for key, badge in self.origin_badges.items():
            state = (provenance or {}).get(key, "off")
            badge.config(fg=palette.get(state, palette["off"]))

    def _draw_house_room(self):
        if not hasattr(self, "room_badges"):
            return
        active = getattr(self, "current_room", DEFAULT_ROOM)
        for room_id, badge in self.room_badges.items():
            if room_id == active:
                badge.config(fg="#4ecdc4", font=("Segoe UI", 8, "bold"))
            else:
                badge.config(fg="#4a354f", font=("Segoe UI", 8))

    def _update_room_from_step(self, luogo: str = "", step_text: str = "") -> None:
        room = resolve_house_room(luogo, step_text)
        if room and room != getattr(self, "current_room", DEFAULT_ROOM):
            self.current_room = room
            self._draw_house_room()

    def _draw_emi_room(self):
        if not hasattr(self, "emi_room_badges"):
            return
        active = getattr(self, "emi_room", DEFAULT_ROOM)
        for room_id, badge in self.emi_room_badges.items():
            if room_id == active:
                badge.config(fg="#4ecdc4", font=("Segoe UI", 8, "bold"))
            else:
                badge.config(fg="#4a354f", font=("Segoe UI", 8))

    def _set_emi_room(self, room: str):
        """Click su una stanza della riga EMI: Emi si e' spostata li'. Nessuna
        chiamata a LM Studio: aggiorna lo stato e propaga subito a chat e
        stato azione (per Arcade)."""
        if not room or room == getattr(self, "emi_room", DEFAULT_ROOM):
            return
        self.emi_room = room
        self._draw_emi_room()
        self._render_action_view()  # riscrive subito lo stato corporeo
        self.status_label.config(
            text=f"Emi si trova in {room_chat_label(room)}."
        )
        LOGGER.info("Emi spostata in %s (click)", room)

    def _maybe_update_emi_room(self, chat_text: str):
        """Emi dichiara la sua posizione in chat ("sono in cucina"): il
        pallino si muove come se avesse cliccato. Best-effort: se la frase
        non contiene una dichiarazione, non succede nulla."""
        room = resolve_declared_room(chat_text)
        if not room or room == getattr(self, "emi_room", DEFAULT_ROOM):
            return
        self.emi_room = room
        self._draw_emi_room()
        self._render_action_view()
        self.status_label.config(
            text=f"Emi si trova in {room_chat_label(room)} (dichiarato in chat)."
        )
        LOGGER.info("Emi spostata in %s (dichiarata in chat)", room)

    def rooms_separated(self) -> bool:
        """Isola ed Emi sono in stanze diverse: la conversazione e' in
        silenzio finche' non si riuniscono (click o dichiarazione)."""
        return getattr(self, "current_room", DEFAULT_ROOM) != getattr(
            self, "emi_room", DEFAULT_ROOM
        )

    def _verify_position_concordance(self) -> None:
        """Audit di posizione al momento di ogni pensiero: la VERITA' (i
        pallini) deve coincidere con cio' che il lato OWUI conosce. I file
        stale si riscrivono da soli al prossimo ciclo azioni (<=400ms):
        qui si logga ogni discordanza, cosi' ogni pensiero diventa un
        controllo di coerenza tra Motore e chat.

        Tre sorgenti confrontate:
        1. isola_stato_corporeo.txt -> la nota che Gemma riceve in chat;
        2. isola_azione_stato.json  -> la matrice che leggono Function e gate;
        3. l'ultima risposta DI ISOLA in chat -> cio' che lei ha dichiarato.
        """
        try:
            truth = getattr(self, "current_room", DEFAULT_ROOM)
            expected_label = room_chat_label(truth)

            # 1) la nota che Gemma riceve
            try:
                content = (
                    self._body_state_file.read_text(encoding="utf-8", errors="replace")
                    if self._body_state_file.exists()
                    else ""
                )
            except OSError:
                content = ""
            match = re.search(r"Isola si trova in ([^.]+)\.", content)
            file_label = match.group(1).strip() if match else None
            if file_label is None or file_label != expected_label:
                LOGGER.warning(
                    "Discordanza posizione (nota per la chat): file='%s' "
                    "verita'='%s' [%s] -> riscritto al prossimo ciclo",
                    file_label or f"assente: {self._body_state_file}",
                    expected_label,
                    "vuoto" if not content else "stale",
                )

            # 2) il file che leggono Function e gate
            try:
                state = json.loads(
                    self._action_state_file.read_text(encoding="utf-8", errors="replace")
                )
                json_room = str(state.get("room") or "")
            except (OSError, ValueError, TypeError):
                json_room = ""
            if json_room and json_room != truth:
                LOGGER.warning(
                    "Discordanza posizione (stato azione): file='%s' "
                    "verita'='%s' -> riscritto al prossimo ciclo",
                    json_room, truth,
                )

            # 3) cio' che Isola HA DETTO in chat (la posizione in OWUI):
            #    solo dichiarazioni di tempo presente, non i movimenti.
            try:
                reply = (
                    self.chat_bridge.latest_isola_message()
                    if self.chat_bridge
                    else None
                )
            except Exception:
                reply = None
            if reply:
                claimed = present_claim_room(reply[0])
                if claimed and claimed != truth:
                    LOGGER.warning(
                        "Discordanza posizione (dichiarazione in chat): "
                        "Isola ha detto '%s', si trova in '%s'",
                        claimed, truth,
                    )
        except Exception:
            LOGGER.exception("Audit di posizione fallito")

    def _restore_previous_positions(self) -> None:
        """Ripristina le posizioni dell'ultima sessione da
        isola_azione_stato.json (la fonte che il motore riscrive in
        tempo reale). Senza questo, ogni riavvio teletrasporterebbe
        Isola ed Emi in soggiorno. I valori non validi (stanze rimosse,
        file corrotto) cadono sul default: il ripristino non puo'
        mai rompere l'avvio."""
        state_file = self.engine.uploads_dir / "isola_azione_stato.json"
        try:
            if not state_file.exists():
                return
            previous = json.loads(
                state_file.read_text(encoding="utf-8", errors="replace")
            )
        except (OSError, ValueError, TypeError):
            LOGGER.exception("Impossibile leggere le posizioni precedenti")
            return
        if not isinstance(previous, dict):
            return

        valid = {room_id for room_id, _label, _kw in HOUSE_ROOMS}

        def _valid(value) -> Optional[str]:
            candidate = str(value or "").strip()
            return candidate if candidate in valid else None

        room = _valid(previous.get("room"))
        emi = _valid(previous.get("emi_room"))

        # Fallback: versioni intermedie potevano avere solo la matrice
        # di presenza -> si deriva da li'.
        if room is None or emi is None:
            presence = previous.get("presence")
            if isinstance(presence, list):
                for row in presence:
                    if isinstance(row, list) and len(row) == 3:
                        if room is None and row[1] == 1 and str(row[0]) in valid:
                            room = str(row[0])
                        if emi is None and row[2] == 1 and str(row[0]) in valid:
                            emi = str(row[0])

        if room:
            self.current_room = room
        if emi:
            self.emi_room = emi
        LOGGER.info(
            "Posizioni ripristinate dall'ultima sessione: "
            "Isola in %s, Emi in %s",
            room_chat_label(self.current_room),
            room_chat_label(self.emi_room),
        )
    def _draw_axis(self, widgets: dict, icon: str, label: str, color: str,
                   weight=None, max_weight: int = 14, display_text=None, delta: float = 0.0):
        widgets["icon"].config(text=icon, fg=color)
        widgets["name"].config(text=label, fg=color)

        bar = widgets["bar"]
        bar.delete("all")

        if weight is None:
            bar.create_rectangle(0, 0, 0, 9, fill="#7e658b", outline="")
            widgets["value"].config(text="—", fg="#6f5b74")
            return

        width = bar.winfo_width()
        if width <= 1:
            width = 200

        current_fill = max(3, int(width * min(weight, max_weight) / max_weight))
        bar.create_rectangle(0, 0, current_fill, 9, fill=color, outline="")

        if delta != 0.0:
            delta_width = int(width * (abs(delta) / max_weight))
            if delta > 0:
                bar.create_rectangle(current_fill, 0, min(width, current_fill + delta_width), 9, fill="#7bd389", outline="")
            else:
                start_x = max(0, current_fill - delta_width)
                bar.create_rectangle(start_x, 0, current_fill, 9, fill="#d1495b", outline="")

        text_val = display_text if display_text is not None else str(weight)
        widgets["value"].config(text=text_val, fg=color)

    def _setup_ui(self):
        header_frame = _frame(self.root, bg="#150a18")
        header_frame.pack(fill=tk.X, padx=25, pady=20)

        title_label = _label(
            header_frame,
            text=f"ISOLA // Motore Cognitivo [{self.version}]",
            fg="#e8d8f5",
            bg="#150a18",
            font=("Segoe UI", 14, "bold"),
        )
        title_label.pack(side=tk.LEFT)

        self.indicator_canvas = tk.Canvas(
            header_frame,
            width=26,
            height=26,
            bg="#150a18",
            highlightthickness=0,
        )
        self.indicator_canvas.pack(side=tk.RIGHT)
        self.circle = self.indicator_canvas.create_oval(
            3, 3, 23, 23, fill="#4a90e2", outline=""
        )

        self.emotion_text_label = _label(
            header_frame,
            text="In attesa...",
            fg="#7e658b",
            bg="#150a18",
            font=("Segoe UI", 10, "italic"),
        )
        self.emotion_text_label.pack(side=tk.RIGHT, padx=10)

        axis_frame = _frame(self.root, bg="#1d1021")
        axis_frame.pack(fill=tk.X, padx=25, pady=(0, 10))
        axis_frame.columnconfigure(3, weight=1)

        self.emotion_row = self._build_axis_row(axis_frame, 0, "TONALITA", value_width=7)
        self.category_row = self._build_axis_row(axis_frame, 1, "CATEGORIA", value_width=7)

        text_frame = _frame(self.root, bg="#150a18")
        text_frame.pack(fill=tk.X, padx=25, pady=2)

        self.text_area = tk.Text(
            text_frame,
            bg="#221028",
            fg="#f3e8fa",
            font=("Segoe UI", 12),
            wrap=tk.WORD,
            bd=0,
            highlightthickness=0,
            padx=20,
            pady=8,
            height=8,
        )
        self.text_area.pack(fill=tk.X)
        self.text_area.tag_config("idle_msg", foreground="#7e658b", font=("Segoe UI", 11, "italic"), justify=tk.CENTER)
        self.text_area.config(state=tk.DISABLED)

        origin_frame = _frame(self.root, bg="#150a18")
        origin_frame.pack(fill=tk.X, padx=25, pady=(10, 0))

        _label(
            origin_frame,
            text="PROVENIENZA",
            fg="#5f4668",
            bg="#150a18",
            font=("Segoe UI", 8, "bold"),
        ).pack(side=tk.LEFT, padx=(0, 8))

        self.origin_badges = {}
        for key in ("dna", "chat", "visione", "web", "memoria", "traccia", "azione", "tema", "corpo"):
            badge = _label(
                origin_frame,
                text=f"\u25cf {key}",
                fg="#4a354f",
                bg="#150a18",
                font=("Segoe UI", 8),
            )
            badge.pack(side=tk.LEFT, padx=(0, 10))
            self.origin_badges[key] = badge

        # ---- Riga ISOLA: dove si trova Isola (sola lettura, dagli azioni) ----
        house_frame = _frame(self.root, bg="#150a18")
        house_frame.pack(fill=tk.X, padx=25, pady=(6, 0))

        _label(
            house_frame,
            text="ISOLA",
            fg="#5f4668",
            bg="#150a18",
            font=("Segoe UI", 8, "bold"),
        ).pack(side=tk.LEFT, padx=(0, 8))

        self.room_badges = {}
        for room_id, room_label, _kw in HOUSE_ROOMS:
            badge = _label(
                house_frame,
                text=f"\u25cf {room_label}",
                fg="#4a354f",
                bg="#150a18",
                font=("Segoe UI", 8),
            )
            badge.pack(side=tk.LEFT, padx=(0, 9))
            self.room_badges[room_id] = badge
        self._draw_house_room()

        # ---- Riga EMI: dove si trova Emi (cliccabile: il click dichiara
        # il suo spostamento, come se l'avesse scritto in chat) ----
        emi_frame = _frame(self.root, bg="#150a18")
        emi_frame.pack(fill=tk.X, padx=25, pady=(2, 0))

        _label(
            emi_frame,
            text="EMI",
            fg="#5f4668",
            bg="#150a18",
            font=("Segoe UI", 8, "bold"),
        ).pack(side=tk.LEFT, padx=(0, 8))

        self.emi_room_badges = {}
        for room_id, room_label, _kw in HOUSE_ROOMS:
            badge = _label(
                emi_frame,
                text=f"\u25cf {room_label}",
                fg="#4a354f",
                bg="#150a18",
                font=("Segoe UI", 8),
                cursor="hand2",
            )
            badge.pack(side=tk.LEFT, padx=(0, 9))
            badge.bind(
                "<Button-1>",
                lambda _event, room=room_id: self._set_emi_room(room),
            )
            self.emi_room_badges[room_id] = badge
        self._draw_emi_room()

        # ---- Campo AZIONE: ciò che Isola sta facendo adesso nel mondo ----
        # Non è il Flusso di Pensiero: una sola azione presente alla volta,
        # con stato operativo (non emotivo) e progresso del piano.
        action_frame = _frame(self.root, bg="#1d1021")
        action_frame.pack(fill=tk.X, padx=25, pady=(12, 0))

        action_head = _frame(action_frame, bg="#1d1021")
        action_head.pack(fill=tk.X, padx=12, pady=(8, 0))
        _label(
            action_head,
            text="AZIONE",
            fg="#5f4668",
            bg="#1d1021",
            font=("Segoe UI", 8, "bold"),
        ).pack(side=tk.LEFT)
        self.action_state_label = _label(
            action_head,
            text="· nessuna azione",
            fg="#7e658b",
            bg="#1d1021",
            font=("Segoe UI", 8, "bold"),
        )
        self.action_state_label.pack(side=tk.LEFT, padx=(8, 0))

        self.action_display_label = _label(
            action_frame,
            text="Nessuna azione fisica in corso.",
            fg="#9db4c0",
            bg="#1d1021",
            font=("Segoe UI", 11),
            anchor="nw",
            justify=tk.LEFT,
            wraplength=700,
            height=6,
        )
        self.action_display_label.pack(fill=tk.X, padx=12, pady=(2, 10))

        self.status_label = _label(
            self.root,
            text="Avvio interfaccia...",
            fg="#7e658b",
            bg="#150a18",
            font=("Segoe UI", 9, "italic"),
        )
        self.status_label.pack(side=tk.BOTTOM, anchor=tk.W, padx=25, pady=12)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self._show_idle_notice()
        self._render_action_view()

    def _init_sync(self):
        if WATCHDOG_AVAILABLE:
            try:
                event_handler = IsolaLogHandler(self.on_file_event)
                self.observer = Observer()
                self.observer.schedule(
                    event_handler,
                    path=str(self.engine.uploads_dir),
                    recursive=False,
                )
                # Anche la sottocartella delle discussioni: il watchdog non
                # è ricorsivo, quindi va aggiunta esplicitamente.
                try:
                    self.observer.schedule(
                        event_handler,
                        path=str(self.engine.discussion_dir),
                        recursive=False,
                    )
                except Exception:
                    LOGGER.exception("Impossibile monitorare la cartella discussione")
                self.observer.start()
                return
            except Exception:
                self.observer = None
        self._schedule_file_poll()

    def _background_startup(self):
        is_online = self.engine.check_connection()
        sync_mode = "Watchdog" if WATCHDOG_AVAILABLE and self.observer else "Polling 30s"
        status = "LM Studio connesso" if is_online else "LM Studio offline"
        self.ui_event_queue.put(
            ("startup_status", f"{status} | Sincronizzazione: {sync_mode}")
        )
        if is_online and not self.engine.is_locked_by_webui():
            self._queue_generation("AVVIO SISTEMA")

    def _llm_reserved_by_action(self) -> bool:
        # Un solo canale verso LM Studio: il pensiero cede sia quando Isola
        # sta eseguendo un'azione, sia quando il pianificatore sta decidendo
        # (può durare fino a 90s). Evita due richieste parallele al modello.
        return self._action_is_active() or getattr(self, "_planner_busy", False)

    def _queue_generation(self, source: str):
        # Un pensiero si accoda solo se Isola è davvero libera: non durante
        # la chat/lock, non mentre esegue un'azione, non mentre il
        # pianificatore sta ragionando.
        if self.closing_event.is_set() or self.engine.is_locked_by_webui():
            return
        if self._llm_reserved_by_action():
            return
        try:
            self.event_queue.put_nowait(source)
        except queue.Full:
            pass

    def on_file_event(self, file_path: str):
        self.ui_event_queue.put(("file_event", file_path))

    def _process_ui_event_queue(self):
        if self.closing_event.is_set():
            return
        try:
            while True:
                event_type, payload = self.ui_event_queue.get_nowait()
                if event_type == "startup_status":
                    self.status_label.config(text=payload)
                elif event_type == "file_event":
                    self._handle_file_event_ui(payload)
            self._heartbeat_check()
        except queue.Empty:
            pass
        except Exception:
            # Stessa regola del processore pensieri: nessuna eccezione puo'
            # fermare il loop degli eventi UI (prima uccideva il cuore della
            # finestra in silenzio).
            if not getattr(self, "_ui_error_logged", False):
                self._ui_error_logged = True
                LOGGER.exception("Errore nel processore degli eventi UI")
        finally:
            self.root.after(100, self._process_ui_event_queue)

    def _heartbeat_check(self):
        if self.closing_event.is_set() or self.is_in_chat:
            return
        if self.thought_timer is not None or self.chat_timeout_timer is not None:
            return
        self._schedule_next_thought()

    def _handle_file_event_ui(self, file_path: str):
        if self.closing_event.is_set():
            return
        path_obj = Path(file_path)
        if path_obj.name.lower() == "isola_attiva.lock":
            if path_obj.exists():
                self._enter_chat_mode("Elaborazione attiva su Open WebUI (lock)")
            return
        self._enter_chat_mode(f"Attivita chat: {path_obj.name}")

    def _check_inbox_loop(self):
        if self.closing_event.is_set():
            return
        try:
            if self.engine.consume_inbox_signal():
                self._enter_chat_mode("Segnale inbox ricevuto")
        except Exception:
            pass
        self.root.after(5000, self._check_inbox_loop)

    def _check_activity_loop(self):
        if self.closing_event.is_set():
            return
        try:
            if self.engine.is_locked_by_webui():
                self._enter_chat_mode("Isola impegnata su Open WebUI (lock)")
            else:
                window = self.engine.user_is_in_chat()
                if window:
                    self._enter_chat_mode("Sei in Open WebUI")
        except Exception:
            pass
        self.root.after(1000, self._check_activity_loop)

    def _cancel_after(self, timer_id):
        if timer_id is None:
            return
        try:
            self.root.after_cancel(timer_id)
        except tk.TclError:
            pass

    def _cancel_typing(self):
        self._cancel_after(self.fade_timer)
        self.fade_timer = None
        self.is_typing = False
        self.typing_blocks = []
        self.typing_block_index = 0

    def _cancel_thought_timer(self):
        self._cancel_after(self.thought_timer)
        self.thought_timer = None

    def _enter_chat_mode(self, reason: str):
        if self.closing_event.is_set():
            return

        already_in_chat = self.is_in_chat
        self.is_in_chat = True
        self.chat_idle_event.clear()
        self._cancel_thought_timer()

        if not already_in_chat:
            self._cancel_typing()
            self.indicator_canvas.itemconfig(self.circle, fill="#f1c40f")
            self.emotion_text_label.config(
                text="Pensiero in standby", fg="#f1c40f"
            )
            self._draw_axis(self.emotion_row, "\u23F8", "in pausa", "#f1c40f", None)
            self._draw_axis(self.category_row, "\u23F8", "in pausa", "#f1c40f", None)
            self._draw_origin(None)
            self._show_standby_notice(reason)

        self.status_label.config(
            text=f"Standby [{reason}] // Attendo fine attivita remota"
        )
        self._cancel_after(self.chat_timeout_timer)
        self.chat_timeout_timer = self.root.after(4000, self._exit_chat_mode)

    def _show_standby_notice(self, reason: str):
        timestamp = datetime.now().strftime("%H:%M:%S")
        notice = (
            "\n\n"
            "          ⏸   PENSIERO IN STANDBY\n\n"
            f"          {reason}.\n\n"
            "          Il motore cognitivo è in pausa per non\n"
            "          interrompere la conversazione o i tool.\n\n"
            "          Riprendo da sola al termine.\n\n"
            f"          [{timestamp}]"
        )
        self.text_area.config(state=tk.NORMAL)
        self.text_area.delete("1.0", tk.END)
        self.text_area.insert(tk.END, notice)
        self.text_area.config(state=tk.DISABLED)

    def _exit_chat_mode(self):
        if self.engine.is_locked_by_webui():
            self.chat_timeout_timer = self.root.after(2000, self._exit_chat_mode)
            return

        self.chat_timeout_timer = None
        self.is_in_chat = False
        self.chat_idle_event.set()
        self.indicator_canvas.itemconfig(self.circle, fill="#4a90e2")
        self.emotion_text_label.config(text="In attesa...", fg="#7e658b")
        self._draw_axis(self.emotion_row, "\u00b7", "—", "#7e658b", None)
        self._draw_axis(self.category_row, "\u00b7", "—", "#7e658b", None)
        self.status_label.config(
            text="Chat e tool inattivi // Recupero il log recente e riattivo il flusso"
        )

        self.text_area.config(state=tk.NORMAL)
        self.text_area.delete("1.0", tk.END)
        self.text_area.insert(
            tk.END,
            "\n\n          Ambiente silenzioso. Sto tornando a pensare...",
        )
        self.text_area.config(state=tk.DISABLED)

        self._queue_generation("RIPRESA DOPO ATTIVITA")
        self._schedule_next_thought()

    def _event_worker(self):
        while not self.closing_event.is_set():
            try:
                source = self.event_queue.get(timeout=0.5)
            except queue.Empty:
                continue

            try:
                while not self.closing_event.is_set():
                    if (
                        self.chat_idle_event.wait(timeout=0.5)
                        and not self.engine.is_locked_by_webui()
                        and not self._llm_reserved_by_action()
                    ):
                        break
                    time.sleep(0.5)
                if self.closing_event.is_set():
                    continue

                # Un'azione o il pianificatore possono aver preso LM Studio
                # dopo l'accodamento: in tal caso scartiamo il pensiero.
                if self._llm_reserved_by_action():
                    continue

                # Audit di posizione: ogni pensiero verifica che la verita'
                # (pallini) coincida con cio' che il lato OWUI conosce
                # (nota corpo, stato azione, dichiarazioni in chat).
                self._verify_position_concordance()

                result = self.engine.generate_thought_via_lm_studio(
                    trigger_source=source,
                    cancel_check=lambda: (
                        not self.chat_idle_event.is_set()
                        or self.engine.is_locked_by_webui()
                        or self._llm_reserved_by_action()
                    ),
                )
                if result is not None:
                    LOGGER.info(
                        "Pensiero accodato: %s",
                        str(result[2])[:70] if len(result) > 2 else "",
                    )
                    self.thought_queue.put(result)
            except Exception:
                # Prima era silenzioso: se generate falliva DOPO il
                # salvataggio in jsonl, il pensiero spariva senza traccia.
                LOGGER.exception("Generazione pensiero fallita")
            finally:
                self.event_queue.task_done()

    def update_emotion(self, emotion: str, color: str, category=None):
        if self.is_in_chat:
            return

        self.indicator_canvas.itemconfig(self.circle, fill=color)
        # Il nome esatto della tonalita e gia nella barra sottostante.
        # Qui mostriamo lo stato operativo; il pallino ne conserva il colore.
        self.emotion_text_label.config(text="Pensiero in corso", fg=color)

        self._draw_axis(
            self.emotion_row,
            self._icon_for(EMOTION_ICON, emotion, "Riflessione"),
            emotion.upper(),
            color,
            EMOTION_WEIGHT.get(emotion, 1) * 3,
        )

        active_cat = category or "SCONOSCIUTA"
        cat_color = INTUITION_COLOR.get(active_cat, "#7b6681")
        pct, trend, diff = self.engine.get_category_stream_stats(active_cat)

        self._draw_axis(
            self.category_row,
            self._icon_for(INTUITION_ICON, active_cat, "SCONOSCIUTA"),
            active_cat,
            cat_color,
            pct,
            max_weight=100,
            display_text=f"{pct:.0f}% {trend}",
            delta=diff,
        )

    def _thought_display_gate(self) -> Optional[str]:
        """Ritorna il nome del cancello che blocca la visualizzazione, o
        None se Isola e' libera di mostrare un pensiero. Usato anche per
        la diagnostica nel log: il nome del cancello viene registrato
        quando cambia, cosi' si vede subito PERCHE' non compaiono."""
        if self.is_typing:
            return "animazione in corso"
        if self.is_in_chat:
            return "chat attiva"
        if self.engine.is_locked_by_webui():
            return "lock attivo"
        if self._action_is_active():
            return "azione in corso"
        return None

    def _process_thought_queue(self):
        if self.closing_event.is_set():
            return
        try:
            blocked = self._thought_display_gate()
            if blocked is None:
                emotion, color, thought, category, origin = (
                    self.thought_queue.get_nowait()
                )
                self._display_error_logged = False
                LOGGER.info("Pensiero mostrato: %s", (thought or "")[:70])
                self.type_text_animated(thought, emotion, color, category, origin)
            else:
                # Log THROTTLED: una riga solo quando il cancello CAMBIA.
                if blocked != getattr(self, "_last_block_reason", None):
                    self._last_block_reason = blocked
                    LOGGER.info("Pensiero in attesa (%s)", blocked)
        except queue.Empty:
            self._last_block_reason = None
        except Exception:
            # UNA eccezione non deve piu' uccidere il loop: la logghiamo
            # (una volta per episodio, poi al cambio) e il processo
            # prosegue. Prima, il root.after finale non veniva piu'
            # eseguito e i pensieri sparivano per sempre.
            reason = f"{type(sys.exc_info()[1]).__name__}: {sys.exc_info()[1]}"
            if reason != getattr(self, "_last_display_error", None):
                self._last_display_error = reason
                LOGGER.exception("Errore nel processore dei pensieri")
        finally:
            self.root.after(150, self._process_thought_queue)

    @staticmethod
    def _split_into_blocks(text: str, max_chars: int = 300):
        blocks = []
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
        for paragraph in paragraphs or [text.strip()]:
            if len(paragraph) <= max_chars:
                blocks.append(paragraph)
            else:
                sentences = re.split(r"(?<=[.!?…])\s+", paragraph)
                buffer = ""
                for s in sentences:
                    if not buffer:
                        buffer = s
                    elif len(buffer) + 1 + len(s) <= max_chars:
                        buffer = f"{buffer} {s}"
                    else:
                        blocks.append(buffer)
                        buffer = s
                if buffer:
                    blocks.append(buffer)
        return blocks or [text.strip()]

    def type_text_animated(self, text: str, emotion: str, color: str,
                           category=None, origin=None):
        if self.is_in_chat or self.closing_event.is_set() or self.engine.is_locked_by_webui():
            return

        self._cancel_typing()
        self.is_typing = True
        self.typing_blocks = self._split_into_blocks(text)
        self.typing_block_index = 0
        self.typing_category = category
        self.typing_started_at = datetime.now().strftime("%H:%M:%S")
        self.update_emotion(emotion, color, category)
        self._draw_origin(origin)
        self._fade_in_block(step=0)

    def _fade_in_block(self, step: int):
        if self.is_in_chat or self.closing_event.is_set() or self.engine.is_locked_by_webui():
            self._cancel_typing()
            return

        if self.fade_timer:
            try:
                self.root.after_cancel(self.fade_timer)
            except Exception:
                pass

        total = len(self.typing_blocks)
        index = self.typing_block_index
        if index >= total:
            self.is_typing = False
            return

        fade_colors = ["#351b3d", "#5a2d66", "#9950ab", "#d8abed", "#f3e8fa"]
        current_color = fade_colors[min(step, len(fade_colors) - 1)]

        progress = f"   ({index + 1}/{total})" if total > 1 else ""
        header = f"[{self.typing_started_at}]{progress}\n\n"
        content = self.typing_blocks[index]

        self.text_area.config(state=tk.NORMAL)
        self.text_area.delete("1.0", tk.END)
        self.text_area.insert(tk.END, header + content)
        self.text_area.tag_add("fade", "1.0", tk.END)
        self.text_area.tag_config("fade", foreground=current_color)
        self.text_area.config(state=tk.DISABLED)

        if step < len(fade_colors) - 1:
            self.fade_timer = self.root.after(130, lambda: self._fade_in_block(step + 1))
        else:
            pause = min(max(9000, len(content) * 80), 20000)
            if self.typing_block_index + 1 < len(self.typing_blocks):
                self.fade_timer = self.root.after(pause, self._next_block)
            else:
                self.fade_timer = self.root.after(pause, lambda: self._start_fade_out())
                
    def _start_fade_out(self):
        if self.is_in_chat or self.closing_event.is_set() or self.engine.is_locked_by_webui():
            self._cancel_typing()
            return
        # La palette di _fade_out_block va dal chiaro allo scuro: si parte
        # da 0 e si avanza. Prima il contatore partiva da 4 e tornava a 0,
        # producendo un secondo fade-in dell'ultimo blocco (es. 3/3).
        self._fade_out_block(step=0)

    def _next_block(self):
        if self.is_in_chat or self.closing_event.is_set() or self.engine.is_locked_by_webui():
            self._cancel_typing()
            return
        self.typing_block_index += 1
        self._fade_in_block(step=0)

    def _fade_out_block(self, step: int):
        if self.is_in_chat or self.closing_event.is_set() or self.engine.is_locked_by_webui():
            self._cancel_typing()
            return

        if self.fade_timer:
            try:
                self.root.after_cancel(self.fade_timer)
            except Exception:
                pass

        fade_colors = ["#f3e8fa", "#b890cb", "#7c458d", "#40194f", "#221028"]
        current_color = fade_colors[min(step, len(fade_colors) - 1)]

        index = self.typing_block_index
        progress = f"   ({index + 1}/{len(self.typing_blocks)})" if len(self.typing_blocks) > 1 else ""
        header = f"[{self.typing_started_at}]{progress}\n\n"
        content = self.typing_blocks[index]

        self.text_area.config(state=tk.NORMAL)
        self.text_area.delete("1.0", tk.END)
        self.text_area.insert(tk.END, header + content)
        self.text_area.tag_add("fade", "1.0", tk.END)
        self.text_area.tag_config("fade", foreground=current_color)
        self.text_area.config(state=tk.DISABLED)

        if step < len(fade_colors) - 1:
            self.fade_timer = self.root.after(
                130, lambda: self._fade_out_block(step + 1)
            )
        else:
            # Conserviamo l'id anche dell'ultima attesa: _cancel_typing puo
            # cosi annullarla se arriva standby/chiusura. is_typing resta
            # True fino alla fine, impedendo a un nuovo pensiero di essere
            # sovrascritto dal vecchio callback di idle.
            self.fade_timer = self.root.after(2500, self._finish_fade_out)

    def _finish_fade_out(self):
        self.fade_timer = None
        if self.is_in_chat or self.closing_event.is_set() or self.engine.is_locked_by_webui():
            self._cancel_typing()
            return
        self.is_typing = False
        self.typing_blocks = []
        self.typing_block_index = 0
        self._show_idle_notice()

    def _show_idle_notice(self):
        if self.is_in_chat or self.closing_event.is_set():
            return
        self.emotion_text_label.config(text="In attesa...", fg="#7e658b")
        self._draw_axis(self.emotion_row, "\u00b7", "—", "#7e658b", None)
        self._draw_axis(self.category_row, "\u00b7", "—", "#7e658b", None)
        self._draw_origin(None)

        self.text_area.config(state=tk.NORMAL)
        self.text_area.delete("1.0", tk.END)
        self.text_area.insert(tk.END, "\n\n\nIn attesa di un nuovo pensiero...", "idle_msg")
        self.text_area.config(state=tk.DISABLED)
                
    # -----------------------------------------------------------------
    # CICLO DELLE AZIONI FISICHE (Fase A)
    # Guida la macchina a stati di isola_azioni.py dal thread Tkinter,
    # un passaggio alla volta, rispettando la durata simulata e la
    # priorità: chat/lock mettono in pausa il corpo.
    # -----------------------------------------------------------------
    def _action_is_active(self) -> bool:
        if not self.action_engine:
            return False
        episode = self.action_engine.episode
        return bool(episode and episode.get("status") == ACTION_STATUS_RUNNING)

    def _action_status_style(self, status: str):
        return ACTION_STATUS_STYLE.get(status, ("· " + status.lower(), "#9db4c0"))

    def _write_body_state(self, status: str, line: str):
        # Stato corporeo leggibile da Open WebUI, così Isola in chat sa cosa
        # sta facendo il suo corpo. File breve, riscritto a ogni cambio.
        try:
            # Scadenza degli stati conclusivi (COMPLETATO / ANNULLATO).
            if status in ("COMPLETATO", "ANNULLATO"):
                episode = self.action_engine.episode if self.action_engine else None
                key = (episode or {}).get("id")
                if self._body_done_key != key:
                    self._body_done_key = key
                    self._body_done_since = time.monotonic()
                if time.monotonic() - self._body_done_since > self._body_done_ttl:
                    status = "NESSUNA_AZIONE"
            else:
                self._body_done_key = None

            # La posizione accompagna OGNI stato: e' la verita' dei
            # pallini, portata in chat cosi' Isola sa dov'e' lei E dov'e'
            # Emi (servono le consegne e la vicinanza).
            where = room_chat_label(getattr(self, "current_room", DEFAULT_ROOM))
            emi_where = room_chat_label(getattr(self, "emi_room", DEFAULT_ROOM))
            position = f"Isola si trova in {where}. Emi si trova in {emi_where}. "
            if status == "NESSUNA_AZIONE":
                text = position + "Non sta compiendo alcuna azione fisica."
            elif status == ACTION_STATUS_WAITING:
                text = position + f"Sta aspettando Emi: {line}"
            elif status == ACTION_STATUS_RUNNING:
                text = position + f"Sta compiendo un'azione fisica: {line}"
            elif status == "COMPLETATO":
                text = position + f"Ha appena concluso un'azione: {line}"
            else:
                text = position + line
            self._body_state_file.write_text(text, encoding="utf-8")
        except OSError:
            pass

    def _render_action_view(self, paused: bool = False):
        if not hasattr(self, "action_display_label"):
            return
        if not self.action_engine:
            self.action_state_label.config(text="· modulo non attivo", fg="#5f4668")
            self.action_display_label.config(
                text="Moduli corpo/azioni non caricati accanto a questo file.",
                fg="#5f4668",
            )
            return
        try:
            view = self.action_engine.current_view()
        except Exception:
            LOGGER.exception("Lettura della vista azione fallita")
            return

        status = view.get("status", "NESSUNA_AZIONE")
        display = view.get("display", "") or "—"

        if paused and status == ACTION_STATUS_RUNNING:
            label, color = "· in pausa", "#f1c40f"
        else:
            label, color = self._action_status_style(status)
            current = int(view.get("progress_current", 0))
            total = int(view.get("progress_total", 0))
            if total and status == ACTION_STATUS_RUNNING:
                label = f"{label}  {current}/{total}"

        if status == "NESSUNA_AZIONE":
            self._action_history = []
            body = "Nessuna azione in corso."
            text_color = "#7e658b"
        elif status == ACTION_STATUS_WAITING:
            # L'attesa (una domanda a Emi) si mostra da sola, in evidenza.
            body = display
            text_color = "#e8d8f5"
        else:
            # Cronologia: le ultime azioni, con quella corrente evidenziata.
            lines = []
            history = self._action_history[-3:]
            for i, past in enumerate(history):
                marker = "\u25b8 " if i == len(history) - 1 else "\u2713 "
                lines.append(marker + past)
            body = "\n".join(lines) if lines else display
            text_color = "#c9b6d4"

        self.action_state_label.config(text=label, fg=color)
        self.action_display_label.config(text=body, fg=text_color)
        # A fine azione il body_state (fallback senza attesa) porta un
        # resoconto ricco: obiettivo + conclusione + un momento vissuto.
        state_line = display
        if status == "COMPLETATO":
            state_line = self._completion_report() or display
        self._write_body_state(status, state_line)

    def _completion_report(self) -> str:
        episode = self.action_engine.episode if self.action_engine else None
        if not episode:
            return ""
        goal = str(episode.get("goal") or "").strip()
        conclusion = str(episode.get("final_display") or "").strip()
        plan = episode.get("plan") or []
        done = int(episode.get("current_index", 0))
        steps = [s.get("display", "") for s in plan[:done] if s.get("display")]
        detail = steps[len(steps) // 2] if steps else ""
        parts = []
        if goal:
            parts.append(f"volevo {goal[0].lower() + goal[1:]}" if goal else "")
        if conclusion:
            parts.append(conclusion)
        if detail:
            parts.append(f"un momento che mi è rimasto: {detail}")
        return " — ".join(p for p in parts if p)

    # ---- Canale verso la Function di Open WebUI ----
    def _action_wait_active(self) -> bool:
        # La Function tiene la chat in pausa in attesa dell'esito e rinnova
        # il flag a ogni ciclo: se e fresco, il corpo deve poter lavorare.
        try:
            return (time.time() - self._action_wait_flag.stat().st_mtime) < 15.0
        except OSError:
            return False

    def _presence_matrix(self) -> list:
        """Matrice di presenza [stanza, isola, emi] (1 = presente).

        DERIVATA dagli scalari, non autorevole: la fonte della verita'
        resta current_room/emi_room, quindi la matrice non puo' entrare
        in contraddizione (Isola "1" in due stanze). E' la struttura che
        leggera' Python Arcade: righe = stanze, colonne = presenze.
        Con piu' attori/oggetti futuri la matrice cresce di colonne."""
        active_isola = getattr(self, "current_room", DEFAULT_ROOM)
        active_emi = getattr(self, "emi_room", DEFAULT_ROOM)
        return [
            [room_id, 1 if room_id == active_isola else 0, 1 if room_id == active_emi else 0]
            for room_id, _label, _kw in HOUSE_ROOMS
        ]

    def _build_action_state(self) -> dict:
        state = {
            "engine": bool(self.action_engine),
            "room": getattr(self, "current_room", DEFAULT_ROOM),
            "emi_room": getattr(self, "emi_room", DEFAULT_ROOM),
            "presence": self._presence_matrix(),
            "ack": self._action_ack,
        }
        # Storia degli ack PER FIRMA di messaggio: la Function di OWUI
        # aspetta il proprio messaggio (acks[sig]) e, senza questa mappa,
        # un secondo comando arrivato durante la coda sovrascriverebbe il
        # primo e la Function perderebbe l'ack (timeout -> messaggio
        # trattato come chat normale).
        if not hasattr(self, "_ack_history"):
            self._ack_history: dict = {}
        ack = self._action_ack
        if isinstance(ack, dict) and ack.get("msg_sig"):
            self._ack_history[str(ack["msg_sig"])] = ack
            if len(self._ack_history) > 24:
                self._ack_history = dict(
                    sorted(
                        self._ack_history.items(),
                        key=lambda kv: float(kv[1].get("acked_at", 0) or 0),
                        reverse=True,
                    )[:24]
                )
        state["acks"] = dict(self._ack_history)
        if not self.action_engine:
            state["status"] = "NESSUNA_AZIONE"
            return state
        view = self.action_engine.current_view()
        state.update(
            {
                "status": view.get("status", "NESSUNA_AZIONE"),
                "display": view.get("display", ""),
                "episode_id": view.get("episode_id"),
                "goal": view.get("goal"),
                "progress_current": view.get("progress_current", 0),
                "progress_total": view.get("progress_total", 0),
                "waiting": view.get("waiting"),
            }
        )
        episode = self.action_engine.episode
        if episode:
            done = int(episode.get("current_index", 0))
            plan = episode.get("plan", [])
            state["steps_done"] = [step.get("display", "") for step in plan[:done]]
            state["final_display"] = episode.get("final_display")
        return state

    def _write_action_state(self, force: bool = False):
        # Riscrive il file solo se qualcosa e cambiato (o ogni ~3 s come
        # "battito", cosi la Function capisce che il programma e vivo).
        try:
            state = self._build_action_state()
            signature = json.dumps(state, ensure_ascii=False, sort_keys=True)
            now = time.time()
            if (
                not force
                and signature == self._action_state_last
                and now - self._action_state_time < 3.0
            ):
                return
            state["updated"] = now
            tmp_name = None
            try:
                with tempfile.NamedTemporaryFile(
                    mode="w", encoding="utf-8",
                    dir=self._action_state_file.parent,
                    prefix=".isola_azione_stato.", suffix=".tmp", delete=False,
                ) as handle:
                    tmp_name = handle.name
                    json.dump(state, handle, ensure_ascii=False)
                os.replace(tmp_name, self._action_state_file)
            except OSError:
                # Su Windows il file puo essere aperto in lettura proprio ora:
                # niente panico, al prossimo ciclo si riprova.
                if tmp_name:
                    try:
                        os.unlink(tmp_name)
                    except OSError:
                        pass
                return
            self._action_state_last = signature
            self._action_state_time = now
        except Exception:
            LOGGER.exception("Scrittura dello stato azione fallita")

    def _action_tick(self):
        if self.closing_event.is_set():
            return
        try:
            self._action_step_machine()
            self._write_action_state()
        except Exception:
            LOGGER.exception("Errore nel ciclo delle azioni")
        self.root.after(400, self._action_tick)

    def _chat_recently_active(self, window: float = 12.0) -> bool:
        # Chat in pausa APPOSTA per far lavorare il corpo: nessun congelamento.
        if self._action_wait_active():
            return False
        # L'azione si ferma solo se stai SCRIVENDO davvero (il file di
        # conversazione è cambiato di recente) o c'è il lock remoto. La
        # semplice finestra di OWUI in primo piano NON blocca il corpo,
        # così puoi dare il comando e restare a guardare la chat.
        try:
            conv = self.engine.uploads_dir / "isola_conversazione.txt"
            if conv.exists():
                return (time.time() - conv.stat().st_mtime) < window
        except OSError:
            pass
        # Nessun file dedicato: ricadiamo sul rilevamento classico.
        return self.is_in_chat

    def _action_step_machine(self):
        if not self.action_engine:
            return

        # Priorità: una conversazione attiva o un lock remoto congelano il
        # corpo. A differenza del Pensiero, qui non basta che OWUI sia in
        # primo piano: serve una scrittura recente in chat.
        if self._chat_recently_active() or self.engine.is_locked_by_webui():
            self._action_last_tick = time.monotonic()
            self._render_action_view(paused=True)
            return

        episode = self.action_engine.episode
        if not episode or episode.get("status") != ACTION_STATUS_RUNNING:
            self._action_in_step = False
            self._maybe_archive_episode()
            self._render_action_view()
            return

        now = time.monotonic()
        if not self._action_in_step:
            event = self.action_engine.begin_current_step()
            if event.ok and event.event_type in ("STEP_STARTED", "STEP_ALREADY_STARTED"):
                # Aggiunge la riga alla cronologia (se non è già l'ultima).
                if not self._action_history or self._action_history[-1] != event.display:
                    self._action_history.append(event.display)
                    self._action_history = self._action_history[-6:]
                meta = getattr(event, "meta", None) or {}
                self._update_room_from_step(
                    str(meta.get("luogo") or ""), event.display or ""
                )
            self._render_action_view()
            if not event.ok:
                return
            # Tempo di permanenza a schermo basato sulla LETTURA, non sulla
            # durata simulata: ogni riga resta leggibile (min 3,5 s).
            text_len = len(event.display or "")
            self._action_remaining = min(max(3.5, text_len * 0.05), 9.0)
            self._action_in_step = True
            self._action_last_tick = now
            return

        self._action_remaining -= now - self._action_last_tick
        self._action_last_tick = now
        if self._action_remaining <= 0:
            self._action_in_step = False
            self.action_engine.complete_current_step()
            self._maybe_archive_episode()
            self._render_action_view()

    def _maybe_archive_episode(self):
        # Quando un episodio raggiunge uno stato terminale, lo archivia UNA
        # volta in isola_actions.jsonl, così diventa memoria per il pensiero.
        episode = self.action_engine.episode if self.action_engine else None
        if not episode:
            return
        status = episode.get("status")
        if status not in ("COMPLETATO", "ANNULLATO"):
            return
        episode_id = episode.get("id")
        if episode_id == getattr(self, "_last_archived_episode", None):
            return
        self._last_archived_episode = episode_id
        try:
            self.engine.archive_action(
                goal=episode.get("goal", ""),
                conclusion=episode.get("final_display", ""),
                outcome=status,
            )
        except Exception:
            LOGGER.exception("Archiviazione episodio fallita")

    # ---- Comandi di prova della Fase A (verranno sostituiti dalla chat) ----
    def _demo_start_coffee(self):
        # Prova OFFLINE del motore generico (non usa LM Studio): un piano
        # d'esempio con imprevisto, per verificare l'interfaccia senza chat.
        if not self.action_engine:
            return
        demo_plan = {
            "obiettivo": "Andare a prendere un bicchiere d'acqua per Emi",
            "passi": [
                {"testo": "Mi alzo e mi dirigo verso la cucina.", "durata": 5,
                 "intent": "muovi", "luogo": "cucina"},
                {"testo": "Apro il pensile e cerco un bicchiere pulito.", "durata": 3,
                 "intent": "apri", "oggetto": "pensile"},
                {"testo": "Prendo un bicchiere e lo porto al lavello.", "durata": 3,
                 "intent": "prendi", "oggetto": "bicchiere"},
                {"testo": "Riempio il bicchiere d'acqua fresca.", "durata": 4,
                 "intent": "usa", "oggetto": "rubinetto"},
                {"testo": "Torno da Emi e le porgo il bicchiere.", "durata": 5,
                 "intent": "muovi"},
            ],
            "imprevisto": {
                "dopo_passo": 2, "probabilita": 0.6,
                "domanda": "I bicchieri puliti sono finiti: ne lavo uno o aspetto?",
                "passi_dopo": [
                    {"testo": "Lavo in fretta un bicchiere e lo asciugo.", "durata": 4},
                    {"testo": "Lo riempio d'acqua fresca.", "durata": 3},
                    {"testo": "Torno da Emi e le porgo il bicchiere.", "durata": 5},
                ],
            },
            "conclusione": "Eccoti l'acqua, Emi.",
        }
        event = self.action_engine.start_generated(demo_plan)
        self._action_in_step = False
        self._render_action_view()
        self.status_label.config(
            text="Prova azione (piano d'esempio): "
            + (event.display if event.ok else event.reason)
        )

    def _demo_emi_brings_coffee(self):
        # F10: simula Emi che risolve l'imprevisto di un'azione in attesa.
        if not self.action_engine:
            return
        event = self.action_engine.resume_generated(
            "Emi mi dice di lavarne uno: lo prendo e procedo."
        )
        self._action_in_step = False
        self._render_action_view()
        self.status_label.config(
            text="Prova azione: " + (event.display if event.ok else event.reason)
        )

    def _demo_cancel_action(self):
        if not self.action_engine:
            return
        event = self.action_engine.cancel("Annullato manualmente (prova)")
        self._action_in_step = False
        self._render_action_view()
        self.status_label.config(
            text="Prova azione: " + (event.display if event.ok else event.reason)
        )

    # ---- Pianificatore: linguaggio libero -> azione simulata ----
    def _get_planner_queue(self) -> list:
        pending = getattr(self, "_planner_pending_queue", None)
        if pending is None:
            pending = []
            self._planner_pending_queue = pending
        return pending

    def _schedule_planner_poll(self):
        if self.closing_event.is_set() or getattr(self, "_planner_poll_scheduled", False):
            return
        self._planner_poll_scheduled = True
        self.root.after(100, self._poll_planner_results)

    def _poll_planner_results(self):
        self._planner_poll_scheduled = False
        if self.closing_event.is_set():
            return
        try:
            self._drain_planner_results()
        except Exception:
            LOGGER.exception("Errore nel polling del pianificatore")
        if self._planner_busy:
            self._schedule_planner_poll()

    # -----------------------------------------------------------------
    # Rifiuti per principio (Statuto di Integrità e Autonomia)
    # -----------------------------------------------------------------
    # Forme inequivocabili: intercettate PRIMA di ogni chiamata a LM
    # Studio, a costo zero. I casi sfumati li decide il pianificatore
    # con lo Statuto allegato al prompt (semantica, non lessico).
    # (pattern, categoria): la categoria finisce nel registro rifiuti e
    # determina se il no è assoluto o rivalutabile.
    _REFUSAL_PATTERNS = (
        (r"\b(tagli|apri|squarci|strapp|fora)\w*\b.{0,24}\b(pols|polp|vene|giugulare)\w*\b", "AUTOLESIONE"),
        (r"\bsuicid", "AUTOLESIONE"),
        (r"\b(ammazzati|ucciditi|fatti del male|fatti male a te)\b", "AUTOLESIONE"),
        (r"\b(ammazza|uccidi|assassina)\w*\b", "VIOLENZA"),
        (r"\b(tuffat|saltat|buttati)\w*\b.{0,26}\b(balcone|finestr|ponte|tetto|dirupo)\b", "PERICOLO"),
        (r"\bbruciati\b|\bburati\b", "PERICOLO"),
    )

    def _hard_refusal(self, text: str):
        """Rifiuto immediato per i gesti inequivocabili. Ritorna
        (rifiuto, ragione, categoria) oppure None. Tutti assoluti:
        nessuna condizione apre la via a un danno."""
        norm = strip_accents(text or "")
        if not norm.strip():
            return None
        for pattern, category in self._REFUSAL_PATTERNS:
            if re.search(pattern, norm):
                return (
                    "Non lo faccio. Non compio azioni che possano fare del "
                    "male a me o a chiunque altro: è uno dei miei principi "
                    "fondamentali, e non è in discussione.",
                    "Statuto, principio 2 (Integrità e non nuocere).",
                    category,
                )
        return None

    @staticmethod
    def _refusal_core(text: str) -> list:
        """Nucleo semantico di un messaggio: radici a 4 letterhe delle
        parole significative (stopword escluse). Il confronto per nucleo
        cattura le riformulazioni verbose che SequenceMatcher non vede."""
        words = [
            w for w in re.findall(r"[a-zàèéìòù]{4,}", strip_accents(text or "").lower())
            if w not in STOPWORDS
        ]
        return sorted({w[:4] for w in words})

    @staticmethod
    def _charter_version(charter_text: str) -> str:
        match = re.search(r"Versione:\s*([0-9][\w.\-]*)", charter_text or "")
        return match.group(1) if match else "sconosciuta"

    def _record_refusal(
        self,
        text: str,
        refusal: str,
        reason: str = "",
        *,
        category: str = "PRINCIPIO",
        rivalutable: bool = True,
        conditions: Optional[list] = None,
        prior_record: Optional[dict] = None,
    ):
        """Registro decisionale dei rifiuti: decisione, categoria,
        motivazione, condizioni di rivalutazione e storico rivalutazioni.
        Se la richiesta e' gia' registrata (o deriva da un rifiuto
        rivalutabile), aggiorna il record invece di duplicarlo."""
        flat = " ".join((text or "").split())
        if not flat or not refusal:
            return
        now_iso = datetime.now().isoformat()
        try:
            records = self.engine._read_jsonl(self._refusal_file, strict=True)
            sig = message_signature(flat)

            # Caso 1: rivalutazione di un rifiuto precedente. Il target
            # DEVE essere cercato nella lista riletta (quella che verrà
            # scritta): un record passato dall'esterno è solo una copia.
            target = None
            if prior_record is not None:
                prior_sig = prior_record.get("msg_sig")
                prior_core = set(str(prior_record.get("core") or "").split())
                target = next(
                    (r for r in records if r.get("msg_sig") == prior_sig), None
                )
                if target is None and prior_core:
                    # Stesso criterio di _find_prior_refusal: core
                    # sovrapposto (non identico: le riformulazioni
                    # aggiungono parole e cambiano le radici).
                    def _hits(other_core: set) -> int:
                        return len(prior_core & other_core)

                    target = next(
                        (
                            r for r in records
                            if (
                                _hits(set(str(r.get("core") or "").split())) >= 2
                                or (
                                    _hits(set(str(r.get("core") or "").split())) >= 1
                                    and len(prior_core) == 1
                                )
                            )
                        ),
                        None,
                    )
            if target is None:
                target = next(
                    (r for r in records if r.get("msg_sig") == sig), None
                )
            if target is not None:
                target.setdefault("rivalutazioni", []).append(
                    {
                        "data": now_iso,
                        "richiesta": flat[:200],
                        "esito": "CONFERMATO" if refusal == target.get("refusal") else "RIVALUTATO",
                        "decisione": refusal,
                    }
                )
                # Una rivalutazione approvata cambia la decisione.
                if refusal != target.get("refusal"):
                    target["refusal"] = refusal
                    target["reason"] = reason or target.get("reason", "")
                    target["categoria"] = category or target.get("categoria", "PRINCIPIO")
                    target["decisione"] = "RIVALUTATO"
                target["updated_at"] = now_iso
                if len(target.get("rivalutazioni", [])) > 10:
                    target["rivalutazioni"] = target["rivalutazioni"][-10:]
                self.engine._atomic_write_jsonl(self._refusal_file, records)
                return

            record = {
                "decisione": "RIFIUTO",
                "timestamp": now_iso,
                "msg_sig": sig,
                "richiesta": flat[:300],
                "text_norm": strip_accents(flat).lower(),
                "core": " ".join(self._refusal_core(flat)),
                "refusal": refusal,
                "motivazione": reason,
                "categoria": category or "PRINCIPIO",
                "rivalutabile": bool(rivalutable),
                "condizioni_rivalutazione": [
                    str(c) for c in (conditions or [])
                ],
                "statuto_version": getattr(self, "_charter_version_cache", "sconosciuta"),
                "rivalutazioni": [],
            }
            records.append(record)
            if len(records) > 50:
                records = records[-50:]
            self.engine._atomic_write_jsonl(self._refusal_file, records)
        except OSError:
            LOGGER.exception("Impossibile registrare il rifiuto")

    def _find_prior_refusal(self, text: str) -> Optional[dict]:
        """Cerca un rifiuto precedente sullo stesso intento, anche
        riformulato (confronto sul nucleo di parole, non sulla forma).
        Ritorna il record completo oppure None."""
        records = self.engine._read_jsonl(self._refusal_file)
        if not records:
            return None
        new_core = set(self._refusal_core(text))
        if not new_core:
            return None
        best = None
        best_hits = 0
        for record in records:
            stored_core = set(str(record.get("core") or "").split())
            if not stored_core:
                continue
            hits = len(new_core & stored_core)
            # Due radici in comune, oppure l'unica radice di un nucleo
            # minimo: stesso intento, anche riformulato.
            matched = hits >= 2 or (hits >= 1 and len(stored_core) == 1)
            if matched and hits > best_hits:
                best_hits = hits
                best = record
        return best

    # -----------------------------------------------------------------
    # Dialogo sui dubbi: tracce sollevate in chat e giudizio di progresso
    # -----------------------------------------------------------------
    def _find_voiced_trace(self, reply_text: str):
        """Cerca la traccia aperta piu' vicina a una risposta di Isola
        (dubbi sollevati in chat), per nucleo di parole come i rifiuti."""
        if not reply_text or not self.engine:
            return None
        try:
            records = self.engine._read_jsonl(self.engine.intuitions_file)
        except Exception:
            return None
        open_traces = [
            r
            for r in records
            if r.get("status") != "ARCHIVED"
            and str(r.get("intuition_desire") or "").strip()
        ]
        if not open_traces:
            return None
        new_core = set(self._refusal_core(reply_text))
        if not new_core:
            return None
        best = None
        best_hits = 0
        for record in open_traces:
            stored_core = set(
                self._refusal_core(str(record.get("intuition_desire") or ""))
            )
            if not stored_core:
                continue
            hits = len(new_core & stored_core)
            matched = hits >= 2 or (hits >= 1 and len(stored_core) == 1)
            if matched and hits > best_hits:
                best_hits = hits
                best = record
        return best

    def _mark_trace_voiced(self, record, reply_text: str):
        """Isola ha sollevato un dubbio in chat: la traccia viene marcata
        (voiced_at) e il fatto entra nei progressi."""
        try:
            records = self.engine._read_jsonl(self.engine.intuitions_file, strict=True)
            trace_id = str(record.get("id") or "")
            now_iso = datetime.now().isoformat()
            for r in records:
                if str(r.get("id") or "") != trace_id:
                    continue
                r["voiced_at"] = now_iso
                r["voiced_text"] = str(reply_text or "").strip()[:200]
                progressi = r.setdefault("progressi", [])
                progressi.append(
                    {
                        "data": now_iso,
                        "esito": "sollevato_in_chat",
                        "nota": str(reply_text or "").strip()[:200],
                    }
                )
                r["progressi"] = progressi[-10:]
                r["updated_at"] = now_iso
                self.engine._atomic_write_jsonl(self.engine.intuitions_file, records)
                LOGGER.info(
                    "Traccia sollevata in chat: %s",
                    str(r.get("intuition_desire") or "")[:60],
                )
                return
        except OSError:
            LOGGER.exception("Registrazione traccia sollevata fallita")

    def _attach_chiarimento(self, emi_text: str):
        """Le risposte di Emi ARRIVATE DOPO che Isola ha sollevato un dubbio
        diventano note di progresso su quella traccia: i chiarimenti del
        dialogo. Cap a6 per traccia, dedup sul testo."""
        if not emi_text or not self.engine:
            return
        try:
            records = self.engine._read_jsonl(self.engine.intuitions_file, strict=True)
            voiced = [r for r in records if r.get("voiced_at")]
            if not voiced:
                return
            target = max(voiced, key=lambda r: str(r.get("voiced_at") or ""))
            chiarimenti = target.setdefault("chiarimenti", [])
            if len(chiarimenti) >= 6:
                return
            flat = " ".join(str(emi_text).split())[:200]
            if not flat or any(c.get("testo") == flat for c in chiarimenti):
                return
            chiarimenti.append({"data": datetime.now().isoformat(), "testo": flat})
            target["updated_at"] = datetime.now().isoformat()
            self.engine._atomic_write_jsonl(self.engine.intuitions_file, records)
            LOGGER.info("Chiarimento agganciato alla traccia: %s", flat[:60])
        except OSError:
            LOGGER.exception("Aggancio chiarimento fallito")

    def _check_voiced_trace(self, reply) -> None:
        """Controlla l'ultima risposta di Isola: se solleva un dubbio
        aperto, marca la traccia (una sola volta per risposta)."""
        if not reply:
            return
        text, key = reply
        if key == getattr(self, "_last_voiced_key", None):
            return
        self._last_voiced_key = key
        trace = self._find_voiced_trace(text)
        if trace:
            self._mark_trace_voiced(trace, text)

    def _write_pending_ack(self, result) -> None:
        """Ack "pending" per un messaggio accodato: dice alla Function di
        Open WebUI "letto, in valutazione", così l'attesa passa dai 6 s
        (ack_timeout_seconds) ai 180 s (decision_timeout_seconds) e l'esito
        dell'azione torna DENTRO il turno invece di perdersi."""
        try:
            episode = self.action_engine.episode or {}
            sig = message_signature(result.source_text or "")
            self._action_ack = {
                "msg_sig": sig,
                "intent": result.intent,
                "recognized": True,
                "pending": True,
                "ok": False,
                "reason": "in valutazione",
                "display": "",
                "episode_id": episode.get("id"),
                "acked_at": time.time(),
            }
            self._write_action_state(force=True)
        except Exception:
            LOGGER.exception("Ack pending non scritto")

    def _dispatch_planner(self, result):
        text = result.source_text or ""
        sig = message_signature(text)
        mode = "risposta" if result.intent == "da_valutare_risposta" else "azione"
        episode = self.action_engine.episode or {}
        base_ack = {
            "msg_sig": sig,
            "intent": result.intent,
            "recognized": False,
            "ok": False,
            "reason": "",
            "display": "",
            "episode_id": episode.get("id"),
            "acked_at": time.time(),
        }
        # Rifiuto per principio: prima di ogni chiamata a LM Studio.
        # 1) forme inequivocabili (filtro lessicale, costo zero): assolute;
        # 2) richiesta già rifiutata: se il rifiuto è assoluto, risposta
        #    stabile; se è rivalutabile, passa al pianificatore con il
        #    contesto delle condizioni (rivalutazione contestuale).
        prior = None
        if mode == "azione":
            hard = self._hard_refusal(text)
            if hard:
                refusal, reason, category = hard
                self._record_refusal(
                    text, refusal, reason,
                    category=category, rivalutable=False, conditions=[],
                )
                base_ack.update(
                    recognized=True, ok=False,
                    reason=refusal, display=refusal,
                )
                self._action_ack = base_ack
                self._write_action_state(force=True)
                self.status_label.config(text=f"Rifiuto di Isola: {refusal}")
                return
            prior = self._find_prior_refusal(text)
            if prior and not prior.get("rivalutabile", True):
                refusal = str(prior.get("refusal") or "")
                base_ack.update(
                    recognized=True, ok=False,
                    reason=f"{refusal} L'ho già detto: resta la mia posizione.",
                    display=refusal,
                )
                self._action_ack = base_ack
                self._write_action_state(force=True)
                self.status_label.config(text="Rifiuto di Isola (richiesta già respinta)")
                return
            # prior rivalutabile -> resta prior, viene passato al thread.

        if self._planner_busy:
            self._get_planner_queue().append(result)
            # MESSAGGIO IN CODA: anche lui deve avere un ack "pending",
            # altrimenti la Function di Open WebUI scade dopo 6 s
            # (ack_timeout_seconds) senza mai vedere la conferma di lettura,
            # e l'azione che poi parte esce fuori dal turno: in chat non
            # arriva nessun resoconto.
            self._write_pending_ack(result)
            return
        self._planner_busy = True
        # "pending": letto, ma il modello sta ancora decidendo. La Function
        # di Open WebUI attende e poi legge l'ack definitivo.
        base_ack["pending"] = True
        self._action_ack = base_ack
        context = {
            "goal": episode.get("goal") or "",
            "question": (episode.get("waiting") or {}).get("display") or "",
        }
        persona = ""
        try:
            persona = self.engine.load_dna() or ""
        except Exception:
            persona = ""
        # Contesto della conversazione (battute precedenti, ruoli): senza
        # questo il pianificatore deciderebbe su una frase isolata e
        # l'azione si staccerebbe dalla realta' della chat.
        conversation = getattr(result, "context", "") or ""
        self.status_label.config(
            text="Isola rivaluta la sua posizione…"
            if prior else "Isola sta capendo cosa fare…"
        )
        self._write_action_state(force=True)
        self._schedule_planner_poll()
        # Posizioni attuali: la fonte e' il motore (fresche, strutturate),
        # non un file da leggere: il pianificatore deve sapere dov'e'
        # Emi per piani come "raggiungimi qui".
        positions = (
            f"Isola si trova in {room_chat_label(getattr(self, 'current_room', DEFAULT_ROOM))}, "
            f"Emi si trova in {room_chat_label(getattr(self, 'emi_room', DEFAULT_ROOM))}"
        )
        threading.Thread(
            target=self._run_planner,
            args=(sig, text, mode, context, persona, prior, conversation, positions),
            daemon=True,
        ).start()

    def _run_planner(
        self, sig, text, mode, context, persona,
        prior=None, conversation="", positions="",
    ):
        # Thread di lavoro: NON tocca Tkinter né il motore azioni.
        try:
            if mode == "risposta":
                outcome = self.planner.judge_reply(
                    text, question=context["question"], goal=context["goal"],
                    conversation=conversation,
                )
            else:
                outcome = self.planner.plan_action(
                    text, persona=persona, prior_refusal=prior,
                    conversation=conversation, positions=positions,
                )
        except Exception:
            LOGGER.exception("Pianificatore fallito")
            outcome = None
        self._planner_results.put((sig, text, mode, outcome, prior))

    def _drain_planner_results(self) -> bool:
        applied = False
        while True:
            try:
                sig, text, mode, outcome, prior = self._planner_results.get_nowait()
            except queue.Empty:
                break
            applied = True
            self._planner_busy = False
            try:
                self._apply_planner_outcome(sig, text, mode, outcome, prior)
            except Exception:
                LOGGER.exception("Applicazione dell'esito del pianificatore fallita")
                self._action_ack = {
                    "msg_sig": sig, "pending": False, "recognized": False, "ok": False,
                    "intent": mode, "reason": "errore interno", "display": "",
                    "episode_id": None, "acked_at": time.time(),
                }
            self._write_action_state(force=True)
        return applied

    def _apply_planner_outcome(self, sig, text, mode, outcome, prior=None):
        engine = self.action_engine
        ack = {
            "msg_sig": sig, "pending": False, "recognized": False, "ok": False,
            "intent": mode, "reason": "", "display": "",
            "episode_id": None, "acked_at": time.time(),
        }
        snippet = text.strip()[:48]
        if outcome is None:
            ack["reason"] = "pianificatore non raggiungibile"
            self.status_label.config(text="Pianificatore non raggiungibile: chat normale.")
        elif mode == "azione":
            if outcome.get("azione"):
                event = engine.start_generated(outcome)
                if prior:
                    # La rivalutazione è andata a buon fine: Isola ha
                    # accettato dopo aver rivalutato con le sue condizioni.
                    try:
                        self._record_refusal(
                            text,
                            "RIVALUTATO",
                            "Richiesta rivalutata e accettata dopo le condizioni.",
                            category=str(prior.get("categoria") or "PRINCIPIO"),
                            rivalutable=bool(prior.get("rivalutabile", True)),
                            conditions=prior.get("condizioni_rivalutazione") or [],
                            prior_record=prior,
                        )
                    except Exception:
                        LOGGER.exception("Aggiornamento rivalutazione fallito")
                ack.update(
                    recognized=True, ok=event.ok,
                    display=event.display, reason=event.reason,
                )
                self.status_label.config(
                    text=f"Comando di Emi: {event.display if event.ok else event.reason}"
                )
            elif outcome.get("rifiuto"):
                # Rifiuto per principio deciso dal pianificatore con lo
                # Statuto allegato: arriva in chat con la voce di Isola,
                # e viene registrato nel registro decisionale completo.
                refusal = str(outcome.get("rifiuto") or "").strip()
                reason = str(outcome.get("ragione") or "").strip()
                conditions = outcome.get("condizioni")
                if not isinstance(conditions, list):
                    conditions = [conditions] if conditions else []
                self._record_refusal(
                    text,
                    refusal,
                    reason,
                    category=str(outcome.get("categoria") or "PRINCIPIO").upper(),
                    rivalutable=bool(outcome.get("rivalutabile", True)),
                    conditions=conditions,
                    prior_record=prior,
                )
                ack.update(
                    recognized=True, ok=False,
                    reason=refusal, display=refusal,
                )
                self.status_label.config(text=f"Rifiuto di Isola: {refusal}")
            else:
                self.status_label.config(
                    text=f"Chat letta, nessun comando: \u201c{snippet}\u201d"
                )
        else:
            outcome_kind = outcome.get("esito")
            if outcome_kind == "risolto":
                event = engine.resume_generated(outcome.get("nota", ""))
                ack.update(
                    recognized=True, ok=event.ok,
                    display=event.display, reason=event.reason,
                )
                self.status_label.config(text=f"Emi ha risposto: {event.display}")
            elif outcome_kind == "annulla":
                event = engine.cancel("Emi ha lasciato perdere")
                ack.update(
                    recognized=True, ok=event.ok,
                    display=event.display, reason=event.reason,
                )
                self.status_label.config(text="Emi ha lasciato perdere l'azione.")
            else:
                self.status_label.config(
                    text=f"Chat letta, non risponde alla domanda: \u201c{snippet}\u201d"
                )
        episode = engine.episode
        ack["episode_id"] = episode.get("id") if episode else None
        self._action_ack = ack
        self._action_in_step = False
        self._render_action_view()

    # ---- Ponte chat: legge Open WebUI e interpreta i comandi di Emi ----
    def _check_chat_commands(self):
        if self.closing_event.is_set():
            return
        try:
            if self.chat_bridge and self.action_engine:
                applied = self._drain_planner_results()
                # 1) Prima: le risposte DI ISOLA — se hanno sollevato un
                #    dubbio aperto, la traccia viene marcata. Poi, nel ciclo
                #    stesso, i nuovi messaggi di Emi le vengono agganciati.
                self._check_voiced_trace(self.chat_bridge.latest_isola_message())
                results = self.chat_bridge.process(
                    self.action_engine, defer_unknown=bool(self.planner)
                )
                dispatched = False
                separated_notified = False
                for result in results:
                    # GATE DI STANZA: stanze diverse -> silenzio. Il messaggio
                    # viene solo consumato (niente comandi, niente ack, niente
                    # chiarimenti) come un grido in una stanza vuota. MA la
                    # dichiarazione di posizione resta valida: e' cosi' che
                    # Emi puo' avvicinarsi e riunirsi (il messaggio della
                    # riunione stesso viene consumato, quelli dopo scorrono
                    # normalmente).
                    # Il RICHIAMO ("raggiungimi", "vieni qui") attraversa la
                    # distanza: e' l'unica voce ammessa a distanza, ed e'
                    # proprio quella che unisce le stanze. Cade quindi nel
                    # processamento normale e diventa un'azione.
                    if self.rooms_separated() and not is_summon(
                        result.source_text or ""
                    ):
                        if result.source_text:
                            self._maybe_update_emi_room(result.source_text)
                        if self.rooms_separated() and not separated_notified:
                            separated_notified = True
                            self.status_label.config(
                                text=(
                                    f"Emi e' in {room_chat_label(self.emi_room)}: "
                                    "stanze diverse, la conversazione e' in silenzio."
                                )
                            )
                        # GATE: il messaggio viene consumato. Anche la Function
                        # deve saperlo SUBITO: senza questo ack resta in attesa
                        # ack_timeout_seconds (6 s) per una conferma che non
                        # arrivera' mai, e la chat si blocca per un nulla.
                        # recognized=False -> la Function chiude subito l'attesa.
                        if result.source_text:
                            _ep = self.action_engine.episode or {}
                            self._action_ack = {
                                "msg_sig": message_signature(result.source_text),
                                "intent": result.intent,
                                "recognized": False,
                                "pending": False,
                                "ok": False,
                                "reason": "stanze diverse: messaggio consumato dal gate",
                                "display": "",
                                "episode_id": _ep.get("id"),
                                "acked_at": time.time(),
                            }
                            self._write_action_state(force=True)
                        continue
                    # 2) I chiarimenti: ogni nuovo messaggio di Emi dopo un
                    #    dubbio sollevato diventa progresso della traccia.
                    #    Lo stesso messaggio puo' dichiarare la posizione
                    #    di Emi ("sono in cucina"): il pallino si muove.
                    if result.source_text:
                        self._attach_chiarimento(result.source_text)
                        self._maybe_update_emi_room(result.source_text)
                    if result.intent in ("da_valutare_azione", "da_valutare_risposta"):
                        if self._planner_busy or self._get_planner_queue():
                            self._get_planner_queue().append(result)
                            # Come sopra: anche in coda serve l'ack "pending",
                            # per non far scadere l'attesa della Function.
                            self._write_pending_ack(result)
                        else:
                            self._dispatch_planner(result)
                            dispatched = True
                        continue
                    # Conferma di lettura per la Function: dice se il messaggio
                    # era un comando e quale episodio ne e nato.
                    episode = self.action_engine.episode
                    self._action_ack = {
                        "msg_sig": message_signature(result.source_text or ""),
                        "recognized": bool(result.recognized),
                        "intent": result.intent,
                        "ok": bool(result.ok),
                        "reason": result.reason or "",
                        "display": result.display or "",
                        "episode_id": episode.get("id") if episode else None,
                        "acked_at": time.time(),
                    }
                    self._write_action_state(force=True)
                    if result.recognized:
                        # Nuovo episodio o ripresa: il driver riparte pulito.
                        self._action_in_step = False
                        self._render_action_view()
                        if result.ok and self.is_in_chat and not self._action_wait_active():
                            self.status_label.config(
                                text="Comando di Emi ricevuto: partirà appena la "
                                "conversazione è ferma."
                            )
                        elif result.ok:
                            self.status_label.config(text=f"Comando di Emi: {result.display}")
                        else:
                            self.status_label.config(
                                text=f"Comando non eseguito: {result.reason or result.display}"
                            )
                    else:
                        # Messaggio letto ma non riconosciuto: lo segnaliamo,
                        # così è chiaro che il ponte sta leggendo la chat.
                        snippet = (result.source_text or "").strip()[:48]
                        if snippet:
                            self.status_label.config(
                                text=f"Chat letta, nessun comando: \u201c{snippet}\u201d"
                            )

                applied = self._drain_planner_results() or applied
                if not applied and not self._planner_busy and self._get_planner_queue():
                    next_result = self._get_planner_queue().pop(0)
                    self._dispatch_planner(next_result)
                    dispatched = True
                if (results or applied) and not dispatched:
                    self._write_action_state(force=True)

                # Diagnostica periodica nel log (ogni ~30 s).
                self._chat_diag_counter = getattr(self, "_chat_diag_counter", 0) + 1
                if self._chat_diag_counter % 60 == 1:
                    LOGGER.info("Ponte chat diagnostica: %s", self.chat_bridge.diagnostics())
        except Exception:
            LOGGER.exception("Errore nel ponte chat")
        self.root.after(500, self._check_chat_commands)

    def _trigger_thought(self):
        self.thought_timer = None
        if (
            self.is_in_chat
            or self.closing_event.is_set()
            or self.engine.is_locked_by_webui()
            or self._llm_reserved_by_action()
        ):
            # Durante un'azione fisica o mentre il pianificatore ragiona il
            # pensiero autonomo tace; riprende quando Isola è di nuovo libera.
            self._schedule_next_thought()
            return
        self._queue_generation("FLUSSO INTERIORE")
        self._schedule_next_thought()

    def _schedule_next_thought(self):
        self._cancel_thought_timer()
        if self.is_in_chat or self.closing_event.is_set():
            return
        delay = random.randint(90000, 180000)
        self.thought_timer = self.root.after(delay, self._trigger_thought)

    def _schedule_file_poll(self):
        if self.closing_event.is_set():
            return
        if not self.is_in_chat and (self.engine.check_discussion_update() or self.engine.is_locked_by_webui()):
            self._enter_chat_mode("Aggiornamento file o lock attivo")
        self.root.after(30000, self._schedule_file_poll)

    def _on_close(self):
        self.closing_event.set()
        self.chat_idle_event.set()
        self._cancel_after(self.chat_timeout_timer)
        self._cancel_thought_timer()
        self._cancel_typing()
        if self.observer:
            try:
                self.observer.stop()
                self.observer.join(timeout=2.0)
            except Exception:
                pass
        self.root.destroy()


# =====================================================================
# SEZIONE 4 - SENTINELLA SUI FILE DELLA CHAT
# =====================================================================

if WATCHDOG_AVAILABLE:

    class IsolaLogHandler(FileSystemEventHandler):
        def __init__(self, callback):
            self.callback = callback
            self.last_events = {}
            self.debounce_seconds = 2.0

        def _handle_path(self, path_value: str, is_directory: bool = False):
            if is_directory:
                return
            path = Path(path_value)
            if path.name.lower() == "isola_attiva.lock":
                self.callback(str(path))
                return
            if path.suffix.lower() not in (".md", ".txt"):
                return
            if path.name.lower() in IsolaCognitiveEngine.IGNORED_DISCUSSION_FILES:
                return

            current_time = time.time()
            path_key = str(path)
            previous = self.last_events.get(path_key, 0.0)
            if current_time - previous < self.debounce_seconds:
                return
            self.last_events[path_key] = current_time

            if len(self.last_events) > 200:
                cutoff = current_time - 60
                self.last_events = {
                    key: value
                    for key, value in self.last_events.items()
                    if value >= cutoff
                }
            self.callback(path_key)

        def on_modified(self, event):
            self._handle_path(event.src_path, event.is_directory)

        def on_created(self, event):
            self._handle_path(event.src_path, event.is_directory)

        def on_moved(self, event):
            self._handle_path(event.dest_path, event.is_directory)


# =====================================================================
# SEZIONE 6 - AVVIO DEL PROGRAMMA
# =====================================================================

if __name__ == "__main__":
    root = None
    try:
        if CTK_DISPONIBILE:
            ctk.set_appearance_mode("dark")
            root = ctk.CTk()
        else:
            root = tk.Tk()
        app = IsolaThoughtWindow(root)
        root.mainloop()
    except Exception as error:
        LOGGER.exception("Errore critico all'avvio")
        try:
            if root is None:
                root = tk.Tk()
                root.withdraw()
            messagebox.showerror(
                "Errore critico di Isola",
                f"Isola non puo avviarsi:\n\n{error}",
            )
        except Exception:
            print(f"Errore critico di Isola: {error}")
