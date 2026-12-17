"""Test H24 Fase 2 — passo 5 (contesto dell'assenza) + correzioni A e B.

Esecuzione:  python3 tools/test_p5.py
Nessuna dipendenza esterna, nessun LM Studio: le parti grafiche sono
stubate. Copre i casi richiesti dal passo 5 e le due correzioni
(A: filtro temporale sulle attivita' in corso, B: etichetta rigorosa
delle iniziative autonome).
"""
import os
import subprocess
import sys
import tempfile
import threading
import time
import types
from datetime import datetime, timezone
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
_stub("requests", Session=object, RequestException=Exception)

from isola_controllore import (  # noqa: E402
    ATTESA_RIPRESA_S,
    Controllore,
    _epoch_da_iso,
    _epoch_da_locale,
    _voce_assenza,
)
from isola_memoria import Memoria  # noqa: E402

OK, KO = [], []


def ck(nome, cond, det=""):
    (OK if cond else KO).append(nome)
    print(("  OK   " if cond else "  FAIL ") + nome + ("" if not det else f"  [{det}]"))


class MemVuota:
    def messaggi(self, **kw):
        return []

    def aggiungi(self, **kw):
        return True


class Conv:
    proiezione_attiva = False


class T(Controllore):
    def __init__(self, memoria=None):
        self.memoria = memoria or MemVuota()
        self.conversazione = Conv()
        self.cognizione = types.SimpleNamespace(chat_attiva=False)
        self.azioni = None

    def _mostra_risposta(self, t):
        pass

    def _mostra_stato(self, t):
        pass

    @property
    def sta_scrivendo(self):
        return False


# ==================== T1 — da_ts su Memoria reale ====================
print("=== T1 — Memoria.messaggi(da_ts=) ===")
tmp = tempfile.mkdtemp()
m = Memoria(uploads_dir=tmp, nome_proiezione="p.txt")
m.apri()
m.aggiungi(ts="2026-12-16 08:00:00", label="Isola", testo="A", origine="azione", riga=None)
m.aggiungi(ts="2026-12-16 09:00:00", label="Isola", testo="B", origine="azione", riga=None)
m.aggiungi(ts="2026-12-16 10:00:00", label="Isola", testo="C", origine="azione", riga=None)
m.aggiungi(ts="2026-12-16 11:00:00", label="Utente", testo="D", origine="chat", riga=None)
ck("T1 senza da_ts -> comportamento precedente (4 righe)", len(m.messaggi()) == 4)
ck("T1 struttura invariata",
   all(set(r) >= {"ts", "testo", "origine", "label"} for r in m.messaggi()))
ck("T1 da_ts=09:00 -> solo quelle successive",
   [r["testo"] for r in m.messaggi(da_ts="2026-12-16 09:00:00")] == ["C", "D"])
ck("T1 da_ts + origine combinati",
   [r["testo"] for r in m.messaggi(origine="azione", da_ts="2026-12-16 09:00:00")] == ["C"])
ck("T1 senza da_ts + origine -> tutte le azioni", len(m.messaggi(origine="azione")) == 3)
ck("T1 ts nel formato locale di 19 caratteri",
   all(len(r["ts"]) == 19 for r in m.messaggi()))
m.chiudi()

# ==================== T2 — _voce_assenza ====================
print("=== T2 — estrazione delle voci ===")
AUTO = ("ID episodio: abc-123\nOrigine: iniziativa autonoma di Isola\n"
        "Obiettivo: Preparare una tazza di te\n"
        "Passi pianificati (3): 1) muovi -> cucina; 2) prendi -> teiera\n"
        "Passi completati (3): Vado in cucina; Prendo la teiera; Verso il te\n"
        "Esito verificato dal motore: COMPLETATO — Ho finito.")
ANN = ("ID episodio: def-456\nOrigine: iniziativa autonoma di Isola\n"
       "Obiettivo: Tornare in soggiorno\nPassi pianificati (4): …\n"
       "Esito verificato dal motore: ANNULLATO — Interrompo.")
EMI = ("ID episodio: ghi-789\nOrigine: richiesta di Emi\n"
       "Richiesta di Emi: portami il taccuino\nObiettivo: Portare il taccuino\n"
       "Esito verificato dal motore: COMPLETATO — Fatto.")
ALTRO = ("ID episodio: klm-000\nOrigine: richiedente non specificato\n"
         "Obiettivo: Qualcosa\nEsito verificato dal motore: COMPLETATO — Fatto.")
ck("T2 autonomo completato",
   _voce_assenza(AUTO) == "«Preparare una tazza di te»: completata.",
   repr(_voce_assenza(AUTO)))
ck("T2 annullato -> mai 'completata'",
   "annullata, non portata a termine" in _voce_assenza(ANN)
   and "completata" not in _voce_assenza(ANN))
