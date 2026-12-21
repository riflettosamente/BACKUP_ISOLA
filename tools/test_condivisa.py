"""Test ATTIVITA' CONDIVISA — docs/VERIFICA.md sez. 2 e 3, scenari 1-7.

Esecuzione:  python3 tools/test_condivisa.py
Nessun LM Studio, nessuna dipendenza esterna: le parti grafiche sono
stubate come nelle altre sei suite. Tutto gira su cartelle temporanee:
gli archivi .jsonl del backup non vengono letti ne' scritti.

Scenari previsti dalla proposta (sez. 3):
  1 lettura condivisa + assenza di Emi + prosecuzione coerente
  2 visione condivisa, nessuna iniziativa estranea
  3 partita a scacchi, nessuna mossa di Emi inventata
  4 attivita' che richiede entrambi, nessuna sostituzione arbitraria
  5 conclusione esplicita -> successiva ripresa dell'autonomia H24
  6 normale conversazione + assenza -> autonomia H24 invariata
  7 normale richiesta individuale di Emi -> NON condivisa
"""
import importlib.util
import inspect
import json
import os
import random
import subprocess
import sys
import tempfile
import time
import types
from importlib.machinery import SourceFileLoader
from pathlib import Path

ISOLA = Path(__file__).resolve().parent.parent / "isola"
ARCHIVI = Path(__file__).resolve().parent.parent / "archivi"
sys.path.insert(0, str(ISOLA))
os.chdir(ISOLA)

# ---- stub delle dipendenze grafiche/esterne (identici alle altre suite) ----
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

from isola_azioni import (  # noqa: E402
    CHIAVE_ATTIVITA_CONDIVISA,
    FILE_STATO_AZIONE,
    TERMINAL_STATUSES,
    EpisodeStatus,
    IsolaActionEngine,
    chiudi_attivita_condivisa,
    leggi_attivita_condivisa,
)
from isola_controllore import (  # noqa: E402
    Controllore,
    coerente_con_attivita_aperta,
    dichiara_conclusione,
    istruzione_proseguimento,
    riga_attivita_condivisa,
)
from isola_pianificatore import PLAN_SYSTEM_PROMPT, sanitize_plan  # noqa: E402

OK, KO = [], []


def ck(nome, cond, det=""):
    (OK if cond else KO).append(nome)
    print(("  OK   " if cond else "  FAIL ") + nome + ("" if not det else f"  [{det}]"))


def passi(n=3):
    return [{"testo": f"Apro il libro e leggo la pagina {i}.", "durata": 1,
             "intent": "guarda", "oggetto": "libro", "luogo": ""}
            for i in range(n)]


def piano(condivisa=None, obiettivo="Leggere il capitolo insieme"):
    p = {"azione": True, "obiettivo": obiettivo, "passi": passi(),
         "imprevisto": None, "conclusione": "Capitolo letto."}
    if condivisa is not None:
        p["condivisa"] = condivisa
    return p


def esegui(engine, max_giri=60):
    """Avanza l'episodio fino a uno stato terminale (nessun LLM)."""
    terminale = set(TERMINAL_STATUSES)
    for _ in range(max_giri):
        ep = engine.episode
        if not ep or ep.get("status") in terminale:
            break
        engine.advance()
    return engine.episode


def nuova_cartella():
    d = Path(tempfile.mkdtemp()) / "uploads"
    d.mkdir(parents=True, exist_ok=True)
    return d


def scrivi_residuo(uploads, obiettivo="Leggere il capitolo insieme"):
    percorso = uploads / FILE_STATO_AZIONE
    dati = {"room": "studio"}
    dati[CHIAVE_ATTIVITA_CONDIVISA] = {
        "obiettivo": obiettivo,
        "passi_fatti": ["Apro il libro."],
        "passi_rimanenti": [],
        "intent": ["guarda"],
        "inizio": "2026-12-16T10:00:00",
        "ultimo": "2026-12-16T10:05:00",
    }
    percorso.write_text(json.dumps(dati, ensure_ascii=False), encoding="utf-8")
    return percorso


# Snapshot degli archivi: devono essere IDENTICI alla fine.
ARCHIVI_PRIMA = {
    p.name: (p.stat().st_size, p.stat().st_mtime_ns)
    for p in sorted(ARCHIVI.glob("*")) if p.is_file()
}

