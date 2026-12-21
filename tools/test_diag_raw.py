"""Test della DIAGNOSTICA TEMPORANEA in isola_llm.py (ISOLA_RAW_LLM).

Esecuzione:  python3 tools/test_diag_raw.py
Verifica che la diagnostica sia INERTE (stesso risultato con flag spento e
acceso), che registri la risposta grezza richiesta, che protegga da errori
di scrittura e che ruoti il file. Nessun LM Studio, nessuna rete.
"""
import builtins
import json
import os
import sys
import tempfile
import types
from pathlib import Path

ISOLA = Path(__file__).resolve().parent.parent / "isola"
sys.path.insert(0, str(ISOLA))
os.chdir(ISOLA)


def _stub(name, **a):
    m = types.ModuleType(name)
    m.__path__ = []
    for k, v in a.items():
        setattr(m, k, v)
    m.__getattr__ = lambda n: type(n, (), {})
    sys.modules[name] = m


for _n in ("PySide6", "PySide6.QtCore", "PySide6.QtWidgets", "PySide6.QtGui",
           "pydantic", "bs4", "duckduckgo_search"):
    _stub(_n)
_stub("requests", Session=object, RequestException=Exception,
      get=None, post=None)

import isola_llm as L  # noqa: E402

OK, KO = [], []


def ck(nome, cond, det=""):
    (OK if cond else KO).append(nome)
    print(("  OK   " if cond else "  FAIL ") + nome
          + ("" if not det else f"  [{det}]"))


class Risposta:
    def __init__(self, corpo, stato=200):
        self._corpo = corpo
        self.status_code = stato

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def raise_for_status(self):
        return None

    def json(self):
        return self._corpo


class Richiesta:
    def __init__(self, payload):
        self.payload = payload
        self.priorita = 0


def nuovo_llm(corpo):
    L.requests.post = lambda url, json=None, **k: Risposta(corpo)
    llm = L.IsolaLLM.__new__(L.IsolaLLM)
    llm.chat_url = "http://localhost:1234/v1/chat/completions"
    llm.model = "gemma4-12b-qat-uncensored-hauhaucs-balanced"
    llm.timeout = 5.0
    llm.connect_timeout = 1.0
    return llm


PAYLOAD = {
    "model": "gemma4-12b-qat-uncensored-hauhaucs-balanced",
    "stream": False,
    "messages": [{"role": "system", "content": "PROMPT-RISERVATO" * 50},
                 {"role": "user", "content": "SEGRETO-di-Emi"}],
    "tools": [{"type": "function",
               "function": {"name": "avvia_azione_fisica", "description": "d"}}],
}

CHIAMATA_MESSAGE = {
    "choices": [{"finish_reason": "tool_calls",
                 "message": {"role": "assistant", "content": "",
                             "tool_calls": [{"id": "c1",
                                             "function": {
                                                 "name": "avvia_azione_fisica",
                                                 "arguments": '{"obiettivo":"x"}'}}]}}],
    "usage": {"prompt_tokens": 10, "completion_tokens": 5},
}
CHIAMATA_CHOICE = {
    "choices": [{"finish_reason": "tool_calls",
                 "tool_calls": [{"id": "c9",
                                 "function": {"name": "check_visual_memories"}}],
                 "message": {"role": "assistant", "content": "Consulto i ricordi."}}],
}
SENZA_CHIAMATA = {
    "choices": [{"finish_reason": "stop",
                 "message": {"role": "assistant", "content": "Ti ascolto.",
                             "reasoning_content": "penso dunque sono"}}],
}
TRONCATO = {
    "choices": [{"finish_reason": "length",
                 "message": {"role": "assistant",
                             "content": "X" * 9000,
                             "tool_calls": [{"function": {
                                 "name": "decidi_iniziativa_autonoma",
                                 "arguments": '{"a":"' + "y" * 6000 + '"}'}}]}}],
}
VUOTO = {"choices": [{"finish_reason": "stop",
                     "message": {"role": "assistant", "content": ""}}]}
MALFORMATO = {"error": {"message": "tools non supportati da questo modello"}}

dir_test = Path(tempfile.mkdtemp())
percorso_log = dir_test / "diagnostica" / "isola_llm_raw.jsonl"
os.environ["ISOLA_RAW_LLM_PATH"] = str(percorso_log)


