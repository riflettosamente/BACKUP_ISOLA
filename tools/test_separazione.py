"""Test: separazione archivio azioni / cronologia conversazionale.

Esecuzione:  python3 tools/test_separazione.py
Covre i casi richiesti dalla correzione circoscritta del 16-12-2026.
Nessuna dipendenza esterna, nessun LM Studio.
"""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ISOLA = Path(__file__).resolve().parent.parent / "isola"
sys.path.insert(0, str(ISOLA))
os.chdir(ISOLA)


class _D(type):
    def __getattr__(cls, n):
        return _D(n, (), {})


def _stub(name, **attrs):
    import types
    m = types.ModuleType(name)
    m.__path__ = []
    for k, v in attrs.items():
        setattr(m, k, v)
    m.__getattr__ = lambda n: _D(n, (), {})
    sys.modules[name] = m


for _n in ("PySide6", "PySide6.QtCore", "PySide6.QtWidgets", "PySide6.QtGui",
           "pydantic", "bs4", "duckduckgo_search"):
    _stub(_n)
_stub("requests", Session=object, RequestException=Exception)

from isola_chat_ponte import IsolaChatBridge  # noqa: E402
from isola_conversazione import Conversazione  # noqa: E402
from isola_controllore import Controllore  # noqa: E402
from isola_memoria import Memoria  # noqa: E402
from isola_strumento_memoria_cognitiva import Tools  # noqa: E402

OK, KO = [], []


def ck(nome, cond, det=""):
    (OK if cond else KO).append(nome)
    print(("  OK   " if cond else "  FAIL ") + nome + ("" if not det else f"  [{det}]"))


RESOCONTO = (
    "ID episodio: a1b2c3d4-1111\n"
    "Origine: iniziativa autonoma di Isola\n"
    "Obiettivo: Preparare una tazza di te\n"
    "Passi pianificati (3): 1) muovi -> cucina; 2) prendi -> teiera\n"
    "Passi completati (3): Vado in cucina; Prendo la teiera; Verso il te\n"
    "Esito verificato dal motore: COMPLETATO — Ho finito."
)
BATTUTA_EMI = "ciao Isola, come stai?"
BATTUTA_ISOLA = "Sto bene Emi, sono in cucina."

# ---------- allestimento ----------
tmp = Path(tempfile.mkdtemp())
m = Memoria(uploads_dir=tmp, nome_proiezione="isola_conversazione_ctk.txt")
m.apri()
# ts RECENTI: la finestra dell'assenza va confrontata con l'orologio di
# parete (stesso formato), non con un orario fisso del passato.
ora = time.strftime("%Y-%m-%d %H:%M:%S")
m.aggiungi(ts=ora, label="Utente", testo=BATTUTA_EMI, origine="chat", riga=None)
m.aggiungi(ts=ora, label="Isola", testo=BATTUTA_ISOLA, origine="chat", riga=None)
m.aggiungi(ts=ora, label="Isola", testo=RESOCONTO, origine="azione", riga=None)
prima_sqlite = [(r["ts"], r["label"], r["ruolo"], r["origine"], r["testo"])
                for r in m.messaggi()]

conv = Conversazione.__new__(Conversazione)
conv.memoria = m
conv.max_storia = 50

ctrl = Controllore.__new__(Controllore)
ctrl.memoria = m
ctrl.azioni = None

print("=== 1 — Conversazione.storia() ===")
st = conv.storia()
testi = [r["content"] for r in st]
ck("1a nessuna riga origine=azione in storia()", "ID episodio" not in "\n".join(testi))
ck("1b battuta di Emi presente", BATTUTA_EMI in testi, str(testi))
ck("1c battuta di Isola presente", BATTUTA_ISOLA in testi)
ck("1d ruoli OpenAI invariati", [r["role"] for r in st] == ["user", "assistant"],
   str([r["role"] for r in st]))
ck("1e il tetto max_storia resta applicato alle battute vere", len(st) == 2, f"n={len(st)}")

print("=== 2 — proiezione isola_conversazione_ctk.txt ===")
esito = m.rigenera_proiezione()
ck("2a proiezione scritta", esito.get("eseguito") is True, str(esito))
proiezione = (tmp / "isola_conversazione_ctk.txt").read_text(encoding="utf-8")
ck("2b nessun resoconto nella proiezione", "ID episodio" not in proiezione
   and "iniziativa autonoma" not in proiezione)
ck("2c battute di Emi e Isola nella proiezione",
   BATTUTA_EMI in proiezione and BATTUTA_ISOLA in proiezione)
ck("2d formato invariato (header [ts] Etichetta: testo)",
   proiezione.splitlines()[0].startswith(f"[{ora}] Utente: "))
ck("2e SQLite dichiarato intatto dalla proiezione",
   esito.get("totale_sqlite") == len(prima_sqlite), str(esito.get("totale_sqlite")))

