"""Test dei TRE PROBLEMI reali — MemoryVision, goal_mismatch, doppia risposta.

Esecuzione:  python3 tools/test_problemi.py
Nessun LM Studio, nessuna rete: pydantic, requests e le parti grafiche
sono stubati. Le verifiche STATICHE sono indicate come tali.
"""
import inspect
import os
import sys
import tempfile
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


_stub("pydantic", BaseModel=type("BaseModel", (), {}),
      Field=lambda *a, **k: None)
for _n in ("bs4", "duckduckgo_search", "PySide6", "PySide6.QtCore",
           "PySide6.QtWidgets", "PySide6.QtGui"):
    _stub(_n)
_stub("requests", Session=object, RequestException=Exception,
      get=None, post=None)

from isola_azioni import (  # noqa: E402
    IsolaActionEngine,
    _phase_matches_goal,
)
from isola_strumento_memoria_visiva import (  # noqa: E402
    SEZ_EMOZIONE,
    SEZ_IMPRESSIONE,
    SEZ_OSSERVAZIONE,
    Tools,
    leggi_nota,
)

OK, KO = [], []


def ck(nome, cond, det=""):
    (OK if cond else KO).append(nome)
    print(("  OK   " if cond else "  FAIL ") + nome + ("" if not det else f"  [{det}]"))


SRC_SHELL = Path("isola_customtkinter.pyw").read_text(encoding="utf-8")
SRC_VISIVA = Path("isola_strumento_memoria_visiva.py").read_text(encoding="utf-8")
SRC_AZIONI = Path("isola_azioni.py").read_text(encoding="utf-8")
SRC_CTRL = Path("isola_controllore.py").read_text(encoding="utf-8")

# ============================================================
print("=== 1 — MEMORYVISION: schema, percorsi, compatibilita' ===")
# ============================================================
# 1.1 STATICO: blocco registrato della tool nella shell
blocco = SRC_SHELL.split('"save_visual_note",')[1].split(
    "_memoria_visiva.save_visual_note")[0]
ck("1a lo schema espone il parametro impressione",
   '"impressione"' in blocco)
ck("1b description = SOLO osservazione sui pixel (niente 'cosa si prova')",
   "cosa si prova" not in blocco
   and "solo cio' che si vede nei" in blocco
   and "Nessuna interpretazione" in blocco)
ck("1c la description dell'impressione tiene la voce poetica fuori dall'osservazione",
   "IMPRESSIONE DI ISOLA" in blocco
   and "mai dentro l'osservazione" in blocco)
ck("1d la tool description annuncia le DUE sezioni",
   "OSSERVAZIONE" in blocco and "IMPRESSIONE DI ISOLA" in blocco)

# 1.2 STATICO: lo schema deve combaciare con la FIRMA della funzione
firma = [p for p in inspect.signature(Tools.save_visual_note).parameters
         if p != "self"]
chiavi = []
for riga in blocco.split("\n"):
    riga = riga.strip()
    if riga.startswith('"') and '": {' in riga:
        chiavi.append(riga.split('"')[1])
ck("1e schema dei parametri == parametri della funzione (stessi nomi)",
   set(chiavi) == set(firma), f"schema={sorted(chiavi)} firma={sorted(firma)}")

# 1.3 STATICO: gli altri percorsi che possono generare descrizioni
corpo_identify = SRC_SHELL.split('"identify_image"')[-1][:400] \
    if '"identify_image"' in SRC_SHELL else ""
ck("1f identify_image non scrive .txt (sola lettura/osservazione)",
   "def identify_image" in Path(
       "isola_strumento_visione_web.py").read_text(encoding="utf-8")
   and "write_text" not in Path(
       "isola_strumento_visione_web.py").read_text(encoding="utf-8").split(
       "def identify_image")[1].split("\n    def ")[0])
ck("1g l'unico scrittore del formato DESCRIZIONE resta save_visual_note",
   SRC_VISIVA.count('SEZ_DESCRIZIONE} {description}') == 1)
corpo_check = SRC_VISIVA.split("def check_visual_memories")[1]
corpo_analisi = SRC_VISIVA.split("def _analyze_image_in_background")[1]
ck("1h il percorso di acquisizione passa da normalizza+formatta",
   "_analyze_image_in_background(img)" in corpo_check
   and "normalizza_analisi(" in corpo_analisi
   and "formatta_nota(" in corpo_analisi)

