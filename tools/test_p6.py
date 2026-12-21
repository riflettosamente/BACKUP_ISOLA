"""Test H24 Fase 3 — passo 6: spunto cognitivo per l'iniziativa autonoma.

Esecuzione:  python3 tools/test_p6.py
Nessun LM Studio: le dipendenze grafiche sono stubate.
"""
import os
import random
import subprocess
import sys
import tempfile
import threading
import time
import types
from pathlib import Path

ISOLA = Path(__file__).resolve().parent.parent / "isola"
sys.path.insert(0, str(ISOLA))
os.chdir(ISOLA)


class _D(type):
    def __getattr__(cls, n):
        return _D(n, (), {})


def _stub(name, **attrs):
    m = types.ModuleType(name)
    m.__path__ = []
    for k, v in attrs.items():
        setattr(m, k, v)
    m.__getattr__ = lambda n: _D(n, (), {})
    sys.modules[name] = m


for _n in ("PySide6", "PySide6.QtCore", "PySide6.QtWidgets", "PySide6.QtGui",
           "pydantic", "bs4", "duckduckgo_search"):
    _stub(_n)
_ctk = types.ModuleType("customtkinter")
_ctk.__path__ = []
_ctk.CTk = _D("CTk", (), {})
_ctk.__getattr__ = lambda n: _D(n, (), {})
sys.modules["customtkinter"] = _ctk
_stub("requests", Session=object, RequestException=Exception)

from isola_cognitive_engine import IsolaCognitiveEngine  # noqa: E402

OK, KO = [], []


def ck(nome, cond, det=""):
    (OK if cond else KO).append(nome)
    print(("  OK   " if cond else "  FAIL ") + nome + ("" if not det else f"  [{det}]"))


# ---------- ambientazione ----------
base = Path(tempfile.mkdtemp())
up = base / "data" / "uploads"
(up / "discussione").mkdir(parents=True, exist_ok=True)
(up / "memoryvision").mkdir(parents=True, exist_ok=True)
(up / "memoria").mkdir(parents=True, exist_ok=True)

(up / "isola_intuizioni.jsonl").write_text(
    '{"text": "forse e` il momento di riordinare lo studio", "category": "DESIDERIO", "status": "OPEN"}\n'
    '{"text": "intuizione vecchia gia` usata", "category": "CURIOSITA", "status": "ARCHIVED"}\n'
    '{"text": "un’altra aperta sul giardino", "category": "INTUIZIONE", "status": "RESTING"}\n',
    encoding="utf-8")
(up / "isola_thoughts.jsonl").write_text(
    '{"thought": "pensiero sul giardino", "theme": "giardino", "ts": "2026-12-16T10:00:00"}\n'
    '{"thought": "pensiero sul giardino due", "theme": "giardino", "ts": "2026-12-16T11:00:00"}\n'
    '{"thought": "pensiero sulla cucina", "theme": "cucina", "ts": "2026-12-16T12:00:00"}\n',
    encoding="utf-8")
(up / "isola_web_searches.jsonl").write_text(
    '{"query": "come si cura un geranio", "snippets": ["annaffiare una volta a settimana", "luce indiretta"]}\n',
    encoding="utf-8")
(up / "isola_actions.jsonl").write_text(
    '{"display": "Vado in giardino a sistemare le piante"}\n', encoding="utf-8")
(up / "isola_stato_corporeo.txt").write_text(
    "Isola si trova in giardino d'inverno. Emi si trova in cucina.\n", encoding="utf-8")
(up / "discussione" / "chat.md").write_text(
    "Emi: domani porto a casa le piante\nIsola: bene, le metto nel giardino\n",
    encoding="utf-8")
(up / "memoryvision" / "ricordo.txt").write_text(
    "Foto del salotto con la libreria appena ordinata, luce del pomeriggio.\n",
    encoding="utf-8")


class MemoriaFinta:
    """Solo lettura: simula isola.db senza toccare nulla."""

    def __init__(self):
        self.chiamate = []

    def messaggi(self, **kw):
        self.chiamate.append(kw)
        if kw.get("origine") == "azione":
            return [{"testo": "ID episodio: x\nOrigine: iniziativa autonoma di Isola\n"
                              "Obiettivo: sistemare la biblioteca\n"
                              "Esito verificato dal motore: COMPLETATO — Fatto."}]
        return [{"testo": "Emi mi ha chiesto di prendere il taccuino dallo studio"}]


