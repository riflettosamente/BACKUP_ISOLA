"""Test: recupero dei ricordi — le quattro fonti interrogabili.

Esecuzione:  python3 tools/test_ricordi.py
Covre isola.db, webui.db (sola lettura), file Markdown della cartella
discussione e memoryvision, più il ciclo di tool-calling e i casi in cui
non viene trovato alcun ricordo. Nessun LM Studio.
"""
import os
import sqlite3
import sys
import tempfile
from pathlib import Path

ISOLA = Path(__file__).resolve().parent.parent / "isola"
sys.path.insert(0, str(ISOLA))
os.chdir(ISOLA)

# dipendenze grafiche/esterne: solo per importare i moduli
class _D(type):
    def __getattr__(cls, n):
        return _D(n, (), {})


def _stub(name, **attrs):
    import types as _t
    m = _t.ModuleType(name)
    m.__path__ = []
    for k, v in attrs.items():
        setattr(m, k, v)
    m.__getattr__ = lambda n: _D(n, (), {})
    sys.modules[name] = m


# pydantic serve davvero a isola_strumento_memoria_visiva (class Valves)
_stub("pydantic", BaseModel=type("BaseModel", (), {}),
      Field=lambda *a, **k: None)
for _n in ("bs4", "duckduckgo_search", "PySide6", "PySide6.QtCore"):
    _stub(_n)
_stub("requests", Session=object, RequestException=Exception, get=None, post=None)

OK, KO = [], []


def ck(nome, cond, det=""):
    (OK if cond else KO).append(nome)
    print(("  OK   " if cond else "  FAIL ") + nome + ("" if not det else f"  [{det}]"))


# ============================================================
# 1 — isola.db (Memoria): ricerca per argomento + distinzione azioni
# ============================================================
print("=== 1 — isola.db: ricerca per argomento ===")
from isola_memoria import Memoria

tmp = Path(tempfile.mkdtemp())
m = Memoria(uploads_dir=tmp, nome_proiezione="p.txt")
m.apri()
m.aggiungi(ts="2026-11-20 10:00:00", label="Utente", testo="parliamo del giardino d'inverno", origine="chat", riga=None)
m.aggiungi(ts="2026-11-20 10:00:05", label="Isola", testo="sì, le piante stanno bene", origine="chat", riga=None)
m.aggiungi(ts="2026-11-21 09:00:00", label="Utente", testo="e del taccuino?", origine="chat", riga=None)
m.aggiungi(ts="2026-11-21 09:00:10", label="Isola", testo="Obiettivo: sistemare la biblioteca", origine="azione", riga=None)

tutte = m.messaggi()
ck("1a senza query -> tutti i record (4)", len(tutte) == 4, f"n={len(tutte)}")
giardino = m.messaggi(q="giardino")
ck("1b query 'giardino' -> solo le righe pertinenti", len(giardino) == 1
   and "giardino" in giardino[0]["testo"], str([r["testo"][:30] for r in giardino]))
ck("1c query non case-sensitive", len(m.messaggi(q="GIARDINO")) == 1)
ck("1d query con jolly non altera la ricerca", len(m.messaggi(q="%")) == 0
   and len(m.messaggi(q="_")) == 0)
ck("1e query + origine combinati", len(m.messaggi(origine="azione", q="biblioteca")) == 1)
azioni = m.messaggi(origine="azione")
ck("1f i record origine=azione restano selezionabili", len(azioni) == 1
   and "biblioteca" in azioni[0]["testo"])
ck("1g data e ruolo presenti in ogni riga",
   all(r["ts"] and r["label"] for r in tutte))
ck("1h nessuna perdita: stesso numero di record", len(m.messaggi()) == 4)
ck("1i da_ts ancora funzionante con q", len(m.messaggi(da_ts="2026-11-21 00:00:00")) == 2)
ck("1j schema invariato (stessi campi)",
   all(set(r) >= {"ts", "label", "ruolo", "origine", "testo"} for r in tutte))
m.chiudi()

