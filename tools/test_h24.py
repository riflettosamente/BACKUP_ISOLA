"""Regression test H24 Fase 2 — passi 1, 2, 2b, 3 e 4.

Esecuzione:  python3 tools/test_h24.py
Nessuna dipendenza esterna: le parti grafiche (customtkinter, PySide6,
pydantic, requests) vengono stubate, come nei test fatti durante lo
sviluppo. Non serve LM Studio.
"""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import types
from importlib.machinery import SourceFileLoader
from pathlib import Path

ISOLA = Path(__file__).resolve().parent.parent / "isola"
sys.path.insert(0, str(ISOLA))
os.chdir(ISOLA)

# ---- stub delle dipendenze grafiche/esterne ----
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

from isola_controllore import ATTESA_RIPRESA_S, Controllore  # noqa: E402
from isola_pianificatore import (  # noqa: E402
    JUDGE_SYSTEM_PROMPT,
    RIPRESA_SYSTEM_PROMPT,
    IsolaPlanner,
    sanitize_ripresa,
)

OK, KO = [], []


def ck(nome, cond, det=""):
    (OK if cond else KO).append(nome)
    print(("  OK   " if cond else "  FAIL ") + nome + ("" if not det else f"  [{det}]"))


class Ev:
    def __init__(self, tipo="STEP_COMPLETED", ok=True):
        self.ok, self.event_type, self.display = ok, tipo, "fatto"


class Cog:
    def __init__(self):
        self.chat_attiva = False
        self.uploads_dir = tempfile.mkdtemp()

    def segnala_attivita(self, m):
        self.chat_attiva = True

    def segnala_riposo(self):
        self.chat_attiva = False


class Azioni:
    def __init__(self, requester="isola", status="IN_CORSO", step_started=True):
        self.requester, self.stato = requester, status
        self.begin = self.complete = 0
        self.cancelled = None
        self.avviati = []
        self.episode = {
            "id": "ep-1", "status": status, "requester": requester,
            "step_started": step_started, "current_index": 0,
            "goal": "Preparare il te",
            "plan": [{"display": "Vado in cucina", "duration": 2.0}],
        }

    def current_view(self):
        return {"status": self.stato}

    def begin_current_step(self):
        self.begin += 1
        self.episode["step_started"] = True
        return Ev()

    def complete_current_step(self):
        self.complete += 1
        self.episode["current_index"] = 1
        self.episode["step_started"] = False
        self.stato = "COMPLETATO"
        self.episode["status"] = "COMPLETATO"
        return Ev("EPISODE_COMPLETED")

    def cancel(self, reason=""):
        self.cancelled = reason
        self.episode["status"] = "ANNULLATO"
        self.stato = "ANNULLATO"
        return Ev("EPISODE_CANCELLED")

    def start_generated(self, outcome, requester="emi", **k):
        self.avviati.append(requester)
        return Ev("STARTED")

    def real_seconds_for(self, d):
        return float(d)


class Pian:
    def __init__(self):
        self.chiamate = 0
        self.esito = {"esito": "riprendi", "motivo": "ok"}

    def valuta_ripresa(self, **kw):
        self.chiamate += 1
        self.kw = kw
        return self.esito

    def plan_action(self, *a, **k):
        return None


class T(Controllore):
    def __init__(self, azioni, piano=None):
        self.azioni = azioni
        self.cognizione = Cog()
        self.pianificatore = piano
        self._sospeso = False
        self._sospeso_da = 0.0
        self._messaggio_arrivato = 0.0
        self._ripresa_in_corso = False
        self._azione_scadenza = 0.0
        self._chiuso = threading.Event()
        self._mx_avanzamento = threading.Lock()
        self._thread_invio = None
        self._ultimo_messaggio = time.monotonic()
        self._ultimo_messaggio_orologio = time.strftime("%Y-%m-%d %H:%M:%S")
        self._finestra_assenza = ("", 0.0)
        self.prenotazioni = self.rilasci = 0
        self.voci, self.decisioni = [], 0

    @property
    def sta_scrivendo(self):
        return False

    def prenota_pianificatore(self):
        self.prenotazioni += 1
        return True

    def rilascia_pianificatore(self):
        self.rilasci += 1

    def _richiedi_decisione_progressiva(self):
        self.decisioni += 1

    def _voce_isola(self, c):
        self.voci.append(c)
        return {"eseguito": True}

    def _salva_resoconto(self, e):
        pass

    def _mostra_stato(self, t):
        pass