# =====================================================================
print("=== 7 — PIANIFICATORE: campo condivisa (scenari 7 e 1) ===")
# =====================================================================
p_nudo = sanitize_plan({"azione": True, "obiettivo": "leggere", "passi": passi()})
ck("7 richiesta ordinaria -> condivisa false",
   p_nudo is not None and p_nudo.get("condivisa") is False)
p_si = sanitize_plan({**piano(), "condivisa": True})
ck("7 condivisa esplicita true -> conservata", p_si.get("condivisa") is True)
p_no = sanitize_plan({**piano(), "condivisa": False})
ck("7 condivisa esplicita false -> false", p_no.get("condivisa") is False)
p_rif = sanitize_plan({"azione": False, "rifiuto": "non_accettata",
                       "ragione": "principio", "categoria": "PRINCIPIO"})
ck("7 un rifiuto non porta condivisa", "condivisa" not in p_rif)
ck("7 regola nel prompt in-codice: solo INSIEME esplicito, altrimenti false",
   '"condivisa"' in PLAN_SYSTEM_PROMPT
   and "INSIEME" in PLAN_SYSTEM_PROMPT
   and "condivisa\": false" in PLAN_SYSTEM_PROMPT.replace("'", '"'))
src_p = Path("isola_pianificatore.py").read_text(encoding="utf-8")
ck("7 default false: nessuna classificazione automatica nel codice",
   'bool(raw.get("condivisa", False))' in src_p)
from isola_pianificatore import IsolaPlanner  # noqa: E402
ck("1 la firma di plan_action NON e' cambiata (nessun parametro nuovo)",
   [p for p in inspect.signature(IsolaPlanner.plan_action).parameters] == [
       "self", "message", "persona", "prior_refusal", "conversation",
       "positions", "origine", "posizione", "fase_progressiva"],
   str(inspect.signature(IsolaPlanner.plan_action)))

# =====================================================================
print("=== 1/2 — MOTORE: lo stato residuo sopravvive all'episodio ===")
# =====================================================================
up = nuova_cartella()
eng = IsolaActionEngine(uploads_dir=up, rng=random.Random(7))
ev = eng.start_generated(piano(condivisa=True), requester="emi",
                         richiesta="leggiamo il capitolo insieme")
ck("1 episodio condivisa copiato dal piano", ev.ok and eng.episode.get("condivisa") is True)
ep = esegui(eng)
ck("1 episodio arrivato a COMPLETATO",
   ep and ep.get("status") == EpisodeStatus.COMPLETED.value, str(ep and ep.get("status")))
residuo = leggi_attivita_condivisa(up)
ck("1 stato residuo scritto in isola_azione_stato.json", bool(residuo))
ck("1 residuo: obiettivo + passi fatti + intent + inizio/ultimo",
   set(residuo) == {"obiettivo", "passi_fatti", "passi_rimanenti",
                    "intent", "inizio", "ultimo"}
   and residuo.get("obiettivo") == "Leggere il capitolo insieme"
   and len(residuo.get("passi_fatti") or []) == 3
   and residuo.get("intent") == ["guarda"]
   and residuo.get("inizio") and residuo.get("ultimo"),
   str(sorted(residuo)))
ck("3 nessuna mossa o decisione attribuita a Emi nel residuo",
   all(k not in residuo for k in ("mosse_emi", "passi_emi", "decisioni_emi",
                                  "ha_fatto", "emozioni"))
   and all(isinstance(v, str) for v in (residuo.get("obiettivo"),
                                        residuo.get("inizio"),
                                        residuo.get("ultimo"))))
ck("1 la chiave resta aperta dopo il completamento (G2/G5)",
   json.loads((up / FILE_STATO_AZIONE).read_text(encoding="utf-8")
              ).get(CHIAVE_ATTIVITA_CONDIVISA) is not None)

up2 = nuova_cartella()
eng2 = IsolaActionEngine(uploads_dir=up2, rng=random.Random(7))
eng2.start_generated(piano(condivisa=False), requester="emi",
                     richiesta="controlla se il taccuino e' in tasca")
esegui(eng2)
ck("7 piano non condiviso -> NESSUNA chiave scritta",
   leggi_attivita_condivisa(up2) == {},
   str(list((up2).iterdir())))

up3 = nuova_cartella()
eng3 = IsolaActionEngine(uploads_dir=up3, rng=random.Random(7))
ev3 = eng3.start_staged("Leggere il capitolo insieme", requester="emi",
                        richiesta="leggiamo il capitolo insieme",
                        condivisa=True)
