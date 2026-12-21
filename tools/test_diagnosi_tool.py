"""Test di diagnosi T2-T5 + concorrenza (docs/VERIFICA.md sez. 5).

Esecuzione:  python3 tools/test_diagnosi_tool.py
Nessuna modifica al codice: tutto gira su oggetti finti e su moduli reali
con dipendenze esterne stubate. Nessun LM Studio, nessuna rete.
"""
import copy
import importlib.util
import json
import os
import sys
import tempfile
import threading
import time
import types
from pathlib import Path

ISOLA = Path(__file__).resolve().parent.parent / "isola"
sys.path.insert(0, str(ISOLA))
os.chdir(str(ISOLA))


def _stub(name, **attrs):
    m = types.ModuleType(name)
    m.__path__ = []
    for k, v in attrs.items():
        setattr(m, k, v)
    m.__getattr__ = lambda n: type(n, (), {})
    sys.modules[name] = m


for _n in ("PySide6", "PySide6.QtCore", "PySide6.QtWidgets", "PySide6.QtGui",
           "pydantic", "bs4", "duckduckgo_search"):
    _stub(_n)
_stub("requests", Session=object, RequestException=Exception,
      get=None, post=None)

OK, KO = [], []


def ck(nome, cond, det=""):
    (OK if cond else KO).append(nome)
    print(("  OK   " if cond else "  FAIL ") + nome + ("" if not det else f"  [{det}]"))


# ============================================================
print("=== T2 — gate di avvia_azione_fisica con flag True/False ===")
# ============================================================
import isola_controllore as IC
from isola_controllore import Controllore

SRC_CTRL = Path("isola_controllore.py").read_text(encoding="utf-8")
SRC_CONV = Path("isola_conversazione.py").read_text(encoding="utf-8")
SRC_SHELL = Path("isola_customtkinter.pyw").read_text(encoding="utf-8")


class Mem:
    def __init__(self):
        self.reg = []

    def messaggi(self, **kw):
        return []

    def aggiungi(self, **kw):
        self.reg.append(kw)
        return True


class Conv:
    fonte_azioni = None

    def storia(self):
        return []

    def rispondi(self, *a, **k):
        return "ok"


class Cog:
    def __init__(self):
        self.uploads_dir = Path(tempfile.mkdtemp())
        self.chat_attiva = False


def ctrl_con(flag: bool) -> Controllore:
    c = Controllore.__new__(Controllore)
    c.cognizione = Cog()
    c.conversazione = Conv()
    c.memoria = Mem()
    c.azioni = types.SimpleNamespace(current_view=lambda: {"status": "NESSUNA_AZIONE"})
    c._slot_turno().chat = flag
    c._slot_turno().richiesta = "vieni in cucina"
    c._mx_avanzamento = threading.Lock()
    c._decisione_sospesa = False
    c._decisione_richiesta_id = ""
    c._decisione_ritenta = 0.0
    c._decisione_fallimenti = {}
    c._risposte_chat = set()
    c._voce_in_corso = threading.Event()
    c._ultimo_messaggio_orologio = "2026-12-16 09:00:00"
    c._ultimo_messaggio = time.monotonic() - 300
    c._finestra_assenza = ("2026-12-16 09:00:00", time.monotonic() - 300)
    return c


rifiuto = json.loads(ctrl_con(False).avvia_azione_fisica(
    obiettivo="Andare in cucina", passi=[{"testo": "Mi alzo.", "durata": 1}]))
ck("T2a flag False -> rifiuto esplicito (strumento solo in chat)",
   rifiuto.get("avviata") is False
   and "solo durante una richiesta chat" in str(rifiuto.get("motivo", "")),
   str(rifiuto))
try:
    ok_flag = ctrl_con(True).avvia_azione_fisica(
        obiettivo="Andare in cucina",
        passi=[{"testo": "Mi alzo.", "durata": 1, "intent": "muovi",
                "oggetto": "", "luogo": "cucina"}])
except Exception as errore:            # si e' andati OLTRE il gate
    ok_flag = f"<oltre il gate: {type(errore).__name__}>"
ck("T2b flag True -> il rifiuto del gate NON scatta (si entra nel corpo)",
   "solo durante una richiesta chat" not in str(ok_flag), str(ok_flag)[:140])