def attesa(t, sec=3.0):
    fine = time.monotonic() + sec
    while time.monotonic() < fine:
        if not t._ripresa_in_corso:
            return True
        time.sleep(0.005)
    return False


# ==================== PASSO 1 ====================
print("=== PASSO 1 (pianificatore) ===")
p = IsolaPlanner.__new__(IsolaPlanner)
p.url, p.model, p.timeout = "", "m", 1.0
p.max_total_seconds, p.charter, p.gestore = 150.0, "", None
p._request_lock = threading.Lock()
vista = {}


def chat_ok(system, user, *, max_tokens, temperature, timeout):
    vista.update(s=system, u=user, mt=max_tokens, t=temperature,
                 lk=p._request_lock.locked())
    return json.dumps({"esito": "riprendi", "motivo": "va"})


ck("1 sanitize riprendi",
   sanitize_ripresa({"esito": "RIPRENDI", "motivo": "  a  b "}) ==
   {"esito": "riprendi", "motivo": "a b"})
ck("1 sanitize esito non ammesso -> None", sanitize_ripresa({"esito": "risolto"}) is None)
ck("1 sanitize non-dict -> None", sanitize_ripresa(None) is None)
ck("1 sanitize motivo <= 300",
   len(sanitize_ripresa({"esito": "riprendi", "motivo": "y" * 900})["motivo"]) <= 300)
p._chat = chat_ok
ck("1 valuta_ripresa ritorna l'esito",
   p.valuta_ripresa(obiettivo="Preparare il te", passi_fatti=["Vado in cucina"],
                    passi_mancanti=["Verso il te"], conversazione="Emi: ciao")
   == {"esito": "riprendi", "motivo": "va"})
ck("1 prompt proprio", vista["s"] is RIPRESA_SYSTEM_PROMPT
   and vista["s"] is not JUDGE_SYSTEM_PROMPT)
ck("1 argomenti completi", "Preparare il te" in vista["u"]
   and "Passi già completati (1)" in vista["u"]
   and "Passi ancora da eseguire (1)" in vista["u"]
   and "Emi: ciao" in vista["u"])
ck("1 budget 300/600 temp 0.2 lock preso",
   vista["mt"] == 300 and vista["t"] == 0.2 and vista["lk"] is True)
p._chat = lambda *a, **k: "prosa"
ck("1 senza JSON -> None", p.valuta_ripresa(obiettivo="x", passi_fatti=[], passi_mancanti=[]) is None)
p._chat = lambda *a, **k: json.dumps({"esito": "forse"})
ck("1 esito invalido -> None", p.valuta_ripresa(obiettivo="x", passi_fatti=[], passi_mancanti=[]) is None)
ck("1 prompt vieta ID/dialoghi", "Non menzionare ID" in RIPRESA_SYSTEM_PROMPT
   and "NON è una battuta per Emi" in RIPRESA_SYSTEM_PROMPT)
ck("1 prompt non decide il completamento", "lo sa il motore" in RIPRESA_SYSTEM_PROMPT)
ck("1 metodi precedenti intatti",
   all(hasattr(IsolaPlanner, m) for m in ("judge_reply", "plan_action", "plan_next_phase")))

# ==================== PASSI 2 e 2b ====================
print("=== PASSI 2 e 2b (sospensione + concorrenza) ===")
a = Azioni()
t = T(a)
t.segnala_attivita_chat()
ck("2 sospeso al messaggio (latch + flag)",
   t._sospeso is True and t._sospeso_da > 0 and t._messaggio_arrivato > 0)
primo = t._sospeso_da
t.segnala_attivita_chat()
ck("2 _sospeso_da invariato ai messaggi successivi", t._sospeso_da == primo)
a = Azioni(requester="emi")
t = T(a)
t.segnala_attivita_chat()
ck("2 R-P5 episodio di Emi non sospeso", t._sospeso is False)
a = Azioni(status="COMPLETATO")
t = T(a)
t.segnala_attivita_chat()
ck("2 episodio terminato: nessuna sospensione", t._sospeso is False)
a = Azioni(step_started=True)
t = T(a)
t.segnala_attivita_chat()
for _ in range(5):
    t._avanza_azioni()