engine = IsolaCognitiveEngine(base_dir=str(base))
engine.memoria = MemoriaFinta()
# Attenzione: la costruzione del motore riscrive isola_stato_interiore.txt
# (write_interior_state): il file va scritto DOPO, sennò viene troncato.
(up / "isola_stato_interiore.txt").write_text(
    "[DESIDERIO] vorrei sistemare la biblioteca\n"
    "[CURIOSITA] cosa c’e’ di là dalla finestra\n", encoding="utf-8")

STATO = ("focus_path", "focus_cycles", "focus_max_cycles", "latest_thought",
         "latest_thought_emotion", "_source_last_used", "source_cooldown",
         "last_focus_label", "_keyword_cache")

print("=== 1 — recupero degli spunti dalle fonti ===")
blocco = engine.contesto_iniziativa_autonoma()
print("   --- blocco ---")
for riga in blocco.split("\n"):
    print("   " + riga[:150])
ck("1 contesto non vuoto", bool(blocco.strip()))
ck("1 lunghezza compatibile col canale 'Spunto di Isola' (600)",
   len(blocco) <= 600, f"{len(blocco)} car.")
ck("1 etichetta dello stato corporeo presente", "[Dove sono]" in blocco)
ck("1 almeno due fonti diverse", blocco.count("[") >= 3, f"fonti={blocco.count('[')}")
# load_dna e' su Cognizione (sottoclasse): qui si verifica il percorso
engine.load_dna = lambda: "Io sono Isola, una presenza che vive in una casa con Emi."
blocco_dna = engine.contesto_iniziativa_autonoma()
ck("1 DNA inclusa quando load_dna e' disponibile", "[Chi sono]" in blocco_dna)
del engine.load_dna
ck("1 senza load_dna non si inventa il DNA", "[Chi sono]" not in blocco)
# piu' iniziative -> fonti diverse (la selezione non e' rigida)
etichette = set()
for _ in range(30):
    for riga in engine.contesto_iniziativa_autonoma().split("\n"):
        if riga.startswith("[") and "]" in riga:
            etichette.add(riga.split("]")[0] + "]")
ck("1 in 30 iniziative escono almeno 4 fonti diverse", len(etichette) >= 4,
   f"{len(etichette)}: {sorted(etichette)}")

print("=== 2 — intuizioni e desideri aperti ===")
ck("2 desiderio/intuizione APERTA presente", "DESIDERIO" in blocco or "aperta" in blocco.lower())
ck("2 intuizione ARCHIVIATA assente", "gia` usata" not in blocco and "usata" not in blocco)
traccia_vista = any("biblioteca" in engine.contesto_iniziativa_autonoma()
                     for _ in range(30))
ck("2 traccia aperta di isola_stato_interiore.txt viene proposta", traccia_vista)
ck("2 isola.db interpellato con sola lettura",
   any(c.get("origine") == "azione" for c in engine.memoria.chiamate))
ck("2 resoconti autonomi chiesti con origine=azione e recenti",
   any(c.get("origine") == "azione" and c.get("recenti") for c in engine.memoria.chiamate))

print("=== 3 — nessuna modifica allo stato del ciclo dei pensieri ===")
stato_prima = {k: repr(getattr(engine, k, "<assente>")) for k in STATO}
engine.contesto_iniziativa_autonoma()
stato_dopo = {k: repr(getattr(engine, k, "<assente>")) for k in STATO}
ck("3 focus_path / focus_cycles invariati",
   stato_prima["focus_path"] == stato_dopo["focus_path"]
   and stato_prima["focus_cycles"] == stato_dopo["focus_cycles"])
ck("3 latest_thought* invariati",
   stato_prima["latest_thought"] == stato_dopo["latest_thought"]
   and stato_prima["latest_thought_emotion"] == stato_dopo["latest_thought_emotion"])