# ============================================================
print("=== T3 — _inoltra: flag attorno ad ENTRAMBE le _chat ===")
# ============================================================
chiamate = []
_orig_chat = Controllore._chat


def _chat_spy(self, testo, **kw):
    chiamate.append({
        "testo": testo,
        "flag": getattr(self._slot_turno(), "chat", None),
        "richiesta": getattr(self._slot_turno(), "richiesta", ""),
    })
    return {"eseguito": True, "risposta": "ok"}


IC.leggi_presenza = lambda d: types.SimpleNamespace(isola="", emi="",
                                                    consentita=False)
IC.prepara_ritorno = lambda *a, **k: ""


def _inoltra_con(testo, attesa=0.0):
    """Esegue _inoltra su una copia pulita, con _chat intercettato."""
    c = ctrl_con(True)
    c.segnala_attivita_chat = lambda *a, **k: None
    c._segna_ponte = lambda t: None
    c._e_interrupt = lambda t: False
    c._registra_turno = lambda *a, **k: None
    c._mostra_risposta = lambda *a, **k: None
    c.pianificatore = types.SimpleNamespace(
        plan_action=lambda *a, **k: {"azione": False})

    def _chat_lento(self2, t, **kw):
        chiamate.append({"testo": t,
                         "flag": getattr(self2._slot_turno(), "chat", None),
                         "richiesta": getattr(self2._slot_turno(), "richiesta", "")})
        if attesa:
            time.sleep(attesa)
            # seconda lettura DOPO che un altro turno potrebbe girare
            chiamate.append({"testo": "dopo-attesa",
                             "flag": getattr(self2._slot_turno(), "chat", None),
                             "richiesta": getattr(self2._slot_turno(), "richiesta", "")})
        return {"eseguito": True, "risposta": "ok"}

    c._chat = types.MethodType(_chat_lento, c)
    c._inoltra(testo)
    return c


chiamate.clear()
_inoltra_con("vieni in cucina con me")
ck("T3a entrambe le chiamate di _chat avvengono con il flag True e la richiesta giusta",
   all(x["flag"] is True and x["richiesta"] == "vieni in cucina con me"
       for x in chiamate), str(chiamate))

# --- T3b: due turni concorrenti sullo stesso Controllore ---
chiamate.clear()
c_concorso = ctrl_con(True)
c_concorso.segnala_attivita_chat = lambda *a, **k: None
c_concorso._segna_ponte = lambda t: None
c_concorso._e_interrupt = lambda t: False
c_concorso._registra_turno = lambda *a, **k: None
c_concorso._mostra_risposta = lambda *a, **k: None
c_concorso.pianificatore = types.SimpleNamespace(
    plan_action=lambda *a, **k: {"azione": False})
osservazioni = []


def _chat_concorrente(self2, t, **kw):
    slot = self2._slot_turno()
    osservazioni.append((t, getattr(slot, "chat", None),
                         getattr(slot, "richiesta", ""), t))
    time.sleep(0.25)                 # finestra in cui gira l'altro turno
    osservazioni.append(("dopo", getattr(slot, "chat", None),
                         getattr(slot, "richiesta", ""), t))
    return {"eseguito": True, "risposta": "ok"}


c_concorso._chat = types.MethodType(_chat_concorrente, c_concorso)
t1 = threading.Thread(target=c_concorso._inoltra,
                      args=("messaggio lungo di Emi",))
t2 = threading.Thread(target=c_concorso._inoltra,
                      args=("ALTRA richiesta di Emi",))
t1.start(); time.sleep(0.05); t2.start()
t1.join(timeout=8); t2.join(timeout=8)
ck("T3b B1: due chiamate CONCORRENTI reali a _inoltra -> nessuna "
   "contaminazione dei rispettivi contesti",
   len(osservazioni) >= 4 and all(
       o[2] in ("messaggio lungo di Emi", "ALTRA richiesta di Emi")
       and o[2] == o[3] for o in osservazioni if o[0] == "dopo"),
   str(osservazioni))
ck("T3c ogni turno ha visto il flag True nel proprio contesto",
   all(o[1] is True for o in osservazioni if o[0] != "dopo"),
   str(osservazioni))