ck("2 cinque tick sospesi: begin=0 complete=0", a.begin == 0 and a.complete == 0)
a = Azioni(status="IN_ATTESA_DI_DECISIONE")
t = T(a)
t.segnala_attivita_chat()
t._avanza_azioni()
ck("2 decisioni progressive non bloccate", t._sospeso is True and t.decisioni == 1)
a = Azioni(step_started=True)
t = T(a)
t._azione_scadenza = time.monotonic() + 1
t.segnala_attivita_chat()
t._sospeso_da = time.monotonic() - 60
t._avanza_azioni()
ck("2 sospeso: nessun complete", a.complete == 0)
t._libera_sospensione()
t._avanza_azioni()
ck("2 compensazione 60 s alla liberazione",
   a.complete == 0 and t._sospeso_da == 0.0
   and t._azione_scadenza - (time.monotonic() + 1) > 55,
   f"{t._azione_scadenza - (time.monotonic() + 1):.0f}s")
a = Azioni(requester="emi", step_started=True)
t = T(a)
t.segnala_attivita_chat()
t._azione_scadenza = time.monotonic() - 1
t._avanza_azioni()
ck("2 episodio di Emi completa in chat e parla", a.complete == 1 and len(t.voci) == 1)
t = T(Azioni(step_started=True))
t._mx_avanzamento.acquire()
fine = threading.Event()


def altrove():
    t.segnala_attivita_chat()
    fine.set()


th = threading.Thread(target=altrove, daemon=True)
th.start()
time.sleep(0.15)
ck("2b invio bloccato col lock preso", not fine.is_set() and th.is_alive())
t._mx_avanzamento.release()
th.join(2)
ck("2b poi prosegue e alza _sospeso", fine.is_set() and t._sospeso)
src = Path("isola_controllore.py").read_text(encoding="utf-8")
ck("2b lock in 3 punti", src.count("with self._mx_avanzamento") == 3,
   f"n={src.count('with self._mx_avanzamento')}")
a = Azioni(step_started=False)
t = T(a)
t._avanza_azioni()
inizio = a.begin
t.segnala_attivita_chat()
for _ in range(500):
    t._avanza_azioni()
ck("2b dopo l'arrivo: nessun begin in 500 tick",
   a.begin == inizio and a.complete == 0, f"b={a.begin}")

# ==================== PASSO 3 ====================
print("=== PASSO 3 (riprresa) ===")
ck("3 ATTESA_RIPRESA_S = 60", ATTESA_RIPRESA_S == 60.0)
a, p = Azioni(), Pian()
t = T(a, p)
t.segnala_attivita_chat()
t.segnala_riposo_chat()
t._ultimo_messaggio = time.monotonic() - 10
t._valuta_ripresa_autonoma()
time.sleep(0.05)
ck("3 silenzio 10 s -> nessuna valutazione", p.chiamate == 0)
t._ultimo_messaggio = time.monotonic() - 61
t._valuta_ripresa_autonoma()
attesa(t)
ck("3 61 s -> valutazione partita", p.chiamate == 1, f"n={p.chiamate}")
ck("3 pianificatore prenotato e rilasciato", t.prenotazioni == 1 and t.rilasci == 1)
ck("3 _ripresa_in_corso azzerato", t._ripresa_in_corso is False)
ck("3 riprendi -> sospeso sciolto, latch a 0",
   t._sospeso is False and t._messaggio_arrivato == 0.0)
ck("3 episodio intatto",
   a.episode["current_index"] == 0 and a.complete == 0 and a.cancelled is None)
a, p = Azioni(), Pian()
p.esito = {"esito": "abbandona", "motivo": "x"}
t = T(a, p)
t.segnala_attivita_chat()
t.segnala_riposo_chat()
t._ultimo_messaggio = time.monotonic() - 61
t._valuta_ripresa_autonoma()
attesa(t)
ck("3 abbandona -> ANNULLATO immediato",
   a.cancelled is not None and a.episode["status"] == "ANNULLATO")
for esito, nome in ((None, "None"), ({"esito": "forse"}, "invalido")):
    a, p = Azioni(), Pian()
    p.esito = esito
    t = T(a, p)
    t.segnala_attivita_chat()
    t.segnala_riposo_chat()
    t._ultimo_messaggio = time.monotonic() - 61
    t._valuta_ripresa_autonoma()
    attesa(t)
    ck(f"3 esito {nome} -> default RIPRENDI", t._sospeso is False and a.cancelled is None)
a, p = Azioni(), Pian()


def rotto(**kw):
    raise RuntimeError("boom")


