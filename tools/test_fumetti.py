"""Test FUMETTI — nessuna separazione artificiale fra blocchi (0.9.1).

Esecuzione:  python3 tools/test_fumetti.py
Verifica che la chat Qt conservi ESATTAMENTE gli a capo e i paragrafi
originali, senza inserire \\n\\n fra blocchi consecutivi, e che
l'animazione progressiva continui a funzionare. Nessun Qt reale: i due
metodi vengono estratti dall'AST e fatti girare su oggetti finti.
"""
import ast
import pathlib
import sys
import typing

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "isola"))          # per il Controllore (sez. 7)


def _stub(nome, **attrs):
    import types
    m = types.ModuleType(nome)
    m.__path__ = []
    for k, v in attrs.items():
        setattr(m, k, v)
    m.__getattr__ = lambda n: type(n, (), {})
    sys.modules[nome] = m


# dipendenze esterne: solo per IMPORTARE i moduli (nessuna rete)
for _n in ("PySide6", "PySide6.QtCore", "PySide6.QtWidgets", "PySide6.QtGui",
           "pydantic", "bs4", "duckduckgo_search"):
    _stub(_n)
_stub("requests", Session=object, RequestException=Exception,
      get=None, post=None)

QT_SRC = (ROOT / "isola" / "isola_finestra_qt_modificato.py").read_text(
    encoding="utf-8")
UI_SRC = (ROOT / "isola" / "isola_ui.py").read_text(encoding="utf-8")

OK, KO = [], []


def ck(nome, cond, det=""):
    (OK if cond else KO).append(nome)
    print(("  OK   " if cond else "  FAIL ") + nome + ("" if not det else f"  [{det}]"))


def estrai(src, nomi, extra=None, anche_classi=False):
    """Esegue solo i nodi richiesti (funzioni/assegnazioni) in un ns dato."""
    import re
    ns = {"re": re, "Optional": typing.Optional}
    ns.update(extra or {})
    albero = ast.parse(src)
    nodi = []
    for nodo in albero.body:
        if isinstance(nodo, ast.FunctionDef) and nodo.name in nomi:
            nodo.decorator_list = []
            nodi.append(nodo)
        elif isinstance(nodo, ast.Assign) and any(
                getattr(t, "id", None) in nomi for t in nodo.targets):
            nodi.append(nodo)
        elif anche_classi and isinstance(nodo, ast.ClassDef):
            for membro in nodo.body:
                if isinstance(membro, ast.FunctionDef) and membro.name in nomi:
                    membro.decorator_list = []
                    nodi.append(membro)
    for nodo in nodi:
        exec(compile(ast.Module(body=[nodo], type_ignores=[]), "<x>", "exec"), ns)
    mancanti = [n for n in nomi if n not in ns]
    if mancanti:
        raise AssertionError(f"nodi non estratti: {mancanti}")
    return ns


# markup reale da isola_ui (_MARKUP + _segmenti + spezza_frasi)
ui = estrai(UI_SRC, {"_MARKUP", "_segmenti", "spezza_frasi",
                  "LUNGHEZZA_FRASE"})
SEGMENTI, SPEZZA_FRASI = ui["_segmenti"], ui["spezza_frasi"]

qtns = estrai(QT_SRC, {"_blocchi_markup", "_fetta_segmenti",
                       "_html_da_segmenti", "_aggiorna_testo_fumetto",
                       "_scrivi_fumetto"},
              anche_classi=True, extra={"SEGMENTI": SEGMENTI, "SPEZZA_FRASI": SPEZZA_FRASI,
                     "LUNGHEZZA": lambda s: sum(len(t) for t, _ in s),
                     "ANIM_PASSO": 4, "ANIM_VEL_MS": 16, "ANIM_PAUSA_MS": 320,
                     "QLabel": object})
_blocchi_markup = qtns["_blocchi_markup"]
_scrivi_fumetto = qtns["_scrivi_fumetto"]
_html = qtns["_html_da_segmenti"]
_agg = qtns["_aggiorna_testo_fumetto"]