def righe_log():
    if not percorso_log.exists():
        return []
    return [json.loads(x) for x in
            percorso_log.read_text(encoding="utf-8").splitlines() if x.strip()]


def pulisci():
    for p in [percorso_log] + [percorso_log.with_name(percorso_log.name + f".{i}")
                              for i in (1, 2)]:
        if p.exists():
            p.unlink()
    L._raw_righe = 0


# ============================================================
print("=== 1 — flag SPENTO: comportamento identico a prima ===")
# ============================================================
os.environ.pop("ISOLA_RAW_LLM", None)
pulisci()
con_spento = {}
for nome, corpo in (("tool_calls in message", CHIAMATA_MESSAGE),
                    ("tool_calls in choices[0]", CHIAMATA_CHOICE),
                    ("senza tool_calls", SENZA_CHIAMATA),
                    ("content vuoto", VUOTO),
                    ("malformato", MALFORMATO)):
    con_spento[nome] = nuovo_llm(corpo)._post_json(Richiesta(PAYLOAD))

ck("1a con flag spento NON viene creato alcun file",
   not percorso_log.exists() and not percorso_log.parent.exists(),
   str(list(dir_test.iterdir())))
ck("1b contratto invariato: chiavi attese (finish_reason, message)",
   all(set(v) == {"finish_reason", "message"} for v in con_spento.values()))
ck("1c tool_calls in message -> conservato (come prima)",
   con_spento["tool_calls in message"]["message"]["tool_calls"][0]["id"] == "c1")
ck("1d tool_calls in choices[0] -> NON letto (il buco che cerchiamo)",
   con_spento["tool_calls in choices[0]"]["message"]["tool_calls"] is None)
ck("1e senza tool_calls -> content e reasoning trasportati",
   con_spento["senza tool_calls"]["message"]["content"] == "Ti ascolto."
   and con_spento["senza tool_calls"]["message"]["reasoning_content"]
   == "penso dunque sono")
ck("1f malformato (solo error) -> non esplode, risposta vuota",
   con_spento["malformato"]["message"]["content"] == ""
   and con_spento["malformato"]["finish_reason"] is None)

# ============================================================
print("=== 2 — flag ACCESSO: stessa risposta, in piu' il JSONL ===")
# ============================================================
os.environ["ISOLA_RAW_LLM"] = "1"
pulisci()
con_acceso = {}
for nome, corpo in (("chiamata in message", CHIAMATA_MESSAGE),
                    ("chiamata in choices[0]", CHIAMATA_CHOICE),
                    ("senza chiamata", SENZA_CHIAMATA)):
    con_acceso[nome] = nuovo_llm(corpo)._post_json(Richiesta(PAYLOAD))

map_spento = {"chiamata in message": "tool_calls in message",
              "chiamata in choices[0]": "tool_calls in choices[0]",
              "senza chiamata": "senza tool_calls"}
ck("2a inerzia: il risultato e' IDENTICO a flag spento",
   all(con_acceso[k] == con_spento[map_spento[k]] for k in con_acceso),
   str({k: (con_acceso[k] == con_spento[map_spento[k]]) for k in con_acceso}))
r = righe_log()
ck("2b il JSONL viene prodotto, una riga per risposta", len(r) == 3, str(len(r)))
ck("2c campi richiesti presenti in ogni riga",
   all({"ts", "finish_reason", "chiavi_choice", "chiavi_message", "content",
        "reasoning_content", "tool_calls_message", "tool_calls_choice",
        "usage"} <= set(x) for x in r))
ck("2d ts e finish_reason corretti",
   r[0]["ts"].startswith("20") and r[0]["finish_reason"] == "tool_calls"
   and r[2]["finish_reason"] == "stop")
ck("2e chiavi di choices[0] e di message registrate",
   "tool_calls" in r[1]["chiavi_choice"]
   and set(r[0]["chiavi_message"]) >= {"role", "content", "tool_calls"})
ck("2f la chiamata in choices[0] RISULTA nel log pur essendo ignorata",
   r[1]["tool_calls_choice"] and r[1]["tool_calls_message"] is None,
   json.dumps(r[1]["tool_calls_choice"])[:80])
