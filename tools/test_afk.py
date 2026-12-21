"""Test RIORGANIZZAZIONE AUTONOMIA AFK — flusso decisionale unico.

Esecuzione:  python3 tools/test_afk.py
Nessun LM Studio, nessuna rete: pydantic, requests e le parti grafiche
sono stubate. Le verifiche STATICHE sono indicate come tali.
"""
import json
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

from isola_azioni import IsolaActionEngine  # noqa: E402
from isola_pianificatore import AFK_SYSTEM_PROMPT, IsolaPlanner, sanitize_afk  # noqa: E402

OK, KO = [], []


def ck(nome, cond, det=""):
    (OK if cond else KO).append(nome)
    print(("  OK   " if cond else "  FAIL ") + nome + ("" if not det else f"  [{det}]"))


def nuova_cartella():
    d = Path(tempfile.mkdtemp()) / "uploads"
    d.mkdir(parents=True, exist_ok=True)
    return d


def scrivi_residuo(uploads, obiettivo="Leggere il capitolo insieme"):
    (uploads / "isola_azione_stato.json").write_text(json.dumps({
        "room": "studio",
        "attivita_condivisa": {"obiettivo": obiettivo,
                               "passi_fatti": ["Apro il libro."],
                               "passi_rimanenti": [], "intent": ["guarda"],
                               "inizio": "2026-12-16T10:00:00",
                               "ultimo": "2026-12-16T10:05:00"},
    }), encoding="utf-8")


# ============================================================
print("=== 1 — decidi_afk: UNA sola chiamata, contesto completo ===")
# ============================================================
pl = IsolaPlanner.__new__(IsolaPlanner)
pl.charter = ""
catturato = {"n": 0, "system": "", "user": ""}


def _ask_finto(system, user, **k):
    catturato["n"] += 1
    catturato["system"] = system
    catturato["user"] = user
    return {"decisione": "tempo_libero", "attivita": "Leggere",
            "frase": "Prendo il libro e mi accomodo sul divano.",
            "azione": True}


pl._ask_json = _ask_finto
esito = pl.decidi_afk(
    conversation="Emi: continuiamo domani\nIsola: volentieri",
    attivita_condivisa="Obiettivo: Leggere il capitolo insieme",
    spunto="Ricordo: il giardino d'inverno",
    posizione="soggiorno")
ck("1a UNA sola chiamata a Gemma", catturato["n"] == 1, str(catturato["n"]))
ck("1b la conversazione REALE arriva nel prompt",
   "continuiamo domani" in catturato["user"])
ck("1c l'attività condivisa aperta arriva nel prompt",
   "ATTIVITÀ CONDIVISA APERTA" in catturato["user"]
   and "Leggere il capitolo insieme" in catturato["user"])
ck("1d orario e fascia arrivano nel prompt", "ORARIO:" in catturato["user"])
ck("1e il contesto cognitivo arriva nel prompt",
   "Ricordo: il giardino d'inverno" in catturato["user"])
ck("1f nessuna seconda chiamata per la frase: la frase e' quella di Gemma",
   esito["frase"] == "Prendo il libro e mi accomodo sul divano.")
ck("1g nessun template: il prompt chiede una frase intera e vietata la"
   " classificazione rigida",
   "non un'etichetta" in catturato["system"]
   and "senza cataloghi" in catturato["system"]
   and "senza categorie forzate" in catturato["system"]
   and "tema" not in catturato["system"].split("Regole:")[0])
ck("1h decide senza attività -> azione=false (nessun episodio vuoto)",
   sanitize_afk({"decisione": "tempo_libero", "attivita": "",
                 "frase": "Resto qui un po'.", "azione": True})["azione"]
   is False)
ck("1i risposta inutilizzabile -> None (nessuna eccezione)",
   sanitize_afk(None) is None and sanitize_afk("ciao") is None)
ck("1j decisione fuori campo -> RIFIUTATA (None), mai tempo_libero",
   sanitize_afk({"decisione": "sportivo", "attivita": "x",
                 "frase": "y", "azione": True}) is None)