# 1.4 DINAMICO: percorsi di scrittura + compatibilita' con i vecchi
cart = Path(tempfile.mkdtemp()) / "memoryvision"
cart.mkdir(parents=True)
vis = Tools()
vis.valves.VISUAL_DIR = str(cart)
(cart / "nuova.png").write_bytes(b"\x89PNG\r\n\x1a\nfake")


class Worker:
    def __init__(self):
        self.chiamate = 0

    def interprete(self, payload, cancel_check=None):
        self.chiamate += 1
        return {"message": {"content": (
            "TITOLO: Conchiglie\n"
            + SEZ_OSSERVAZIONE + "\nConchiglie di forme varie su sabbia chiara.\n"
            + SEZ_IMPRESSIONE + "\nIl mare che respira lento.\n"
            + SEZ_EMOZIONE + " serenità")}}


vis.llm = Worker()
vis.check_visual_memories()
nota = leggi_nota((cart / "nuova.txt").read_text(encoding="utf-8"))
ck("1i acquisizione automatica: formato a due sezioni",
   nota["formato"] == "sezioni"
   and nota["osservazione"].startswith("Conchiglie")
   and "mare che respira" in nota["impressione"])
ck("1j nessun DESCRIzIONE nel percorso automatico",
   "DESCRIZIONE" not in (cart / "nuova.txt").read_text(encoding="utf-8"))

vis.save_visual_note("nuova.png", "T", "Ho visto le conchiglie",
                     "meraviglia", impressione="Un sussurro.")
ck("1k save_visual_note con impressione -> due sezioni",
   SEZ_OSSERVAZIONE in (cart / "nuova.txt").read_text(encoding="utf-8")
   and SEZ_IMPRESSIONE in (cart / "nuova.txt").read_text(encoding="utf-8"))

vis.save_visual_note("nuova.png", "T", "Descrizione vecchia", "calma")
ck("1l save_visual_note senza impressione resta nel formato precedente",
   "DESCRIZIONE: Descrizione vecchia" in (cart / "nuova.txt").read_text(
       encoding="utf-8"))

(cart / "vecchio.png").write_bytes(b"\x89PNG\r\n\x1a\nfake")
testo_vecchio = "Foto del mare con le conchiglie, luce del mattino."
(cart / "vecchio.txt").write_text(testo_vecchio, encoding="utf-8")
prima = (cart / "vecchio.txt").read_bytes()
ris = vis.check_visual_memories("vecchio")
ck("1m vecchio ricordo: leggibile, non riscritto, non rianalizzato",
   testo_vecchio in ris
   and (cart / "vecchio.txt").read_bytes() == prima
   and "formato precedente" in ris)

# ============================================================
print("=== 2 — PIANIFICATORE/CONTROLLORE: goal_mismatch ===")
# ============================================================
GOAL = "Osservare l'immagine inviata da Emi"
RICHIESTA = "osserva CQ10PWPBFPMPC56279GPTW2DF0.jfif"
ck("2a una fase estranea resta RIFIUTATA (conservazione)",
   _phase_matches_goal(GOAL, RICHIESTA, "Riordinare la biblioteca",
                       [{"display": "Sistemo i libri sugli scaffali.",
                         "meta": {"oggetto": "libri", "luogo": "biblioteca"}}])
   is False)
ck("2b riformulazione morfologica (osservazione/osservare) ACCETTATA",
   _phase_matches_goal(GOAL, RICHIESTA, "Concludo l'osservazione",
                       [{"display": "Concludo l'osservazione dell'immagine.",
                         "meta": {"oggetto": "", "luogo": ""}}]) is True)
ck("2c desinenze diverse (immagini/immagine) ACCETTATE",
   _phase_matches_goal(GOAL, RICHIESTA, "Guardo le immagini da vicino",
                       [{"display": "Avvicino le immagini per leggere i dettagli.",
                         "meta": {"oggetto": "", "luogo": ""}}]) is True)
ck("2d fase senza alcun legame nemmeno morfologico resta rifiutata",
   _phase_matches_goal(GOAL, RICHIESTA, "Preparo la cena per quattro",
                       [{"display": "Metto la pasta a bollire.",
                         "meta": {"oggetto": "pasta", "luogo": "cucina"}}]) is False)

