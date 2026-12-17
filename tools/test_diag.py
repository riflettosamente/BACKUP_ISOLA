"""Test: diagnostica della generazione dei Pensieri (Isola Pensiero).

Esecuzione:  python3 tools/test_diag.py
Verifica che l'eccezione reale finisca nei log con traceback, che la
diagnostica non possa generare una seconda eccezione e che il messaggio
mostrato in UI resti letteralmente invariato.
"""
import sys
from pathlib import Path

ISOLA = Path(__file__).resolve().parent.parent / "isola"
sys.path.insert(0, str(ISOLA))
import os
os.chdir(ISOLA)

import sys, types, logging, tempfile, os, subprocess
from pathlib import Path
class _D(type):
    def __getattr__(cls, n): return _D(n, (), {})
def stub(name, **a):
    m = types.ModuleType(name); m.__path__ = []
    for k, v in a.items(): setattr(m, k, v)
    m.__getattr__ = lambda n: _D(n, (), {}); sys.modules[name] = m
for n in ("PySide6","PySide6.QtCore","PySide6.QtWidgets","PySide6.QtGui",
          "pydantic","bs4","duckduckgo_search"): stub(n)
class _ReqTimeout(Exception): pass
class _ReqErr(Exception): pass
# classi DISTINTE: con Timeout=Exception, `except requests.Timeout`
# intercetterebbe anche ValueError e il ramo da testare non verrebbe toccato.
stub("requests", Session=object, RequestException=_ReqErr,
     Timeout=_ReqTimeout, get=None, post=None)

import isola_cognitive_engine as M
from isola_cognitive_engine import IsolaCognitiveEngine

ok, ko = [], []
def ck(n, c, d=""):
    (ok if c else ko).append(n); print(("  OK   " if c else "  FAIL ")+n+(f"  [{d}]" if d else ""))

MSG_UI = "LM Studio ha restituito una risposta non valida. Controlla il log."

class H(logging.Handler):
    def __init__(s): super().__init__(level=logging.DEBUG); s.records=[]
    def emit(s, r): s.records.append(r)

def motore():
    b = Path(tempfile.mkdtemp())
    (b/"data"/"uploads").mkdir(parents=True, exist_ok=True)
    e = IsolaCognitiveEngine(base_dir=str(b))
    # metodi che stanno su Cognizione (la sottoclasse): qui il test usa
    # il motore base, quindi si montano come stub di sola lettura
    e.is_locked_by_webui = lambda: False
    e.load_dna = lambda: "DNA di prova lungo abbastanza per i test."
    h = H(); M.LOGGER.addHandler(h); M.LOGGER.setLevel(logging.DEBUG)
    return e, h

print("=== D1 — traceback registrato nel punto giusto ===")
e, h = motore()
e._budgeti_pensiero = lambda *a: (300, 600)      # qui si supera il budget
e._stream_chat_completion = lambda p, c: (_ for _ in ()).throw(ValueError("test-sotto-stream"))
res = e.generate_thought_via_lm_studio(trigger_source="FLUSSO")
ck("D1a il messaggio UI resta IDENTICO", res[2] == MSG_UI, repr(res[2]))
ck("D1b la tupla di ritorno e' invariata", res[0]=="Errore" and res[1]=="#ff4a4a" and res[3] is None and res[4] is None, str(res))
reg = [r for r in h.records if "Pensiero non generato" in r.getMessage()]
ck("D1c una riga di log registrata", len(reg)==1, f"n={len(reg)}")
ck("D1d TRACEBACK completo (exc_info)", bool(reg) and reg[0].exc_info is not None)
ck("D1e tipo e messaggio dell'eccezione", bool(reg) and "ValueError" in (reg[0].exc_info[0].__name__ if reg[0].exc_info else "") and "test-sotto-stream" in reg[0].getMessage())
ck("D1f fase registrata", bool(reg) and "fase=richiesta" in reg[0].getMessage(), reg[0].getMessage() if reg else "")
ck("D1g tentativo registrato", bool(reg) and "tentativo=1" in reg[0].getMessage())
ck("D1h trigger e finish registrati", bool(reg) and "trigger=FLUSSO" in reg[0].getMessage() and "finish=-" in reg[0].getMessage())
e._stream_chat_completion = None if False else e._stream_chat_completion
M.LOGGER.removeHandler(h)