ck("1j2 decisione mancante -> RIFIUTATA",
   sanitize_afk({"attivita": "x", "frase": "y", "azione": True}) is None
   and sanitize_afk({"decisione": None, "attivita": "x",
                     "frase": "y", "azione": True}) is None)
ck("1j3 azione come STRINGA -> RIFIUTATA (bool('false') sarebbe True)",
   sanitize_afk({"decisione": "tempo_libero", "attivita": "x",
                 "frase": "y", "azione": "false"}) is None
   and sanitize_afk({"decisione": "tempo_libero", "attivita": "x",
                     "frase": "y", "azione": "true"}) is None)
ck("1j4 azione mancata o non booleana -> RIFIUTATA",
   sanitize_afk({"decisione": "tempo_libero", "attivita": "x",
                 "frase": "y"}) is None
   and sanitize_afk({"decisione": "tempo_libero", "attivita": "x",
                     "frase": "y", "azione": 1}) is None)
ck("1j5 la distinzione condivisa / tempo libero resta intatta",
   sanitize_afk({"decisione": "condivisa", "attivita": "a",
                 "frase": "f", "azione": True})["decisione"] == "condivisa"
   and sanitize_afk({"decisione": "tempo_libero", "attivita": "a",
                     "frase": "f", "azione": True})["decisione"]
   == "tempo_libero")
ck("1k il prompt AFK distingue SOLO le due situazioni",
   "ATTIVITÀ CONDIVISA" in AFK_SYSTEM_PROMPT
   and "TEMPO LIBERO" in AFK_SYSTEM_PROMPT
   and "non fare nulla è una risposta perfetta" in AFK_SYSTEM_PROMPT)

# ============================================================
print("=== 2 — _iniziativa: flusso effettivo ===")
# ============================================================
import importlib.util  # noqa: E402
from importlib.machinery import SourceFileLoader  # noqa: E402

loader = SourceFileLoader("isola_shell_afk", "isola_customtkinter.pyw")
spec = importlib.util.spec_from_loader(loader.name, loader)
shell = importlib.util.module_from_spec(spec)
sys.modules[loader.name] = shell
spec.loader.exec_module(shell)
CicloPonte = shell.CicloPonte


class ConvFinta:
    def __init__(self, battute):
        self.battute = battute

    def storia(self):
        return self.battute


class CtrlFinto:
    def __init__(self, battute=None, afk=False, log=None):
        self.conversazione = ConvFinta(battute or [])
        self.registrate = []
        self.afk = None
        self._afk = afk
        self.log = log if log is not None else []

    def emi_attivo(self):
        return self._afk

    def registra_decisione_afk(self, decisione, attivita, frase,
                               avviata=False, motivo=""):
        self.log.append("registra")
        self.registrate.append({"decisione": decisione,
                                "attivita": attivita, "frase": frase,
                                "avviata": avviata, "motivo": motivo})


class PianFinto:
    def __init__(self, esito):
        self.esito = esito
        self.chiamate = []

    def decidi_afk(self, **kw):
        self.chiamate.append(kw)
        if callable(self.esito):
            return self.esito(kw)
        return dict(self.esito)


class AzFinte:
    def __init__(self, rifiuta=False, log=None):
        self.episode = None
        self.avviate = []
        self.rifiuta = rifiuta
        self.log = log if log is not None else []

    def current_view(self):
        return {"status": "NESSUNA_AZIONE"}

    def start_afk(self, goal, descrizione="", condivisa=False):
        self.log.append("start_afk")
        if self.rifiuta:
            return types.SimpleNamespace(
                ok=False, reason="active_episode",
                display="Sto già facendo qualcosa.", episode_id=None)
        self.avviate.append({"goal": goal, "descrizione": descrizione,
                             "condivisa": condivisa})
        return types.SimpleNamespace(ok=True, reason="", display="ok",
                                     episode_id="afk-1")


class CogFinto:
    def __init__(self, uploads):
        self.uploads_dir = uploads
        self.chat_attiva = False


def nuovo_ponte(uploads, esito, battute=None, afk=False, rifiuta=False):
    log = []
    az = AzFinte(rifiuta=rifiuta, log=log)
    pi = PianFinto(esito)
    c = CicloPonte(None, az, pianificatore=pi,
                   cognizione=CogFinto(uploads), mostra=lambda *a, **k: None)
    c._controllore = CtrlFinto(battute, afk=afk, log=log)
    return c, az, pi, c._controllore