ck("1 start_staged copia condivisa (percorso progressivo di Emi)",
   ev3.ok and eng3.episode.get("condivisa") is True)
fase = piano()
fase["_finale"] = True
ev_fase = eng3.append_phase(fase)
ck("1 fase avviata", ev_fase.ok, ev_fase.display)
esegui(eng3)
ck("1 completamento progressivo scrive il residuo",
   bool(leggi_attivita_condivisa(up3)))

up4 = nuova_cartella()
eng4 = IsolaActionEngine(uploads_dir=up4, rng=random.Random(7))
eng4.start_staged("Leggere il capitolo insieme", requester="emi",
                  richiesta="leggiamo insieme")
ck("4 start_staged senza campo -> condivisa false",
   eng4.episode.get("condivisa") is False)
eng4.append_phase({**piano(condivisa=True), "_finale": True})
ck("4 append_phase accende la bandiera (difensivo)",
   eng4.episode.get("condivisa") is True)

up5 = nuova_cartella()
eng5 = IsolaActionEngine(uploads_dir=up5, rng=random.Random(7))
ev5 = eng5.start_staged("Spostare il bicchiere", "emi", "porta il bicchiere",
                        "soggiorno", "", "")
ck("4 firma vecchia di start_staged ancora valida (retrocompatibilita')",
   ev5.ok and eng5.episode.get("condivisa") is False, ev5.display)

# =====================================================================
print("=== 5 — CHIUSURA: solo per rimozione della chiave ===")
# =====================================================================
up6 = nuova_cartella()
percorso6 = scrivi_residuo(up6)
ck("5 la chiusura toglie SOLO la chiave, room resta",
   chiudi_attivita_condivisa(up6, "test") is True
   and leggi_attivita_condivisa(up6) == {}
   and json.loads(percorso6.read_text(encoding="utf-8")).get("room") == "studio")
ck("5 chiudere due volte -> False (nessuna scrittura inutile)",
   chiudi_attivita_condivisa(up6) is False)
ck("5 file assente -> {} (nessuna invenzione)",
   leggi_attivita_condivisa(Path(tempfile.mkdtemp()) / "mai_creato") == {})
corrotto = nuova_cartella()
(corrotto / FILE_STATO_AZIONE).write_text("{non e' json", encoding="utf-8")
ck("5 file corrotto -> {} e nessuna eccezione",
   leggi_attivita_condivisa(corrotto) == {})
ck("5 frasi di conclusione: solo formulazioni esplicite",
   dichiara_conclusione("abbiamo finito, possiamo chiuderla")
   and dichiara_conclusione("ci siamo: è finita")
   and not dichiara_conclusione("come stai?")
   and not dichiara_conclusione("siamo insieme a leggere")
   and not dichiara_conclusione(""))

# =====================================================================
print("=== 2/4 — H24: nessuna iniziativa estranea (scenari 2 e 4) ===")
# =====================================================================
loader = SourceFileLoader("isola_shell_condivisa", "isola_customtkinter.pyw")
spec = importlib.util.spec_from_loader(loader.name, loader)
shell = importlib.util.module_from_spec(spec)
sys.modules[loader.name] = shell
spec.loader.exec_module(shell)
CicloPonte = shell.CicloPonte


class Pian:
    def __init__(self):
        self.chiamate = 0
        self.decise = 0

    def plan_action(self, *a, **k):
        self.chiamate += 1
        return {"azione": False}

    def decidi_afk(self, **k):
        # NUOVO FLUSSO AFK: l'iniziativa autonoma non usa piu'
        # plan_action(origine="iniziativa").
        self.decise += 1
        return {"azione": False, "decisione": "tempo_libero",
                "attivita": "", "frase": ""}


class Cog:
    def __init__(self, uploads):
        self.uploads_dir = uploads
        self.chat_attiva = False


class Az:
    def __init__(self):
        self.episode = None
        self.avviati = []

    def current_view(self):
        return {"status": "NESSUNA_AZIONE"}

    def start_generated(self, plan, requester="emi", richiesta=""):
        self.avviati.append((requester, plan))
        return types.SimpleNamespace(ok=True, reason="", display="ok",
                                     episode_id="x")


def nuovo_ponte(uploads):
    az, pi, cog = Az(), Pian(), Cog(uploads)
    c = CicloPonte(None, az, pianificatore=pi, cognizione=cog,
                   mostra=lambda *a, **k: None)
    return c, az, pi, cog