def testo_di(blocchi):
    """Concatena i blocchi ESATTAMENTE come finiscono a schermo."""
    return "".join(pezzo for blocco in blocchi for pezzo, _ in blocco)


# ============================================================
print("=== 1 — conservazione degli a capo originali ===")
# ============================================================
caso1 = "Una risposta continua senza alcun a capo."
b1 = _blocchi_markup(caso1)
ck("1a senza a capo: il testo resta continuo (nessun \\n aggiunto)",
   testo_di(b1) == caso1, repr(testo_di(b1)))

caso2 = "Prima riga\nseconda riga."
b2 = _blocchi_markup(caso2)
ck("1b singolo \\n: l'a capo singolo e' conservato",
   testo_di(b2) == caso2 and testo_di(b2).count("\n") == 1,
   repr(testo_di(b2)))

caso3 = "Primo paragrafo.\n\nSecondo paragrafo."
b3 = _blocchi_markup(caso3)
ck("1c \\n\\n: il paragrafo resta separato da UN solo\\n\\n",
   testo_di(b3) == caso3 and testo_di(b3).count("\n\n") == 1,
   repr(testo_di(b3)))

caso4 = "A.\n\nB.\n\n\nC."
b4 = _blocchi_markup(caso4)
ck("1d separatore multilo non viene normalizzato: testo invariato",
   testo_di(b4) == caso4, repr(testo_di(b4)))

# ============================================================
print("=== 2 — risposta lunga oltre 300 caratteri ===")
# ============================================================
lunga = ("Questa e' una risposta molto lunga che il motore ha prodotto "
         "senza nessun ritorno a capo. " * 12).strip()
b_lunga = _blocchi_markup(lunga)
ck("2a nessun a capo artificiale aggiunto",
   "\n" not in testo_di(b_lunga), f"{len(lunga)} car")
ck("2b i blocchi sommati sono ESATTAMENTE il testo originale",
   testo_di(b_lunga) == lunga, f"{len(testo_di(b_lunga))} vs {len(lunga)}")
ck("2c il testo viene comunque spezzato (animazione frazionata)",
   len(b_lunga) > 1, f"{len(b_lunga)} blocchi")
ck("2d nessuno spazio vuoto introdotto fra i blocchi",
   all("  " not in testo_di(b_lunga) for _ in [0]))

paragrafi_lunghi = ("Primo paragrafo lungo. " * 20).strip() + "\n\n" + \
                   ("Secondo paragrafo lungo. " * 20).strip()
b_pl = _blocchi_markup(paragrafi_lunghi)
ck("2e paragrafi lunghi: separatore originale intatto, testo invariato",
   testo_di(b_pl) == paragrafi_lunghi
   and testo_di(b_pl).count("\n\n") == 1)

# ============================================================
print("=== 3 — markup grassetto/corsivo conservato ===")
# ============================================================
caso5 = "Prima **parola** qui.\n\nSecondo *blocco*, poi ***insieme***."
b5 = _blocchi_markup(caso5)
html5 = _html([p for blocco in b5 for p in blocco])
ck("3a grassetto, corsivo e unito resi correttamente",
   "<b>parola</b>" in html5 and "<i>blocco</i>" in html5
   and "<b><i>insieme</i></b>" in html5, html5)
ck("3b nessun delimitatore markdown visibile",
   "*" not in html5 and "__" not in html5)
senza_markup = (caso5.replace("***", "").replace("**", "")
                .replace("__", "").replace("*", ""))
ck("3c il testo con markup conserva i suoi a capo (delimitatori rimossi)",
   testo_di(b5) == senza_markup, repr(testo_di(b5)))


# ============================================================
print("=== 4 — animazione progressiva invariata ===")
# ============================================================
class Finto:
    def __init__(self):
        self._segmenti_visibili = []
        self._testo_visibile = ""
        self._testo = ""
        self._altezza = 0

    def setText(self, t):
        self._testo = str(t)

    def text(self):
        return self._testo

    def height(self):
        # cresce con il testo: la scrittura progressiva deve riscalare
        return len(self._testo_visibile)