# --- caso 1: stavano leggendo insieme -> continua la lettura ---
up1 = nuova_cartella()
scrivi_residuo(up1)
c1, az1, pi1, ctrl1 = nuovo_ponte(
    up1, {"decisione": "condivisa", "attivita": "Leggere il capitolo",
          "frase": "Riprendo il capitolo da dove ci eravamo lasciati.",
          "azione": True},
    battute=[{"role": "user", "content": "leggiamo insieme il capitolo 3"},
             {"role": "assistant", "content": "vado avanti con te"}])
c1._iniziativa()
ck("2a CASO 1 — attività condivisa: l'attività prosegue",
   az1.avviate and az1.avviate[0]["condivisa"] is True
   and "capitolo" in az1.avviate[0]["goal"], str(az1.avviate))
ck("2a2 le battute REALI della cronologia arrivano a Gemma",
   "leggiamo insieme il capitolo 3" in pi1.chiamate[0]["conversation"]
   and "vado avanti con te" in pi1.chiamate[0]["conversation"])
ck("2a3 il residuo condiviso arriva come contesto, non come divieto",
   "Leggere il capitolo insieme" in pi1.chiamate[0]["attivita_condivisa"])

# --- caso 2: stavano conversando -> tempo libero ---
up2 = nuova_cartella()
c2, az2, pi2, ctrl2 = nuovo_ponte(
    up2, {"decisione": "tempo_libero", "attivita": "Annaffiare le piante",
          "frase": "Vado ad annaffiare il giardino d'inverno.",
          "azione": True},
    battute=[{"role": "user", "content": "che bella giornata"},
             {"role": "assistant", "content": "davvero, splendida"}])
c2._iniziativa()
ck("2b CASO 2 — tempo libero: Isola sceglie liberamente",
   az2.avviate and az2.avviate[0]["condivisa"] is False
   and az2.avviate[0]["goal"] == "Annaffiare le piante", str(az2.avviate))
ck("2b2 nessuna attività condivisa nel contesto quando non ce n'e'",
   pi2.chiamate[0]["attivita_condivisa"] == "")

# --- caso 3: residuo persistente -> Gemma lo valuta, nessun blocco ---
up3 = nuova_cartella()
scrivi_residuo(up3)
c3, az3, pi3, ctrl3 = nuovo_ponte(
    up3, {"decisione": "tempo_libero", "attivita": "",
          "frase": "Resto in attesa che tu torni.", "azione": False})
ck("3a CASO 3 — il residuo NON blocca piu' la porta (vecchio controllo rimosso)",
   c3.richiedi_iniziativa() is True)
if c3._thread_pianificatore:
    c3._thread_pianificatore.join(timeout=3)
ck("3b il residuo arriva a Gemma come contesto",
   "Leggere il capitolo insieme" in pi3.chiamate[0]["attivita_condivisa"])
src_shell = Path("isola_customtkinter.pyw").read_text(encoding="utf-8")
corpo_ini = src_shell.split("def _iniziativa")[1].split("def _")[0]
ck("3c il flusso vecchio (plan_action origine=iniziativa) non e' piu' usato",
   "plan_action(" not in corpo_ini and "decidi_afk(" in corpo_ini)

# --- caso 4: Emi torna mentre Gemma elabora -> nessun avvio ---
up4 = nuova_cartella()
scrivi_residuo(up4)


def esito_con_emi(kw):
    c4._controllore._afk = True          # Emi torna DURANTE l'elaborazione
    return {"decisione": "tempo_libero", "attivita": "Leggere",
            "frase": "Inizio a leggere.", "azione": True}


c4, az4, pi4, ctrl4 = nuovo_ponte(up4, esito_con_emi)
c4._iniziativa()
ck("4a CASO 4 — Emi torna durante l'elaborazione: NESSUNA attività avviata",
   az4.avviate == [], str(az4.avviate))