up7 = nuova_cartella()
scrivi_residuo(up7)
c, az, pi, cog = nuovo_ponte(up7)
ck("2 con attivita' condivisa aperta la porta NON rifiuta piu': la valuta Gemma",
   c.richiedi_iniziativa() is True, f"thread={c._thread_pianificatore}")
if c._thread_pianificatore:
    c._thread_pianificatore.join(timeout=3)
ck("2b il residuo passa come contesto, mai come divieto (decidi_afk)",
   pi.decise >= 1 and pi.chiamate == 0, f"decise={pi.decise}")

up8 = nuova_cartella()
c8, az8, pi8, cog8 = nuovo_ponte(up8)
partita = c8.richiedi_iniziativa()
ck("5 senza attivita' aperta la porta unica riparte come prima",
   partita is True, f"ritorno={partita}")
if c8._thread_pianificatore:
    c8._thread_pianificatore.join(timeout=3)
ck("5 autonomia H24 ripresa: UNA decisiAFK, zero plan_action, nessun avvio",
   pi8.decise >= 1 and pi8.chiamate == 0 and az8.avviati == [],
   f"decise={pi8.decise} chiamate={pi8.chiamate}")

up9 = nuova_cartella()
scrivi_residuo(up9)
c9, az9, pi9, cog9 = nuovo_ponte(up9)
c9._iniziativa()
ck("4 nessuna sostituzione: _iniziativa non chiama nemmeno il Pianificatore",
   pi9.chiamate == 0 and az9.avviati == []
   and c9._pianificatore_occupato is False and c9._iniziativa_in_corso is False,
   f"chiamate={pi9.chiamate}")

# =====================================================================
print("=== 1/5/6 — CONTROLLORE: contesto, conclusione, assenza ===")
# =====================================================================
import isola_controllore as IC  # noqa: E402

IC.leggi_presenza = lambda d: types.SimpleNamespace(isola="", emi="",
                                                    consentita=False)
IC.prepara_ritorno = lambda *a, **k: ""


class Mem:
    def messaggi(self, *a, **k):
        return []

    def aggiungi(self, **k):
        return True


class Conv:
    fonte_azioni = None

    def storia(self):
        return []

    def rispondi(self, *a, **k):
        return "risposta"


class Cog2:
    def __init__(self, uploads):
        self.uploads_dir = uploads
        self.chat_attiva = False


class Az2:
    def __init__(self):
        self.episode = None
        self.staged = []

    def start_staged(self, *a, **k):
        self.staged.append(k)
        return types.SimpleNamespace(ok=True, episode_id="ep1", display="ok",
                                     reason="")

    def append_phase(self, plan):
        return types.SimpleNamespace(ok=True, episode_id="ep1", display="ok",
                                     reason="")


class Pian2:
    def __init__(self, esito):
        self.chiamate = []
        self.esito = esito

    def plan_action(self, message, **kw):
        self.chiamate.append((message, kw))
        return self.esito


def nuovo_controllore(uploads, esito):
    ctrl = Controllore(Cog2(uploads), Conv(), Mem(), azioni=Az2())
    ctrl.pianificatore = Pian2(esito)
    ctrl.segnala_attivita_chat = lambda *a, **k: None
    ctrl._segna_ponte = lambda t: None
    ctrl.chat_chiamate = []

    def _chat(*a, **k):
        ctrl.chat_chiamate.append((a, k))
        return {"eseguito": True, "risposta": "ok"}

    ctrl._chat = _chat
    ctrl._registra_turno = lambda *a, **k: None
    ctrl._mostra_risposta = lambda *a, **k: None
    return ctrl


def contesto_chat(ctrl):
    """Ultimo contesto_decisione passato a _chat (o stringa vuota)."""
    if not ctrl.chat_chiamate:
        return ""
    return str(ctrl.chat_chiamate[-1][1].get("contesto_decisione") or "")


up10 = nuova_cartella()
scrivi_residuo(up10)
ctrl = nuovo_controllore(up10, {"azione": True,
                                "obiettivo": "Leggere il capitolo insieme",
                                "condivisa": True, "passi": passi()})