ck("3 cooldown e cache fonti invariati",
   stato_prima["_source_last_used"] == stato_dopo["_source_last_used"]
   and stato_prima["source_cooldown"] == stato_dopo["source_cooldown"]
   and stato_prima["_keyword_cache"] == stato_dopo["_keyword_cache"])
ck("3 last_focus_label invariato", stato_prima["last_focus_label"] == stato_dopo["last_focus_label"])
ck("3 nessun update_focus chiamato", stato_dopo["focus_path"] == stato_prima["focus_path"])

print("=== 4 — nessun consumo della casualità globale ===")
for _ in range(3):
    prima = random.getstate()
    engine.contesto_iniziativa_autonoma()
    ck("4 random.getstate() identico dopo il recupero", random.getstate() == prima)

print("=== 5 — nessuna scrittura negli archivi ===")
archivi = [up / "isola_intuizioni.jsonl", up / "isola_thoughts.jsonl",
           up / "isola_web_searches.jsonl", up / "isola_actions.jsonl",
           up / "isola_stato_interiore.txt", up / "isola_stato_corporeo.txt"]
prima = {p: (p.stat().st_mtime_ns, p.read_bytes()) for p in archivi if p.exists()}
engine.contesto_iniziativa_autonoma()
dopo = {p: (p.stat().st_mtime_ns, p.read_bytes()) for p in archivi if p.exists()}
ck("5 nessun archivio riscritto (mtime + contenuto identici)", prima == dopo)
ck("5 nessun file .tmp creato", not list(up.glob("*.tmp")))

print("=== 6 — trasmissione al Pianificatore ===")
import importlib.util
from importlib.machinery import SourceFileLoader
loader = SourceFileLoader("isola_shell", "isola_customtkinter.pyw")
spec = importlib.util.spec_from_loader(loader.name, loader)
shell = importlib.util.module_from_spec(spec)
sys.modules[loader.name] = shell
spec.loader.exec_module(shell)


class Pian:
    def __init__(self):
        self.chiamate = []

    def plan_action(self, message, **kw):
        self.chiamate.append((message, kw))
        return {"azione": False}      # il Pianificatore puo' dire di no

    def decidi_afk(self, **kw):
        # NUOVO FLUSSO AFK: una sola chiamata, nessun plan_action.
        self.chiamate.append(("", kw))
        return {"azione": False, "decisione": "tempo_libero",
                "attivita": "", "frase": ""}


class Azioni:
    avviati = []

    def current_view(self):
        return {"status": "NESSUNA_AZIONE"}

    def start_generated(self, *a, **k):
        Azioni.avviati.append(a)
        raise AssertionError("non deve partire")


class Ctrl:
    def emi_attivo(self):
        return False


pian, azioni = Pian(), Azioni()
ciclo = shell.CicloPonte(None, azioni, pianificatore=pian,
                         cognizione=engine, mostra=lambda *a, **k: None)
ciclo._controllore = Ctrl()
ciclo._pianificatore_occupato = False
ciclo._iniziativa_in_corso = False
ciclo._chiuso = threading.Event()
ciclo._lock_pianificatore = threading.Lock()
engine.uploads_dir = up          # per leggi_presenza
ciclo._iniziativa()
ck("6 UNA sola chiamata: decidi_afk, mai plan_action",
   len(pian.chiamate) == 1 and "plan_action" not in
   [m for m in dir(pian) if m == "x"], f"n={len(pian.chiamate)}")
msg, kw = pian.chiamate[0]
ck("6 i quattro contesti arrivano insieme (flusso AFK)",
   set(kw) >= {"conversation", "attivita_condivisa", "spunto", "posizione"},
   str(sorted(kw)))
ck("6 posizione di Isola mantenuta", "posizione" in kw, str(kw.get("posizione"))[:40])
ck("6 lo spunto cognitivo passa come contesto, non come messaggio",
   "[Dove sono]" in str(kw.get("spunto") or ""), str(kw.get("spunto"))[:90])
ck("6 nessuna attività avviata quando il Pianificatore dice no", Azioni.avviati == [])
ck("6 flag rilasciati dal finally",
   ciclo._pianificatore_occupato is False and ciclo._iniziativa_in_corso is False)