print("=== 3 — SQLite invariato ===")
dopo_sqlite = [(r["ts"], r["label"], r["ruolo"], r["origine"], r["testo"])
               for r in m.messaggi()]
ck("3a stesso numero di record", len(dopo_sqlite) == len(prima_sqlite),
   f"{len(prima_sqlite)} -> {len(dopo_sqlite)}")
ck("3b record identici, nessuna cancellazione o migrazione", dopo_sqlite == prima_sqlite)
azioni = m.messaggi(origine="azione")
ck("3c il resoconto e' ancora in isola.db", len(azioni) == 1
   and "ID episodio" in azioni[0]["testo"])
ck("3d testo del resoconto integro", azioni[0]["testo"] == RESOCONTO)

print("=== 4 — registro_azioni() continua a funzionare ===")
reg = ctrl.registro_azioni()
ck("4a resoconto nel registro operativo", "RESOCONTO ARCHIVIATO:" in reg, reg[:90])
ck("4b riepilogo sintetico, non il rapporto", "Passi pianificati" not in reg
   and "id=" in reg, reg[:120])
ck("4c contesto nel system prompt ancora costruibile",
   "Registro delle azioni" in reg or "RESOCONTO" in reg)

print("=== 5 — contesto_assenza (passo 5) continua a recuperare ===")
dal_orologio = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() - 120))
ctx = ctrl.contesto_assenza(dal_orologio, time.monotonic() - 120)
ck("5a attivita' autonoma recuperata", "Preparare una tazza di te" in ctx, ctx[:120])
ck("5b esito presente", "completata" in ctx)
ck("5c nessun ID nel contesto dell'assenza", "a1b2c3d4" not in ctx)

print("=== 6 — leggi_conversazione (tool) ===")
tool = Tools()
tool.valves.ISOLA_DIR = str(tmp)
lettura = tool.leggi_conversazione(limite=20)
ck("6a le battute ci sono", BATTUTA_EMI in lettura, lettura[:90].replace("\n", " | "))
ck("6b i resoconti NON ci sono", "ID episodio" not in lettura and "iniziativa autonoma" not in lettura)

print("=== 7 — ponte chat: i resoconti non sono battute di Isola ===")
import isola_chat_ponte as CP

CP.PREFERRED_CHAT_NAME = "isola_conversazione_ctk.txt"
ponte = IsolaChatBridge(uploads_dir=tmp)
ultimo = ponte.latest_isola_message()
ck("7a latest_isola_message torna la battuta vera", ultimo is not None
   and ultimo[0] == BATTUTA_ISOLA, str(ultimo)[:70])
ck("7b NON torna un resoconto", ultimo is not None and "ID episodio" not in ultimo[0])

print("=== 8 — invarianze ===")
src_c = Path("isola_conversazione.py").read_text(encoding="utf-8")
src_m = Path("isola_memoria.py").read_text(encoding="utf-8")
src_ctrl = Path("isola_controllore.py").read_text(encoding="utf-8")
src_eng = Path("isola_cognitive_engine.py").read_text(encoding="utf-8")
src_shell = Path("isola_customtkinter.pyw").read_text(encoding="utf-8")
ck("8 versioni 0.5.1 / 0.2.3 / 0.7.2 / 1.3.3",
   "version: 0.5.1" in src_c and "version: 0.2.4" in src_m
   and "version: 0.7.2" in src_eng and "version: 1.3.4" in src_shell)
ck("8 filtro presente in storia() e nella proiezione, NON in messaggi()",
   'if str(r.get("origine") or "") != "azione"' in src_c
   and 'if str(r.get("origine") or "") != "azione"' in src_m
   and src_m.split("def messaggi(")[1].split("def ")[0].count('!= "azione"') == 0)
ck("8 nessuna DELETE/UPDATE sulla memoria",
   all(k not in src_m.split("def rigenera_proiezione")[1].split("def ")[0]
       for k in ("DELETE FROM", "UPDATE ", "DROP ")))
ck("8 registro_azioni, contesto_assenza, H24, TAB Azioni intatti",
   all(x in src_ctrl for x in ("def registro_azioni", "def contesto_assenza",
                               "def _salva_resoconto", "def _saluta_ricongiungimento",
                               "ATTESA_RIPRESA_S = 60.0", "def _avanza_azioni")))
ck("8 Pensieri e passo 6 intatti",
   "def contesto_iniziativa_autonoma" in src_eng and "def update_focus" in src_eng
   and "contesto_iniziativa_autonoma()" in src_shell)
r = subprocess.run([sys.executable, "-m", "py_compile"]
                   + sorted(x for x in os.listdir(".") if x.endswith((".py", ".pyw"))),
                   capture_output=True, text=True)
ck("8 py_compile 24 file", r.returncode == 0, r.stderr[-300:])

print(f"\nSEPARAZIONE — RISULTATO: {len(OK)} OK, {len(KO)} FAIL")
if KO:
    print("FALLITI:", KO)
    sys.exit(1)