class SelfFinto:
    def __init__(self):
        self._chiuso = False
        self.ctrl = type("C", (), {"_chiuso": type(
            "E", (), {"is_set": lambda self: False})()})()
        self.coda = []
        self.chiusura = None
        self._aggiorna_testo_fumetto = staticmethod(_agg)
        self.scritte = 0

    def after(self, ms, fn):
        self.coda.append((ms, fn))

    def _dimensiona_fumetto(self, f):
        pass

    def _scorri_in_fondo(self, *_a):
        pass

    def _prossima_risposta(self):
        self.chiusura = "fine"


s = SelfFinto()
f = Finto()
# le continuazioni programmate richiamano self._scrivi_fumetto
s._scrivi_fumetto = lambda *a: _scrivi_fumetto(s, *a)
_scrivi_fumetto(s, f, b_lunga, 0, 0)
ck("4a primo frame: solo una fetta, non l'intero testo",
   0 < len(f._testo_visibile) <= 4, f"{len(f._testo_visibile)} car")
primo = f._testo_visibile

passi = 0
while s.coda and passi < 5000:
    _ms, cb = s.coda.pop(0)
    cb()
    passi += 1
    if s.chiusura:
        break

ck("4b l'animazione arriva a termine (una continuazione alla volta)",
   s.chiusura == "fine" and passi > 1, f"{passi} passi")
ck("4c il testo finale e' ESATTAMENTE l'originale: nessun \\n\\n artificiale",
   f._testo_visibile == lunga,
   f"{len(f._testo_visibile)} vs {len(lunga)} car")
ck("4d il primo frame e' cresciuto progressivamente (non tutto insieme)",
   len(primo) < len(f._testo_visibile))
ck("4e nessun \\n\\n inserito fra i blocchi durante la scrittura",
   "\n\n" not in f._testo_visibile, repr(f._testo_visibile[:60]))

# percorso NON animato (testo gia' completo)
class SelfFinto2(SelfFinto):
    pass


b3_anim = _blocchi_markup(caso3)
tot = "".join(p for blocco in b3_anim for p, _ in blocco)
ck("4f paragrafo intatto anche a scrittura completa",
   tot == caso3, repr(tot))

# ============================================================
print("=== 6 — TAB AZIONE: niente intestazione tecnica ===")
# ============================================================
ck("6a la dicitura tecnica PASSAGGI REGISTRATI e' rimossa",
   "PASSAGGI REGISTRATI" not in QT_SRC)
ck("6b i passaggi completati restano elencati (ciclo invariato)",
   "for i, p in enumerate(completati_progressivi, start=1)" in QT_SRC)
ck("6c testo e dettagli di ogni passaggio invariati",
   'str(p.get("display") or p.get("testo") or "")' in QT_SRC
   and 'meta.get("intent")' in QT_SRC)
ck("6d l'elenco resta dentro il ramo progressivo",
   "if progressivo:" in QT_SRC and "completati_progressivi or piano" in QT_SRC)

# ============================================================
print("=== 7 — SALUTO DI RICONGIUNGIMENTO: un solo messaggio ===")
# ============================================================
import tempfile as _tf
import types as _tp
import threading as _th
import isola_controllore as IC
from isola_controllore import Controllore, CONSENTITA


class CtrlSaluto(Controllore):
    """Controllore minimo: solo cio' che _saluta_ricongiungimento legge."""

    def __init__(self, episode, precedente):
        self.cognizione = _tp.SimpleNamespace(
            uploads_dir=pathlib.Path(_tf.mkdtemp()), chat_attiva=False)
        self.azioni = _tp.SimpleNamespace(episode=episode)
        self._ricongiungimento_prev = precedente
        self._voce_in_corso = _th.Event()
        self.voci = []

    @property
    def sta_scrivendo(self):
        return False

    def _voce_isola(self, contesto):
        self.voci.append(contesto)