# integrazione: append_phase con la riformulazione
up = Path(tempfile.mkdtemp())
eng = IsolaActionEngine(uploads_dir=up)
eng.start_staged(GOAL, requester="emi", richiesta=RICHIESTA)
fase = {"obiettivo_fase": "Concludo l'osservazione",
        "passi": [{"testo": "Concludo l'osservazione dell'immagine.",
                   "durata": 2, "intent": "guarda", "oggetto": "", "luogo": ""}],
        "_finale": True}
ev = eng.append_phase(fase)
ck("2e append_phase accetta la fase riformulata (nessun abort)",
   ev.ok, f"{ev.reason}: {ev.display}")
# SENZA _finale: e' l'unico modo per far girare il controllo
# _phase_matches_goal dentro append_phase (con _finale e' saltato).
fase_cattiva = {"obiettivo_fase": "Preparo la cena per quattro",
                "passi": [{"testo": "Metto la pasta a bollire.",
                           "durata": 2, "intent": "usa", "oggetto": "pasta",
                           "luogo": "cucina"}]}
eng2 = IsolaActionEngine(uploads_dir=up)
eng2.start_staged(GOAL, requester="emi", richiesta=RICHIESTA)
eng2.append_phase({"obiettivo_fase": "Prima osservazione",
                   "passi": [{"testo": "Guardo l'immagine.",
                              "durata": 1, "intent": "guarda",
                              "oggetto": "", "luogo": ""}],
                   "_finale": True})
eng2.episode["status"] = "IN_ATTESA_DI_DECISIONE"
ev2 = eng2.append_phase(fase_cattiva)
ck("2f append_phase rifiuta comunque la fase estranea (goal_mismatch)",
   (not ev2.ok) and ev2.reason == "goal_mismatch", ev2.reason)
SRC_LLM = Path("isola_llm.py").read_text(encoding="utf-8")
ck("2g la chat PUO' ancora interrompere: priorita' annulla le cognitive "
   "(statico, invariato)",
   "Chat in arrivo: annullate %d richieste cognitive" in SRC_LLM
   and "annulla_cognitivi = priorita == PRIORITA_CHAT" in SRC_LLM
   and "PRIORITA_CHAT = 0" in SRC_LLM)
ck("2h invariato: repeated_phase usa ancora _phase_similarity (statico)",
   "_phase_similarity(candidato, testo_precedente)" in SRC_AZIONI)

# ============================================================
print("=== 3 — CHAT/TAB AZIONI: una sola risposta ===")
# ============================================================
from isola_controllore import Controllore  # noqa: E402


class Mem:
    def messaggi(self, **kw):
        return []

    def aggiungi(self, **kw):
        return True


class Conv:
    fonte_azioni = None

    def storia(self):
        return []

    def rispondi(self, *a, **k):
        return "ok"


class Cog:
    def __init__(self, uploads):
        self.uploads_dir = uploads
        self.chat_attiva = False


class Az:
    def __init__(self):
        self.episode = None
        self.staged = []

    def current_view(self):
        return {"status": "NESSUNA_AZIONE"}

    def start_staged(self, *a, **k):
        self.staged.append(k)
        return types.SimpleNamespace(ok=True, episode_id="ep-prova",
                                     display="ok", reason="")

    def append_phase(self, plan):
        return types.SimpleNamespace(ok=True, episode_id="ep-prova",
                                     display="ok", reason="")


class Pian:
    def __init__(self):
        self.chiamate = []

    def plan_action(self, message, **kw):
        self.chiamate.append((message, kw))
        return {"azione": True, "obiettivo": "Osservare l'immagine",
                "condivisa": False, "passi": [{"testo": "Guardo l'immagine.",
                                              "durata": 1, "intent": "guarda",
                                              "oggetto": "", "luogo": ""}]}


import isola_controllore as IC  # noqa: E402
IC.leggi_presenza = lambda d: types.SimpleNamespace(isola="", emi="",
                                                    consentita=False)
IC.prepara_ritorno = lambda *a, **k: ""

up3 = Path(tempfile.mkdtemp())
ctrl = Controllore(Cog(up3), Conv(), Mem(), azioni=Az())
ctrl.pianificatore = Pian()
ctrl.segnala_attivita_chat = lambda *a, **k: None
ctrl._segna_ponte = lambda t: None
ctrl._registra_turno = lambda *a, **k: None
ctrl._mostra_risposta = lambda *a, **k: None
ctrl.chat_chiamate = []