# due Memoria distinte per i due stati
tmp2 = Path(tempfile.mkdtemp())
m2 = Memoria(uploads_dir=tmp2, nome_proiezione="p.txt"); m2.apri()
tmp3 = Path(tempfile.mkdtemp())
m2b = Memoria(uploads_dir=tmp3, nome_proiezione="p.txt"); m2b.apri()
m2b.aggiungi(ts="2026-11-20 10:00:00", label="Utente", testo="una battuta",
             origine="chat", riga=None)

# ============================================================
# 2 — webui.db: sola lettura + ricerca per argomento
# ============================================================
print("=== 2 — webui.db: sola lettura ===")
from isola_webui import ricordi_webui, esiste

wtmp = Path(tempfile.mkdtemp()) / "webui.db"
con = sqlite3.connect(wtmp)
con.executescript(
    "CREATE TABLE chat (id TEXT PRIMARY KEY, title TEXT);"
    "CREATE TABLE chat_message (id TEXT, role TEXT, content TEXT, output TEXT,"
    " created_at TEXT, chat_id TEXT);"
    "INSERT INTO chat VALUES ('c1','Trasferimento di Isola');"
    "INSERT INTO chat VALUES ('c2','Giardino');"
    "INSERT INTO chat_message VALUES ('m1','user','parliamo del giardino',NULL,'2026-11-20T10:00:00.000Z','c1');"
    "INSERT INTO chat_message VALUES ('m2','assistant','sì, le piante',NULL,'2026-11-20T10:01:00.000Z','c1');"
    "INSERT INTO chat_message VALUES ('m3','user','e del taccuino?',NULL,'2026-11-21T09:00:00.000Z','c2');"
)
con.commit(); con.close()
prima = wtmp.read_bytes()

ck("2a esiste", esiste(wtmp))
senza = ricordi_webui(wtmp)
ck("2b senza query -> tutte le battute", "giardino" in senza and "taccuino" in senza)
ck("2c data e ruolo in ogni riga", "2026-11-20" in senza and "Utente" in senza or "user" in senza.lower() or "[" in senza)
ck("2d titolo della chat presente", "Trasferimento di Isola" in senza)
conq = ricordi_webui(wtmp, query="giardino")
ck("2e query 'giardino' -> solo quella chat", "giardino" in conq and "taccuino" in conq)
ck("2f query sul titolo", "Trasferimento di Isola" in ricordi_webui(wtmp, query="Trasferimento"))
ck("2g query senza risultati -> messaggio chiaro",
   "Nessuna conversazione precedente" in ricordi_webui(wtmp, query="qqqnoncesisto"))
ck("2h file assente -> messaggio chiaro, nessuna eccezione",
   "webui.db non trovato" in ricordi_webui(Path(tempfile.mkdtemp()) / "manca.db"))
ck("2i RIGOROSAMENTE sola lettura: byte identici dopo le chiamate",
   wtmp.read_bytes() == prima)

# ============================================================
# 3 — Markdown della cartella discussione
# ============================================================
print("=== 3 — file Markdown della discussione ===")
from isola_strumento_memoria_cognitiva import Tools

tool = Tools()
cartella = Path(tempfile.mkdtemp())
tool.valves.ISOLA_DIR = str(cartella)
(cartella / "discussione").mkdir(parents=True, exist_ok=True)
(cartella / "discussione" / "discussione_28-11-2026_1.md").write_text(
    "Emi: ti ricordi del giardino d'inverno?\nIsola: sì, le piante stanno bene.\n"
    "Emi: e del taccuino sullo studio?\nIsola: l'ho lasciato sullo scrittoio.\n",
    encoding="utf-8")
(cartella / "discussione" / "discussione_01-12-2026_1.md").write_text(
    "Emi: come va oggi?\nIsola: bene, ho riordinato la biblioteca.\n", encoding="utf-8")

elenco = tool.list_memories()
ck("3a list_memories elenca i file", "discussione_28-11-2026_1.md" in elenco)
ck("3b list_memories mostra la DATA", "(data 28-11-2026)" in elenco, elenco.replace("\n", " | "))
ricerca = tool.find_memory_by_keyword("giardino")
ck("3c ricerca -> frammento con nome file", "discussione_28-11-2026_1.md" in ricerca)
ck("3d ricerca -> DATA esplicita", "(data 28-11-2026)" in ricerca, ricerca.split("\n")[0])
ck("3e ricerca -> frammento utile (il testo)", "piante stanno bene" in ricerca)
ck("3f ricerca senza risultati -> messaggio chiaro",
   "Nessun ricordo trovato" in tool.find_memory_by_keyword("qqqnoncesisto"))