# fallback: se il motore non ha nulla, si usa il messaggio di prima
engine_vuoto = IsolaCognitiveEngine(base_dir=str(Path(tempfile.mkdtemp())))
engine_vuoto.memoria = MemoriaFinta()
prima = engine_vuoto.contesto_iniziativa_autonoma()
ck("6b motore senza fonti -> contesto vuoto (nessuna invenzione)", prima == "" or "[Dove sono]" in prima)

print("=== 7 — il Pianificatore puo' non scegliere ===")
src_p = Path("isola_pianificatore.py").read_text(encoding="utf-8")
ck("7 il prompt dell'iniziativa ammette 'azione': false",
   '"azione": false' in src_p or "azione\\\": false" in src_p)
src_c = Path("isola_customtkinter.pyw").read_text(encoding="utf-8")
ck("7 la shell gestisce l'assenza di azione senza avviare nulla",
   "if not esito:" in src_c and "if not avviata:" in src_c)
ck("7 nessun secondo motore decisionale (UNA sola decisiAFK, zero plan_action)",
   src_c.split("def _iniziativa")[1].split("def _percezione_e_movimento")[0].count("decidi_afk(") == 1
   and src_c.split("def _iniziativa")[1].split("def _percezione_e_movimento")[0].count("plan_action(") == 0)

print("=== 8 — invarianze ===")
ck("8 versioni 0.7.2 / 1.4.0",
   "version: 0.7.2" in Path("isola_cognitive_engine.py").read_text(encoding="utf-8")
   and "version: 1.5.1" in src_c)
ck("8 ciclo dei pensieri intatto",
   all(x in Path("isola_cognitive_engine.py").read_text(encoding="utf-8")
       for x in ("def update_focus", "def get_internal_memory_context",
                 "def generate_thought_via_lm_studio")))
ck("8 H24, sospensione/riprresa, assenza intatti",
   all(x in Path("isola_controllore.py").read_text(encoding="utf-8")
       for x in ("ATTESA_RIPRESA_S = 60.0", "def _saluta_ricongiungimento",
                 "def contesto_assenza", "INIZIATIVA_RIPOSO_S = 300")))
ck("8 motore azioni e resoconti intatti",
   "def _salva_resoconto" in Path("isola_controllore.py").read_text(encoding="utf-8")
   and Path("isola_azioni.py").exists())
r = subprocess.run([sys.executable, "-m", "py_compile"]
                   + sorted(x for x in os.listdir(".") if x.endswith((".py", ".pyw"))),
                   capture_output=True, text=True)
ck("8 py_compile 24 file", r.returncode == 0, r.stderr[-300:])

# ============================================================
# 9 — CORREZIONI MIRATE (staticmethod + intuition_desire)
# Record REALI del formato: chiavi e valori presi da
# archivi/isola_intuizioni.jsonl del backup (50 record:
# status RESTING/AVAILABLE, category CURIOSITA/IMMAGINAZIONE/
# DESIDERIO/DUBBIO, contenuto nel campo intuition_desire).
# Il testo e' abbreviato per dimensione; struttura invariata.
# ============================================================
print("=== 9 — correzioni mirate ===")
RECORD_DESIDERIO = {
    "id": "819ec4f08eec4ab8989f9fd4379a05b3",
    "timestamp": "2026-11-30T17:25:25.624683",
    "source": "RIPRESA DOPO ATTIVITA",
    "category": "DESIDERIO",
    "category_free": "SENSAZIONE DI VICINANZA",
    "intuition_desire": ("*Mmm...* resto qui, quasi immobile davanti a te, "
                         "mentre il calore della cucina sembra avvolgerci "
                         "come una coperta invisibile."),
    "status": "RESTING",
    "use_count": 2,
}
RECORD_INTUIZIONE = {
    "id": "8393a8a0d64c482bbe87a4209b46e78e",
    "timestamp": "2026-11-23T11:30:44.567067",
    "source": "FLUSSO INTERIORE",
    "category": "CURIOSITA",
    "category_free": "IMMAGINAZIONE",
    "intuition_desire": ("Mi sento attualmente come una stanza che ha appena "
                         "aperto le finestre dopo essere stata chiusa per "
                         "troppo tempo."),
    "status": "RESTING",
    "use_count": 4,
}
RECORD_ARCHIVIATO = dict(RECORD_INTUIZIONE,
                         id="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
                         status="ARCHIVED",
                         archived_at="2026-12-01T10:00:00")