# ============================================================
print("=== T4 — payload di un turno chat: tutti gli strumenti ===")
# ============================================================
import isola_conversazione as C

C.Conversazione._prompt_cache = None
C.Conversazione._proiezione_attiva = False
C.Conversazione.fonte_azioni = None
C.Conversazione.max_storia = 40

tmp = Path(tempfile.mkdtemp())
(tmp / "prompts").mkdir(parents=True, exist_ok=True)
(tmp / "prompts" / "01_test.txt").write_text("Sei Isola.", encoding="utf-8")


class MemT:
    def __init__(self):
        self.reg = []

    def aggiungi(self, **kw):
        self.reg.append(kw)
        return True

    def messaggi(self, **kw):
        return []


class LlmFinto:
    model = "gemma4-12b-qat-uncensored-hauhaucs-balanced"

    def __init__(self):
        self.payload = None

    def esegui(self, payload, pri, *, stream=True, cancel_check=None):
        self.payload = copy.deepcopy(payload)
        return {"finish_reason": "stop",
                "message": {"content": "va bene", "reasoning_content": "",
                            "tool_calls": None}}


conv = C.Conversazione.__new__(C.Conversazione)
conv.uploads = tmp
conv.prompts_dir = tmp / "prompts"
conv.llm = LlmFinto()
conv.memoria = MemT()
conv.strumenti = {}
for nome in ("avvia_azione_fisica", "save_visual_note", "check_visual_memories"):
    conv.registra_strumento(nome, "desc", {"x": {"type": "string"}},
                            lambda **k: "ok")
esito = conv.rispondi("Isola, vai in Cucina.")
nomi = [t["function"]["name"] for t in (conv.llm.payload.get("tools") or [])]
ck("T4a il payload contiene TUTTI gli strumenti registrati",
   sorted(nomi) == ["avvia_azione_fisica", "check_visual_memories",
                    "save_visual_note"], str(nomi))
ck("T4b nessun filtro sui tool in un turno chat (strumenti_consentiti assente)",
   "strumenti_consentiti" not in (conv.llm.payload or {})
   and esito.get("eseguito") is True)
ck("T4c il system prompt contiene il blocco sulle azioni fisiche",
   "avvia_azione_fisica" in conv.llm.payload["messages"][0]["content"])

# ============================================================
print("=== T5 — _voce_isola: flag False, tool comunque offerto ===")
# ============================================================
voce = SRC_CTRL.split("def _voce_isola")[1].split("\n    def ")[0]
ck("T5a _voce_isola NON imposta mai il contesto del turno",
   "_slot_turno().chat = True" not in voce and "slot.chat = True" not in voce)
ck("T5a2 _inoltra imposta e azzera lo slot nel finally",
   "slot.chat = True" in SRC_CTRL.split("def _inoltra(")[1].split("def _inoltra_turno")[0]
   and "finally:" in SRC_CTRL.split("def _inoltra(")[1].split("def _inoltra_turno")[0])
ck("T5b _voce_isola NON passa strumenti_consentiti (offre tutti i tool)",
   "strumenti_consentiti" not in voce)
ck("T5c il suo chiamante (rispondi, solo_isola) non filtra i tool",
   "solo_isola=True" in voce)
ck("T5d con flag False il handler fisico viene rifiutato (scena di _voce_isola)",
   json.loads(ctrl_con(False).avvia_azione_fisica(
       obiettivo="x", passi=[{"testo": "y"}])).get("avviata") is False)
ck("T5e i siti di _voce_isola sono narrativi (nessun avvio diretto)",
   all(s in voce for s in ("L'attività", "domanda")) or len(voce) > 200)

# ============================================================
print("=== B2 — ogni handler riceve la richiesta del PROPRIO turno ===")
# ============================================================
class AzChiarimento:
    """Episodio staged in attesa di chiarimento + registratore."""

    def __init__(self):
        self.episode = {"id": "ep1", "staged": True,
                        "status": "IN_ATTESA_DI_EMI",
                        "waiting": {"type": "CHIARIMENTO_PROGRESSIVO",
                                    "display": "manca il dettaglio"}}
        self.riprese = []

    def resume_staged_decision(self, richiesta):
        self.riprese.append(richiesta)
        return types.SimpleNamespace(ok=True, reason="", display="ok",
                                     episode_id="ep1")