p.valuta_ripresa = rotto
t = T(a, p)
t.segnala_attivita_chat()
t.segnala_riposo_chat()
t._ultimo_messaggio = time.monotonic() - 61
t._valuta_ripresa_autonoma()
attesa(t)
ck("3 eccezione -> RIPRENDI, flag puliti, rilascio",
   t._sospeso is False and t._ripresa_in_corso is False and t.rilasci == 1)
a = Azioni()
t = T(a, None)
t.segnala_attivita_chat()
t.segnala_riposo_chat()
t._ultimo_messaggio = time.monotonic() - 61
t._valuta_ripresa_autonoma()
time.sleep(0.05)
ck("3 pianificatore assente -> RIPRENDI, nessun blocco", t._sospeso is False)
a, p = Azioni(requester="emi"), Pian()
t = T(a, p)
t._sospeso = True
t._ultimo_messaggio = time.monotonic() - 61
t._valuta_ripresa_autonoma()
time.sleep(0.05)
ck("3 R-P5 episodio di Emi -> nessuna valutazione", p.chiamate == 0 and t._sospeso is False)

# ==================== PASSO 4 ====================
print("=== PASSO 4 (iniziative e rumori) ===")
ck("4 emi_attivo dichiarato", "def emi_attivo(self) -> bool:" in src)
t = T(Azioni())
t.cognizione.chat_attiva = True
ck("4 emi_attivo: chat attiva", t.emi_attivo() is True)
t.cognizione.chat_attiva = False
t._ultimo_messaggio = time.monotonic() - 10
ck("4 emi_attivo: 10 s -> vero (60 s, non 8 s)", t.emi_attivo() is True)
t._ultimo_messaggio = time.monotonic() - 61
ck("4 emi_attivo: 61 s -> falso", t.emi_attivo() is False)
loader = SourceFileLoader("isola_shell", "isola_customtkinter.pyw")
spec = importlib.util.spec_from_loader(loader.name, loader)
shell = importlib.util.module_from_spec(spec)
sys.modules[loader.name] = shell
spec.loader.exec_module(shell)
CicloPonte = shell.CicloPonte


class Ctrl:
    def __init__(self, cog):
        self.cognizione, self.forzato = cog, None

    def emi_attivo(self):
        if self.forzato is not None:
            return self.forzato
        return bool(self.cognizione.chat_attiva)


def nuovo():
    az = Azioni()
    az.stato, az.episode = "NESSUNA_AZIONE", None
    pi, cog = Pian(), Cog()
    c = CicloPonte(None, az, pianificatore=pi, cognizione=cog,
                   mostra=lambda *a, **k: None)
    c._controllore = Ctrl(cog)
    return c, az, pi, cog


c, az, pi, cog = nuovo()
c._controllore.forzato = True
ck("4 porta unica: iniziativa rifiutata con Emi attivo",
   c.richiedi_iniziativa() is False and c._thread_pianificatore is None)
c._controllore.forzato = False
ck("4 porta unica: la richiesta parte", c.richiedi_iniziativa() is True)
if c._thread_pianificatore:
    c._thread_pianificatore.join(timeout=3)
c, az, pi, cog = nuovo()


def plan_scrive(*a, **k):
    pi.chiamate += 1
    c._controllore.cognizione.chat_attiva = True
    return {"azione": {"obiettivo": "Esplora", "passi": []}}


pi.plan_action = plan_scrive
c._iniziativa()
ck("4 corsa lunga: nessun avvio dopo plan_action", az.avviati == [], str(az.avviati))
ck("4 flag rilasciati dal finally",
   c._pianificatore_occupato is False and c._iniziativa_in_corso is False)
import isola_posizioni as pz  # noqa: E402

c, az, pi, cog = nuovo()
pz.percezione_sonora = lambda *a, **k: "Percezione uditiva: rumore da X"
pi.plan_action = lambda *a, **k: {"azione": {"obiettivo": "Vado", "passi": []}}
c._pianifica_rumore("stimolo")
ck("4 rumore: stimolo presente -> avvio (ricongiungimento intatto)",
   az.avviati == ["isola"], str(az.avviati))
c, az, pi, cog = nuovo()
pz.percezione_sonora = lambda *a, **k: ""
c._pianifica_rumore("stimolo")
ck("4 rumore: stimolo sparito -> nessun avvio", az.avviati == [], str(az.avviati))
pz.percezione_sonora = lambda *a, **k: "Percezione uditiva: rumore da X"
src_c = Path("isola_customtkinter.pyw").read_text(encoding="utf-8")
ck("4 _emi_attivo in 2 soli punti", src_c.count("self._emi_attivo()") == 2,
   f"n={src_c.count('self._emi_attivo()')}")