ctrl._inoltra("continuiamo il capitolo insieme")
ck("1 il messaggio di Emi arriva al Pianificatore CON il contesto "
   "dell'attivita'",
   bool(ctrl.pianificatore.chiamate)
   and "ATTIVITA' CONDIVISA" in ctrl.pianificatore.chiamate[0][1].get(
       "conversation", "")
   and "Leggere il capitolo insieme" in ctrl.pianificatore.chiamate[0][1].get(
       "conversation", ""),
   str(ctrl.pianificatore.chiamate[:1]))
ck("1 la prosecuzione resta condivisa: la chiave non viene chiusa",
   bool(leggi_attivita_condivisa(up10)))
ck("1 la nuova fase parte con condivisa=True",
   bool(ctrl.azioni.staged)
   and ctrl.azioni.staged[-1].get("condivisa") is True,
   str(ctrl.azioni.staged))

# --- CASO 2: CAMBIO DI ATTIVITA' — non chiude, segna il passaggio ---
up11 = nuova_cartella()
scrivi_residuo(up11)
ctrl11 = nuovo_controllore(up11, {"azione": True,
                                  "obiettivo": "Sistemare la cucina",
                                  "condivisa": False, "passi": passi()})
ctrl11._inoltra("adesso sistema tu la cucina")
r11 = leggi_attivita_condivisa(up11)
ck("2 CAMBIO DI ATTIVITA': la nuova azione di Emi NON chiude l'attivita'",
   bool(r11), str(r11))
ck("2 il passaggio e' registrato CONSERVANDO il contesto precedente",
   r11.get("passaggio", {}).get("nuova") == "Sistemare la cucina"
   and r11.get("obiettivo") == "Leggere il capitolo insieme"
   and r11.get("passi_fatti") == ["Apro il libro."]
   and bool(r11.get("passaggio", {}).get("dal")),
   str(r11))
ck("2 in chat Isola viene avvertita che l'attivita' resta APERTA",
   "APERTA" in contesto_chat(ctrl11) and "non la chiude" in contesto_chat(ctrl11),
   contesto_chat(ctrl11)[:200])
ctrl11._inoltra("e adesso cosa facciamo?")
ck("2 al Pianificatore il passaggio e' detto esplicitamente (dal turno "
   "successivo: il passaggio si registra DOPO plan_action)",
   "ATTIVITA' DIVERSA" in (ctrl11.pianificatore.chiamate[-1][1].get(
       "conversation") or ""),
   (ctrl11.pianificatore.chiamate[-1][1].get("conversation") or "")[:200])
ck("2 H24 resta bloccata: la chiave non e' stata rimossa",
   bool(json.loads((up11 / FILE_STATO_AZIONE).read_text(
       encoding="utf-8")).get(CHIAVE_ATTIVITA_CONDIVISA)))

# --- CASO 1: PROSECUZIONE/AMPLIAMENTO — resta aperta, nessun passaggio ---
up16 = nuova_cartella()
scrivi_residuo(up16)
ctrl16 = nuovo_controllore(up16, {"azione": True,
                                  "obiettivo": "Leggere il capitolo insieme",
                                  "condivisa": True, "passi": passi()})
ctrl16._inoltra("continuiamo il capitolo, aggiungi il capitolo 7")
r16 = leggi_attivita_condivisa(up16)
ck("1 PROSECUZIONE: attivita' aperta e NESSUN passaggio registrato",
   bool(r16) and "passaggio" not in r16, str(r16))
ck("1 prosecuzione: nessun avvertimento di passaggio in chat",
   "ATTIVITA' DIVERSA" not in contesto_chat(ctrl16)
   and "non la chiude" not in contesto_chat(ctrl16),
   contesto_chat(ctrl16)[:200])
ck("1 prosecuzione: la fase nuova parte con condivisa=True",
   bool(ctrl16.azioni.staged)
   and ctrl16.azioni.staged[-1].get("condivisa") is True)

up12 = nuova_cartella()
scrivi_residuo(up12)
ctrl12 = nuovo_controllore(up12, {"azione": False})
ctrl12._inoltra("abbiamo finito, possiamo chiuderla")
ck("5 DICHIARAZIONE esplicita di Emi -> chiusura e H24 libera",
   leggi_attivita_condivisa(up12) == {},
   str(leggi_attivita_condivisa(up12)))

up13 = nuova_cartella()
scrivi_residuo(up13)
ctrl13 = nuovo_controllore(up13, {"azione": False})
ctrl13._inoltra("come stai oggi?")
ck("1 una chiacchiera non chiude l'attivita' condivisa",
   bool(leggi_attivita_condivisa(up13)))