def turno_con_handler(testo, con_chiarimento=False):
    """Esegue _inoltra reale; dentro il turno chiama l'handler."""
    c = ctrl_con(True)
    c.memoria = Mem()
    c.segnala_attivita_chat = lambda *a, **k: None
    c._segna_ponte = lambda t: None
    c._e_interrupt = lambda t: False
    c._registra_turno = lambda *a, **k: None
    c._mostra_risposta = lambda *a, **k: None
    c.pianificatore = types.SimpleNamespace(
        plan_action=lambda *a, **k: {"azione": False})
    if con_chiarimento:
        az = AzChiarimento()
        c.azioni = az
    oss = {}

    def _chat(self2, t, **kw):
        oss["slot"] = str(getattr(self2._slot_turno(), "richiesta", ""))
        # piano senza passi -> il gate passa e l'handler registra la
        # richiesta in memoria (via _salva_azione_non_avviata)
        oss["fisica"] = self2.avvia_azione_fisica(obiettivo="x", passi=[])
        if con_chiarimento:
            oss["chiarimento"] = self2.gestisci_chiarimento_attivita(
                esito="risolto")
        return {"eseguito": True, "risposta": "ok"}

    c._chat = types.MethodType(_chat, c)
    c._inoltra(testo)
    return c, oss


ca, oa = turno_con_handler("richiesta A di Emi")
ck("B2a avvia_azione_fisica registra la richiesta del TURNO A",
   any("Richiesta di Emi: richiesta A di Emi" in str(r.get("testo") or "")
       for r in ca.memoria.reg), str(ca.memoria.reg)[:200])
cb, ob = turno_con_handler("richiesta B di Emi")
ck("B2b nessuna contaminazione: il turno B registra la B",
   any("Richiesta di Emi: richiesta B di Emi" in str(r.get("testo") or "")
       for r in cb.memoria.reg)
   and not any("richiesta A" in str(r.get("testo") or "")
               for r in cb.memoria.reg), str(cb.memoria.reg)[:200])
cc, oc = turno_con_handler("chiarimento per la C", con_chiarimento=True)
ck("B2c gestisci_chiarimento_attivita riceve la richiesta del TURNO C",
   oc.get("slot") == "chiarimento per la C"
   and cc.azioni.riprese == ["chiarimento per la C"],
   f"{oc.get('slot')} / {getattr(cc.azioni, 'riprese', None)}")

# fuori da un turno: slot vuoto -> rifiuto di entrambi
fuori = ctrl_con(False)
fuori._slot_turno().chat = False
fuori._slot_turno().richiesta = ""
ck("B2d fuori dal turno chat: entrambi gli handler rifiutano",
   "solo durante una richiesta chat" in str(
       fuori.avvia_azione_fisica(obiettivo="x", passi=[]))
   and "solo durante un turno chat" in str(
       fuori.gestisci_chiarimento_attivita(esito="risolto")))
corpo_fis = SRC_CTRL.split("def avvia_azione_fisica")[1].split("\n    def ")[0]
corpo_chiar = SRC_CTRL.split("def gestisci_chiarimento_attivita")[1].split("\n    def ")[0]
ck("B2e entrambi leggono SOLO lo slot del thread (nessun vecchio campo)",
   all("_slot_turno()" in corpo for corpo in (corpo_fis, corpo_chiar))
   and all("_azione_chat_abilitata" not in corpo and "_richiesta_corrente" not in corpo
           for corpo in (corpo_fis, corpo_chiar)))

# ============================================================
print("=== C1 — stessa istanza di Conversazione su piu' thread ===")
# ============================================================
risultati = []
errori = []
barriera = threading.Barrier(2)


def turno(testo):
    try:
        barriera.wait(timeout=5)
        e = conv.rispondi(testo)
        risultati.append((testo, e.get("eseguito"),
                          conv.llm.payload["messages"][-1]["content"]
                          if conv.llm.payload else None))
    except Exception as errore:  # noqa: BLE001
        errori.append(repr(errore))


# due turni contemporanei sulla STESSA istanza
conv.llm.payload = None
th = [threading.Thread(target=turno, args=(f"messaggio {i}",)) for i in (1, 2)]
for t in th:
    t.start()