ck("T2 richiesta di Emi -> ESCLUSA", _voce_assenza(EMI) == "")
ck("T2 richiedente non specificato -> ESCLUSA", _voce_assenza(ALTRO) == "")
ck("T2 nessun obiettivo -> vuoto (non si inventa)",
   _voce_assenza("ID: x\nOrigine: iniziativa autonoma di Isola\n"
                 "Esito verificato dal motore: COMPLETATO") == "")
ck("T2 nessun ID / passi / etichette nella voce",
   all(x not in _voce_assenza(AUTO)
       for x in ("abc", "Passi", "1)", "COMPLETATO", "ID")))

# ==================== T3 — contesto_assenza ====================
print("=== T3 — contesto_assenza ===")


class Mem:
    def __init__(self, righe):
        self.righe, self.kwargs = righe, None

    def messaggi(self, **kw):
        self.kwargs = kw
        return self.righe


def finestra(silenzio=120.0, orologio="2026-12-16 09:00:00"):
    t = T(Mem([]))
    t._finestra_assenza = (orologio, time.monotonic() - silenzio)
    return t


t = finestra()
t.memoria = Mem([])
ck("T3a nessuna attivita' autonoma -> contesto VUOTO",
   t.contesto_assenza(*t._finestra_assenza) == "")
t = finestra()
t.memoria = Mem([{"testo": AUTO}])
b = t.contesto_assenza(*t._finestra_assenza)
ck("T3b attivita' completata -> contesto presente",
   "Preparare una tazza di te" in b and "completata" in b)
ck("T3b passa da_ts = finestra (non il monotonic)",
   t.memoria.kwargs.get("da_ts") == "2026-12-16 09:00:00", str(t.memoria.kwargs))
ck("T3b filtra per origine=azione", t.memoria.kwargs.get("origine") == "azione")
ck("T3b dichiara avanzamento narrativo, non riscontro fisico",
   "NON un riscontro fisico" in b)
ck("T3b NON forza il racconto",
   "non sei tenuto a raccontare tutto" in b and "oppure no" in b)
ck("T3b vieta ID/tecnica e la ripetizione del testo",
   all(x in b for x in ("Non citare ID", "numeri di passo", "non ripetere")))
t = finestra()
t.memoria = Mem([{"testo": AUTO}, {"testo": ANN}, {"testo": EMI}])
b = t.contesto_assenza(*t._finestra_assenza)
ck("T3c completata e annullata distinte",
   "tazza di te»: completata" in b
   and "soggiorno»: annullata, non portata a termine" in b)
ck("T3c nessuna richiesta di Emi e nessun ID nel blocco",
   "taccuino" not in b and "abc-123" not in b)


def episodio_ep(requester="isola", status="IN_CORSO", goal="Esplorare la biblioteca"):
    # created_at e' obbligatorio dal passo 5 (correzione A): senza, un
    # episodio in corso NON viene incluso nel contesto dell'assenza.
    return {"id": "e1", "status": status, "requester": requester, "goal": goal,
            "plan": [], "current_index": 0,
            "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}


t = finestra()
t.memoria = Mem([{"testo": AUTO}])
t.azioni = types.SimpleNamespace(episode=episodio_ep(),
                                 current_view=lambda: {"status": "IN_CORSO"})
b = t.contesto_assenza(*t._finestra_assenza)
ck("T3d in corso -> 'ancora in corso', MAI 'completata'",
   "Esplorare la biblioteca»: ancora in corso" in b
   and "Esplorare la biblioteca»: completata" not in b)
t.azioni = types.SimpleNamespace(episode=episodio_ep(requester="emi"),
                                 current_view=lambda: {"status": "IN_CORSO"})
b_em = t.contesto_assenza(*t._finestra_assenza)
ck("T3e episodio di Emi in corso -> ESCLUSO (ma il resoconto resta)",
   "Esplorare la biblioteca" not in b_em and "Preparare una tazza di te" in b_em)
t = finestra(silenzio=10)
t.memoria = Mem([{"testo": AUTO}])
ck("T3g silenzio 10 s -> NESSUN contesto (messaggi consecutivi)",
   t.contesto_assenza(*t._finestra_assenza) == "")
t = finestra(silenzio=61)
t.memoria = Mem([{"testo": AUTO}])
ck("T3i 61 s -> contesto presente", "tazza di te" in t.contesto_assenza(*t._finestra_assenza))
t = finestra(orologio="")
t.memoria = Mem([{"testo": AUTO}])
ck("T3j finestra assente -> vuoto", t.contesto_assenza(*t._finestra_assenza) == "")
t = finestra()
t.memoria = Mem([{"testo": AUTO}] * 40)
b = t.contesto_assenza(*t._finestra_assenza)
ck("T3k troppi resoconti -> riga di troncamento, non un rapporto",
   "non elencate qui" in b and b.count("- «") == 40, f"voci={b.count('- «')}")

# ==================== T4 — integrazione ====================
print("=== T4 — integrazione ===")
from isola_conversazione import Conversazione  # noqa: E402


class Conv2:
    def __init__(self):
        self.ultimi = None

    def rispondi(self, testo, **kw):
        self.ultimi = kw
        return {"eseguito": True, "risposta": "ciao"}


t = finestra()
t.memoria = Mem([{"testo": AUTO}])
t.azioni = types.SimpleNamespace(episode=None,
                                 current_view=lambda: {"status": "NESSUNA_AZIONE"})
t.conversazione = Conv2()
t.pianificatore = None
t.ponte = None
t._chat("ciao")
ck("T4a _chat normale passa contesto_assenza a rispondi",
   "Preparare una tazza di te" in str(t.conversazione.ultimi.get("contesto_assenza", "")))
ck("T4b generato da Conversazione, mai dal Pianificatore",
   t.conversazione.ultimi is not None and t.pianificatore is None)
t.conversazione = Conv2()
t._chat("ciao", contesto_decisione="messaggio di servizio")
ck("T4c con contesto_decisione il blocco NON entra",
   not t.conversazione.ultimi.get("contesto_assenza"))
ck("T4d system_prompt accetta il blocco (firma invariata)",
   "contesto_assenza" in Conversazione.system_prompt.__code__.co_varnames)

# ==================== A — filtro temporale ====================
print("=== A — created_at dentro la finestra di assenza ===")


def locale(offset_s):
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() + offset_s))


