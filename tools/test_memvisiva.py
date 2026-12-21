"""Test FASE 1 MEMORYVISION — osservazione e impressione separate.

Esecuzione:  python3 tools/test_memvisiva.py
Covre: creazione di un nuovo ricordo visivo, formato a due sezioni,
salvataggio/aggiornamento con save_visual_note(), lettura dei vecchi .txt,
consultazione senza sovrascrittura, compatibilita' con il worker LM Studio.
Nessun LM Studio, nessuna rete: pydantic, requests e il worker sono stubati.
"""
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

from isola_strumento_memoria_visiva import (  # noqa: E402
    SEZ_DESCRIZIONE,
    SEZ_EMOZIONE,
    SEZ_IMPRESSIONE,
    SEZ_OSSERVAZIONE,
    SEZ_TITOLO,
    Tools,
    formatta_nota,
    leggi_nota,
    normalizza_analisi,
)

OK, KO = [], []


def ck(nome, cond, det=""):
    (OK if cond else KO).append(nome)
    print(("  OK   " if cond else "  FAIL ") + nome + ("" if not det else f"  [{det}]"))


ANALISI = (
    "TITOLO: Il gatto sul divano\n"
    + SEZ_OSSERVAZIONE + "\n"
    "Gatto arancione sdraiato sul divano grigio, occhi chiusi, luce da "
    "sinistra; sul tavolo una tazza. Incerto: il colore esatto della parete.\n"
    + SEZ_IMPRESSIONE + "\n"
    "Una quiete densa, come se la stanza trattenesse il respiro.\n"
    + SEZ_EMOZIONE + " tenerezza"
)


class WorkerFinto:
    """Rispetta il contratto di IsolaLLM.interprete(): dict con message.content."""

    def __init__(self, testo=ANALISI):
        self.testo = testo
        self.chiamate = []

    def interprete(self, payload, cancel_check=None):
        self.chiamate.append(payload)
        return {"finish_reason": "stop",
                "message": {"content": self.testo, "reasoning_content": ""}}


def nuova_cartella():
    d = Path(tempfile.mkdtemp()) / "memoryvision"
    d.mkdir(parents=True, exist_ok=True)
    return d


def nuovo_tool(cartella, worker=None):
    t = Tools()
    t.valves.VISUAL_DIR = str(cartella)
    t.llm = worker
    return t


# ============================================================
print("=== 1 — NUOVO RICORDO VISIVO: creazione con due sezioni ===")
# ============================================================
cart = nuova_cartella()
(cart / "salotto.png").write_bytes(b"\x89PNG\r\n\x1a\nfake")
worker = WorkerFinto()
vis = nuovo_tool(cart, worker)
ris = vis.check_visual_memories()
txt = cart / "salotto.txt"
ck("1a il .txt del nuovo ricordo e' stato creato", txt.exists())
contenuto = txt.read_text(encoding="utf-8") if txt.exists() else ""
ck("1b OSSERVAZIONE e IMPRESSIONE DI ISOLA sono presenti e DISTINTE",
   SEZ_OSSERVAZIONE in contenuto and SEZ_IMPRESSIONE in contenuto
   and contenuto.index(SEZ_OSSERVAZIONE) < contenuto.index(SEZ_IMPRESSIONE))
nota = leggi_nota(contenuto)
ck("1c l'osservazione contiene il dettaglio oggettivo e il 'incerto'",
   "gatto arancione" in nota["osservazione"].lower()
   and "incerto" in nota["osservazione"].lower())
ck("1d l'impressione e' separata e contiene la voce poetica",
   "quiete densa" in nota["impressione"])
ck("1e l'impressione NON sostituisce l'osservazione (corpi diversi)",
   nota["osservazione"] and nota["impressione"]
   and nota["impressione"] not in nota["osservazione"])
ck("1f titolo ed emozione conservati", nota["titolo"] == "Il gatto sul divano"
   and nota["emozione"] == "tenerezza")