riga13 = ctrl13.pianificatore.chiamate[0][1].get("conversation") or ""
ck("1 la chiacchiera riceve SOLO il residuo scritto: nessun passo inventato",
   "Leggere il capitolo insieme" in riga13
   and "capitolo 2" not in riga13 and "pagina 7" not in riga13,
   riga13[:120])

up14 = nuova_cartella()
ctrl14 = nuovo_controllore(up14, {"azione": False})
ctrl14._inoltra("come stai oggi?")
ck("6 senza chiave il turno e' identico a prima (nessun contesto condiviso)",
   "ATTIVITA' CONDIVISA" not in (ctrl14.pianificatore.chiamate[0][1].get(
       "conversation") or "")
   and leggi_attivita_condivisa(up14) == {})

ck("6 registro_azioni menziona l'attivita' aperta",
   "ATTIVITA' CONDIVISA CON EMI, APERTA" in ctrl.registro_azioni(),
   ctrl.registro_azioni()[:160])
ck("6 registro_azioni senza attivita' non la menziona",
   "ATTIVITA' CONDIVISA" not in ctrl14.registro_azioni())

def blocco_assenza(ctrl):
    """Finestra dell'assenza simulata.

    Vincolo noto (archivio, PARTE Z): time.monotonic() e' il tempo di
    BOOT, quindi su una macchina accesa da meno di ATTESA_RIPRESA_S
    secondi un valore "monotonic - 600" diventa negativo e
    contesto_assenza() torna "". Qui la soglia viene azzerata solo per
    la chiamata e la finestra passa con un valore positivo.
    """
    soglia = IC.ATTESA_RIPRESA_S
    try:
        IC.ATTESA_RIPRESA_S = 0
        return ctrl.contesto_assenza(
            time.strftime("%Y-%m-%d %H:%M:%S"),
            max(0.5, time.monotonic() - 600))
    finally:
        IC.ATTESA_RIPRESA_S = soglia


blocco = blocco_assenza(ctrl14)
ck("6 contesto_assenza senza attivita' -> vuoto (turno invariato)",
   blocco == "", repr(blocco[:60]))
up15 = nuova_cartella()
scrivi_residuo(up15)
ctrl15 = nuovo_controllore(up15, {"azione": False})
blocco15 = blocco_assenza(ctrl15)
ck("1 al ritorno di Emi il filo e' ritrovabile nel contesto dell'assenza",
   "ATTIVITA' CONDIVISA" in blocco15 and "Leggere il capitolo insieme" in blocco15,
   repr(blocco15[:160]))

riga = riga_attivita_condivisa(residuo)
ck("3 la riga di contesto non inventa passi o decisioni di Emi",
   "Leggere il capitolo insieme" in riga
   and "gia' fatti 3 passi" in riga
   and "inventare passi" in riga
   and "Emi ha" not in riga)
ck("3 residuo vuoto -> riga vuota (nessuna affermazione senza fonte)",
   riga_attivita_condivisa({}) == "" and riga_attivita_condivisa(None) == "")

# =====================================================================
print("=== P — CONTINUITA': PROSECUZIONE E AMPLIAMENTO (0.8.2) ===")
# =====================================================================
# Il modello riceve istruzione_proseguimento(): qui lo si rappresenta
# come un Pianificatore che la segue (condivisa=true) e come uno che la
# omette (condivisa=false) — nel secondo caso entra la rete di sicurezza.
up20 = nuova_cartella()
scrivi_residuo(up20, obiettivo="Leggere il capitolo")
ctrl20 = nuovo_controllore(up20, {"azione": True,
                                  "obiettivo": "Continuiamo a leggere il "
                                               "prossimo capitolo",
                                  "condivisa": True, "passi": passi()})
ctrl20._inoltra("continuiamo a leggere il prossimo capitolo")
r20 = leggi_attivita_condivisa(up20)
ck("P1 PROSECUZIONE senza la parola «insieme»: resta aperta, nessun passaggio",
   bool(r20) and "passaggio" not in r20
   and r20.get("obiettivo") == "Leggere il capitolo", str(r20))
ck("P1 al Pianificatore arriva l'istruzione di interpretare nel contesto",
   "SENZA ripetere la parola «insieme»" in (ctrl20.pianificatore.chiamate[-1][1].get(
       "conversation") or "")
   and "condivisa" in (ctrl20.pianificatore.chiamate[-1][1].get(
       "conversation") or ""),
   (ctrl20.pianificatore.chiamate[-1][1].get("conversation") or "")[-400:])