ck("4b e la decisione NON viene registrata (era presa su un contesto superato)",
   ctrl4.registrate == [], str(ctrl4.registrate))

# --- caso 7: decide di non fare nulla ---
up5 = nuova_cartella()
c5, az5, pi5, ctrl5 = nuovo_ponte(
    up5, {"decisione": "tempo_libero", "attivita": "",
          "frase": "Prendo una pausa sul divano.", "azione": True})
c5._iniziativa()
ck("7a nessuna attività -> NESSUN episodio vuoto e nessun errore",
   az5.avviate == [] and c5._pianificatore_occupato is False
   and c5._iniziativa_in_corso is False, str(az5.avviate))
ck("7b la decisione resta registrata anche senza attività",
   len(ctrl5.registrate) == 1
   and ctrl5.registrate[0]["avviata"] is False, str(ctrl5.registrate))

# --- caso 8: Emi torna a attività gia' avviata -> porta chiusa ---
up6 = nuova_cartella()
c6, az6, pi6, ctrl6 = nuovo_ponte(
    up6, {"decisione": "tempo_libero", "attivita": "x", "frase": "y",
          "azione": True}, afk=True)
ck("5a CASO 5 — con Emi che scrive la porta unica resta chiusa",
   c6.richiedi_iniziativa() is False and c6._thread_pianificatore is None)
ck("5b l'interruzione della chat e' invariata (statico)",
   "if self._emi_attivo():" in Path(
       "isola_customtkinter.pyw").read_text(encoding="utf-8"))

# ============================================================
print("=== 4 — MOTORE: start_afk separato dalle richieste di Emi ===")
# ============================================================
up7 = nuova_cartella()
eng = IsolaActionEngine(uploads_dir=up7)
ev = eng.start_afk("Leggere il capitolo",
                   descrizione="Riprendo il capitolo da dove eravamo.",
                   condivisa=True)
ck("4d avvia un episodio AFK con UN solo passo",
   ev.ok and eng.episode.get("type") == "AFK"
   and len(eng.episode.get("plan") or []) == 1
   and eng.episode.get("requester") == "isola"
   and eng.episode.get("condivisa") is True, str(eng.episode and eng.episode.get("type")))
ck("4e l'obiettivo e la descrizione restano quelli decisi",
   eng.episode.get("goal") == "Leggere il capitolo"
   and "Riprendo il capitolo" in (eng.episode["plan"][0].get("display") or ""))
eng.episode["status"] = "IN_CORSO"
ev2 = eng.start_afk("Altro")
ck("4f validazione identica: episodio gia' attivo -> rifiutato",
   (not ev2.ok) and ev2.reason == "active_episode", ev2.reason)
eng._episode = None
ev3 = eng.start_afk("   ")
ck("4g validazione identica: obiettivo vuoto -> rifiutato",
   (not ev3.ok) and ev3.reason == "empty_goal", ev3.reason)
ck("4h percorsi di Emi invariati (firma e funzioni intatte)",
   all(f"def {f}(" in Path("isola_azioni.py").read_text(encoding="utf-8")
       for f in ("start_generated", "start_staged", "append_phase",
                 "_complete_episode")))
ck("4i pianificatore di Emi invariato (firma e funzioni intatte)",
   all(f"def {f}(" in Path("isola_pianificatore.py").read_text(encoding="utf-8")
       for f in ("plan_action", "plan_next_phase", "judge_reply")))

# ============================================================
print("=== 6 — MEMORIA: decisione registrata, cronologia pulita ===")
# ============================================================
import isola_controllore as IC  # noqa: E402
from isola_memoria import Memoria  # noqa: E402

tmp = Path(tempfile.mkdtemp())
m = Memoria(uploads_dir=tmp, nome_proiezione="p.txt")
m.apri()
ctrl_mem = IC.Controllore.__new__(IC.Controllore)
ctrl_mem.memoria = m
ctrl_mem.registra_decisione_afk(
    "tempo_libero", "Annaffiare le piante",
    "Vado ad annaffiare il giardino d'inverno.", avviata=True)
m.aggiungi(ts="2026-12-16 09:00:00", label="Utente",
           testo="andiamo al giardino dopo?", origine="chat", riga=None)