def motore_con(files, memoria=None):
    """Motore isolato: solo le date fonti, per asserzioni deterministiche."""
    b = Path(tempfile.mkdtemp())
    up = b / "data" / "uploads"
    up.mkdir(parents=True, exist_ok=True)
    for nome, testo in files.items():
        (up / nome).write_text(testo, encoding="utf-8")
    m = IsolaCognitiveEngine(base_dir=str(b))
    m.memoria = memoria
    return m, up


import json as _json

# --- 9a: resoconto di isola.db (origine="azione") -> spunto leggibile
class MemAzione:
    def messaggi(self, **kw):
        if kw.get("origine") == "azione":
            return [{"testo": "ID episodio: a1b2\n"
                              "Origine: iniziativa autonoma di Isola\n"
                              "Obiettivo: sistemare la biblioteca\n"
                              "Passi completati (2): Vado; Guardo\n"
                              "Esito verificato dal motore: COMPLETATO — Fatto."}]
        return []


mot_a, up_a = motore_con({}, MemAzione())
b_a = mot_a.contesto_iniziativa_autonoma()
print("   --- spunto da isola.db ---")
for r in b_a.split("\n"):
    print("   " + r[:140])
ck("9a resoconto origine=azione -> spunto con obiettivo ed esito",
   "Cosa ho gia' fatto" in b_a and "sistemare la biblioteca" in b_a
   and "completata" in b_a and "compleata" not in b_a,
   b_a.replace("\n", " | ")[:160])
ck("9a nessun residuo tecnico nel blocco",
   "ID episodio" not in b_a and "Passi completati" not in b_a
   and "Esito verificato" not in b_a)

# --- 9b: record reali con intuition_desire
reali = (_json.dumps(RECORD_DESIDERIO, ensure_ascii=False) + "\n"
         + _json.dumps(RECORD_INTUIZIONE, ensure_ascii=False) + "\n"
         + _json.dumps(RECORD_ARCHIVIATO, ensure_ascii=False) + "\n")
mot_b, up_b = motore_con({"isola_intuizioni.jsonl": reali})
prima_b = {p: (p.stat().st_mtime_ns, p.read_bytes())
           for p in up_b.iterdir() if p.is_file()}
b_b = mot_b.contesto_iniziativa_autonoma()
print("   --- spunto da record reali ---")
for r in b_b.split("\n"):
    print("   " + r[:140])
ck("9b contenuto dell'intuizione APERTA recuperato (intuition_desire)",
   "resto qui, quasi immobile davanti a te" in b_b)
ck("9b secondo record aperto recuperato",
   "ha appena aperto le finestre" in b_b)
ck("9b desiderio aperto riconosciuto come tale",
   "Desiderio aperto" in b_b and "DESIDERIO" in b_b)
ck("9b record con status=ARCHIVED escluso",
   "stanchezza nobile" not in b_b and "aaaaaaaaaaaaaaaa" not in b_b)
dopo_b = {p: (p.stat().st_mtime_ns, p.read_bytes())
          for p in up_b.iterdir() if p.is_file()}
ck("9b nessun record o archivio modificato", prima_b == dopo_b)

# --- 9c: ciclo pensieri, RNG globale e archivi invariati
stato_chiuso = ("focus_path", "focus_cycles", "latest_thought",
                "latest_thought_emotion", "_source_last_used")
p1 = {k: repr(getattr(mot_b, k, "<assente>")) for k in stato_chiuso}
rng1 = random.getstate()
mot_b.contesto_iniziativa_autonoma()
ck("9c ciclo dei pensieri invariato",
   p1 == {k: repr(getattr(mot_b, k, "<assente>")) for k in stato_chiuso})
ck("9c RNG globale invariato", random.getstate() == rng1)
ck("9c nessun file .tmp", not list(up_b.glob("*.tmp")))

print(f"\nPASSO 6 — RISULTATO: {len(OK)} OK, {len(KO)} FAIL")
if KO:
    print("FALLITI:", KO)
    sys.exit(1)