ck("1g l'analisi e' passata dal worker con payload multimodale",
   len(worker.chiamate) == 1
   and worker.chiamate[0]["messages"][0]["content"][1]["type"] == "image_url"
   and "base64," in worker.chiamate[0]["messages"][0]["content"][1]["image_url"]["url"])
ck("1h in uscita la nota e' presentata completa",
   "Nuovamente scopro" in ris and SEZ_OSSERVAZIONE in ris)

# ============================================================
print("=== 2 — FORMATO: stabile, riconoscibile, completo ===")
# ============================================================
ck("2a formatta_nota(completo=True) scrive SEMPRE entrambi i marcatori",
   SEZ_OSSERVAZIONE in formatta_nota(completo=True)
   and SEZ_IMPRESSIONE in formatta_nota(completo=True))
ck("2b ordine stabile: TITOLO, OSSERVAZIONE, IMPRESSIONE, EMOZIONE",
   formatta_nota("t", "o", "i", "e").split("\n")[0].startswith(SEZ_TITOLO)
   and formatta_nota("t", "o", "i", "e").index(SEZ_OSSERVAZIONE)
   < formatta_nota("t", "o", "i", "e").index(SEZ_IMPRESSIONE)
   < formatta_nota("t", "o", "i", "e").index(SEZ_EMOZIONE))
ck("2c leggi_nota riconosce il formato 'sezioni'",
   leggi_nota(contenuto)["formato"] == "sezioni")
ck("2d formatta_nota senza completamento non inventa sezioni vuote",
   SEZ_OSSERVAZIONE not in formatta_nota(titolo="t", emozione="e"))
ck("2e normalizza_analisi: output SENZA marcatori diventa osservazione",
   normalizza_analisi("testo libero senza marcatori")["osservazione"]
   == "testo libero senza marcatori")
ck("2f normalizza_analisi non perde i marcatori quando ci sono",
   normalizza_analisi(ANALISI)["impressione"].startswith("Una quiete"))

# ============================================================
print("=== 3 — save_visual_note: salvataggio e aggiornamento ===")
# ============================================================
(cart / "nota.png").write_bytes(b"\x89PNG\r\n\x1a\nfake")
vecchia = vis.save_visual_note("nota.png", "T", "Descrizione vecchia", "calma")
ck("3a chiamata VECCHIA (3 parametri) -> messaggio di successo",
   "Successo" in vecchia, vecchia)
cont_vecchio = (cart / "nota.txt").read_text(encoding="utf-8")
ck("3b senza impressione il formato resta quello di prima (DESCRIZIONE)",
   cont_vecchio.startswith(SEZ_TITOLO)
   and SEZ_DESCRIZIONE in cont_vecchio
   and SEZ_OSSERVAZIONE not in cont_vecchio, repr(cont_vecchio))
ck("3c la chiamata vecchia scrive esattamente come prima",
   cont_vecchio == f"{SEZ_TITOLO} T\n{SEZ_DESCRIZIONE} Descrizione vecchia\n"
                  f"{SEZ_EMOZIONE} calma", repr(cont_vecchio))

nuova = vis.save_visual_note("nota.png", "T2", "Ho visto la tazza sul tavolo",
                             "curiosità", impressione="Mi ha colpito il silenzio.")
cont_nuovo = (cart / "nota.txt").read_text(encoding="utf-8")
ck("3d con impressione il file ha le DUE sezioni",
   SEZ_OSSERVAZIONE in cont_nuovo and SEZ_IMPRESSIONE in cont_nuovo
   and "tazza sul tavolo" in cont_nuovo
   and "Mi ha colpito il silenzio" in cont_nuovo, repr(cont_nuovo))
ck("3e aggiornamento: il contenuto precedente e' sostituito",
   "Descrizione vecchia" not in cont_nuovo and "T2" in cont_nuovo)