print("=== D2 — eccezione PRIMA del ciclo: tentativo non disponibile ===")
e, h = motore()
# Qui si SIMULA un'eccezione prima del ciclo, per verificare
# l'inizializzazione di "tentativo" (che nel codice reale nasce dentro il
# for e potrebbe non essere mai assegnato). Il caso reale e' ora in D7.
def _budget_rotto(*a, **k):
    raise TypeError("test-prima-del-ciclo")
e._budgeti_pensiero = _budget_rotto
res = e.generate_thought_via_lm_studio(trigger_source="AVVIO SISTEMA")
reg = [r for r in h.records if "Pensiero non generato" in r.getMessage()]
ck("D2a messaggio UI identico", res[2] == MSG_UI)
ck("D2b traceback presente", bool(reg) and reg[0].exc_info is not None)
ck("D2c tentativo=0 (non ancora disponibile, inizializzato prima del try)",
   bool(reg) and "tentativo=0" in reg[0].getMessage(), reg[0].getMessage() if reg else "")
ck("D2e eccezione simulata registrata con traceback",
   bool(reg) and reg[0].exc_info is not None
   and "test-prima-del-ciclo" in str(reg[0].exc_info[1]),
   str(reg[0].exc_info[1]) if reg and reg[0].exc_info else "")
ck("D2d fase=preparazione", bool(reg) and "fase=preparazione" in reg[0].getMessage())
M.LOGGER.removeHandler(h)

print("=== D3 — la diagnostica non puo' generare una seconda eccezione ===")
e, h = motore()
e._budgeti_pensiero = lambda *a: (300, 600)
e._stream_chat_completion = lambda p, c: (_ for _ in ()).throw(ValueError("x"))
class LogRotto:
    def exception(s, *a, **k): raise RuntimeError("log rotto")
    def error(s, *a, **k): raise RuntimeError("log di riserva rotto")
    def info(s, *a, **k): pass
    def debug(s, *a, **k): pass
    def warning(s, *a, **k): pass
vecchio, M.LOGGER = M.LOGGER, LogRotto()
escappa = None
try:
    res = e.generate_thought_via_lm_studio(trigger_source="FLUSSO")
except Exception as errore:
    escappa = errore
M.LOGGER = vecchio
ck("D3a NESSUNA seconda eccezione esce dal metodo", escappa is None,
   f"{type(escappa).__name__}: {escappa}" if escappa else "")
ck("D3b il messaggio UI resta identico anche con il log rotto",
   escappa is None and res[2] == MSG_UI, repr(res[2]) if escappa is None else "")

print("=== D4 — nessun contenuto personale nel log ===")
e, h = motore()
e._budgeti_pensiero = lambda *a: (300, 600)
e._stream_chat_completion = lambda p, c: (_ for _ in ()).throw(ValueError("x"))
e.generate_thought_via_lm_studio(trigger_source="FLUSSO")
testo_log = " ".join(r.getMessage() for r in h.records if "Pensiero non generato" in r.getMessage())
ck("D4a nessun prompt/DNA/cronologia nel log",
   all(x not in testo_log for x in ("system_prompt", "user_content", "storia", "Tracce di conversazione", "Il tuo corpo")), testo_log[:120])
ck("D4b solo i campi ammessi", all(x in testo_log for x in ("fase=", "tentativo=", "trigger=", "finish=")))
M.LOGGER.removeHandler(h)

print("=== D5 — invarianze ===")
s = Path("isola_cognitive_engine.py").read_text(encoding="utf-8")
ck("D5a messaggio UI letterale invariato", f'"{MSG_UI}"' in s)
ck("D5b _stream_chat_completion non toccato",
   "return self.llm.pensiero(payload, cancel_check=cancel_check)" in Path("isola_cognizione.py").read_text(encoding="utf-8"))
ck("D5c isola_llm.py non toccato", "Errore stream LM Studio" in Path("isola_llm.py").read_text(encoding="utf-8"))
ck("D5d ciclo dei pensieri intatto",
   all(x in s for x in ("def update_focus", "def get_internal_memory_context",
                        "def generate_thought_via_lm_studio", "_save_thought(")))