righe = m.messaggi()
ck("6a la decisione e' nella memoria breve SQLite",
   any("Decisione AFK" in str(r.get("testo") or "") for r in righe),
   str([r.get("origine") for r in righe]))
ck("6b origine DISTINTA dalle battute della chat",
   any(str(r.get("origine")) == IC.ORIGINE_AFK for r in righe)
   and any(str(r.get("origine")) == "chat" for r in righe))
ck("6c conserva decisione, attivita', frase e data/ora",
   all(x in " ".join(str(r.get("testo") or "") for r in righe)
       for x in ("Decisione AFK: tempo libero", "Annaffiare le piante",
                 "Vado ad annaffiare"))
   and any(str(r.get("ts") or "").startswith("2026") for r in righe))

# cronologia: la decisione NON entra come battuta
src_conv = Path("isola_conversazione.py").read_text(encoding="utf-8")
corpo_storia = src_conv.split("def storia(")[1].split("def ")[0]
ck("6d storia() esclude la decisione AFK (statico sul corpo della funzione)",
   '!= "decisione_afk"' in corpo_storia
   and '!= "azione"' in corpo_storia)
src_mem = Path("isola_memoria.py").read_text(encoding="utf-8")
corpo_prog = src_mem.split("def rigenera_proiezione")[1].split("def ")[0]
ck("6e la proiezione esclude la decisione AFK (statico)",
   '!= "decisione_afk"' in corpo_prog)
corpo_mess = src_mem.split("def messaggi(")[1].split("def ")[0]
ck("6f messaggi() invariato (nessun filtro nuovo li' dentro)",
   '!= "azione"' not in corpo_mess and '!= "decisione_afk"' not in corpo_mess)
m.rigenera_proiezione()
proiezione = Path(tmp / "p.txt").read_text(encoding="utf-8") if (
    tmp / "p.txt").exists() else ""
ck("6g la decisione non compare nella proiezione della chat",
   "Vado ad annaffiare" not in proiezione, proiezione[:120])

# contesto_assenza ricorda la decisione
class MemFake:
    def __init__(self):
        self.kwargs = {}

    def messaggi(self, **kw):
        self.kwargs = kw
        if kw.get("origine") == IC.ORIGINE_AFK:
            return [{"testo": "Decisione AFK: tempo libero\n"
                              "Attivita': Leggere\nIsola: Riprendo a leggere"}]
        return []


ctrl_as = IC.Controllore.__new__(IC.Controllore)
ctrl_as.memoria = MemFake()
ctrl_as.azioni = None
ctrl_as.cognizione = types.SimpleNamespace(uploads_dir=Path(tempfile.mkdtemp()))
# time.monotonic() e' il tempo di BOOT (vincolo noto dei test): qui la
# soglia viene azzerata solo per la chiamata, come in test_condivisa.
_soglia = IC.ATTESA_RIPRESA_S
try:
    IC.ATTESA_RIPRESA_S = 0
    blocco = ctrl_as.contesto_assenza(
        "2026-12-16 10:00:00", max(0.5, __import__("time").monotonic() - 600))
finally:
    IC.ATTESA_RIPRESA_S = _soglia
ck("6h contesto_assenza ricorda la DECISIONE al ritorno di Emi",
   "Isola ha deciso" in blocco and "Leggere" in blocco, blocco[:200])

# ============================================================
print("=== 7 — TAB AZIONI (statico) ===")
# ============================================================
src_qt = Path("isola_finestra_qt_modificato.py").read_text(encoding="utf-8")
corpo_tab = src_qt.split("def _aggiorna_azione")[1].split("\n    def ")[0]
ck("7a mostra decisione, attività, frase e stato",
   all(x in corpo_tab for x in
       ("DECISIONE AUTONOMA (AFK)", "Decisione", "Attività scelta", "Isola",
        "stato_afk")))
ck("7b sostituisce la decisione precedente: firma + svuota (nessun accumulo)",
   "_firma_azione = firma_afk" in corpo_tab and "_svuota(lay)" in corpo_tab
   and corpo_tab.index("_svuota(lay)") < corpo_tab.index("addStretch()"))