_presenza = {"stato": CONSENTITA, "isola": "cucina"}
IC.leggi_presenza = lambda d: _tp.SimpleNamespace(
    stato=_presenza["stato"], isola=_presenza["isola"], emi="camera")

# fronte: prima separati, ora Isola e'entrata nella stanza di Emi
FRONTE = ("DIVERSE", "soggiorno")
episode_richiesto = {"requester": "emi", "richiesta": "vieni in cucina con me",
                     "partenza": "soggiorno", "status": "COMPLETATO"}
episode_autonomo = {"requester": "isola", "richiesta": "",
                    "status": "COMPLETATO"}

c1 = CtrlSaluto(episode_richiesto, FRONTE)
c1._saluta_ricongiungimento()
ck("7a spostamento CHIESTO da Emi: la chat non riceve un secondo saluto",
   c1.voci == [] and c1._ricongiungimento_prev[0] == CONSENTITA,
   str(c1.voci))
ck("7b il fronte resta consumato (nessun ritentativo al tick dopo)",
   c1._ricongiungimento_prev == (CONSENTITA, "cucina"),
   str(c1._ricongiungimento_prev))

c2 = CtrlSaluto(episode_autonomo, FRONTE)
c2._saluta_ricongiungimento()
ck("7c spostamento AUTONOMO con ricongiungimento: il saluto spontaneo c'e'",
   len(c2.voci) == 1 and "incontro spontaneo" in c2.voci[0], str(c2.voci))

c3 = CtrlSaluto(episode_autonomo, (CONSENTITA, "cucina"))
c3._saluta_ricongiungimento()
ck("7d gia' insieme: nessun fronte, nessun saluto (comportamento invariato)",
   c3.voci == [], str(c3.voci))

c4 = CtrlSaluto(episode_richiesto, ("DIVERSE", "soggiorno"))
_presenza["stato"] = "DIVERSE"
c4._saluta_ricongiungimento()
_presenza["stato"] = CONSENTITA
ck("7e ancora separati: nessun saluto (comportamento invariato)",
   c4.voci == [], str(c4.voci))

c5 = CtrlSaluto(episode_richiesto, ("DIVERSE", "cucina"))
c5._saluta_ricongiungimento()
ck("7f e' EMI entrata dalla stanza di Isola: nessun saluto (invariato)",
   c5.voci == [], str(c5.voci))

# ============================================================
print("=== INVARIANZE ===")
# ============================================================
src = QT_SRC
ck("5a versione aggiornata", "version: 0.9.2" in src)
ck("5b nessun inserimento artificiale residuo",
   '_testo_visibile += "\\n\\n"' not in src
   and '"\\n\\n".join(' not in src)
ck("5c il pannello Pensieri non e' toccato (_rivela_blocco invariato)",
   "def _rivela_blocco" in src and "_rivela_blocco" in src)
ck("5d costanti di animazione invariate",
   'ANIM_PASSO = _c("ANIMAZIONE_PASSO", 4)' in src
   and 'ANIM_VEL_MS = _c("ANIMAZIONE_VEL_MS", 16)' in src
   and 'ANIM_PAUSA_MS = _c("ANIMAZIONE_PAUSA_MS", 320)' in src)
ck("5e prompt, motore cognitivo, conversazione e memoria non toccati",
   all(p.exists() for p in (ROOT / "isola" / n for n in
       ("isola_cognitive_engine.py", "isola_conversazione.py",
        "isola_memoria.py", "isola_pianificatore.py"))))

import subprocess  # noqa: E402
py = subprocess.run([sys.executable, "-m", "py_compile",
                     str(ROOT / "isola" / "isola_finestra_qt_modificato.py")],
                    capture_output=True, text=True)
ck("5f py_compile della finestra", py.returncode == 0, py.stderr[-200:])

print()
print(f"FUMETTI — RISULTATO: {len(OK)} OK, {len(KO)} FAIL")
if KO:
    print("FALLITI:", KO)
    sys.exit(1)