ck("D5e nessun tocco a memoria/azioni/H24",
   all(x in Path("isola_controllore.py").read_text(encoding="utf-8") for x in
       ("def _salva_resoconto", "def _saluta_ricongiungimento", "INIZIATIVA_RIPOSO_S = 300",
        "ATTESA_RIPRESA_S = 60.0", "def contesto_assenza")))
ck("D5f versione 0.7.2", "version: 0.7.2" in s)
r=subprocess.run([sys.executable,"-m","py_compile"]+sorted(x for x in os.listdir(".") if x.endswith((".py",".pyw"))),capture_output=True,text=True)
ck("D5g py_compile 24 file", r.returncode==0, r.stderr[-300:])
# ============================================================
# D6/D7 — CORREZIONE: @staticmethod su _budgeti_pensiero
# ============================================================
print("=== D6 — _budgeti_pensiero invocabile via self ===")
_src = Path("isola_cognitive_engine.py").read_text(encoding="utf-8")
_linee = _src.splitlines()
_riga = next(i for i, l in enumerate(_linee) if l.strip().startswith("def _budgeti_pensiero"))
ck("D6a @staticmethod presente subito prima della def",
   _linee[_riga - 1].strip() == "@staticmethod", repr(_linee[_riga - 1].strip()))
ck("D6b firma invariata (4 parametri, nessun self)",
   "def _budgeti_pensiero(modalita: str, max_pensiero: int," in _src
   and "default: int, retry: int) -> tuple:" in _src)
ck("D6c corpo invariato",
   'if modalita == "flash":' in _src
   and "return (max_pensiero, max_pensiero)" in _src
   and "return (default, retry)" in _src)

_e, _h = motore()
try:
    _budget = _e._budgeti_pensiero("flash", 120, 1024, 1536)
    _err = None
except TypeError as errore:
    _budget, _err = None, errore
ck("D6d invocato con self NON genera TypeError", _err is None,
   str(_err) if _err else "")
ck("D6e flash -> (max_pensiero, max_pensiero)", _budget == (120, 120), str(_budget))
ck("D6f normale -> (default, retry)",
   _e._budgeti_pensiero("normale", 1024, 1024, 1536) == (1024, 1536))
ck("D6g altre modalita' -> (default, retry)",
   _e._budgeti_pensiero("profondo", 999, 1024, 1536) == (1024, 1536))

print("=== D7 — il percorso reale arriva allo stream ===")
_e2, _h2 = motore()
# NESSUN patch su _budgeti_pensiero: si verifica che il codice REALE
# superi il primo passaggio e arrivi alla chiamata a LM Studio.
_e2._stream_chat_completion = lambda p, c: (_ for _ in ()).throw(ValueError("test-dopo-budget"))
_ris = _e2.generate_thought_via_lm_studio(trigger_source="FLUSSO")
_reg = [r for r in _h2.records if "Pensiero non generato" in r.getMessage()]
ck("D7a eccezione DOPO il budget (fase=richiesta, non preparazione)",
   bool(_reg) and "fase=richiesta" in _reg[0].getMessage(),
   _reg[0].getMessage() if _reg else "")
ck("D7b nessun TypeError su _budgeti_pensiero nel traceback",
   bool(_reg) and _reg[0].exc_info is not None
   and "_budgeti_pensiero" not in str(_reg[0].exc_info[1]),
   str(_reg[0].exc_info[1]) if _reg and _reg[0].exc_info else "")
ck("D7c tentativo=1 (il ciclo e' partito)",
   bool(_reg) and "tentativo=1" in _reg[0].getMessage())
ck("D7d messaggio UI invariato", _ris[2] == MSG_UI)
ck("D7e diagnostica intatta: traceback completo",
   bool(_reg) and _reg[0].exc_info is not None and "ValueError" in _reg[0].getMessage())
ck("D7f nessun contenuto personale",
   all(x not in " ".join(r.getMessage() for r in _reg)
       for x in ("system_prompt", "user_content", "storia")))
M.LOGGER.removeHandler(_h2)

print(f"\nDIAGNOSTICA — RISULTATO: {len(ok)} OK, {len(ko)} FAIL")
if ko: print("FALLITI:", ko); sys.exit(1)