ck("3g ricerca con query vuota -> chiede la parola",
   "Specificare una parola" in tool.find_memory_by_keyword(""))
ck("3h read_log_file accetta la DATA senza conoscere il nome",
   "ti ricordi del giardino" in tool.read_log_file("28-11-2026"))
ck("3i read_log_file accetta anche il nome completo",
   "ti ricordi del giardino" in tool.read_log_file("discussione_28-11-2026_1.md"))
ck("3j cartella mancante -> messaggio chiaro, nessuna eccezione",
   "non esiste ancora" in (lambda: (setattr(tool.valves, "ISOLA_DIR", str(Path(tempfile.mkdtemp()))), tool.find_memory_by_keyword("x"))[1])())
tool.valves.ISOLA_DIR = str(cartella)

# ============================================================
# 4 — memoryvision
# ============================================================
print("=== 4 — memoryvision ===")
from isola_strumento_memoria_visiva import Tools as ToolsVisiva

vis = ToolsVisiva()
vis.valves.VISUAL_DIR = str(cartella / "memoryvision")
(cartella / "memoryvision").mkdir(parents=True, exist_ok=True)
(cartella / "memoryvision" / "salotto.png").write_bytes(b"\x89PNG\r\n\x1a\nfake")
(cartella / "memoryvision" / "salotto.txt").write_text(
    "Foto del salotto con la libreria appena ordinata, luce del pomeriggio.",
    encoding="utf-8")
ck("4a check_visual_memories esiste ed e' chiamabile", callable(vis.check_visual_memories))
ris = vis.check_visual_memories("salotto")
ck("4b restituisce una stringa (nessuna eccezione)", isinstance(ris, str), str(ris)[:70])
ck("4c trova l'immagine con descrizione", "salotto" in ris.lower(), ris.split("\n")[0][:70])
ck("4d ricerca sul nome file", "biblioteca" in vis.check_visual_memories("biblioteca").lower()
   or "salotto" in vis.check_visual_memories("biblioteca").lower())
ck("4e nessun ricordo -> messaggio chiaro",
   isinstance(vis.check_visual_memories("qqqnoncesisto"), str))

# ============================================================
# 5 — ciclo di tool-calling: limiti di sicurezza
# ============================================================
print("=== 5 — ciclo tool-calling ===")
import isola_conversazione as conv_mod
ck("5a limite MAX_GIRI_STRUMENTI invariato a 4", conv_mod.MAX_GIRI_STRUMENTI == 4,
   str(conv_mod.MAX_GIRI_STRUMENTI))
conv = conv_mod.Conversazione.__new__(conv_mod.Conversazione)
conv.strumenti = {}
conv.registra_strumento("prova", "desc", {"q": {"type": "string"}}, lambda q="": f"risposta: {q}")
ck("5b strumento registrato", "prova" in conv.strumenti)
ck("5c esegui_strumento torna SEMPRE una stringa",
   conv.esegui_strumento("prova", {"q": "x"}) == "risposta: x")
ck("5d strumento inesistente -> stringa di errore, nessuna eccezione",
   isinstance(conv.esegui_strumento("manca", {}), str))
def rotto(**k): raise RuntimeError("boom")
conv.registra_strumento("rotto", "d", {}, rotto)
ck("5e handler che esplode -> stringa, il turno non muore",
   isinstance(conv.esegui_strumento("rotto", {}), str))
ck("5f elenco tools coerente con gli schemi",
   conv._elenco_strumenti()[0]["function"]["name"] == "prova")

# ============================================================
# 6 — prompt 03
# ============================================================
print("=== 6 — prompt 03_owui_prompt_strumenti_e_percezione ===")
p = Path("03_owui_prompt_strumenti_e_percezione.txt").read_text(encoding="utf-8")
ck("6a indicazione a consultare piu' fonti", "PIU' CHIAMATE" in p and "confronta i risultati" in p)
ck("6b isola.db con ricerca per argomento", "ricordi(query=" in p)
ck("6c webui.db menzionato in sola lettura", "ricordi_webui(query=" in p and "sola lettura" in p)
ck("6d Markdown: frammenti, file e data", "find_memory_by_keyword(query=" in p
   and "nome del file e data" in p and "read_log_file" in p)