def utc_ora(offset_s=0):
    """Istante UTC, con offset in secondi (negativo = nel passato)."""
    return datetime.fromtimestamp(
        time.time() + offset_s, tz=timezone.utc).isoformat(timespec="seconds")


def ep(requester="isola", created=None, status="IN_CORSO", goal="Esplorare la biblioteca"):
    e = {"id": "e1", "status": status, "requester": requester, "goal": goal,
         "plan": [{"display": "Vado"}], "current_index": 0}
    if created is not None:
        e["created_at"] = created
    return e


def con(e):
    return types.SimpleNamespace(episode=e, current_view=lambda: {"status": e["status"]})


t = T()
dal = locale(-120)
t.azioni = con(ep(created=utc_ora(-60)))
ck("A1 iniziata DURANTE l'assenza -> INCLUSA",
   "Esplorare la biblioteca»: ancora in corso" in t._attivita_autonoma_in_corso(dal))
t.azioni = con(ep(created=utc_ora(-600)))
ck("A2 iniziata PRIMA dell'assenza -> ESCLUSA", t._attivita_autonoma_in_corso(dal) == "")
t.azioni = con(ep(requester="emi", created=utc_ora(-60)))
ck("A3 requester 'emi' -> ESCLUSA", t._attivita_autonoma_in_corso(dal) == "")
for rq in ("rumore", "noise", "", None, "OWUI"):
    t.azioni = con(ep(requester=rq, created=utc_ora(-60)))
    ck(f"A4 requester {rq!r} (diverso da emi/isola) -> ESCLUSA",
       t._attivita_autonoma_in_corso(dal) == "")
t.azioni = con(ep(created=None))
ck("A5 created_at MANCANTE -> ESCLUSA", t._attivita_autonoma_in_corso(dal) == "")
for brutto in ("non-una-data", "2026-13-45T99:99:99", "", "2026/12/16"):
    t.azioni = con(ep(created=brutto))
    ck(f"A6 created_at non interpretabile {brutto!r} -> ESCLUSA",
       t._attivita_autonoma_in_corso(dal) == "")
t.azioni = con(ep(status="COMPLETATO", created=utc_ora(-60)))
ck("A7 terminato -> ESCLUSA (e' nel resoconto)", t._attivita_autonoma_in_corso(dal) == "")
t.azioni = con(ep(goal="", created=utc_ora(-60)))
ck("A8 senza obiettivo -> ESCLUSA (niente inventato)",
   t._attivita_autonoma_in_corso(dal) == "")
ck("A9 finestra vuota -> ESCLUSA", t._attivita_autonoma_in_corso("") == "")
ck("A10 finestra illeggibile -> ESCLUSA", t._attivita_autonoma_in_corso("ieri") == "")
pari = _epoch_da_iso("2026-12-16T12:00:00+00:00")
ck("A11 Z, +00:00 e naive danno lo stesso epoch",
   _epoch_da_iso("2026-12-16T12:00:00Z") == pari
   and _epoch_da_iso("2026-12-16T12:00:00") == pari)
