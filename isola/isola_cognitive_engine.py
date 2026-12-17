"""
isola_cognitive_engine.py — nucleo cognitivo DI ISOLA: vocabolari,
tassonomie, costanti di casa, funzioni pure E il cervello.
version: 0.7.2

0.7.2 — DIAGNOSTICA PENSIERI (Isola Pensiero, nessun cambio di logica)
  generate_thought_via_lm_studio(): il ramo
  except (ValueError, KeyError, TypeError) SCARTAVA l'eccezione in
  silenzio, mentre il pannello diceva "Controlla il log" — che non
  conteneva nulla. Ora:
    - inizializzazione SICURA prima del try: fase, tentativo (nasce
      dentro il ciclo e potrebbe non essere mai assegnato), finish_reason,
      choice;
    - LOGGER.exception con tipo, messaggio e TRACEBACK COMPLETO;
    - marcatore di fase a ogni passaggio (preparazione, richiesta,
      stream, estrazione, interpretazione, salvataggio);
    - guard annidato: la diagnostica non puo' generare una seconda
      eccezione ne' sostituire quella reale.
  Registrati SOLO fase, tentativo, trigger, finish_reason, tipo e
  messaggio: NESSUN prompt, NESSUN DNA, NESSUNA cronologia della chat.
  Messaggio mostrato in UI INVARIATO, letteralmente.
  Non toccati: logica di generazione, _stream_chat_completion(),
  isola_cognizione.py, isola_llm.py, chat, memoria, desideri, intuizioni,
  azioni, autonomia H24.

0.7.1 — CORREZIONI MIRATE A contesto_iniziativa_autonoma()
  1) _riga_attivita() ora e' davvero @staticmethod con firma SENZA self:
     la chiamata self._riga_attivita(testo) passa un solo argomento. (La
     forma con @staticmethod + self avrebbe dato TypeError, intercettato
     dal try/except: il resoconto diventava uno spunto vuoto.)
  2) primo() considera ora anche intuition_desire, che e' il campo REALE
     del contenuto in isola_intuizioni.jsonl. Senza, tutte le intuizioni
     aperte venivano recuperate vuote e scartate dal filtro di lunghezza.
  3) Un record con archived_at e' considerato archiviato anche se lo
     status non dice ARCHIVED (stesso intento di esclusione).
  Verificato su record reali del formato (50 record del backup):
  category DEsIDIERIO/CURIOSITA/IMMAGINAZIONE/DUBBIO, status
  RESTING/AVAILABLE, campo intuition_desire. Nessun record o archivio
  modificato.

0.7.0 — H24 FASE 3, PASSO 6: contesto_iniziativa_autonoma()
  Nuovo punto di accesso che raccoglie gli spunti cognitivi per le
  iniziative autonome, SENZA toccare il ciclo dei pensieri:
    - nessun update_focus (focus_path, focus_cycles, cooldown);
    - nessun get_internal_memory_context (latest_thought*);
    - nessuna scrittura negli archivi;
    - selezione con random.Random() INDIPENDENTE: il RNG globale del
      motore resta invariato (verificato con random.getstate()).
  Fonti riusate dove pure: get_recent_discussion, get_memoryvision_context,
  _stato_corporeo, load_dna. Adattamenti isolati (stessi percorsi di
  lettura, scelta deterministica) per tracce, temi, azioni e ricerche web.
  Memorie storiche: isola.db via self.memoria (sola lettura) e webui.db via
  isola_webui.ricordi_webui (mode=ro, import lazily, solo se il file
  esiste). Archivi DISTINTI, non fusi.
  Output: stringa corta, <= 560 caratteri, per il canale "Spunto di Isola"
  (limite 600) di IsolaPlanner.plan_action(origine="iniziativa").

ESTRATTO da isola_pensiero.pyw (FASE 4, punto 4-B) con uno script di
taglio: le funzioni NON sono state riscritte, sono le stesse righe.
Il file di origine resta intatto come riferimento e come archetipo per
i test di parita'.

Questo modulo contiene SOLO dati e funzioni pure: nessuno stato, nessuna
connessione, nessun import di Tkinter, nessuna chiamata a LM Studio.

Contenuto (righe di provenienza da isola_pensiero.pyw):
    fix_mojibake            183
    EMOTION_RULES           196
    EMOTION_WEIGHT          241
    strip_accents           256
    INTUITION_RULES         266
    EMOTION_ICON            290
    INTUITION_ICON          304
    INTUITION_COLOR         314
    STOPWORDS               343
    HOUSE_ROOMS             490
    DEFAULT_ROOM            500
    HOUSE_ROOM_NAMES        587
    room_chat_label         599
    spezza_in_blocchi       3596  (era IsolaThoughtWindow._split_into_blocks)
"""