def _chat(*a, **k):
    ctrl.chat_chiamate.append((a, k))
    return {"eseguito": True, "risposta": "ok"}


ctrl._chat = _chat
ctrl._inoltra("osserva CQ10PWPBFPMPC56279GPTW2DF0.jfif")

ck("3a all'avvio la chat risponde UNA volta e l'episodio e' registrato",
   len(ctrl.chat_chiamate) == 1
   and "ep-prova" in ctrl._risposte_chat,
   str(ctrl._risposte_chat))
ck("3b la risposta all'avvio e' quella dell'azione (tipo azione)",
   ctrl.chat_chiamate[0][1].get("contesto_decisione") is not None)

# il gate dentro _avanza_azioni (statico: cosa viene zittito e cosa no)
corpo_avanza = SRC_CTRL.split("def _avanza_azioni")[1].split("def ")[0]
ck("3c l'eco di STEP/EPISODE_COMPLETED e' silenziato se gia' risposto",
   '"EPISODE_COMPLETED", "STEP_COMPLETED"' in corpo_avanza
   and "in self._risposte()" in corpo_avanza)
ck("3d WAITING_EMI NON viene silenziato (resta una domanda a Emi)",
   '"EPISODE_COMPLETED", "STEP_COMPLETED"' in corpo_avanza
   and "WAITING_EMI" not in corpo_avanza.split(
       "in self._risposte()")[1].split("if evento.event_type")[0])
ck("3e il TAB AZIONE non e' toccato (statico: legge ancora il motore)",
   "current_view" in SRC_AZIONI)

# svuotamento in un solo punto
ctrl._salva_resoconto({"id": "ep-prova", "status": "COMPLETATO",
                       "requester": "emi", "richiesta": "x",
                       "goal": "g", "plan": []})
ck("3f a episodio terminale la memoria dei 'gia' risposti' si svuota",
   "ep-prova" not in ctrl._risposte_chat)

ck("3g requester=isola resta silenzioso (comportamento H24 invariato)",
   Controllore._parla_in_chat({"requester": "isola"}) is False
   and Controllore._parla_in_chat({"requester": "emi"}) is True)
ck("3h nessun secondo percorso di risposta: _voce_isola resta l'unico eco",
   corpo_avanza.count("self._voce_isola(") == 3)

# ============================================================
print("=== INVARIANZE ===")
# ============================================================
ck("4a versioni aggiornate",
   "version: 1.5.2" in SRC_CTRL
   and "version: 0.11.0" in SRC_AZIONI
   and "version: 1.5.1" in SRC_SHELL)
ck("4b moduli vietati invariati",
   "version: 0.7.2" in Path("isola_cognitive_engine.py").read_text(encoding="utf-8")
   and "version: 0.5.2" in Path("isola_conversazione.py").read_text(encoding="utf-8")
   and "version: 0.1.3" in Path("isola_llm.py").read_text(encoding="utf-8"))
ck("4c worker e priorita' intatti (statico)",
   "PRIORITA_CHAT = 0" in Path("isola_llm.py").read_text(encoding="utf-8")
   and "def interprete(" in Path("isola_llm.py").read_text(encoding="utf-8"))
ck("4d nessuna modifica a webui.db / archivi (statico)",
   "mode=ro" in Path("isola_webui.py").read_text(encoding="utf-8")
   and all(p.name.startswith("isola_") for p in
           (Path(__file__).resolve().parent.parent / "archivi").iterdir()))
ck("4e nessun nuovo sistema: nessun classificatore, nessun motore parallelo",
   all(x not in SRC_CTRL for x in
       ("import numpy", "import sklearn", "import openai", "import asyncio",
        "LangChain", "langchain")))

import subprocess  # noqa: E402
py = subprocess.run([sys.executable, "-m", "py_compile",
                     "isola_controllore.py", "isola_azioni.py",
                     "isola_customtkinter.pyw",
                     "isola_strumento_memoria_visiva.py"],
                    capture_output=True, text=True)
ck("4f py_compile dei file toccati", py.returncode == 0, py.stderr[-200:])

print()
print(f"TRE PROBLEMI — RISULTATO: {len(OK)} OK, {len(KO)} FAIL")
if KO:
    print("FALLITI:", KO)
    sys.exit(1)