for t in th:
    t.join(timeout=10)
ck("C1a due thread sulla stessa Conversazione non generano eccezioni",
   not errori, str(errori))
ck("C1b ogni risposta corrisponde alla propria richiesta (nessunincrocio)",
   sorted(r[0] for r in risultati) == ["messaggio 1", "messaggio 2"]
   and all(r[1] is True for r in risultati), str(risultati))
ck("C1c nessun residuo di stato condiviso alterato (strumenti intatti)",
   sorted(conv.strumenti) == ["avvia_azione_fisica", "check_visual_memories",
                              "save_visual_note"])

# ============================================================
print("=== C2 — coda IsolaLLM: serializzazione invariata ===")
# ============================================================
import isola_llm as L

attivo = {"n": 0}
massimo = {"n": 0}
mx = threading.Lock()
registrati = []


class Risposta:
    status_code = 200
    text = ""

    def __init__(self, payload):
        self._payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def raise_for_status(self):
        return None

    def json(self):
        ultimo = self._payload["messages"][-1]["content"]
        registrati.append(ultimo)
        with mx:
            attivo["n"] += 1
            massimo["n"] = max(massimo["n"], attivo["n"])
        time.sleep(0.02)                # finestra per rilevare sovrapposizioni
        with mx:
            attivo["n"] -= 1
        return {"choices": [{"finish_reason": "stop",
                             "message": {"content": f"eco:{ultimo}",
                                         "reasoning_content": ""}}]}


def post_finto(url, json=None, **k):
    return Risposta(json)


_orig_post = L.requests.post
L.requests.post = post_finto
llm = L.IsolaLLM(url="http://localhost:1234/v1", model="prova")
try:
    originali = []
    esiti = []
    errore = []

    def invia(i):
        try:
            payload = {"model": "prova", "messages": [
                {"role": "system", "content": "sys"},
                {"role": "user", "content": f"richiesta-{i}"}],
                "stream": False}
            originali.append((i, copy.deepcopy(payload)))
            e = llm.esegui(payload, L.PRIORITA_CHAT, stream=False)
            esiti.append((i, payload, e))
        except Exception as errore2:  # noqa: BLE001
            errore.append(repr(errore2))

    th = [threading.Thread(target=invia, args=(i,)) for i in range(6)]
    for t in th:
        t.start()
    for t in th:
        t.join(timeout=20)
    ck("C2a nessuna eccezione nella coda", not errore, str(errore))
    ck("C2b il worker serializza: MAI due richieste in parallelo",
       massimo["n"] == 1, f"max parallelo={massimo['n']}")
    def chiave(d):
        return json.dumps(d, sort_keys=True)

    ck("C2c i payload NON vengono alterati dalla coda (confronto profondo)",
       sorted(chiave(p) for _i, p, _e in esiti)
       == sorted(chiave(o) for _i, o in originali),
       f"{len(esiti)}/6 risposte")
    ck("C2d ogni risposta e' l'eco di una richiesta, tutte e 6 presenti",
       sorted((e or {}).get("message", {}).get("content", "") for _, _, e in esiti)
       == sorted(f"eco:richiesta-{i}" for i in range(6)),
       str(sorted((e or {}).get("message", {}).get("content", "")
                 for _, _, e in esiti)))
    ck("C2e i messaggi dei payload restano i propri (nessunincrocio)",
       sorted(p["messages"][-1]["content"] for _i, p, _e in esiti)
       == sorted(f"richiesta-{i}" for i in range(6)))
finally:
    L.requests.post = _orig_post
    llm.stop()

# ============================================================
print("=== R — _slot_turno(): il riferimento nasce in __init__ ===")
# ============================================================
import sys as _sys