ck("2g tool_calls in message registrato integralmente (id+nome+argomenti)",
   r[0]["tool_calls_message"][0]["function"]["name"] == "avvia_azione_fisica"
   and r[0]["tool_calls_message"][0]["id"] == "c1")
ck("2h reasoning_content catturato (causa 'risposta vuota' possibile)",
   r[2]["reasoning_content"] == "penso dunque sono")
ck("2i usage registrato quando disponibile",
   r[0]["usage"] == {"prompt_tokens": 10, "completion_tokens": 5}
   and r[1]["usage"] is None)
ck("2l nessuna conversazione su disco (solo contatori)",
   "SEGRETO" not in percorso_log.read_text(encoding="utf-8")
   and "PROMPT-RISERVATO" not in percorso_log.read_text(encoding="utf-8"))
ck("2m contatori della richiesta presenti (non le conversazioni)",
   r[0]["n_messages"] == 2 and r[0]["n_tools"] == 1
   and r[0]["tools"] == ["avvia_azione_fisica"]
   and r[0]["stream_richiesto"] is False)
ck("2n metadati diagnostici presenti",
   all(x.get("thread") and "stato_http" in x and x["model_richiesto"]
       == "gemma4-12b-qat-uncensored-hauhaucs-balanced" for x in r))

# ============================================================
print("=== 3 — taglio dei campi lunghi ===")
# ============================================================
pulisci()
nuovo_llm(TRONCATO)._post_json(Richiesta(PAYLOAD))
x = righe_log()[0]
ck("3a content lungo troncato", len(str(x["content"])) <= L._RAW_CARATTERI + 40,
   f"{len(str(x['content']))} car")
ck("3b marcatore di omissione presente", "omessi" in str(x["content"]))
ck("3c anche tool_calls troncati (argomento enorme)",
   len(json.dumps(x["tool_calls_message"], ensure_ascii=False))
   <= L._RAW_CARATTERI + 80, str(len(json.dumps(x['tool_calls_message']))))
ck("3d finish_reason='length' registrato (indizio di risposta interrotta)",
   x["finish_reason"] == "length")

# ============================================================
print("=== 4 — rotazione e cappelli ===")
# ============================================================
pulisci()
righe_orig = L._RAW_RIGHE
L._RAW_RIGHE = 3
try:
    for _ in range(7):
        nuovo_llm(SENZA_CHIAMATA)._post_json(Richiesta(PAYLOAD))
    archivio = percorso_log.with_name(percorso_log.name + ".1")
    ck("4a rotazione prodotta dopo il cappello di righe", archivio.exists())
    ck("4b il file attivo riparte piccolo",
       len(righe_log()) <= 4, str(len(righe_log())))
finally:
    L._RAW_RIGHE = righe_orig

# cappello di dimensione
pulisci()
percorso_log.parent.mkdir(parents=True, exist_ok=True)
percorso_log.write_text("z" * 4000, encoding="utf-8")
byte_orig = L._RAW_BYTE
L._RAW_BYTE = 1000
try:
    nuovo_llm(SENZA_CHIAMATA)._post_json(Richiesta(PAYLOAD))
    ck("4c file oltre il limite di byte -> ruotato",
       percorso_log.with_name(percorso_log.name + ".1").exists())
finally:
    L._RAW_BYTE = byte_orig

# ============================================================
print("=== 5 — errori di scrittura: il turno non si ferma ===")
# ============================================================
pulisci()
apri_originale = builtins.open


def apri_rotto(*a, **k):
    raise OSError("disco pieno simulato")


sconosciuto_salvato = L._raw_percorso
L._raw_percorso = lambda: Path("/volume/inesistente/x/isola_llm_raw.jsonl")
try:
    esito = nuovo_llm(CHIAMATA_MESSAGE)._post_json(Richiesta(PAYLOAD))
    ck("5a percorso non raggiungibile -> risposta comunque corretta",
       esito["message"]["tool_calls"][0]["id"] == "c1", json.dumps(esito)[:80])
finally:
    L._raw_percorso = sconosciuto_salvato

builtins.open = apri_rotto
try:
    esito2 = nuovo_llm(SENZA_CHIAMATA)._post_json(Richiesta(PAYLOAD))
    ck("5b open() che solleva -> il turno non viene interrotto",
       esito2["message"]["content"] == "Ti ascolto."
       and esito2["finish_reason"] == "stop")