ck("3f nessun parametro nuovo reso obbligatorio (firma compatibile)",
   [p for p in __import__("inspect").signature(
       Tools.save_visual_note).parameters]
   == ["self", "image_name", "title", "description", "emotion", "impressione"])
nota_gia = vis.save_visual_note("nota.png", "", ANALISI, "")
ck("3g description GIA' strutturata: nessun raddoppio dei marcatori",
   (cart / "nota.txt").read_text(encoding="utf-8").count(SEZ_OSSERVAZIONE) == 1
   and (cart / "nota.txt").read_text(encoding="utf-8").count(SEZ_IMPRESSIONE) == 1)

# ============================================================
print("=== 4 — VECCHI RICORDI: leggibili, mai riscritti, mai rianalizzati ===")
# ============================================================
(cart / "vecchio.png").write_bytes(b"\x89PNG\r\n\x1a\nfake")
testo_vecchio = "Foto del salotto con la libreria appena ordinata."
(cart / "vecchio.txt").write_text(testo_vecchio, encoding="utf-8")
prima = (cart / "vecchio.txt").read_bytes()
mtime_prima = (cart / "vecchio.txt").stat().st_mtime_ns
ris4 = vis.check_visual_memories("vecchio")
ck("4a il vecchio ricordo privo di struttura e' leggibile",
   testo_vecchio in ris4, ris4[:200])
ck("4b viene segnalato come formato precedente (solo in uscita)",
   "formato precedente" in ris4)
ck("4c il file NON e' stato riscritto",
   (cart / "vecchio.txt").read_bytes() == prima
   and (cart / "vecchio.txt").stat().st_mtime_ns == mtime_prima)
ck("4d nessuna rianalisi delle immagini che hanno gia' il .txt",
   len(worker.chiamate) == 1, str(len(worker.chiamate)))
ck("4e la consultazione non ha creato .txt nuovi",
   sorted(p.name for p in cart.glob("*.txt"))
   == ["nota.txt", "salotto.txt", "vecchio.txt"])
ck("4f leggi_nota sul vecchio testo -> formato 'precedente'",
   leggi_nota(testo_vecchio)["formato"] == "precedente"
   and leggi_nota(testo_vecchio)["descrizione"] == testo_vecchio)
ck("4g nessun ricordo -> messaggio chiaro, nessuna eccezione",
   isinstance(vis.check_visual_memories("qqqnoncesisto"), str))

# ============================================================
print("=== 5 — WORKER LM STUDIO: payload multimodale invariato ===")
# ============================================================
import isola_llm as llm_mod  # noqa: E402

catturato = {"payload": None}


class _Risposta:
    status_code = 200
    text = ""

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def raise_for_status(self):
        return None

    def json(self):
        return {"choices": [{"message": {"content": ANALISI}}]}


def _post_finto(url, json=None, **k):
    catturato["payload"] = json
    return _Risposta()


post_prima = llm_mod.requests.post
llm_mod.requests.post = _post_finto
try:
    llm = llm_mod.IsolaLLM(url="http://localhost:1234/v1", model="prova")
    vis2 = nuovo_tool(cart, llm)
    testo5 = vis2._analyze_image_in_background(cart / "salotto.png")
    ck("5a la richiesta e' passata dal worker unico",
       catturato["payload"] is not None)
    ck("5b il payload multimodale e' arrivato INVARIATO (2 parti, image_url)",
       catturato["payload"]["messages"][0]["content"][1]["type"] == "image_url"
       and "base64," in catturato["payload"]["messages"][0]["content"][1]["image_url"]["url"]
       and catturato["payload"]["stream"] is False)
    ck("5c nessuna modifica al contratto di isola_llm (interprete invariato)",
       "def interprete(" in Path("isola_llm.py").read_text(encoding="utf-8")
       and Path("isola_llm.py").read_text(encoding="utf-8").count(
           "version: 0.1.3") == 1)
    ck("5d dal worker esce il formato a due sezioni",
       SEZ_OSSERVAZIONE in testo5 and SEZ_IMPRESSIONE in testo5)
    llm.stop()