from __future__ import annotations

import json
import logging
import os
import random
import re
import tempfile
import time
import uuid
from collections import Counter
from html.parser import HTMLParser
from datetime import datetime
from difflib import SequenceMatcher
import requests
import unicodedata
from pathlib import Path
from typing import Any, Dict, Optional


# --- fix_mojibake  (isola_pensiero.pyw:183-191, riparazione mojibake) ---
def fix_mojibake(text: str) -> str:
    """Ripara stringhe UTF-8 interpretate erroneamente come Latin-1/Cp1252."""
    if not text:
        return ""
    try:
        return text.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return text



# --- EMOTION_RULES  (isola_pensiero.pyw:196-238, vocabolario emotivo) ---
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



# --- EMOTION_WEIGHT  (isola_pensiero.pyw:241-255, pesi delle tonalita') ---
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




# --- strip_accents  (isola_pensiero.pyw:256-261, normalizzazione accenti) ---
def strip_accents(text: str) -> str:
    """Riduce il testo a lettere semplici e minuscole."""
    normalized = unicodedata.normalize("NFD", text.casefold())
    return "".join(ch for ch in normalized if unicodedata.category(ch) != "Mn")




# --- INTUITION_RULES  (isola_pensiero.pyw:266-289, categorie delle tracce) ---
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



# --- EMOTION_ICON  (isola_pensiero.pyw:290-303, icone tonalita') ---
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



# --- INTUITION_ICON  (isola_pensiero.pyw:304-313, icone categorie) ---
INTUITION_ICON = {
    "DESIDERIO": ("\U0001F48B", "\u2665"),
    "CURIOSITA": ("\U00002728", "\u2726"),
    "GIOCOSITA": ("\U0001F3B2", "\u2682"),
    "DUBBIO": ("\U0001F914", "?"),
    "IMMAGINAZIONE": ("\U0001F308", "\u2756"),
    "PAURA": ("\U0001F480", "\u2620"),
    "SCONOSCIUTA": ("\U00002753", "\u25A1"),
}



# --- INTUITION_COLOR  (isola_pensiero.pyw:314-323, colori categorie) ---
INTUITION_COLOR = {
    "DESIDERIO": "#e0b66e",
    "GIOCOSITA": "#f6c667",
    "IMMAGINAZIONE": "#b687c5",
    "CURIOSITA": "#7bd389",
    "DUBBIO": "#6fa8c7",
    "PAURA": "#d1495b",
    "SCONOSCIUTA": "#7b6681",
}



# --- STOPWORDS  (isola_pensiero.pyw:343-351, stopwords) ---
STOPWORDS = frozenset("""
a ad ai al alla alle allo anche ancora avere box que chi ci come con cosa
cui da dal dalla del della delle dello di dove due e ed essere fa fare gli
ha hanno ho i il in io la le lo loro ma me mi mia mie mio miei ne nel nella
nelle no noi non nostro o per piu poi qual quale quando quasi quel quella
quello questa queste questi questo se sei senza si sia siamo solo sono sua
sue sui sul sulla suo te ti tra tu tua tue tuo tutti tutto un una uno vi voi
""".split())



# --- HOUSE_ROOMS  (isola_pensiero.pyw:490-499, le 8 stanze) ---
HOUSE_ROOMS = (
    ("soggiorno", "soggiorno", ("soggiorno", "salotto", "divano")),
    ("cucina", "cucina", ("cucina", "fornell", "lavello", "dispensa", "frigorifero")),
    ("bagno", "bagno", ("bagno", "doccia", "specchio del bagno", "lavabo")),
    ("camera", "camera", ("camera da letto", "camera", "letto", "comodino", "armadio")),
    ("studio", "studio", ("studio", "scrivania")),
    ("biblioteca", "biblioteca", ("biblioteca", "libreria", "scaffal")),
    ("giardino", "giardino d'inv.", ("giardino d'inverno", "giardino", "serra", "veranda", "piante")),
    ("ingresso", "ingresso", ("ingresso", "porta d'ingresso", "entrata", "anticamera")),
)