ck("P1 la fase nuova parte con condivisa=True",
   bool(ctrl20.azioni.staged) and ctrl20.azioni.staged[-1].get("condivisa") is True)
ck("P1 nessun avvertimento di passaggio in chat",
   "non la chiude" not in contesto_chat(ctrl20))

up21 = nuova_cartella()
scrivi_residuo(up21, obiettivo="Leggere il capitolo insieme")
ctrl21 = nuovo_controllore(up21, {"azione": True,
                                           "obiettivo": "Leggere il "
                                                        "capitolo 7",
                                           "condivisa": False,
                                           "passi": passi()})
ctrl21._inoltra("e poi il capitolo 7?")
r21 = leggi_attivita_condivisa(up21)
ck("P2 RETE DI SICUREZZA: prosecuzione coerente anche se il modello "
   "omette condivisa -> nessun passaggio, nessuna chiusura",
   bool(r21) and "passaggio" not in r21, str(r21))
ck("P2 e la fase viene comunque marcata condivisa=True",
   bool(ctrl21.azioni.staged) and ctrl21.azioni.staged[-1].get("condivisa") is True,
   str(ctrl21.azioni.staged))
ck("P2 la rete NON promuove un obiettivo estraneo",
   not coerente_con_attivita_aperta(
       {"obiettivo": "Leggere il capitolo insieme", "intent": ["guarda"]},
       "Sistemare la cucina")
   and coerente_con_attivita_aperta(
       {"obiettivo": "Leggere il capitolo insieme", "intent": ["guarda"]},
       "Continuiamo a leggere il prossimo capitolo")
   and coerente_con_attivita_aperta(
       {"obiettivo": "Giocare a scacchi", "intent": ["altro"]},
       "Rivediamo le mosse della partita a scacchi"))

up22 = nuova_cartella()
scrivi_residuo(up22, obiettivo="Leggere il capitolo insieme")
ctrl22 = nuovo_controllore(up22, {"azione": True,
                                  "obiettivo": "Ampliare: leggere il "
                                               "capitolo 7 e rivedere il "
                                               "capitolo 1",
                                  "condivisa": True, "passi": passi()})
ctrl22._inoltra("aggiungici anche il capitolo 7")
r22 = leggi_attivita_condivisa(up22)
ck("P3 AMPLIAMENTO: resta aperta, nessun passaggio, nessuna chiusura",
   bool(r22) and "passaggio" not in r22, str(r22))
ck("P3 la nuova fase e' condivisa (l'attivita' viene ampliata, non sostituita)",
   bool(ctrl22.azioni.staged) and ctrl22.azioni.staged[-1].get("condivisa") is True)

# =====================================================================
print("=== C — CAMBIO EFFETTIVO SENZA CHIUSURA AUTOMATICA ===")
# =====================================================================
up23 = nuova_cartella()
scrivi_residuo(up23, obiettivo="Guardare il film insieme")
ctrl23 = nuovo_controllore(up23, {"azione": True,
                                  "obiettivo": "Riordinare la soffitta",
                                  "condivisa": False, "passi": passi()})
ctrl23._inoltra("adesso riordina la soffitta")
r23 = leggi_attivita_condivisa(up23)
ck("C1 CAMBIO EFFETTIVO: il contesto precedente e' conservato per intero",
   bool(r23) and r23.get("obiettivo") == "Guardare il film insieme"
   and r23.get("passi_fatti") == ["Apro il libro."]
   and r23.get("passaggio", {}).get("nuova") == "Riordinare la soffitta",
   str(r23))
ck("C1 nessuna chiusura automatica: la chiave c'è ancora",
   json.loads((up23 / FILE_STATO_AZIONE).read_text(encoding="utf-8")
              ).get(CHIAVE_ATTIVITA_CONDIVISA) is not None)
c23, az23, pi23, cog23 = nuovo_ponte(up23)
ck("C1 il residuo NON blocca H24: la valuta Gemma (nuovo flusso AFK)",
   c23.richiedi_iniziativa() is True, f"thread={c23._thread_pianificatore}")
if c23._thread_pianificatore:
    c23._thread_pianificatore.join(timeout=3)
ck("C1 in chat Isola non da' per conclusa la vecchia attivita'",
   "APERTA" in contesto_chat(ctrl23) and "non la chiude" in contesto_chat(ctrl23))