finally:
    llm_mod.requests.post = post_prima

vis3 = nuovo_tool(cart, None)
post_chiamate = {"n": 0}
import requests as _req_prima  # noqa: E402


def _post_diretto(url, json=None, **k):
    post_chiamate["n"] += 1
    catturato["payload"] = json
    return _Risposta()


_req_prima.post = _post_diretto
try:
    testo5b = vis3._analyze_image_in_background(cart / "salotto.png")
    ck("5e senza worker iniettato resta il percorso diretto (standalone)",
       post_chiamate["n"] == 1 and SEZ_OSSERVAZIONE in testo5b)
finally:
    _req_prima.post = None

# ============================================================
print("=== 6 — INVARIANZE ===")
# ============================================================
src = Path("isola_strumento_memoria_visiva.py").read_text(encoding="utf-8")
ck("6a versione aggiornata", "version: 0.2.0" in src)
ck("6b i tre strumenti pubblici sono invariati",
   all(f"def {f}(" in src for f in
       ("save_visual_note", "rename_visual_memory", "check_visual_memories")))
ck("6c nessun modulo vietato toccato",
   "version: 0.7.2" in Path("isola_cognitive_engine.py").read_text(encoding="utf-8")
   and "version: 0.5.2" in Path("isola_conversazione.py").read_text(encoding="utf-8")
   and "version: 1.5.1" in Path("isola_customtkinter.pyw").read_text(encoding="utf-8"))
ck("6d la shell inietta il worker (unica riga aggiunta)",
   "_memoria_visiva.llm = llm" in Path("isola_customtkinter.pyw").read_text(encoding="utf-8"))
ck("6e nessuna chiamata HTTP diretta quando il worker c'e'",
   "llm.interprete(payload)" in src)
ck("6f archivi intatti (nessun .jsonl toccato)",
   all(p.name.startswith("isola_") for p in
       (Path(__file__).resolve().parent.parent / "archivi").iterdir()))

src_shell = Path("isola_customtkinter.pyw").read_text(encoding="utf-8")
ck("6h l'iniezione del worker avviene PRIMA della registrazione strumento",
   src_shell.index("_memoria_visiva.llm = llm")
   < src_shell.index("_memoria_visiva.check_visual_memories")
   and src_shell.index("_memoria_visiva.llm = llm")
   < src_shell.index("_memoria_visiva.save_visual_note"))

src_llm = Path("isola_llm.py").read_text(encoding="utf-8")
import inspect as _inspect  # noqa: E402
ck("6i interprete() ACCETTA cancel_check e lo inoltra a esegui()",
   "cancel_check" in str(_inspect.signature(llm_mod.IsolaLLM.interprete))
   and "cancel_check=cancel_check" in src_llm.split("def interprete(")[1]
       .split("def check_connection")[0])
corpo_post = src_llm.split("def _post_json(")[1].split("def ")[0]
ck("6j ma _post_json() NON interrompe il trasporto: nessun controllo li'",
   "annulla" not in corpo_post and "cancel_check" not in corpo_post)
ck("6k l'unico controllo prima del trasporto e' nel worker (prima di partire)",
   "if req.annulla.is_set():" in src_llm)

import subprocess  # noqa: E402
py = subprocess.run([sys.executable, "-m", "py_compile",
                     "isola_strumento_memoria_visiva.py",
                     "isola_customtkinter.pyw"],
                    capture_output=True, text=True)
ck("6g py_compile dei file toccati", py.returncode == 0, py.stderr[-200:])

print()
print(f"MEMORIA VISIVA FASE 1 — RISULTATO: {len(OK)} OK, {len(KO)} FAIL")
if KO:
    print("FALLITI:", KO)
    sys.exit(1)