ck("7c le azioni di Emi mantengono la vista attuale: ramo AFK separato, "
   "entrata solo con episodio AFK o senza episodio, e chiuso con return",
   'if isinstance(afk, dict) and (episodio_afk or not episodio)' in corpo_tab
   and "requester" in corpo_tab and "piano" in corpo_tab
   and corpo_tab.split("firma_afk = (")[1].split("return")[0]
       .count("lay.addWidget") == 4)


# ============================================================
print("=== 8 — MEMORIA E STATO: MAI AVVITI PRIMA DEL MOTORE ===")
# ============================================================
# Controllore REALE con Memoria reale: qui si verifica il metodo,
# non il fake.
def controllore_reale(log=None):
    """Controllore REALE con Memoria reale; log = ordine delle chiamate."""
    ctrl = IC.Controllore.__new__(IC.Controllore)
    ctrl.memoria = Memoria(uploads_dir=Path(tempfile.mkdtemp()),
                           nome_proiezione="p.txt")
    ctrl.memoria.apri()
    if log is not None:
        originale = ctrl.registra_decisione_afk

        def wrapper(*a, **k):
            log.append("registra")
            return originale(*a, **k)

        ctrl.registra_decisione_afk = wrapper
    return ctrl


def testi_memoria(ctrl):
    return [str(r.get("testo") or "") for r in ctrl.memoria.messaggi()]


ESITO_OK = {"decisione": "tempo_libero", "attivita": "Leggere",
            "frase": "Prendo il libro.", "azione": True}

up8 = nuova_cartella()
c8, az8, pi8, _ = nuovo_ponte(up8, ESITO_OK, rifiuta=True)
ctrl8 = controllore_reale(az8.log)
c8._controllore = ctrl8
c8._iniziativa()
testi8 = testi_memoria(ctrl8)
ck("8a avvio RIFIUTATO dal motore: la decisione resta e si DICE che "
   "non e' partita",
   len(testi8) == 1 and "Avvio: non partita (active_episode)" in testi8[0],
   str(testi8)[:160])
ck("8b il TAB AZIONI indica l'attività non partita",
   isinstance(getattr(ctrl8, "afk", None), dict)
   and ctrl8.afk["stato"] == "attività non partita",
   str(getattr(ctrl8, "afk", None)))
ck("8c l'ordine e' MOTORE POI MEMORIA (mai anticipato)",
   az8.log == ["start_afk", "registra"], str(az8.log))
ck("8d l'attività rifiutata NON compare fra quelle avviate",
   az8.avviate == [], str(az8.avviate))

up9 = nuova_cartella()
c9, az9, pi9, _ = nouveau = nuovo_ponte(up9, ESITO_OK, rifiuta=False)
ctrl9 = controllore_reale(az9.log)
c9._controllore = ctrl9
c9._iniziativa()
testi9 = testi_memoria(ctrl9)
ck("8e avvio RIUSCITO: memoria 'Avvio: si' e stato 'attività avviata'",
   len(testi9) == 1 and "Avvio: si" in testi9[0]
   and ctrl9.afk["stato"] == "attività avviata"
   and az9.log == ["start_afk", "registra"],
   f"{az9.log} {testi9}")

up10 = nuova_cartella()
c10, az10, pi10, _ = nuovo_ponte(
    up10, {"decisione": "tempo_libero", "attivita": "",
           "frase": "Resto qui.", "azione": False})
ctrl10 = controllore_reale(az10.log)
c10._controllore = ctrl10
c10._iniziativa()
testi10 = testi_memoria(ctrl10)
ck("8f decisione senza attività: conservata con 'nessuna attivita'",
   len(testi10) == 1 and "Avvio: nessuna attivita" in testi10[0]
   and ctrl10.afk["stato"] == "nessuna attività"
   and az10.avviate == [], str(testi10))

up11 = nuova_cartella()
c11, az11, pi11, _ = nuovo_ponte(
    up11, {"azione": "true", "decisione": "tempo_libero",
           "attivita": "Leggere", "frase": "Vado."})