ck("A12 offset dichiarato rispettato (12:00+02:00 == 10:00 UTC)",
   abs(_epoch_da_iso("2026-12-16T12:00:00+02:00")
       - _epoch_da_iso("2026-12-16T10:00:00+00:00")) < 1
   and abs(_epoch_da_iso("2026-12-16T12:00:00+02:00") - pari) > 7000)
t.azioni = con(ep(created=utc_ora(-60)))
ck("A13 finestra locale e created_at UTC sullo stesso istante -> incluso",
   t._attivita_autonoma_in_corso(locale(-60)) != "")
ck("A14 finestra futura -> esclusa (nessun confronto stringa/UTC)",
   t._attivita_autonoma_in_corso(locale(+600)) == "")
ck("A15 _epoch_da_locale interpreta come ora locale",
   abs(_epoch_da_locale(locale(0)) - time.time()) < 2)

# ==================== B — etichetta rigorosa ====================
print("=== B — etichetta delle iniziative in _salva_resoconto ===")


class Mem2:
    def __init__(self):
        self.testi = []

    def aggiungi(self, **kw):
        self.testi.append(kw.get("testo") or "")
        return True

    def messaggi(self, **kw):
        return [{"ruolo": "emi", "testo": "portami il taccuino"}]


def salva(requester):
    e = {"id": "abc", "status": "COMPLETATO", "requester": requester,
         "goal": "Portare il taccuino",
         "plan": [{"display": "Vado", "meta": {}}], "completed_steps": [],
         "current_index": 1, "final_display": "Fatto."}
    t = T(Mem2())
    t._salva_resoconto(e)
    return t.memoria.testi[0] if t.memoria.testi else ""


b_isola, b_emi = salva("isola"), salva("emi")
b_altro, b_nullo = salva("rumore"), salva(None)
ck("B1 requester 'isola' -> iniziativa autonoma di Isola",
   "Origine: iniziativa autonoma di Isola" in b_isola)
ck("B2 requester 'emi' -> richiesta di Emi", "Origine: richiesta di Emi" in b_emi)
ck("B3 requester diverso -> NON e' un'iniziativa autonoma",
   "iniziativa autonoma" not in b_altro, b_altro.split("\n")[1])
ck("B4 requester assente -> NON e' un'iniziativa autonoma",
   "iniziativa autonoma" not in b_nullo, b_nullo.split("\n")[1])
ck("B5 B3/B4 etichettati onestamente",
   "richiedente non specificato" in b_altro and "richiedente non specificato" in b_nullo)
ck("B6 _voce_assenza esclude i non autonomi",
   _voce_assenza(b_altro) == "" and _voce_assenza(b_nullo) == ""
   and _voce_assenza(b_emi) == "")
ck("B7 _voce_assenza include quelli di Isola",
   _voce_assenza(b_isola) == "«Portare il taccuino»: completata.",
   repr(_voce_assenza(b_isola)))

# ==================== invarianze ====================
print("=== invarianze ===")
src = Path("isola_controllore.py").read_text(encoding="utf-8")
src_v = Path("isola_conversazione.py").read_text(encoding="utf-8")
ck("V1 versione 0.7.1", "version: 0.7.1" in src)
ck("V2 motore azioni non toccato (utc_now intatto)",
   "return datetime.now(timezone.utc).isoformat()" in
   Path("isola_azioni.py").read_text(encoding="utf-8"))
ck("V3 sospensione/riprresa 60 s intatte",
   all(x in src for x in ("ATTESA_RIPRESA_S = 60.0", "def _libera_sospensione",
                          "verifica_messaggio", "def emi_attivo",
                          "INIZIATIVA_RIPOSO_S = 300")))
ck("V4 storia() e cronologia intatte",
   "def storia" in src_v and 'if r["ruolo"] in ("emi", "isola")' in src_v)
ck("V5 gate, saluto, resoconti, lock, H24 intatti",
   all(x in src for x in ("def gate_presenza", "def _saluta_ricongiungimento",
                          'label="Isola", testo=testo, origine="azione"',
                          "def segnala_riposo_chat")))
ck("V6 lock sempre 3", src.count("with self._mx_avanzamento") == 3)
ck("V7 datetime importato", "from datetime import datetime, timezone" in src)
ck("V8 UI Qt e prompt esterni intatti",
   Path("isola_finestra_qt_modificato.py").exists() and Path("isola_pensiero.pyw").exists())
r = subprocess.run([sys.executable, "-m", "py_compile"]
                   + sorted(x for x in os.listdir(".") if x.endswith((".py", ".pyw"))),
                   capture_output=True, text=True)
ck("V9 py_compile 24 file", r.returncode == 0, r.stderr[-300:])

print(f"\nPASSO 5 + A + B — RISULTATO: {len(OK)} OK, {len(KO)} FAIL")
if KO:
    print("FALLITI:", KO)
    sys.exit(1)