ck("4 percorso Emi senza guard",
   src_c.split("def _valuta(")[1].split("def _pianifica_rumore")[0].count("_emi_attivo()") == 0)
ck("4 nessun emi_attivo in _percezione_e_movimento",
   src_c.split("def _percezione_e_movimento")[1].split("def _pianifica_rumore")[0].count("emi_attivo()") == 0)

# ==================== RACE ====================
print("=== RACE (chiusura Parte A) ===")


def sospeso():
    t = T(Azioni())
    t.segnala_attivita_chat()
    t.segnala_riposo_chat()
    t._ultimo_messaggio = time.monotonic() - 61
    t._sospeso_da = t._messaggio_arrivato
    return t


t = sospeso()
t._mx_avanzamento.acquire()
fine2 = threading.Event()


def rilascia():
    t._libera_sospensione(verifica_messaggio=True)
    fine2.set()


th = threading.Thread(target=rilascia, daemon=True)
th.start()
time.sleep(0.15)
ck("RACE liberazione in attesa del lock", not fine2.is_set() and th.is_alive())
t.cognizione.segnala_attivita("chat")
t._ultimo_messaggio = time.monotonic()
t._messaggio_arrivato = time.monotonic()
t._mx_avanzamento.release()
th.join(2)
ck("RACE episodio RESTA SOSPESO", t._sospeso is True)
ck("RACE LATCH NON CANCELLATO", t._messaggio_arrivato > 0,
   f"latch={t._messaggio_arrivato:.3f}")
ck("RACE nessun errore nel thread", fine2.is_set())
t = sospeso()
t._libera_sospensione(verifica_messaggio=True)
ck("RACE senza nuovo messaggio -> liberato",
   t._sospeso is False and t._messaggio_arrivato == 0.0)
t = sospeso()
t.cognizione.segnala_attivita("chat")
t._ultimo_messaggio = time.monotonic()
t._libera_sospensione(verifica_messaggio=True)
ck("RACE rifiutato a 0 s", t._sospeso is True)
t.cognizione.chat_attiva = False
t._ultimo_messaggio = time.monotonic() - 61
t._libera_sospensione(verifica_messaggio=True)
ck("RACE a 61 s liberato: nessun blocco permanente", t._sospeso is False)

# ==================== INVARIANZE ====================
print("=== invarianze ===")
ck("versioni 0.11.4 / 0.7.1 / 1.3.3 / 0.2.3 / 0.5.1",
   "Versione 0.11.4-ripresa" in Path("isola_pianificatore.py").read_text(encoding="utf-8")
   and "version: 0.7.1" in src
   and "version: 1.3.4" in src_c
   and "version: 0.2.4" in Path("isola_memoria.py").read_text(encoding="utf-8")
   and "version: 0.5.1" in Path("isola_conversazione.py").read_text(encoding="utf-8")
   and "version: 0.7.2" in Path("isola_cognitive_engine.py").read_text(encoding="utf-8"))
ck("abbandona senza verifica, riprendi con verifica",
   src.count("self._libera_sospensione(verifica_messaggio=True)") == 2
   and 'if scelta == "abbandona":' in src)
ck("gate/saluto/resoconti/H24/Fase 1 intatti",
   all(x in src for x in ("def gate_presenza", "def _saluta_ricongiungimento",
                          'label="Isola", testo=testo, origine="azione"',
                          "INIZIATIVA_RIPOSO_S = 300", "def segnala_riposo_chat",
                          "INIZIATIVA_INTERVALLO_S = 240")))
ck("concorrenza: latch + 3 lock invariati",
   "self._messaggio_arrivato = time.monotonic()" in src
   and src.count("with self._mx_avanzamento") == 3)
r = subprocess.run([sys.executable, "-m", "py_compile"]
                   + sorted(x for x in os.listdir(".") if x.endswith((".py", ".pyw"))),
                   capture_output=True, text=True)
ck("py_compile 24 file", r.returncode == 0, r.stderr[-300:])

print(f"\nREGRESSIONE PASSI 1/2/2b/3/4 — RISULTATO: {len(OK)} OK, {len(KO)} FAIL")
if KO:
    print("FALLITI:", KO)
    sys.exit(1)