# --- DEFAULT_ROOM  (isola_pensiero.pyw:500-502, stanza di default) ---
# ATTENZIONE (FASE 7): e' un valore di VISUALIZZAZIONE. Non deve mai
# diventare una posizione fisica o una conoscenza attribuita a Isola:
# chi legge una posizione che non sa, usa POSIZIONE_SCONOSCIUTA.
DEFAULT_ROOM = "soggiorno"

# FASE 7 — stato ESPlicito quando la posizione di Isola non e' registrata.
# Silenzio o un generico "in casa" farebbero attribuire a Gemma una
# posizione non verificata: meglio dirle di non sapere dove si trovi.
POSIZIONE_SCONOSCIUTA = (
    "posizione di Isola non registrata: non sai dove ti trovi, "
    "non assumere alcuna stanza"
)




# --- HOUSE_ROOM_NAMES  (isola_pensiero.pyw:587-598, nomi per la chat) ---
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




# --- room_chat_label  (isola_pensiero.pyw:599-600, etichetta stanza per la chat) ---
def room_chat_label(room_id: Optional[str]) -> str:
    return HOUSE_ROOM_NAMES.get(room_id or DEFAULT_ROOM, "soggiorno")


def resolve_house_room(luogo: str = "", step_text: str = "") -> Optional[str]:
    """Riconosce una delle 8 stanze partendo prima da meta.luogo e poi,
    come rete di sicurezza, dal testo narrativo del passo.
    (ESTRATTO da isola_pensiero.pyw:503-515, invariato.)"""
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
# dichiarazioni e vengono ignorate.
# (ESTRATTO da isola_pensiero.pyw:521-546, invariato.)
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


# --- spezza_in_blocchi  (isola_pensiero.pyw:3596-3616,
#     era IsolaThoughtWindow._split_into_blocks, @staticmethod) ---
def spezza_in_blocchi(text: str, max_chars: int = 300) -> list[str]:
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


# ====================================================================
# FASE 4-D1 — IL CERVELLO
# Estratto meccanicamente da isola_pensiero.pyw (righe 651-2599).
# Togli12 metodi: i7 sovrascritti da Cognizione (i corpi vecchi sono
# morti) e i5 inutilizzati/canali OWUI (_configure_logging, decisione3;
# active_window_title, foreground_process_name, A4; check_discussion_update,
# loop OWUI; archive_action, nessun call site).
# RISULTATO: niente ctypes, niente wintypes, niente tkinter, niente
# RotatingFileHandler — i canali OWUI sono spariti con i metodi.
# ====================================================================


# --- LOGGER  (isola_pensiero.pyw:178-178) ---
LOGGER = logging.getLogger("isola_pensiero")


# --- EMOTION_FALLBACK  (isola_pensiero.pyw:239-239) ---
EMOTION_FALLBACK = ("Riflessione", "#4a90e2")


# --- INTUITION_TEMPER  (isola_pensiero.pyw:324-332) ---
INTUITION_TEMPER = {
    "DESIDERIO": {"span": 2, "recency": 3.0},
    "DUBBIO": {"span": 2, "recency": 2.5},
    "PAURA": {"span": 2, "recency": 2.5},
    "CURIOSITA": {"span": 5, "recency": 0.8},
    "IMMAGINAZIONE": {"span": 5, "recency": 0.8},
    "GIOCOSITA": {"span": 5, "recency": 0.9},
    "SCONOSCIUTA": {"span": 3, "recency": 1.5},
}


# --- DEFAULT_TEMPER  (isola_pensiero.pyw:334-334) ---
DEFAULT_TEMPER = {"span": 3, "recency": 1.5}


# --- INTUITION_WEIGHT  (isola_pensiero.pyw:352-360) ---
INTUITION_WEIGHT = {
    "DESIDERIO": 0,
    "GIOCOSITA": 0,
    "IMMAGINAZIONE": 0,
    "CURIOSITA": 0,
    "DUBBIO": 0,
    "PAURA": 0,
    "SCONOSCIUTA": 0,
}


# --- _DIRECTIVE_SYNTHESIS  (isola_pensiero.pyw:370-373) ---
_DIRECTIVE_SYNTHESIS = (
    "Unisci le tracce del passato (chat passate, ricordi visivi, tuoi "
    "pensieri recenti e dubbi irrisolti) con un vettore proiettato al futuro."
)