ctrl11 = controllore_reale(az11.log)
c11._controllore = ctrl11
c11._iniziativa()
ck("8g risposta malformata (azione = stringa): NESSUN avvio, NESSUNA "
   "registrazione",
   az11.avviate == [] and testi_memoria(ctrl11) == []
   and az11.log == [] and not hasattr(ctrl11, "afk"),
   f"{az11.log} {testi_memoria(ctrl11)}")

up12 = nuova_cartella()
c12, az12, pi12, _ = nuovo_ponte(
    up12, {"decisione": "sportivo", "attivita": "Corsa",
           "frase": "Vado a correre.", "azione": True})
ctrl12 = controllore_reale(az12.log)
c12._controllore = ctrl12
c12._iniziativa()
ck("8h decisione fuori campo: NESSUN avvio, NESSUNA registrazione",
   az12.avviate == [] and testi_memoria(ctrl12) == [],
   str(testi_memoria(ctrl12)))

up13 = nuova_cartella()
c13, az13, pi13, _ = nuovo_ponte(up13, None)
ctrl13 = controllore_reale(az13.log)
c13._controllore = ctrl13
c13._iniziativa()
ck("8i nessuna decisione utilizzabile: nessun avvio, nessuna registrazione",
   az13.avviate == [] and testi_memoria(ctrl13) == [])

# ============================================================
print("=== INVARIANZE ===")
# ============================================================
ck("4j versioni aggiornate",
   "Versione 0.13.1" in Path("isola_pianificatore.py").read_text(encoding="utf-8")
   and "version: 0.11.0" in Path("isola_azioni.py").read_text(encoding="utf-8")
   and "version: 1.5.1" in Path("isola_customtkinter.pyw").read_text(encoding="utf-8")
   and "version: 1.5.2" in Path("isola_controllore.py").read_text(encoding="utf-8")
   and "version: 0.5.2" in Path("isola_conversazione.py").read_text(encoding="utf-8")
   and "version: 0.2.5" in Path("isola_memoria.py").read_text(encoding="utf-8"))
ck("4k worker e priorita' intatti (isola_llm invariato)",
   "version: 0.1.3" in Path("isola_llm.py").read_text(encoding="utf-8")
   and "PRIORITA_CHAT = 0" in Path("isola_llm.py").read_text(encoding="utf-8"))
ck("4l nessun nuovo motore, archivio o thread (statico)",
   all(x not in Path("isola_pianificatore.py").read_text(encoding="utf-8")
       for x in ("import sklearn", "import numpy", "threading.Thread("))
   and all(x not in Path("isola_customtkinter.pyw").read_text(encoding="utf-8")
       for x in ("threading.Thread(target=self._afk", "classificatore")))
ck("4m moduli vietati invariati",
   "version: 0.7.2" in Path("isola_cognitive_engine.py").read_text(encoding="utf-8")
   and "version: 0.1.3" in Path("isola_llm.py").read_text(encoding="utf-8"))
ck("4n funzioni da preservare non eliminate",
   all(x in Path("isola_customtkinter.pyw").read_text(encoding="utf-8")
       for x in ("def richiedi_iniziativa", "def _attivita_condivisa",
                 "def _ultime_battute"))
   and all(x in Path("isola_controllore.py").read_text(encoding="utf-8")
       for x in ("def chiudi_attivita_condivisa" if False else
                 "def _chiudi_attivita_condivisa",
                 "def dichiara_conclusione", "def contesto_assenza")))
ck("4o archivi intatti",
   all(p.name.startswith("isola_") for p in
       (Path(__file__).resolve().parent.parent / "archivi").iterdir()))

import subprocess  # noqa: E402
py = subprocess.run(
    [sys.executable, "-m", "py_compile", "isola_pianificatore.py",
     "isola_azioni.py", "isola_customtkinter.pyw", "isola_controllore.py",
     "isola_conversazione.py", "isola_memoria.py",
     "isola_finestra_qt_modificato.py"],
    capture_output=True, text=True)
ck("4p py_compile dei 7 file toccati", py.returncode == 0, py.stderr[-200:])

print()
print(f"AUTONOMIA AFK — RISULTATO: {len(OK)} OK, {len(KO)} FAIL")
if KO:
    print("FALLITI:", KO)
    sys.exit(1)