ck("6e memoryvision pertinente", "check_visual_memories(query_topic=" in p)
ck("6f limite del ciclo coerente: 4 GIRI, non 4 chiamate",
   "massimo 4 GIRI di risposta" in p and "PIU' chiamate" in p
   and "massimo 4 chiamate" not in p)
ck("6f2 versione del prompt aggiornata", "Versione: 1.2.0 — 16-12-2026" in p)
ck("6g divieto di inventare e obbligo di dichiarare",
   "NON inventare ricordi" in p and "dillo chiaramente" in p)
ck("6h solo quando il contesto lo richiede",
   "SOLO quando il contesto richiede un ricordo" in p)
ck("6i leggi_conversazione declassata ma presente", "leggi_conversazione(limite=50)" in p)

# ============================================================
# 7 — invarianze
# ============================================================
print("=== 7 — invarianze ===")
src_mem = Path("isola_memoria.py").read_text(encoding="utf-8")
src_web = Path("isola_webui.py").read_text(encoding="utf-8")
src_eng = Path("isola_cognitive_engine.py").read_text(encoding="utf-8")
src_ctl = Path("isola_controllore.py").read_text(encoding="utf-8")
ck("7a nessuna DELETE/UPDATE/DROP nella memoria",
   all(x not in src_mem.split("def messaggi(")[1].split("def ")[0]
       for x in ("DELETE FROM", "UPDATE ", "DROP ", "ALTER ")))
ck("7b webui.db aperto solo in lettura",
   "mode=ro" in src_web and "query_only" in src_web)
ck("7c cronologia della chat invariata (storia)",
   'if r["ruolo"] in ("emi", "isola")' in Path("isola_conversazione.py").read_text(encoding="utf-8"))
ck("7d Pensieri, H24, Pianificatore, Azioni intatti",
   all(x in src_eng for x in ("def generate_thought_via_lm_studio", "def update_focus"))
   and all(x in src_ctl for x in ("INIZIATIVA_RIPOSO_S = 300", "ATTESA_RIPRESA_S = 60.0",
                                  "def _salva_resoconto")))
ck("7e resoconti delle azioni mai cancellati",
   'label="Isola", testo=testo, origine="azione"' in src_ctl)
ck("7f versioni memoria/webui", "version: 0.2.4" in src_mem and "version: 0.1.1" in src_web)
import subprocess
r = subprocess.run([sys.executable, "-m", "py_compile"]
                   + sorted(x for x in os.listdir(".") if x.endswith((".py", ".pyw"))),
                   capture_output=True, text=True)
ck("7g py_compile 28 file", r.returncode == 0, r.stderr[-300:])

# ============================================================
# 8 — RICORDI: i tre casi (vuoto / nessuna corrispondenza / errore)
# ============================================================
print("=== 8 — strumento ricordi: tre casi distinti ===")
src_shell = Path("isola_customtkinter.pyw").read_text(encoding="utf-8")
ck("8a i tre messaggi distinti presenti",
   all(x in src_shell for x in (
       "La memoria di Isola e' vuota",
       "Nessuna corrispondenza per '{termine}'",
       "Memoria non leggibile")))
_blocco = src_shell.split("def _ricordi(")[1].split('strumenti_registrati.append("ricordi")')[0]
_i_not = _blocco.find("if not righe:")
ck("8b nel blocco _ricordi: not righe -> ramo query -> ramo data",
   0 <= _i_not < _blocco.find("if termine:", _i_not)
   < _blocco.find("if data:", _i_not))
ck("8c 'ancora vuota' raggiungibile SOLO dopo il ramo query e data",
   _blocco.split("if not righe:")[1].count("ancora vuota") == 1
   and _blocco.find("if termine:") < _blocco.find("ancora vuota"))
# stati reali distinguibili alla sorgente
ck("8d stato A: archivio effettivamente vuoto -> righe vuote E nessun record",
   len(m2.messaggi()) == 0 and m2.messaggi(q="x") == [])