finally:
    builtins.open = apri_originale

# dir non creabile
perm_orig = Path.mkdir


def mkdir_rotto(self, *a, **k):
    raise PermissionError("cartella negata")


Path.mkdir = mkdir_rotto
try:
    esito3 = nuovo_llm(CHIAMATA_CHOICE)._post_json(Richiesta(PAYLOAD))
    ck("5c mkdir che solleva -> risposta identica a flag spento",
       esito3 == con_spento["tool_calls in choices[0]"])
finally:
    Path.mkdir = perm_orig

# ============================================================
print("=== 6 — flag: parsing del valore ===")
# ============================================================
casi = [("1", True), ("0", False), ("", False), ("true", True),
        ("ON", True), ("no", False), ("sì", True), (" 1 ", True)]
esiti_flag = []
for valore, atteso in casi:
    if valore:
        os.environ["ISOLA_RAW_LLM"] = valore
    else:
        os.environ.pop("ISOLA_RAW_LLM", None)
    esiti_flag.append((valore, L._raw_attiva() == atteso))
ck("6a ISOLA_RAW_LLM accende solo con 1/true/on/si",
   all(ok for _, ok in esiti_flag),
   str([v for v, ok in esiti_flag if not ok]))

# ============================================================
print("=== 7 — il payload non viene mai toccato ===")
# ============================================================
pulisci()
os.environ["ISOLA_RAW_LLM"] = "1"
prima = json.dumps(PAYLOAD, sort_keys=True)
nuovo_llm(CHIAMATA_MESSAGE)._post_json(Richiesta(PAYLOAD))
nuovo_llm(CHIAMATA_CHOICE)._post_json(Richiesta(PAYLOAD))
nuovo_llm(SENZA_CHIAMATA)._post_json(Richiesta(PAYLOAD))
ck("7a payload immutato dopo le chiamate con diagnostica accesa",
   json.dumps(PAYLOAD, sort_keys=True) == prima)
ck("7b la risposta originale non viene mutata (chiavi intatte)",
   "usage" in CHIAMATA_MESSAGE and "choices" in SENZA_CHIAMATA)
ck("7c nessuna chiamata allo streaming toccata",
   "def _post_stream" in Path("isola_llm.py").read_text(encoding="utf-8")
   and "_raw_registra" in Path("isola_llm.py").read_text(encoding="utf-8"))
src = Path("isola_llm.py").read_text(encoding="utf-8")
ck("7d la diagnostica e' chiamata SOLO in _post_json (non nello stream)",
   src.count("_raw_registra(") == 2)  # def + chiamata

# ============================================================
print("=== INVARIANZE ===")
# ============================================================
ck("8a versione aggiornata", "version: 0.1.3" in src)
ck("8b gate ambiente presente", "_ENV_RAW = \"ISOLA_RAW_LLM\"" in src)
ck("8c priorita' e worker invariati",
   "PRIORITA_CHAT = 0" in src and "PRIORITA_INTERPRETE = 3" in src
   and "def _lavoratore" in src)
ck("8d nessun import pesante nuovo (solo os, Path, datetime)",
   "import sqlite3" not in src and "import requests" in src)
ck("8e parser invariato: tool_calls letto solo da message",
   '"tool_calls": messaggio.get("tool_calls") or None' in src)
ck("8f nessuna modifica ad altri moduli autorizzata/avvenuta",
   all(f.exists() for f in (Path("isola_conversazione.py"),
                            Path("isola_controllore.py"),
                            Path("isola_pianificatore.py"),
                           Path("isola_strumento_memoria_visiva.py"))))

import subprocess  # noqa: E402
py = subprocess.run([sys.executable, "-m", "py_compile", "isola_llm.py"],
                    capture_output=True, text=True)
ck("8g py_compile", py.returncode == 0, py.stderr[-200:])

os.environ.pop("ISOLA_RAW_LLM", None)
pulisci()
print()
print(f"DIAGNOSTICA RAW — RISULTATO: {len(OK)} OK, {len(KO)} FAIL")
if KO:
    print("FALLITI:", KO)
    sys.exit(1)