# --- _DIRECTIVE_CONTRACT  (isola_pensiero.pyw:374-382) ---
_DIRECTIVE_CONTRACT = (
    "Scrivi in prima persona, come un pensiero che nasce in silenzio: "
    "non descrivere il tuo stato, vivilo. Non ripetere cio' che hai gia' "
    "pensato: se un tema e' gia' stato toccato, prendine un ramo nuovo o "
    "lascialo andare. Formula un'intuizione spontanea, un desiderio da "
    "esplorare, un dubbio o una tensione aperta. Produci soltanto il "
    "pensiero finale, senza mostrare ragionamento interno, e completa "
    "sempre la frase. Un solo nucleo per pensiero: quando l'intuizione "
    "e' espressa, fermati. Non svilupparla ulteriormente, non elencare "
    "considerazioni e non aggiungere spiegazioni."
)


# --- EXPLORATION_BY_SPINTA  (isola_pensiero.pyw:384-409) ---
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


# --- EXPLORATION_BY_TONALITA  (isola_pensiero.pyw:413-425) ---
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


# --- DDGParser  (isola_pensiero.pyw:607-644) ---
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


class IsolaCognitiveEngine:
    def _configure_logging(self) -> None:
        """SOSTITUITO (decisione 3): la configurazione del log resta al vecchio file.

        __init__ la chiama, quindi va soddisfatta — ma NON la copiamo:
        lo shell configura il logging con logging.basicConfig e la
        cartella logs/ ospita i nuovi log. isola_pensiero.log resta dove
        sta e non viene mai toccato.
        """
        return None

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


    # Prompt che entrano nel PENSIERO AUTONOMO, letti dalla cartella
    # uploads/systemprompt/ (gli stessi file della chat: una sola copia).
    # 03 strumenti e 04 statuto restano fuori: nel pensiero non esistono
    # tool, e lo statuto viene gia' consegnato al pianificatore come
    # charter. 06 e' solo per l'umano.
    DNA_PROMPT_FOLDER = "systemprompt"
    DNA_PROMPT_PREFIXES = ("01_", "02_", "05_")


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
        provenance: Optional[dict] = None,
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
            # TUTTI i segnali di provenienza gia' calcolati dal motore,
            # con i loro valori reali on/warn/off (dna, chat, visione,
            # web, memoria, traccia, azione, tema, corpo). E' la fonte
            # dei 9 dot in SEZ-04: "sources" resta com'e' perche' lo
            # leggono anche gli strumenti (sono booleani).
            "provenienza": dict(provenance or {}),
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

    @staticmethod
    def _is_meaningful_intuition(text: str) -> bool:
        """Evita di archiviare esitazioni o frammenti come tracce interiori.

        Il pensiero originale viene comunque conservato nello storico:
        questo controllo riguarda soltanto la nascita di un'intuizione.
        """
        raw = str(text or "").strip()
        if not raw:
            return False

        # Ignora la formattazione Markdown ai soli fini della validazione.
        plain = re.sub(r"[\*_\x60>#]", " ", raw)
        plain = re.sub(r"\s+", " ", plain).strip()
        words = re.findall(r"[a-zàèéìòù]+", strip_accents(plain))
        if len(words) < 3:
            return False

        interjections = {
            "mmm", "mm", "mmh", "mh", "uh", "eh", "ah", "oh",
            "boh", "beh", "mah", "uff", "ops",
        }
        meaningful_words = [word for word in words if word not in interjections]
        if len(meaningful_words) < 3:
            return False

        # Una frase breve lasciata palesemente in sospeso non è una traccia.
        if len(words) <= 4 and re.search(r"(?:\.{2,}|…|[-,:])\s*$", raw):
            return False

        return True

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

    def _stato_corporeo(self) -> str:
        """isola_stato_corporeo.txt — la posizione DI ISOLA.

        FASE 7: se la posizione MANCA (file assente o frase assente) non
        torna una stringa vuota — che lascerebbe Gemma senza stato — ma
        uno stato ESPlicito di posizione sconosciuta. Mai una stanza
        predefinita, mai un'affermazione generica che suggerisca una
        posizione non verificata.

        UNICO punto di lettura: lo usano il primo pensiero (AVVIO /
        RIPRESA) e ogni pensiero normale ([Dove sei]). Il percorso si
        deriva da uploads_dir (niente attributi della finestra), quindi
        rilegge il file A OGNI generazione: dopo un movimento il
        pensiero successivo riceve gia' la stanza nuova.
        """
        try:
            testo = (
                self.uploads_dir / "isola_stato_corporeo.txt"
            ).read_text(encoding="utf-8", errors="replace")
        except OSError:
            return POSIZIONE_SCONOSCIUTA
        # FASE 2 — principio epistemico: a Gemma NON arriva la posizione
        # di Emi. Resta la posizione di Isola e il SUO stato; la posizione
        # di Emi resta al gate di presenza, che e' interno al sistema.
        isola = re.search(r"Isola si trova in ([^.]+)\.", testo)
        if not isola:
            return POSIZIONE_SCONOSCIUTA
        # FASE 7b: l'etichetta deve essere una delle 8 stanze REALI.
        # Qualsiasi altro testo ("corridoio", un refuso, un nome
        # inventato) NON diventa una posizione: Gemma riceve lo stato
        # ignoto, mai un nome non verificato.
        etichetta = isola.group(1).strip()
        valide = {v.strip().lower() for v in HOUSE_ROOM_NAMES.values()}
        if etichetta.lower() not in valide:
            return POSIZIONE_SCONOSCIUTA
        parti = [f"Isola si trova in {etichetta}."]
        stato = re.search(r"(Non sta compiendo[^.]*\.)", testo)
        if stato:
            parti.append(stato.group(1).strip())
        return " ".join(parti)

    @staticmethod
    # =================================================================
    # H24 FASE 3, PASSO 6 — SPUNTO PER L'INIZIATIVA AUTONOMA
    # =================================================================
    @staticmethod
    def _riga_attivita(testo: str) -> str:
        """Obiettivo + esito di un resoconto, in una riga. Solo lettura.

        STATIC: non tocca l'istanza, e la chiamata resta
        self._riga_attivita(r.get("testo")) — un solo argomento.
        """
        righe = [r.strip() for r in str(testo or "").replace("\r\n", "\n").split("\n")]
        obiettivo = next((r.split(":", 1)[1].strip()
                          for r in righe if r.startswith("Obiettivo:")), "")
        if not obiettivo:
            return ""
        esito = next((r.split(":", 1)[1].strip()
                      for r in righe if r.startswith("Esito verificato")), "")
        stato = ("completata" if "COMPLETATO" in esito.upper()
                 else "annullata" if "ANNULLATO" in esito.upper()
                 else "in corso")
        return f"{obiettivo[:120]} — {stato}"

    def contesto_iniziativa_autonoma(self, max_caratteri: int = 560) -> str:
        """Spunto cognitivo per un'iniziativa autonoma (H24 Fase 3, passo 6).

        ISOLAMENTO — qui NON si tocca il ciclo dei pensieri:
          * nessun update_focus (cambia focus_path, focus_cycles e i
            cooldown delle fonti);
          * nessun get_internal_memory_context (scrive latest_thought e
            latest_thought_emotion e pesca col RNG globale);
          * nessuna scrittura negli archivi (_save_thought,
            _atomic_write_jsonl, _mark_intuition_used, write_interior_state);
          * la selezione usa un generatore INDIPENDENTE (random.Random()):
            il random globale del motore resta esattamente dov'era.

        Le letture riusate sono solo quelle senza effetti collaterali
        (discussione, memoria visiva, stato corporeo, DNA); per le altre
        qui ci sono adattamenti isolati che riusano gli STESSI percorsi di
        recupero (_read_jsonl, i file di archivio) con scelta
        deterministica, senza pescare col RNG globale.

        Ritorna una stringa corta, compatibile col limite di 600
        caratteri di "Spunto di Isola" in IsolaPlanner.plan_action().
        "" se non c'e' nulla: e' il Pianificatore a decidere se fare
        qualcosa o no, non questo metodo.
        """
        rng = random.Random()          # INDIPENDENTE: non tocca il globale
        candidati: list[tuple[int, str, str]] = []

        def aggiungi(priorita: int, etichetta: str, testo: Any, limite: int = 190):
            pulito = " ".join(str(testo or "").split())
            if len(pulito) < 12:        # niente di raccontabile
                return
            candidati.append((priorita, etichetta, pulito[:limite]))

        # intuition_desire e' il campo REALE del contenuto in
        # isola_intuizioni.jsonl (verificato su archivi/isola_intuizioni
        # del backup: 50 record, chiavi id/timestamp/source/category/
        # category_free/intuition_desire/status/use_count/...). Senza,
        # ogni intuizione aperta veniva recuperata vuota e scartata.
        def primo(records, chiavi=("intuition_desire", "text", "thought",
                                  "intuition", "content", "message")):
            for r in records or []:
                for k in chiavi:
                    v = str(r.get(k) or "").strip()
                    if v:
                        return v
            return ""

        # --- TRACCIA: intuizioni e desideri ancora APERTI (priorita' 0)
        try:
            # "aperto" = status != ARCHIVED (stesso criterio di
            # Controllore.desideri()) E senza archived_at: un record con
            # il timestamp di archiviazione e' archiviato, anche se lo
            # status non lo dice.
            aperte = [
                r for r in self._read_jsonl(self.intuitions_file)
                if str(r.get("status") or "").upper() != "ARCHIVED"
                and not str(r.get("archived_at") or "").strip()
            ]
            for r in aperte[-3:]:
                categoria = str(r.get("category") or r.get("category_free") or "").strip()
                etichetta = ("Desiderio aperto" if categoria.upper() == "DESIDERIO"
                             else "Intuizione aperta")
                testo = primo([r])
                if categoria and testo:
                    testo = f"{categoria}: {testo}"
                aggiungi(0, etichetta, testo)
        except Exception:  # noqa: BLE001 — una fonte che fallisce non blocca
            LOGGER.debug("Traccia non leggibile per l'iniziativa", exc_info=True)
        try:
            for riga in (self.interior_state_file.read_text(
                    encoding="utf-8", errors="replace").splitlines())[-3:]:
                aggiungi(0, "Traccia aperta", riga)
        except OSError:
            pass

        # --- MEMORIA: isola.db, sola lettura (priorita' 0 e 1)
        memoria = getattr(self, "memoria", None)
        if memoria is not None:
            try:
                for r in memoria.messaggi(origine="azione", limite=2, recenti=True):
                    aggiungi(0, "Cosa ho gia' fatto", self._riga_attivita(r.get("testo")))
            except Exception:  # noqa: BLE001
                LOGGER.debug("Resoconti non leggibili per l'iniziativa", exc_info=True)
            try:
                for r in memoria.messaggi(limite=2, recenti=True):
                    aggiungi(1, "Ricordo recente", r.get("testo"))
            except Exception:  # noqa: BLE001
                LOGGER.debug("Memoria non leggibile per l'iniziativa", exc_info=True)

        # --- MEMORIA VISIVA (priorita' 1) — lettura pura, riusata
        try:
            aggiungi(1, "Ricordo visivo", self.get_memoryvision_context())
        except Exception:  # noqa: BLE001
            LOGGER.debug("Memoria visiva non disponibile", exc_info=True)

        # --- TEMI ricorrenti (priorita' 1) — adattamento isolato
        try:
            temi = [str(r.get("theme") or "").strip()
                    for r in self._read_jsonl(self.thoughts_file)]
            temi = [t for t in temi if t]
            if temi:
                # "Tema: <nome>" e non il solo nome: un tema e' corto di
                # per se e il filtro di lunghezza lo scarterebbe sempre.
                aggiungi(1, "Tema ricorrente", f"Tema: {temi[-1]}")
                if len(set(temi[-3:])) == 1:
                    aggiungi(1, "Tema che si ripete",
                             f"Tema ricorrente: {temi[-1]}")
        except Exception:  # noqa: BLE001
            pass

        # --- ATTIVITA' AUTONOME COMPLETATE gia' nella memoria (priorita' 0)
        # (coperta sopra da origine="azione"; qui le azioni archiviate del motore)
        try:
            azioni = self._read_jsonl(self.actions_file)
            if azioni:
                ultimo = azioni[-1]
                aggiungi(0, "Ultima azione registrata",
                         primo([ultimo], ("display", "text", "goal", "obiettivo")))
        except Exception:  # noqa: BLE001
            pass

        # --- RICERCHE WEB recenti (priorita' 2) — adattamento isolato
        try:
            ricerche = self._read_jsonl(self.web_searches_file)
            if ricerche:
                snippets = ricerche[-1].get("snippets") or []
                aggiungi(2, "Qualcosa che avevo cercato",
                         " | ".join(s for s in snippets[:2] if s))
        except Exception:  # noqa: BLE001
            pass

        # --- CONVERSAZIONI PRECEDENTI: webui.db, SOLO LETTURA (priorita' 2)
        # Archivio DISTINTO da isola.db: non si fondono, non si copiano.
        try:
            db = self.base_dir / "data" / "webui.db"
            if db.exists():
                from isola_webui import ricordi_webui   # mode=ro, mai scrittura
                aggiungi(2, "Conversazioni precedenti (webui.db)",
                         ricordi_webui(db, limite=3))
        except Exception:  # noqa: BLE001 — file assente o schema diverso
            LOGGER.debug("webui.db non leggibile per l'iniziativa", exc_info=True)

        # --- CHAT recente (priorita' 2) — lettura pura, riusata
        try:
            aggiungi(2, "Conversazione recente", self.get_recent_discussion())
        except Exception:  # noqa: BLE001
            pass

        # --- Contesto stabile: stato corporeo e DNA (sempre, ma corti)
        stabili: list[str] = []
        try:
            corpo = self._stato_corporeo()
            if corpo:
                stabili.append(f"[Dove sono] {corpo[:130]}")
        except Exception:  # noqa: BLE001
            pass
        try:
            load_dna = getattr(self, "load_dna", None)
            if callable(load_dna):
                dna = load_dna()
                if dna:
                    stabili.append(f"[Chi sono] {dna[:90]}")
        except Exception:  # noqa: BLE001
            pass

        if not candidati and not stabili:
            return ""
        # --- SELEZIONE: fino a 3 fonti, priorita' + rumore INDIPENDENTE.
        # Non e' una sequenza rigida: la priorita' pesa, il rumore lascia
        # emergere fonti diverse a ogni iniziativa.
        scelti = sorted(candidati, key=lambda c: c[0] + rng.random() * 1.6)[:3]
        parti = stabili + [f"[{etichetta}] {testo}" for _, etichetta, testo in scelti]
        blocco = "\n".join(parti)
        if len(blocco) > max_caratteri:
            righe = blocco.split("\n")
            out, tot = [], 0
            for riga in righe:
                if tot + len(riga) + 1 > max_caratteri:
                    break
                out.append(riga)
                tot += len(riga) + 1
            blocco = "\n".join(out)
        return blocco

    @staticmethod
    def _budgeti_pensiero(modalita: str, max_pensiero: int,
                          default: int, retry: int) -> tuple:
        """Budget dei tentativi, rispettando il tetto della modalita'.

        FLASH: il tetto (120) vale al PRIMO tentativo E nel ciclo dei
        retry — non viene mai sostituito dai budget generali.
        Le altre modalita' restano come prima: (1024, 1536).
        """
        if modalita == "flash":
            return (max_pensiero, max_pensiero)
        return (default, retry)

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
                    # FASE 7c: STESSA validazione degli altri pensieri:
                    # mai passare a Gemma una stanza non riconosciuta.
                    # Se non e' valida il "Sei in ..." non viene scritto
                    # e [Dove sei] portera' POSIZIONE_SCONOSCIUTA.
                    candidato = m_pos.group(1).strip()
                    valide = {v.strip().lower()
                              for v in HOUSE_ROOM_NAMES.values()}
                    if candidato.lower() in valide:
                        posizione = candidato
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
            body_state = self._stato_corporeo()
            user_content += (
                "\n\n[Il tuo corpo - primo pensiero]\n"
                # FASE 7: _stato_corporeo() non torna MAI piu' vuoto (la
                # posizione sconosciuta e' uno stato esplicito), quindi il
                # vecchio fallback "in casa" — che suggeriva una posizione
                # non verificata — non serve piu' e viene rimosso.
                f"{body_state}\n"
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

        # [Dove sei] entra in OGNI pensiero, non solo nel primo. Prima la
        # posizione arrivava solo in flash e in AVVIO/RIPRESA DOPO
        # ATTIVITA: nella maggior parte dei pensieri Isola non sapeva
        # in quale stanza si trovasse.
        dove_sono = self._stato_corporeo()
        if dove_sono:
            user_content += f"\n\n[Dove sei]: {dove_sono}"

        # FASE 3 — PRIMO COMPORTAMENTO: percezione locale (docs/VERIFICA.md
        # sez.18). Il SISTEMA sa dove sono entrambi, ma qui entra SOLO cio'
        # che Isola puo' percepire: un rumore da indagare quando le stanze
        # sono diverse, la vista di Emi quando sono insieme. Mai la posizione
        # di Emi come INFORMAZIONE, e nessun segnale dal chat di Emi.
        try:
            from isola_posizioni import percezione_sonora, percezione_visiva

            percezione = (percezione_sonora(self.uploads_dir)
                          or percezione_visiva(self.uploads_dir))
        except Exception:  # noqa: BLE001 — nessuna percezione, nessun danno
            percezione = ""
        if percezione:
            user_content += f"\n\n[Percezione]: {percezione}"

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

        # --- DIAGNOSTICA PENSIERI (Isola Pensiero, 16-12-2026) ---
        # Inizializzata PRIMA del try, come richiesto: "tentativo" nasce
        # dentro il ciclo for e potrebbe non essere mai assegnato se
        # l'eccezione arriva prima del primo giro; "fase" dice a che
        # punto siamo arrivati. Si registra SOLO tipo, messaggio, fase,
        # tentativo e finish_reason: MAI prompt, DNA, cronologia della
        # chat o altri contenuti personali.
        fase = "preparazione"
        tentativo: int = 0
        finish_reason = None
        choice = None
        try:
            choice = None
            # Il ciclo dei tentativi deve RISPETTARE il tetto della
            # modalita'. Prima partiva da (max_tokens, retry_max_tokens)
            # = (1024,1536) e riscriveva payload["max_tokens"] PRIMA
            # della prima chiamata: in flash il limite di120 non veniva
            # mai applicato, ne' al primo tentativo ne' al retry.
            budgets = self._budgeti_pensiero(
                modalita, max_pensiero, self.max_tokens, self.retry_max_tokens)

            fase = "richiesta"
            for attempt, token_budget in enumerate(budgets, start=1):
                payload["max_tokens"] = token_budget
                tentativo = attempt
                choice = self._stream_chat_completion(payload, cancel_check)
                if choice is None:
                    return None
                fase = "stream"
                if isinstance(choice, dict):
                    finish_reason = choice.get("finish_reason")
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

            fase = "estrazione"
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
            fase = "interpretazione"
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

            fase = "salvataggio"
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
                provenance=provenance,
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
                if (
                    (spinta_canonica or spinta_libera)
                    and self._is_meaningful_intuition(thought_text)
                ):
                    self._save_or_consolidate_intuition(
                        thought_text,
                        emotion,
                        trigger_source,
                        spinta_canonica or "SCONOSCIUTA",
                        category_free=spinta_libera,
                    )
                elif spinta_canonica or spinta_libera:
                    LOGGER.info(
                        "Traccia interiore non archiviata: pensiero troppo breve "
                        "o incompleto (%s)",
                        thought_text[:80],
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
        except (ValueError, KeyError, TypeError) as errore:
            # DIAGNOSTICA (Isola Pensiero, 16-12-2026): prima questa
            # eccezione veniva SCARTATA in silenzio e il pannello diceva
            # "Controlla il log" senza che ci fosse nulla da leggere.
            # Ora il traceback ARRIVA nel log.
            # Contenuti registrati: fase, tentativo, trigger, finish_reason,
            # tipo e messaggio dell'eccezione. NESSUN prompt, NESSUN DNA,
            # NESSUNA cronologia della chat.
            # Il try/except garantisce che la diagnostica non possa mai
            # generare una seconda eccezione e sostituire l'errore reale.
            try:
                LOGGER.exception(
                    "Pensiero non generato | fase=%s | tentativo=%d | "
                    "trigger=%s | finish=%s | %s: %s",
                    fase, tentativo, trigger_source,
                    finish_reason if finish_reason is not None else "-",
                    type(errore).__name__, errore,
                )
            except Exception:  # noqa: BLE001 — la diagnostica non deve mai rompere
                try:
                    LOGGER.error(
                        "Pensiero non generato: diagnostica non disponibile "
                        "(fase=%s, tentativo=%d)", fase, tentativo,
                    )
                except Exception:  # noqa: BLE001 — nemmeno il log di riserva
                    pass
            return (
                "Errore",
                "#ff4a4a",
                "LM Studio ha restituito una risposta non valida. Controlla il log.",
                None,
                None,
            )