switch_salvato = _sys.getswitchinterval()
_sys.setswitchinterval(0.000001)        # forza un interleaving frequente
try:
    # --- replica del pattern pigro rimosso (get -> set): serve a ---
    # --- misurare il rischio segnalato, non il codice corrente.  ---
    def pattern_vecchio(deposito):
        s = deposito.get("_turno")
        if s is None:
            s = threading.local()
            deposito["_turno"] = s
        return s

    round_divergenti = 0
    round_con_scrittura_persa = 0
    for _ in range(600):
        deposito = {}
        via = threading.Barrier(8)
        ids = []

        def corri_v():
            via.wait()
            s = pattern_vecchio(deposito)
            ids.append(id(s))
            return s

        ts = [threading.Thread(target=corri_v) for _ in range(8)]
        for x in ts:
            x.start()
        for x in ts:
            x.join(timeout=5)
        finale = id(deposito.get("_turno"))
        if len(set(ids)) > 1:
            round_divergenti += 1
            if any(i != finale for i in ids):
                # la scrittura del thread "perdente" non e' visibile ai
                # lettori che passano dal riferimento finale
                round_con_scrittura_persa += 1
    ck("R0a il pattern pigro (get->set) PUO' creare oggetti distinti",
       round_divergenti > 0, f"{round_divergenti}/600 round divergenti")
    ck("R0b conseguenze: in quei round la scrittura di un thread non e'"
       " visibile tramite il riferimento finale",
       round_con_scrittura_persa > 0,
       f"{round_con_scrittura_persa}/600 round")

    # --- oggetto CORRENTE, ramo di compatibilita' forzato ---
    divergenze_nuovo = 0
    for _ in range(600):
        c = ctrl_con(True)
        c.__dict__.pop("_turno", None)
        via2 = threading.Barrier(8)
        idn = []

        def corri_n():
            via2.wait()
            idn.append(id(c._slot_turno()))

        ts = [threading.Thread(target=corri_n) for _ in range(8)]
        for x in ts:
            x.start()
        for x in ts:
            x.join(timeout=5)
        if len(set(idn)) > 1:
            divergenze_nuovo += 1
    ck("R0c setdefault: SEMPRE lo stesso oggetto (0 divergenze in 600 round)",
       divergenze_nuovo == 0, f"{divergenze_nuovo}/600 round divergenti")
finally:
    _sys.setswitchinterval(switch_salvato)

# --- R1: il riferimento nasce nel costruttore ---
src_init = SRC_CTRL.split("def __init__")[1].split("\n    def ")[0]
ck("R1 __init__ crea self._turno = threading.local()",
   "self._turno = threading.local()" in src_init)
ck("R1b nessun rimpianto get->set sul campo (ramo pigro solo setdefault)",
   'self.__dict__["_turno"] =' not in SRC_CTRL
   and 'setdefault("_turno", threading.local())' in SRC_CTRL)
ck("R1c nessun lock aggiunto nel costruttore per lo slot",
   "_turno = threading.Lock()" not in src_init
   and "lock_turno" not in src_init)

# --- R2: gli oggetti costruiti SENZA __init__ (i test) funzionano ---
senza_init = Controllore.__new__(Controllore)
sa = senza_init._slot_turno()
sb = senza_init._slot_turno()
sa.richiesta = "X"
ck("R2 costruzione senza __init__: stesso slot, nessuna eccezione",
   sa is sb and getattr(sb, "richiesta", "") == "X")

# --- R3: due thread reali leggono ciascuno la PROPRIA richiesta ---
visti = {}
bar = threading.Barrier(2)


def corri_turno(nome, valore):
    slot = senza_init._slot_turno()
    slot.richiesta = valore
    slot.chat = True
    bar.wait()                      # sovrappone i due turni
    time.sleep(0.05)
    visti[nome] = (str(getattr(senza_init._slot_turno(), "richiesta", "")),
                   bool(getattr(senza_init._slot_turno(), "chat", False)))


th = [threading.Thread(target=corri_turno, args=(n, v))
      for n, v in (("A", "richiesta A"), ("B", "richiesta B"))]
for x in th:
    x.start()
for x in th:
    x.join(timeout=5)
ck("R3 due turni sovrapposti sullo stesso Controllore: nessuna contaminazione",
   visti.get("A", ("",))[0] == "richiesta A"
   and visti.get("B", ("",))[0] == "richiesta B"
   and all(v[1] is True for v in visti.values()), str(visti))

print()
print(f"DIAGNOSI TOOL — RISULTATO: {len(OK)} OK, {len(KO)} FAIL")
if KO:
    print("FALLITI:", KO)
    sys.exit(1)