# =====================================================================
print("=== D — CONCLUSIONE: ESPLICITA vs NEGAZIONI E DOMANDE ===")
# =====================================================================
da_non_chiudere = (
    "Non abbiamo finito",
    "Hai finito?",
    "Non credo che abbiamo finito",
    "Possiamo continuare?",
    "come stai oggi?",
    "siamo insieme a leggere",
    "non è ancora finita",
    "Abbiamo finito? no, aspetta",
    "Ci siamo quasi",
    "Abbiamo finito, poi continuiamo",
)
for frase in da_non_chiudere:
    ck(f"D1 NON chiude: «{frase}»", dichiara_conclusione(frase) is False)
da_chiudere = (
    "Abbiamo finito, possiamo chiuderla",
    "ci siamo: è finita",
    "basta così",
    "lascia perdere",
    "fine dell'attività",
    "non serve più",
    "Abbiamo chiuso il libro.",
    "L'abbiamo finita.",
)
for frase in da_chiudere:
    ck(f"D2 chiude: «{frase}»", dichiara_conclusione(frase) is True)

# =====================================================================
# =====================================================================
print("=== E — FRASI AMBIGUE: FALSI POSITIVI CORRETTI (0.8.3) ===")
# =====================================================================
ambigue_non_chiudono = (
    "ci siamo capiti",
    "ci siamo intesi",
    "ci siamo organizzati per domani",
    "ci siamo dentro",
    "abbiamo chiuso la finestra",
    "abbiamo chiuso la porta",
    "abbiamo chiuso il gas",
    "abbiamo finito il gelato",
    "abbiamo finito la cena",
    "la batteria è finita",
    "la pellicola è finita",
    "la benzina è finita",
    "è finita la batteria",
)
for frase in ambigue_non_chiudono:
    ck(f"E1 NON chiude: «{frase}»", dichiara_conclusione(frase) is False)
ambigue_chiudono = (
    "Ci siamo.",
    "Abbiamo chiuso il libro.",
    "la partita è finita",
    "è finita la lettura",
    "Tutto qui, è finita la serata.",
    "abbiamo chiuso tutto",
)
for frase in ambigue_chiudono:
    ck(f"E2 chiude: «{frase}»", dichiara_conclusione(frase) is True)

print("=== INVARIANZE ===")
# =====================================================================
verifiche = [
    ("isola_pianificatore.py", "Versione 0.13.1"),
    ("isola_azioni.py", "version: 0.11.0"),
    ("isola_controllore.py", "version: 1.5.2"),
    ("isola_customtkinter.pyw", "version: 1.5.1"),
]
for nome, atteso in verifiche:
    ck(f"versione {nome} = {atteso}",
       atteso in Path(nome).read_text(encoding="utf-8"))

py = subprocess.run(
    [sys.executable, "-m", "py_compile", *[n for n, _ in verifiche]],
    capture_output=True, text=True)
ck("py_compile dei 4 file toccati", py.returncode == 0, py.stderr[-200:])

ARCHIVI_DOPA = {
    p.name: (p.stat().st_size, p.stat().st_mtime_ns)
    for p in sorted(ARCHIVI.glob("*")) if p.is_file()
}
ck("archivi .jsonl intatti (mtime + dimensione)", ARCHIVI_PRIMA == ARCHIVI_DOPA)
ck("nessun file nuovo in uploads tranne isola_azione_stato.json",
   all(p.name == FILE_STATO_AZIONE for p in up.iterdir()))
ck("nessun archivio nuovo creato dal test",
   not (Path(tempfile.mkdtemp()) / FILE_STATO_AZIONE).exists()
   and sorted(p.name for p in ARCHIVI.iterdir()) == sorted(ARCHIVI_PRIMA))

src_a = Path("isola_azioni.py").read_text(encoding="utf-8")
ck("nessun sistema nuovo: nessuna tabella, nessun worker, nessun archivio",
   all(x not in src_a for x in ("CREATE TABLE", "Thread(", "threading.Thread",
                                "isola_attivita", "condivisa.json")))
ck("la chiusura e' solo per rimozione della chiave (nessuno stato alternativo)",
   "del dati[CHIAVE_ATTIVITA_CONDIVISA]" in src_a)

print()
print(f"ATTIVITA' CONDIVISA — RISULTATO: {len(OK)} OK, {len(KO)} FAIL")
if KO:
    print("FALLITI:", KO)
sys.exit(1 if KO else 0)