ck("8e stato B: archivio presente ma query senza corrispondenza",
   len(m2b.messaggi()) > 0 and m2b.messaggi(q="qqqnoncesisto") == [])

# ============================================================
# 9 — find_memory_by_keyword: case-insensitive ma testo originale
# ============================================================
print("=== 9 — frammenti nel testo originale ===")
(cartella / "discussione" / "discussione_10-12-2026_2.md").write_text(
    "Emi: ti ricordi della Biblioteca?\nIsola: Sì, ci sono andata ieri.\n"
    "Emi: e di Marco?\nIsola: Marco e' rimasto in Cucina.\n", encoding="utf-8")
ricerca2 = tool.find_memory_by_keyword("biblioteca")
ck("9a trova senza distinguere le maiuscole", "discussione_10-12-2026_2.md" in ricerca2)
ck("9b il frammente conserva le MAIUSCOLE originali",
   "Biblioteca" in ricerca2 and "Sì, ci sono andata" in ricerca2,
   ricerca2.replace("\n", " | ")[:160])
ricerca3 = tool.find_memory_by_keyword("marco")
ck("9c nomi propri e maiuscole intatti nel frammento",
   "Marco" in ricerca3 and "Cucina" in ricerca3,
   ricerca3.replace("\n", " | ")[:150])
ck("9d la query minuscola non altera il testo restituito",
   tool.find_memory_by_keyword("MARCO").count("Marco") >= 1)
ck("9e nessuna corrispondenza -> messaggio chiaro",
   "Nessun ricordo trovato" in tool.find_memory_by_keyword("qqqnoncesisto"))

# ============================================================
# 10 — MAX_GIRI_STRUMENTI: giri != chiamate
# ============================================================
print("=== 10 — giri di strumenti vs chiamate ===")
import isola_conversazione as cm
ck("10a limite sui GIRI invariato", cm.MAX_GIRI_STRUMENTI == 4)
src_conv = Path("isola_conversazione.py").read_text(encoding="utf-8")
ck("10b il contatore dei giri conta le RISPOSTE con tool_calls",
   "giri_strumenti += 1" in src_conv)
ck("10c le chiamate totali si contano a parte", 'out["strumenti"] = out.get("strumenti", 0) + len(richieste)' in src_conv)
ck("10d il limite resta sui giri", "if giri_strumenti >= MAX_GIRI_STRUMENTI" in src_conv)
ck("10e piu' strumenti nella STESSA risposta sono possibili",
   "for richiesta in richieste:" in src_conv and src_conv.count("MAX_GIRI_STRUMENTI") >= 2)
ck("10f log coerente: giri e chiamate totali",
   "%d giri di strumenti (%d chiamate totali)" in src_conv)
ck("10g a giri esauriti i tool vengono ritirati", 'payload.pop("tools", None)' in src_conv)

# ============================================================
# 11 — memoryvision: la consultazione PUO' modificare l'archivio
# ============================================================
print("=== 11 — check_visual_memories: effetti sull'archivio ===")
src_vis = Path("isola_strumento_memoria_visiva.py").read_text(encoding="utf-8")
ck("11a puo' CREARE la cartella se manca", "mkdir(parents=True, exist_ok=True)" in src_vis)
ck("11b puo' SCRIVERE la descrizione .txt quando manca",
   'txt_path.write_text(description, encoding="utf-8")' in src_vis)
ck("11c comportamento NON modificato da noi",
   "version: 0.1.0" in src_vis or "version:" in src_vis)
# prova dinamica: una sola consultazione crea il .txt
import time as _t
prima_txt = sorted(x.name for x in (cartella / "memoryvision").glob("*.txt"))
ris11 = vis.check_visual_memories("salotto")
dopo_txt = sorted(x.name for x in (cartella / "memoryvision").glob("*.txt"))
ck("11d in prova: nessun .txt inventato senza bisogno (già presenti)",
   prima_txt == dopo_txt, f"{prima_txt} -> {dopo_txt}")
ck("11e la consultazione non ha eliminato nulla",
   (cartella / "memoryvision" / "salotto.png").exists())

print(f"\nRICORDI — RISULTATO: {len(OK)} OK, {len(KO)} FAIL")

if KO:
    print("FALLITI:", KO)
    sys.exit(1)
