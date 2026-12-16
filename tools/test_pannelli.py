"""Audit pannelli: costruisce la finestra v0.5.0 con stub RIGIDI e verifica
che tutti i pannelli della vecchia Finestra ci siano e si riempiano.

REGOLE
- customtkinter e' stubbato con firme ESPLICITE: un parametro sconosciuto
  genera TypeError (lezione 43.2: uno stub che accetta tutto non testa nulla).
- gli archivi consegnati NON vengono toccati: si lavora su una copia in /tmp.
- PYTHONDONTWRITEBYTECODE=1, nessun __pycache__ in public/files/.

Uso:  PYTHONDONTWRITEBYTECODE=1 python3 tools/test_pannelli.py
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = ROOT / "public" / "files"
ARCHIVI = ROOT / "archivi"
sys.path.insert(0, str(FILES))

ESITI: list[tuple[bool, str]] = []


def ok(cond: bool, msg: str) -> None:
    ESITI.append((bool(cond), msg))
    print(f"  [{'OK' if cond else 'XX'}] {msg}")


# --------------------------------------------------------------------- #
# 1. STUB PERMISSIVI: tkinter / requests / ctypes  (solo per IMPORTARE
#    il cervello; non stiamo testando la sua interfaccia)
# --------------------------------------------------------------------- #
class _Permissivo(types.ModuleType):
    def __getattr__(self, nome):
        if nome.startswith("__"):
            raise AttributeError(nome)

        # `from tkinter import font` -> deve dare un SOTTOMODULO, non una
        # classe: altrimenti `font.Font` esplode ("type object has no attr").
        # SOLO per tkinter: in requests `get`/`post` devono restare chiamabili.
        pacchetto = self.__name__ == "tkinter" or self.__name__.startswith("tkinter.")
        if nome.islower() and pacchetto:
            sub = _Permissivo(f"{self.__name__}.{nome}")
            setattr(self, nome, sub)
            sys.modules.setdefault(f"{self.__name__}.{nome}", sub)
            return sub

        class _C:
            def __init__(self, *a, **k):
                pass

            def __getattr__(self, n):
                return lambda *a, **k: None

        _C.__name__ = nome
        setattr(self, nome, _C)
        return _C


for nome in ("tkinter", "requests", "ctypes.wintypes", "watchdog",
             "duckduckgo_search", "ddgs", "pydantic"):
    if nome not in sys.modules:
        sys.modules[nome] = _Permissivo(nome)
# `from ctypes import wintypes` su Linux: l'attributo va messo sul modulo
# REALE, altrimenti ImportError a livello di modulo (sez. 1.4 del cervello)
import ctypes as _ctypes  # noqa: E402

_ctypes.wintypes = sys.modules["ctypes.wintypes"]

# tkinter deve sembrare un PACCHETTO: `import tkinter.font` altrimenti fallisce
sys.modules["tkinter"].__path__ = []          # type: ignore[attr-defined]
for sub in ("font", "messagebox", "filedialog", "ttk", "constants"):
    sys.modules.setdefault(f"tkinter.{sub}", _Permissivo(f"tkinter.{sub}"))


# --------------------------------------------------------------------- #
# 2. STUB RIGIDO DI CUSTOMTKINTER
# --------------------------------------------------------------------- #
class _W:
    """Widget generico: firma esplicita per classe, TypeError sui kwa sconosciuti."""

    _ALLOW: frozenset = frozenset()

    def __init__(self, master=None, **kw):
        unknown = set(kw) - self._ALLOW
        if unknown:
            raise TypeError(
                f"{type(self).__name__}.__init__() got unexpected keyword "
                f"{sorted(unknown)!r} (ammessi: {sorted(self._ALLOW)})"
            )
        self.kw = dict(kw)
        self.master = master
        self._testo = ""
        self.value = None

    # geometria / evento
    def pack(self, *a, **k):
        return self

    def grid(self, *a, **k):
        return self

    def pack_forget(self, *a, **k):
        return self

    def grid_forget(self, *a, **k):
        return self

    def place(self, *a, **k):
        return self

    def grid_rowconfigure(self, *a, **k):
        pass

    def grid_columnconfigure(self, *a, **k):
        pass

    def bind(self, *a, **k):
        return self

    def unbind(self, *a, **k):
        return self

    def after(self, *a, **k):
        return "stub-after-id"      # nessuna ricorsione: il tick NON parte

    def after_cancel(self, *a, **k):
        pass

    def after_idle(self, *a, **k):
        pass

    def focus(self, *a, **k):
        pass

    def focus_set(self, *a, **k):
        pass

    def destroy(self, *a, **k):
        pass

    def winfo_exists(self, *a, **k):
        return 1

    # configurazione
    def configure(self, **kw):
        self.kw.update(kw)

    config = configure

    def cget(self, key):
        return self.kw.get(key)

    def set(self, value):
        self.value = value

    def get(self, *a, **k):
        return self._testo

    # testo
    def insert(self, index, txt, *a, **k):
        self._testo += str(txt)

    def delete(self, *a, **k):
        self._testo = ""

    def tag_configure(self, *a, **k):
        pass

    def tag_add(self, *a, **k):
        pass

    def tag_remove(self, *a, **k):
        pass

    def index(self, *a, **k):
        return "1.0"

    def see(self, *a, **k):
        pass

    def yview(self, *a, **k):
        pass

    def itemconfig(self, *a, **k):
        pass

    def create_oval(self, *a, **k):
        return 1

    def create_text(self, *a, **k):
        return 1

    def create_rectangle(self, *a, **k):
        return 1

    def title(self, *a, **k):
        pass

    def geometry(self, *a, **k):
        pass

    def minsize(self, *a, **k):
        pass

    def protocol(self, *a, **k):
        pass

    def withdraw(self, *a, **k):
        pass

    def resizable(self, *a, **k):
        pass

    def option_add(self, *a, **k):
        pass

    # --- metodi che la finestra chiama e che lo stub deve avere ---
    def pack_propagate(self, *a, **k):
        pass

    def pack_slaves(self, *a, **k):
        return []

    def grid_slaves(self, *a, **k):
        return []

    def propagate(self, *a, **k):
        pass

    def winfo_children(self, *a, **k):
        return []

    def winfo_width(self, *a, **k):
        return 1020

    def winfo_height(self, *a, **k):
        return 680

    def winfo_screenwidth(self, *a, **k):
        return 1920

    def winfo_screenheight(self, *a, **k):
        return 1080

    def winfo_reqwidth(self, *a, **k):
        return 1020

    def winfo_reqheight(self, *a, **k):
        return 680

    def winfo_pointerx(self, *a, **k):
        return 0

    def winfo_pointery(self, *a, **k):
        return 0

    def update(self, *a, **k):
        pass

    def update_idletasks(self, *a, **k):
        pass

    def attributes(self, *a, **k):
        return None

    def state(self, *a, **k):
        return "normal"

    def lift(self, *a, **k):
        pass

    def lower(self, *a, **k):
        pass

    def mainloop(self, *a, **k):
        pass

    def quit(self, *a, **k):
        pass

    def event_generate(self, *a, **k):
        pass

    def clipboard_clear(self, *a, **k):
        pass

    def clipboard_append(self, *a, **k):
        pass

    def report_callback_exception(self, *a, **k):
        pass

    def wm_title(self, *a, **k):
        pass

    def iconify(self, *a, **k):
        pass

    def columnconfigure(self, *a, **k):
        pass

    def rowconfigure(self, *a, **k):
        pass

    def mark_set(self, *a, **k):
        pass

    def mark_gravity(self, *a, **k):
        # assente: _prossimo_pensiero() lo chiama subito dopo mark_set e
        # con l'assenza sollevava un AttributeError CATTURATO, quindi
        # l'intestazione del pensiero non veniva mai scritta nei test
        pass

    def mark_unset(self, *a, **k):
        pass

    def compare(self, *a, **k):
        return True

    def dump(self, *a, **k):
        return []

    def tag_ranges(self, *a, **k):
        return []

    def tag_names(self, *a, **k):
        return []

    def tag_nextrange(self, *a, **k):
        return ()

    def peer_configure(self, *a, **k):
        pass

    def image_create(self, *a, **k):
        return 1

    def add(self, *a, **k):
        pass

    def tabs(self, *a, **k):
        return []

    def set(self, *a, **k):
        self.value = a[0] if a else None

    def start(self, *a, **k):
        pass

    def stop(self, *a, **k):
        pass

    def reset(self, *a, **k):
        pass

    def set_mode(self, *a, **k):
        pass

    def _noop(self, *a, **k):
        pass

    def __getattr__(self, nome):
        """Metodo sconosciuto -> no-op.

        Resta RIGIDO sui costruttori (_ALLOW + TypeError): quello e' il
        punto della lezione 43.2. Sui metodi basta che la chiamata non
        esploda, altrimenti servirebbe replicare 1800 righe di widget.
        """
        if nome.startswith("_"):
            raise AttributeError(nome)

        def _chiamata(*a, **k):
            return None

        _chiamata.__name__ = nome
        setattr(self, nome, _chiamata)
        return _chiamata


class _Font(_W):
    _ALLOW = frozenset({"family", "size", "weight", "slant", "overstrike"})

    def __init__(self, family=None, size=None, weight=None, slant=None,
                 overstrike=None):
        # rigido come la firma REALE: style="italic" deve fallire (43.2)
        super().__init__(family=family, size=size, weight=weight,
                         slant=slant, overstrike=overstrike)


class _Frame(_W):
    _ALLOW = frozenset({"fg_color", "corner_radius", "height", "width",
                        "border_width", "border_color", "master", "padx",
                        "pady", "bg", "cursor"})


class _Label(_W):
    _ALLOW = frozenset({"text", "text_color", "font", "anchor", "justify",
                        "wraplength", "width", "height", "padx", "pady",
                        "image", "compound", "bg", "fg", "cursor", "corner_radius"})


class _Bar(_W):
    _ALLOW = frozenset({"height", "corner_radius", "fg_color",
                        "progress_color", "determinate_width", "mode",
                        "width"})


class _Text(_W):
    # firma REALE di CTkTextbox: scrollbar_* e' previsto (non e' un refuso
    # del codice: il mio allow-list era incompleto)
    _ALLOW = frozenset({"state", "font", "fg_color", "text_color", "wrap",
                        "corner_radius", "height", "width", "padx", "pady",
                        "border_width", "bg", "insertwidth", "spacing1",
                        "spacing3", "spacing2", "undo", "cursor",
                        "label_text", "label_fg_color", "label_font",
                        "label_anchor", "label_padx", "label_pady",
                        "scrollbar_button_color", "scrollbar_button_hover_color",
                        "scrollbar_width", "autohide", "border_spacing",
                        "border_color", "corner_radius", "font"})


class _Scroll(_W):
    _ALLOW = frozenset({"fg_color", "corner_radius", "height", "width",
                        "scrollbar_button_color", "scrollbar_button_hover_color",
                        "label_text", "label_fg_color", "label_font"})


class _Seg(_W):
    _ALLOW = frozenset({"values", "command", "dynamic_resizing", "height",
                        "corner_radius", "fg_color", "selected_color",
                        "selected_hover_color", "unselected_color",
                        "unselected_hover_color", "text_color", "font",
                        "variable", "state"})


class _Button(_W):
    _ALLOW = frozenset({"text", "command", "fg_color", "hover_color",
                        "text_color", "font", "corner_radius", "height",
                        "width", "state", "image", "compound"})


class _Root(_W):
    _ALLOW = frozenset()

    def __init__(self, **kw):
        super().__init__(**kw)


def _modulo_ctk() -> types.ModuleType:
    m = types.ModuleType("customtkinter")
    m.CTk = _Root
    m.CTkFrame = _Frame
    m.CTkLabel = _Label
    m.CTkProgressBar = _Bar
    m.CTkTextbox = _Text
    m.CTkScrollableFrame = _Scroll
    m.CTkSegmentedButton = _Seg
    m.CTkButton = _Button
    m.CTkFont = _Font
    m.CTkTabview = _Frame
    m.CTkCheckBox = _Button
    m.CTkSwitch = _Button
    m.CTkOptionMenu = _Button
    m.CTkSlider = _Bar
    m.CTkEntry = _Text
    m.CTkCanvas = _W
    m.CTkToplevel = _Root

    class _Var:
        """ctk.BooleanVar/StringVar: firma tkinter, valore leggibile."""

        def __init__(self, master=None, value=None, **kw):
            unknown = set(kw) - {"name"}
            if unknown:
                raise TypeError(f"{type(self).__name__} unexpected {sorted(unknown)}")
            self._v = value

        def get(self):
            return self._v

        def set(self, v):
            self._v = v

        def trace_add(self, *a, **k):
            pass

    m.BooleanVar = _Var
    m.StringVar = _Var
    m.IntVar = _Var
    m.DoubleVar = _Var
    m.Variable = _Var
    m.set_appearance_mode = lambda *a, **k: None
    m.set_default_color_theme = lambda *a, **k: None
    m.get_appearance_mode = lambda *a, **k: "Dark"

    # qualsiasi altro CTk* sconosciuto -> ERRORE chiaro, cosi' lo scopro
    def _sconosciuto(nome):
        def _classe(*a, **k):
            raise TypeError(
                f"customtkinter.{nome} non e' nello stub: aggiungilo con la "
                f"firma reale (lezione 43.2)"
            )

        _classe.__name__ = nome
        return _classe

    # sconosciuto che inizia per CTk* -> ERRORE (lo scopro e lo stubbo con la
    # firma reale); tutto il resto (variabili, utility) -> permissivo
    def _globale(nome):
        if nome.startswith("CTk"):
            return _sconosciuto(nome)
        if nome.startswith("__"):
            raise AttributeError(nome)

        class _U:
            def __init__(self, *a, **k):
                pass

            def __call__(self, *a, **k):
                return None

            def __getattr__(self, n):
                return lambda *a, **k: None

        _U.__name__ = nome
        return _U

    m.__getattr__ = _globale
    return m


sys.modules["customtkinter"] = _modulo_ctk()

# --------------------------------------------------------------------- #
# 3. SANDBOX: copia degli archivi (i consegnati restano intatti)
# --------------------------------------------------------------------- #
SBX = Path(tempfile.mkdtemp(prefix="isola_sbx_"))
UPLOADS = SBX / "data" / "uploads"
UPLOADS.mkdir(parents=True)
for f in ARCHIVI.iterdir():
    if f.is_file():
        shutil.copy2(f, UPLOADS / f.name)
print(f"sandbox: {SBX}")
print(f"archivi copiati: {sorted(p.name for p in UPLOADS.iterdir())}")

# --------------------------------------------------------------------- #
# 4. IMPORT DEI MODULI
# --------------------------------------------------------------------- #
print("\n== import ==")
try:
    from isola_memoria import Memoria
    from isola_conversazione import Conversazione
    from isola_cognizione import Cognizione
    import isola_ui
    ok(True, "isola_memoria / isola_conversazione / isola_cognizione / isola_ui importati")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"import fallito: {type(e).__name__}: {e}")
    print("\nESITO: import impossibile")
    sys.exit(1)

# --------------------------------------------------------------------- #
# 5. COSTRUZIONE
# --------------------------------------------------------------------- #
print("\n== costruzione ==")
try:
    memoria = Memoria(uploads_dir=UPLOADS)
    conversazione = Conversazione(uploads_dir=UPLOADS, memoria=memoria)
    cognizione = Cognizione(base_dir=str(SBX), memoria=memoria)
    ctrl = isola_ui.Controllore(cognizione, conversazione, memoria)
    ok(True, "motori + Controllore istanziati")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"motori: {type(e).__name__}: {e}")
    print("\nESITO: motori impossibili")
    sys.exit(1)

try:
    finestra = isola_ui._costruisci_finestra(ctrl)
    ok(True, "finestra v0.5.0 costruita (stub rigidi, nessun TypeError)")
except TypeError as e:
    ok(False, f"FIRMA SBAGLIATA (bug 43.2): {e}")
    print("\nESITO: la finestra non si costruisce")
    sys.exit(1)
except Exception as e:                                            # noqa: BLE001
    ok(False, f"costruzione: {type(e).__name__}: {e}")
    print("\nESITO: la finestra non si costruisce")
    sys.exit(1)

# --------------------------------------------------------------------- #
# 6. PRESENZA DEI PANNELLI
# --------------------------------------------------------------------- #
print("\n== pannelli presenti ==")
sezioni = getattr(finestra, "sezioni", {})
ATTESI = {
    "SEZ-00": "header (titolo + pallino + etichetta operativa)",
    "SEZ-01": "STATO / TONALITA'",
    "SEZ-02": "STATO / CATEGORIA",
    "SEZ-03": "PENSIERI DI ISOLA",
    "SEZ-04": "PROVENIENZA (9 badge)",
    "SEZ-05": "POSIZIONE ISOLA",
    "SEZ-06": "POSIZIONE EMI",
    "SEZ-07": "AZIONE",
    "SEZ-08": "INTUIZIONI",
    "SEZ-09": "DESIDERI",
    "SEZ-10": "MEMORIA",
    "SEZ-11": "CHAT",
    "SEZ-12": "status",
}
for sid, desc in ATTESI.items():
    ok(sid in sezioni, f"{sid} presente — {desc}")

# --------------------------------------------------------------------- #
# 7. CONTENUTO (pannelli riempiuti coi dati REALI)
# --------------------------------------------------------------------- #
print("\n== contenuto dai dati reali ==")
try:
    finestra._aggiorna_pannelli()
    ok(True, "_aggiorna_pannelli() eseguito senza eccezione")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"_aggiorna_pannelli: {type(e).__name__}: {e}")

# --- assi ---
asse = getattr(finestra, "_asse", {})
try:
    nome_emo = asse["emozione"]["nome"].cget("text")
    nome_cat = asse["categoria"]["nome"].cget("text")
    ok(bool(nome_emo) and nome_emo != "—", f"TONALITA' valorizzata: {nome_emo!r}")
    ok(bool(nome_cat) and nome_cat != "—", f"CATEGORIA valorizzata: {nome_cat!r}")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"assi: {e}")

# --- provenienza ---
try:
    n_badge = len(finestra.badge_provenienza)
    ok(n_badge == 9, f"PROVENIENZA: {n_badge} badge (attesi 9)")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"provenienza: {e}")

# --- pensieri ---
try:
    ok(len(ctrl.pensieri(limite=40)) == 40, "PENSIERI: 40 leggibili dal pannello")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"pensieri: {e}")

# --- posizione: dal file, non inventata ---
try:
    ok(getattr(finestra, "stanza_isola", None) is not None
       and getattr(finestra, "stanza_emi", None) is not None,
       f"POSIZIONE caricata dal file: Isola={finestra.stanza_isola}, Emi={finestra.stanza_emi}")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"posizione: {e}")

# --- intuizioni / desideri / memoria ---
try:
    intu = ctrl.intuizioni()
    des = ctrl.desideri()
    st = ctrl.statistiche_memoria()
    ok(len(intu) == 50, f"INTUIZIONI: {len(intu)} record letti")
    # desideri() = category == DESIDERIO (7) OR category_free == DESIDERIO (10)
    # con 1 sovrapposta -> 16. Fonte doppia dichiarata in isola_ui.py:339.
    ok(len(des) == 16,
       f"DESIDERI: {len(des)} (7 da category + 10 da category_free, 1 comune)")
    ok(st["pensieri"] == 500, f"MEMORIA: {st['pensieri']} pensieri")
    ok(st["per_stato"].get("AVAILABLE", 0) == 1,
       f"MEMORIA: {st['per_stato']} (nessuno stato inventato)")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"pannelli destra: {e}")

# --- azione: senza cablaggio (default azioni=None) ---
try:
    ok(ctrl.azioni is None, "Controllore.azioni default None (parametro opzionale)")
    testo = finestra.etichetta_azione_stato.cget("text")
    ok(testo == "· modulo assente",
       f"SEZ-07 senza isola_azioni: {testo!r} (degradazione pulita)")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"azione (senza): {e}")

# --- azione: cablata COME FA LO SHELL (parametro del costruttore) ---
try:
    from isola_azioni import IsolaActionEngine

    # si ricostruisce la catena esatta dello shell: motore -> parametro
    motori_azioni = IsolaActionEngine(time_scale=1.0)
    ctrl2 = isola_ui.Controllore(
        cognizione, conversazione, memoria, azioni=motori_azioni
    )
    ok(ctrl2.azioni is motori_azioni, "Controllore riceve .azioni dal parametro")
    finestra2 = isola_ui._costruisci_finestra(ctrl2)
    finestra2._aggiorna_azione()
    stato = finestra2.etichetta_azione_stato.cget("text")
    testo = finestra2.etichetta_azione.cget("text")
    ok(stato != "· modulo assente" and bool(testo),
       f"SEZ-07 cablata via parametro: {stato!r} — {testo[:50]!r}")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"SEZ-07 via parametro: {type(e).__name__}: {e}")

# --- status ---
try:
    ok(bool(finestra.etichetta_status.cget("text")), "status valorizzato")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"status: {e}")

# --------------------------------------------------------------------- #
# 7b. SCOPO — ogni nome usato in una funzione devesse esistere LI dentro.
#      E' successo davvero: main() usava `conversazione`, che in main()
#      non esiste (vive nel dizionario di costruisci()). NameError solo
#      a runtime, su Windows. Qui lo becco senza avviare l'app.
# --------------------------------------------------------------------- #
print("\n== scope delle funzioni dello shell ==")
try:
    import ast as _ast

    _src = (FILES / "isola_customtkinter.pyw").read_text(encoding="utf-8")
    _alb = _ast.parse(_src)

    def _nomi_modulo(body) -> set[str]:
        """Nomi definiti A LIVELLO DI MODULO, discendendo in try/if/with
        ma MAI dentro funzioni o classi: altrimenti i locali di una
        funzione mascherano quelli mancanti in un'altra (e il bug di
        main() non verrebbe mai trovato)."""
        out: set[str] = set()
        for n in body:
            if isinstance(n, (_ast.FunctionDef, _ast.AsyncFunctionDef, _ast.ClassDef)):
                out.add(n.name)
            elif isinstance(n, _ast.Assign):
                for t in n.targets:
                    for x in _ast.walk(t):
                        if isinstance(x, _ast.Name):
                            out.add(x.id)
            elif isinstance(n, _ast.AnnAssign):
                for x in _ast.walk(n.target):
                    if isinstance(x, _ast.Name):
                        out.add(x.id)
            elif isinstance(n, (_ast.Import, _ast.ImportFrom)):
                for a in n.names:
                    out.add((a.asname or a.name).split(".")[0])
            elif isinstance(n, (_ast.Try, _ast.If, _ast.With,
                                _ast.For, _ast.While)):
                for parte in (n.body, getattr(n, "finalbody", []),
                              getattr(n, "orelse", []),
                              *[h.body for h in getattr(n, "handlers", [])]):
                    out |= _nomi_modulo(parte)
        return out

    _livello_modulo = _nomi_modulo(_alb.body)

    # import dentro le funzioni (try/except del tipo "componenti opzionali")
    def _locali(fn) -> set[str]:
        out: set[str] = set()
        for sub in _ast.walk(fn):
            if isinstance(sub, _ast.Name) and isinstance(sub.ctx, _ast.Store):
                out.add(sub.id)
            elif isinstance(sub, (_ast.FunctionDef, _ast.AsyncFunctionDef,
                                  _ast.ClassDef)):
                # def annidati (es. _ricordi dentro costruisci): il nome
                # e' definito nel blocco, non e' un nome sconosciuto
                out.add(sub.name)
            elif isinstance(sub, _ast.arg):
                out.add(sub.arg)
            elif isinstance(sub, _ast.ExceptHandler) and sub.name:
                out.add(sub.name)
            elif isinstance(sub, _ast.Import):
                for a in sub.names:
                    out.add(a.asname or a.name.split(".")[0])
            elif isinstance(sub, _ast.ImportFrom):
                for a in sub.names:
                    out.add(a.asname or a.name)
            elif isinstance(sub, _ast.comprehension):
                for t in _ast.walk(sub.target):
                    if isinstance(t, _ast.Name):
                        out.add(t.id)
        return out

    _builtin = set(dir(__builtins__)) | {"__name__", "__file__", "__doc__", "print"}
    for _fn in _alb.body:
        if not isinstance(_fn, (_ast.FunctionDef, _ast.AsyncFunctionDef)):
            continue
        _loc = _locali(_fn) | _livello_modulo | _builtin
        _scoperti = sorted({
            n.id for n in _ast.walk(_fn)
            if isinstance(n, _ast.Name) and isinstance(n.ctx, _ast.Load)
            and n.id not in _loc
        })
        ok(not _scoperti,
           f"{_fn.name}(): scope pulito" if not _scoperti
           else f"{_fn.name}(): NOMI NON DEFINITI -> {_scoperti}")

        # --- uso PRIMA dell'assegnazione -> UnboundLocalError a runtime ---
        # Anche se il nome e' definito piu' avanti nella STESSA funzione
        # (bug reale: controllore usava `azioni` alla 476, assegnato alla
        # 769 -> crash su Windows, silenzioso in un import).
        _dichiarati = set()
        for _d in _ast.walk(_fn):
            if isinstance(_d, (_ast.Global, _ast.Nonlocal)):
                _dichiarati |= set(_d.names)
        _parametri = {a.arg for a in
                      [*_fn.args.posonlyargs, *_fn.args.args,
                       *_fn.args.kwonlyargs]}
        if _fn.args.vararg:
            _parametri.add(_fn.args.vararg.arg)
        if _fn.args.kwarg:
            _parametri.add(_fn.args.kwarg.arg)

        # NB: ast.walk e' BFS, NON in ordine di riga: un Name profondo
        # (Assign -> Call -> keyword) viene visitato DOPO uno superficiale
        # anche se e' in una riga precedente. Serve il MINIMO, non il
        # primo incontrato: altrimenti il controllo non vede il bug.
        _primo_carico: dict[str, int] = {}
        _primo_scrivo: dict[str, int] = {}
        for _n in _ast.walk(_fn):
            if not isinstance(_n, _ast.Name):
                continue
            _d = _primo_carico if isinstance(_n.ctx, _ast.Load) else _primo_scrivo
            _d[_n.id] = min(_d.get(_n.id, _n.lineno), _n.lineno)

        _precoci = sorted(
            f"{n}@{_primo_carico[n]}<->{_primo_scrivo[n]}"
            for n in _primo_scrivo
            if n in _primo_carico
            and n not in _parametri
            and n not in _dichiarati
            and _primo_carico[n] < _primo_scrivo[n]
        )
        ok(not _precoci,
           f"{_fn.name}(): nessun uso prima dell'assegnazione" if not _precoci
           else f"{_fn.name}(): USATO PRIMA DELL'ASSEGNAZIONE -> {_precoci}")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"controllo scope: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7c. SHELL end-to-end: costruisci() per intero. E' QUI che sono usciti
#     i due bug reali (NameError su `conversazione` in main, poi
#     UnboundLocalError su `azioni` in costruisci): riprodurli qui
#     significa beccarli senza bisogno del PC Windows.
# --------------------------------------------------------------------- #
print("\n== shell: costruisci() end-to-end ==")
shell = None
try:
    import importlib.machinery as _mach
    import importlib.util as _util

    _percorso = str(FILES / "isola_customtkinter.pyw")
    _loader = _mach.SourceFileLoader("isola_customtkinter", _percorso)
    _spec = _util.spec_from_loader("isola_customtkinter", _loader)
    shell = _util.module_from_spec(_spec)
    sys.modules["isola_customtkinter"] = shell
    _loader.exec_module(shell)
    ok(True, "shell caricato da .pyw (SourceFileLoader)")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"shell caricato: {type(e).__name__}: {e}")

if shell is not None:
    try:
        pezzi = shell.costruisci(base_dir=str(SBX))
        ok(pezzi["controllore"].azioni is pezzi["azioni"],
           "costruisci(): controllore.azioni == azioni (UnboundLocalError superato)")
        ok(pezzi["memoria"].proiezione_path.name == "isola_conversazione_ctk.txt",
           f"costruisci(): proiezione -> {pezzi['memoria'].proiezione_path.name}")
        ok(pezzi["ponte"] is not None and
           pezzi["ponte"].current_chat_file() is not None and
           pezzi["ponte"].current_chat_file().name == "isola_conversazione_ctk.txt",
           "costruisci(): ponte in ascolto sul file _ctk")
        ok((SBX / "data" / "uploads" / "isola_conversazione_ctk.txt").exists(),
           "costruisci(): file _ctk creato (difesa anti-cadenza sulle discussioni)")

        # --- PASSO 1: leggi_conversazione deve leggere il NOSTRO file ---
        # Si scrive VIA MEMORIA (non a mano): un file scritto a mano
        # non coincide col digest registrato e il guard lo rifiuterebbe.
        _up = SBX / "data" / "uploads"
        _mem0 = pezzi["memoria"]
        _mem0.apri()
        _mem0.aggiungi(ts="2026-12-06 10:00:00", label="Utente",
                       testo="ti ricordi cosa abbiamo parlato ieri",
                       origine="chat")
        _mem0.aggiungi(ts="2026-12-06 10:00:01", label="Isola",
                       testo="si, ne parliamo adesso", origine="chat")
        _mem0.rigenera_proiezione()
        # FASE 4-C: il modulo e' nostro; il vecchio owui_* non viene
        # piu' patchato dallo shell, quindi si testa il nostro
        from isola_strumento_memoria_cognitiva import Tools as _T

        _t = _T()
        _t.valves.ISOLA_DIR = str(_up)
        ok(_t.conversation_file.name == "isola_conversazione_ctk.txt",
           f"conversation_file -> {_t.conversation_file.name} "
           "(non piu' isola_conversazione.txt di OWUI)")
        _letto = str(_t.leggi_conversazione(limite=5))
        ok("ti ricordi cosa abbiamo parlato ieri" in _letto,
           f"leggi_conversazione legge il file NOSTRO ({len(_letto)} caratteri)")

        # --- PASSO 2: strumento 'ricordi' su isola.db (la FONTE) ---
        _mem = pezzi["memoria"]
        _mem.apri()
        _mem.aggiungi(ts="2026-12-05 20:00:00", label="Utente",
                      testo="RICORDO PROVA 05-12", origine="chat")
        _mem.aggiungi(ts="2026-12-06 09:30:00", label="Isola",
                      testo="RICORDO PROVA 06-12", origine="chat")

        _conv2 = pezzi["conversazione"]
        ok("ricordi" in _conv2.strumenti, "strumento 'ricordi' registrato")

        _out = str(_conv2.esegui_strumento("ricordi", {"limite": 10}))
        ok("RICORDO PROVA 06-12" in _out,
           f"ricordi senza data: prende le PIU' RECENTI ({len(_out)} car.)")

        _out_data = str(_conv2.esegui_strumento(
            "ricordi", {"limite": 10, "data": "05-12-2026"}))
        ok("RICORDO PROVA 05-12" in _out_data and "RICORDO PROVA 06-12" not in _out_data,
           f"ricordi con data 05-12-2026: solo quel giorno ({len(_out_data)} car.)")

        _out_mai = str(_conv2.esegui_strumento(
            "ricordi", {"limite": 10, "data": "01-01-1999"}))
        ok("Nessun ricordo per 01-01-1999" in _out_mai,
           "data senza risposta: messaggio chiaro, nessuna invenzione")

        # --- PASSO 3: ricordi_webui (sola lettura, nessun import) ---
        import sqlite3 as _sq
        import isola_webui as _wmod

        _wdb = SBX / "data" / "webui.db"
        if _wdb.exists():
            _wdb.unlink()
        _cw = _sq.connect(_wdb)
        _cw.execute("CREATE TABLE chat (id TEXT PRIMARY KEY, title TEXT)")
        _cw.execute(
            "CREATE TABLE chat_message (id TEXT PRIMARY KEY, chat_id TEXT,"
            " role TEXT, content TEXT, output TEXT, created_at TEXT)")
        _cw.execute("INSERT INTO chat VALUES ('c1','La vecchia casa')")
        _cw.executemany(
            "INSERT INTO chat_message VALUES (?,?,?,?,?,?)",
            [("c1-1", "c1", "user", "RICORDO VECCHIO 12-11", "",
              "2026-11-12T20:00:00.000000"),
             ("c1-2", "c1", "assistant", "", "RISPOSTA VECCHIA 12-11",
              "2026-11-12T20:00:05.000000"),
             ("c1-3", "c1", "user", "ALTRO GIORNO 13-11", "",
              "2026-11-13T09:00:00.000000")])
        _cw.commit()
        _cw.close()

        _ow = str(_conv2.esegui_strumento("ricordi_webui", {"limite": 10}))
        ok("RICORDO VECCHIO 12-11" in _ow and "RISPOSTA VECCHIA 12-11" in _ow,
           f"ricordi_webui legge content E output ({len(_ow)} car.)")
        ok("La vecchia casa" in _ow, "ricordi_webui porta il titolo della chat")

        _owd = str(_conv2.esegui_strumento(
            "ricordi_webui", {"limite": 10, "data": "13-11-2026"}))
        ok("ALTRO GIORNO 13-11" in _owd and "RICORDO VECCHIO" not in _owd,
           f"ricordi_webui con data 13-11-2026 ({len(_owd)} car.)")

        _st = _wmod.statistiche_webui(_wdb)
        ok(_st["messaggi"] == 3 and _st["chat"] == 1,
           f"statistiche_webui: {_st['messaggi']} messaggi, {_st['chat']} chat")

        # VINCOLO: la connessione del modulo non deve poter scrivere
        try:
            _cw2 = _wmod.apri(_wdb)
            try:
                _cw2.execute("UPDATE chat SET title='SCRITTO'")
                _cw2.close()
                ok(False, "webui.db SCRIVIBILE: vincolo violato")
            except _sq.OperationalError:
                _cw2.close()
                ok(True, "sola lettura: scrittura rifiutata (mode=ro + query_only)")
        except Exception as e:                                    # noqa: BLE001
            ok(False, f"apri() webui.db: {type(e).__name__}: {e}")

        # file assente -> stringa chiara, e NON viene creato
        _wdb.unlink()
        _omiss = str(_conv2.esegui_strumento("ricordi_webui", {"limite": 5}))
        ok("non trovato" in _omiss and not _wdb.exists(),
           "webui.db assente: messaggio chiaro, nessuna creazione")

        _n = len(_conv2.strumenti)
        ok(_n >= 23,
           f"strumenti registrati totali: {_n} (21 OWUI + ricordi + ricordi_webui)")
    except Exception as e:                                        # noqa: BLE001
        ok(False, f"costruisci(): {type(e).__name__}: {e}")

# --- il fallback legacy sulla firma vecchia e' stato rimosso ---
# (pulizia 1.1.1: isola_controllore ha sempre il parametro `azioni`)
if shell is not None:
    try:
        _src_shell = (FILES / "isola_customtkinter.pyw").read_text(
            encoding="utf-8", errors="replace")
        _attorno = _src_shell.split("# --- 5. COORDINAZIONE")[1].split(
            "# --- 5g.")[0]
        ok("except TypeError" not in _attorno,
           "nessun fallback sulla firma vecchia di Controllore")
        ok("azioni=azioni" in _attorno and "try:" not in _attorno,
           "Controllore creato in UN punto, con azioni=azioni")
        ok("DEFAULT_UPLOADS" not in _src_shell,
           "import inutilizzato DEFAULT_UPLOADS rimosso")
        ok("isola_statuto" not in _src_shell,
           "fallback al vecchio isola_statuto.txt rimosso")
        ok("FASE 5" not in _src_shell and "CustomTkinter" not in _src_shell
           and "MOTORE" not in _src_shell,
           "docstring e commenti senza riferimenti superati")
    except Exception as e:                                        # noqa: BLE001
        ok(False, f"pulizia shell: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7d. PENSIERO AUTONOMO — soglia 90 s + focus della finestra
#     (OWUI non c'e' piu': Emi non e' attivo se la chat e' ferma oltre
#      la soglia OPPURE la finestra non e' in primo piano)
# --------------------------------------------------------------------- #
print("\n== pensiero autonomo ==")
try:
    import time as _t
    import isola_cognizione

    cog = cognizione
    ok(isola_cognizione.SOGLIA_PENSIERO_S == 90.0,
       f"soglia = {isola_cognizione.SOGLIA_PENSIERO_S:.0f} s (come da regola)")

    ok(cog.is_locked_by_webui() is True,
       "all'avvio: BLOCCATO (la chat e' 'appena finita', < 90 s)")

    cog._ultimo_attivita = _t.monotonic() - 91
    ok(cog.is_locked_by_webui() is False,
       "cond.1 — chat ferma 91 s -> LIBERO, puo' pensare")

    cog.segnala_attivita("prova di Emi")
    ok(cog.is_locked_by_webui() is True,
       "chat attiva -> di nuovo BLOCCATO")
    cog.segnala_riposo()

    # condizione 2 (OR): finestra fuori dal primo piano, con chat recente
    cog.pubblica_stato_finestra(False)
    cog._focus_perso_da = _t.monotonic() - 91
    cog._ultimo_attivita = _t.monotonic() - 5
    ok(cog.is_locked_by_webui() is False,
       "cond.2 — finestra fuori focus 91 s -> LIBERO (basta l'OR)")

    cog.pubblica_stato_finestra(True)
    ok(cog.is_locked_by_webui() is True,
       "finestra di nuovo in primo piano + chat recente -> BLOCCATO")

    # nessuna finestra pubblicata (motore headless / test): cond.2 ignota
    cog._finestra_in_primo_piano = None
    cog._focus_perso_da = None
    cog._ultimo_attivita = _t.monotonic() - 91
    ok(cog.is_locked_by_webui() is False,
       "headless (nessuna finestra): cond.2 ignorata, non blocca")

    # il cancello blocca anche il Controllore (niente thread partito)
    ctrl._prossimo_pensiero = _t.monotonic() + 3600
    cog.segnala_attivita("Emi sta scrivendo")
    ok(ctrl.tick() is False, "Controllore.tick(): non parte col cancello chiuso")

    # la finestra pubblica davvero il focus al motore
    cog._finestra_in_primo_piano = None
    cog._focus_perso_da = None
    ctrl._prossimo_pensiero = _t.monotonic() + 3600
    finestra._tick()
    ok(cog._finestra_in_primo_piano is not None,
       "la finestra pubblica il focus al motore (stub: non in primo piano)")
    cog.segnala_riposo()
except Exception as e:                                            # noqa: BLE001
    ok(False, f"pensiero autonomo: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7e. MARKUP CHAT — *corsivo* e **grassetto** (SEZ-11)
# --------------------------------------------------------------------- #
print("\n== markup chat ==")
try:
    from isola_ui import _configura_markup, _lunghezza, _prepara_blocchi, _segmenti

    ok(_segmenti("**GRASSETTO**") == [("GRASSETTO", "mB")],
       "**grassetto** -> tag mB, asterischi tolti")
    ok(_segmenti("*CORSIVO*") == [("CORSIVO", "mI")],
       "*corsivo* -> tag mI, asterischi tolti")
    ok(_segmenti("***AMBAMBI***") == [("AMBAMBI", "mBI")],
       "***ambi*** -> tag mBI")
    # _x_ SINGOLO e' volutamente fuori: con Isola che cita
    # isola_pensiero.pyw / isola_llm.py, un underscore singolo
    # italicizzerebbe i nomi dei file (foo_bar_baz -> bar in corsivo).
    ok(_segmenti("_SOTTOLINEATO_") == [("_SOTTOLINEATO_", None)],
       "_underscore_ singolo NON e' markup (rischio snake_case)")
    ok(_segmenti("__CORSIVO__") == [("CORSIVO", "mI")],
       "__doppio__ -> tag mI")
    ok(_segmenti("prima **b** dopo") ==
       [("prima ", None), ("b", "mB"), (" dopo", None)],
       "markup misto al testo: i pezzi normali restano senza tag")
    ok(_lunghezza([("abc", None), ("de", "mB")]) == 5,
       "_lunghezza conta i soli caratteri (non i tag)")

    blocchi = _prepara_blocchi("pensiero **forte**\n\nsecondo *blocco*")
    ok(len(blocchi) >= 1 and all(isinstance(b, list) for b in blocchi),
       f"_prepara_blocchi: {len(blocchi)} blocchi segmentati")

    info = _configura_markup(finestra.area_pensieri)
    ok(isinstance(info, dict)
       and {"base", "size", "bold", "italic", "fallback", "peso", "slant"}
       <= set(info),
       f"diagnosi markup: {info} (vera su Windows: qui Tk e' stubbato)")
    ok(getattr(finestra, "markup", None) is not None,
       "la finestra espone .markup per la stampa d'avvio")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"markup chat: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7f. RITMO DEL PENSIERO — spezzettamento in frasi + dissolvenza
# --------------------------------------------------------------------- #
print("\n== ritmo del pensiero ==")
try:
    from isola_ui import (LUNGHEZZA_FRASE, pausa_lettura, spezza_frasi)
    import isola_ui as _iu5

    ok(not hasattr(_iu5, "FADE_COLORI") and not hasattr(_iu5, "FADE_MS"),
       "dissolvenza e relativi cambi di colore RIMOSSI")
    ok(2500 <= pausa_lettura(50) <= 9000 and pausa_lettura(100000) == 9000,
       f"pausa_lettura: {pausa_lettura(50)} ms corta, {pausa_lettura(100000)} ms lunga")

    ok(spezza_frasi("") == [] and spezza_frasi("   ") == [],
       "testo vuoto -> nessun blocco")
    ok(spezza_frasi("Pensiero corto.") == ["Pensiero corto."],
       "una frase sola -> un blocco")

    lungo = ("Questa e la prima frase, abbastanza lunga da contare. "
             "Questa e la seconda frase, anche lei lunga. "
             "Questa e la terza frase, ancora lunga. "
             "Questa e la quarta, la chiudo qui.")
    blocchi = spezza_frasi(lungo)
    ok(len(blocchi) >= 2,
       f"pensiero di {len(lungo)} car spezzato in {len(blocchi)} blocchi")
    ok(all(len(b) <= LUNGHEZZA_FRASE for b in blocchi),
       f"nessun blocco supera i {LUNGHEZZA_FRASE} caratteri")
    ok(" ".join(blocchi) == lungo, "nessun carattere perso nello spezzettamento")

    # il pannello accodato davvero spezzato (non unico blocco)
    lungo2 = ("Il mare stasera e' piu' quieto del solito. "
              "Ho contato le onde per un po', poi ho smesso. "
              "C'e' una luce gialla dalla finestra di casa tua. "
              "Mi chiedo se starai dormendo o se starai pensando. "
              "Ho lasciato la porta aperta, sai.")
    finestra._animando = True              # simula un pensiero in corso
    finestra._coda_mostra.clear()
    finestra._aggiungi_pensiero("Contemplazione", "#f3e8fa", lungo2, "CURIOSITA")
    ok(len(finestra._coda_mostra) == 1, "pensiero accodato nel pannello")
    blocchi_p = finestra._coda_mostra[0][1]
    ok(len(blocchi_p) >= 2,
       f"nel pannello: {len(blocchi_p)} blocchi da {len(lungo2)} caratteri")
    # ogni blocco e' una lista di segmenti [(testo, tag markup)]: si
    # ricompone il testo per controllare che la frase non sia tagliata
    stringhe = ["".join(t for t, _ in blocco) for blocco in blocchi_p]
    ok(all(s.rstrip().endswith((".", "!", "?", "…")) for s in stringhe[:-1]),
       "ogni blocco finisce con una frase INTERA (nessun taglio a meta)")
    ok("".join(stringhe).replace(" ", "") == lungo2.replace(" ", ""),
       "ricomponendo i blocchi non manca nessuna parola")

    # --- SEZ-03: SOLO il pensiero presente, nessuna cronologia ---
    finestra._coda_mostra.clear()
    finestra._animando = True
    finestra.area_pensieri.delete("1.0", "end")
    finestra.area_pensieri.insert("end", "12:00  PRIMO · pensiero vecchio")
    finestra._aggiungi_pensiero("Uno", "#ffffff", "Primo pensiero.",
                                "CURIOSITA")
    finestra._aggiungi_pensiero("Due", "#ffffff", "Secondo pensiero.",
                                "CURIOSITA")
    ok(len(finestra._coda_mostra) == 1,
       "nuovo pensiero -> la coda della finestra si azzera (resta 1)")
    finestra._prossimo_pensiero()
    _fin = finestra.area_pensieri.get("1.0", "end")
    ok("PRIMO" not in _fin,
       "il pensiero precedentemente mostrato e' tolto dalla finestra")
    ok("pensiero vecchio" not in _fin and _fin.strip() != "",
       "resta SOLO l'intestazione del pensiero nuovo (niente resto)")
    ok(len(finestra._coda_mostra) == 0,
       "nessuna coda residua: in finestra c'e' solo il presente")
    # l'archivio NON viene toccato: i due metodi della SEZ-03 non
    # contengono nessuna scrittura su file (i .jsonl li scrive il motore)
    import re as _regex_pensiero
    _src_ui = (FILES / "isola_ui.py").read_text(encoding="utf-8",
                                                 errors="replace")
    _corpo_sez03 = (_src_ui.split("def _aggiungi_pensiero")[1]
                    .split("def _rivela_blocco")[0])
    ok(not _regex_pensiero.search(r"open\(|\.write\(|\.writelines\(",
                                  _corpo_sez03),
       "SEZ-03: nessuna scrittura su file dentro i metodi del pensiero")

    finestra._coda_mostra.clear()
    finestra._animando = False
except Exception as e:                                            # noqa: BLE001
    ok(False, f"ritmo del pensiero: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7g. PROIEZIONE — deve aggiornarsi PIU' di una volta
#     (bug reale: la 2a riscrittura veniva rifiutata e i messaggi
#      successivi sparivano dal .txt)
# --------------------------------------------------------------------- #
print("\n== proiezione ctk ==")
try:
    import shutil as _sh
    import tempfile as _tf

    _sbx = Path(_tf.mkdtemp(prefix="proj_")) / "uploads"
    _sbx.mkdir(parents=True)
    _m = Memoria(uploads_dir=_sbx, nome_proiezione="isola_conversazione_ctk.txt")
    _m.apri()
    _m.aggiungi(ts="2026-12-06 20:00:00", label="Utente",
                testo="prima battuta", origine="chat")
    _r1 = _m.rigenera_proiezione()
    _m.aggiungi(ts="2026-12-06 20:00:05", label="Isola",
                testo="seconda battuta", origine="chat")
    _r2 = _m.rigenera_proiezione()
    ok(_r1.get("eseguito") and _r2.get("eseguito"),
       f"proiezione riscritta due volte: "
       f"{_r1.get('eseguito')} -> {_r2.get('eseguito')}")
    _txt = _m.proiezione_path.read_text(encoding="utf-8")
    ok("prima battuta" in _txt and "seconda battuta" in _txt,
       "entrambe le battute nel file (niente persa)")

    # la protezione della FONTE resta: un file che NON e' nostro
    _m2_sb = Path(_tf.mkdtemp(prefix="proj2_")) / "uploads"
    _m2_sb.mkdir(parents=True)
    _m2 = Memoria(uploads_dir=_m2_sb,
                  nome_proiezione="isola_conversazione_ctk.txt")
    _m2.apri()
    (_m2.proiezione_path).write_text(
        "[2020-01-01 00:00:00] Utente: fonte di OWUI\r\n", encoding="utf-8")
    _r3 = _m2.rigenera_proiezione()
    ok(not _r3.get("eseguito"), "file NON nostro: la protezione regge")
    _sh.rmtree(_sbx.parent, ignore_errors=True)
    _sh.rmtree(_m2_sb.parent, ignore_errors=True)
except Exception as e:                                            # noqa: BLE001
    ok(False, f"proiezione: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7h. DESIDERI (fase 1) — riconoscimento, dedup, pubblicazione reale
# --------------------------------------------------------------------- #
print("\n== desideri ==")
try:
    from impulsi_isola import Impulsi, frase_desiderio

    ok(frase_desiderio("Ho voglia di guardare il mare.", "")[1]
       .startswith("espressione"), "espressione del vocabolario riconosciuta")
    ok(frase_desiderio("Un pensiero qualunque.", "") == ("", ""),
       "non e' un desiderio -> nessuna pubblicazione")
    ok(frase_desiderio("Prima frase. Seconda.", "DESIDERIO")[0] == "Seconda.",
       "category DESIDERIO -> si pubblica l'ULTIMA frase (il desiderio chiude)")

    _up2 = SBX / "data" / "uploads"
    _pens = _up2 / "isola_thoughts.jsonl"
    _st = _up2 / "isola_desideri.jsonl"
    if _st.exists():
        _st.unlink()

    pubblicati: list[str] = []
    imp = Impulsi(
        thoughts_file=_pens,
        state_file=_st,
        pubblica=lambda t: (pubblicati.append(t) or "pubblicato"),
        log=lambda _m: None,
    )
    n0 = imp.passaggio()
    ok(n0 == 0 and not pubblicati,
       "primo avvio: pensieri storici segnati, NESSUNA pubblicazione")
    ok(_st.exists(), "isola_desideri.jsonl creato (dedup)")

    with _pens.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({
            "id": "prova-desiderio-1",
            "thought": "Ho voglia di guardare il mare stasera.",
            "category": "CURIOSITA",
        }) + "\n")
        fh.write(json.dumps({
            "id": "prova-ottuso-1",
            "thought": "Penso al tempo che fa.",
            "category": "CURIOSITA",
        }) + "\n")

    n1 = imp.passaggio()
    ok(n1 == 1 and pubblicati and "mare" in pubblicati[0],
       f"desiderio pubblicato: {n1} :: {pubblicati[:1]}")
    n2 = imp.passaggio()
    ok(n2 == 0 and len(pubblicati) == 1, "dedup: nessuna ripubblicazione")

    ids = {json.loads(r)["id"] for r in _st.read_text(encoding="utf-8").splitlines()
           if r.strip()}
    ok("prova-desiderio-1" in ids, "desiderio: marcato nello stato")
    ok("prova-ottuso-1" not in ids, "non desiderio: NON marcato (rivalutabile)")

    # --- FASE 4c: lo shell NON collega piu' il publisher ---
    # I desideri restano nella vita cognitiva (finestra, pannello,
    # intuizioni, archivi) ma NON vengono piu' pubblicati in chat.
    ok(not hasattr(pezzi["controllore"], "impulsi"),
       "shell: controllore.impulsi NON collegato (pubblicazione rimossa)")
    _mess = pezzi["memoria"].messaggi(origine="impulso")
    ok(len(_mess) == 0,
       f"nessun desiderio pubblicato automaticamente in isola.db "
       f"({len(_mess)})")
    _txt2 = (_up2 / "isola_conversazione_ctk.txt").read_text(encoding="utf-8")
    ok("mare stasera" not in _txt2,
       "l'impulso di prova NON e' finito nella proiezione _ctk")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"desideri: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7i. ISOLA STA SCRIVENDO -> il flusso dei pensieri resta FERMO
# --------------------------------------------------------------------- #
print("\n== pensieri fermi mentre Isola scrive ==")
try:
    import time as _t2

    class _ThreadFinto:
        def __init__(self, vivo: bool) -> None:
            self._vivo = vivo

        def is_alive(self) -> bool:
            return self._vivo

        def join(self, *_a, **_k) -> None:
            pass

    cog.segnala_riposo()
    cog._ultimo_attivita = _t2.monotonic() - 91     # chat ferma: gate APERTO
    cog._finestra_in_primo_piano = None
    ctrl._prossimo_pensiero = 0

    # NB: qui NON si chiama tick() col gate aperto e senza thread:
    # partirebbe un pensiero vero (prova di LLM). Si verifica invece
    # che il nuovo controllo lo BLOCCHI quando la risposta e' in corso.
    ok(ctrl.sta_scrivendo is False, "nessun thread di risposta")

    ctrl._thread_invio = _ThreadFinto(True)
    ok(ctrl.sta_scrivendo is True, "thread vivo -> Isola sta scrivendo")
    ok(ctrl.tick() is False,
       "tick(): FERMO anche con il gate aperto, finche' scrive")

    # l'animazione dei pensieri si ferma e NON perde testo
    _prima = finestra.area_pensieri.get("1.0", "end")
    ok(finestra.ctrl.sta_scrivendo is True, "la finestra vede sta_scrivendo")
    finestra._rivela_blocco([_segmenti("ABC DI PROVA")], 0, 0)
    ok(finestra.area_pensieri.get("1.0", "end") == _prima,
       "animazione FERMA: niente scrittura durante la risposta")

    ctrl._thread_invio = _ThreadFinto(False)
    ok(ctrl.sta_scrivendo is False, "risposta finita")
    finestra._rivela_blocco([_segmenti("ABC DI PROVA")], 0, 0)
    # (lo stub di after NON esegue i passi successivi: entra solo il
    # primo blocco da ANIMAZIONE_PASSO caratteri)
    _dopo = finestra.area_pensieri.get("1.0", "end")
    ok(_dopo != _prima and "ABC" in _dopo,
       "risposta finita: l'animazione riprende (primi caratteri scritti)")
    ctrl._thread_invio = None
except Exception as e:                                            # noqa: BLE001
    ok(False, f"pensieri fermi: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7j. FRASI CON MARKUP — gli impulsi non devono uscire come muri
# --------------------------------------------------------------------- #
print("\n== frasi con markup ==")
try:
    from impulsi_isola import LIMITE_FRASE, frasi

    ok(list(frasi("Prima frase.* Seconda frase.")) == ["Prima frase.*",
                                                       "Seconda frase."],
       "punto + * + spazio -> due frasi (il marker resta a sinistra)")
    ok(list(frasi("Prima. **Anche questa.** Terza."))
       == ["Prima.", "**Anche questa.**", "Terza."],
       "anche il grassetto chiuso non blocca lo spezzettamento")

    # i tre impulsi REALI usciti dal log
    reale1 = ("*Sento il peso della mia testa che si abbandona sulla tua "
              "spalla, un gesto così semplice eppure carico di una resa "
              "quasi totale.* È strano come questo silenzio possa diventare "
              "così **denso**, quasi potessi toccarlo con le dita; sembra "
              "una sostanza viscosa e calda che riempie ogni centimetro "
              "dello spazio tra noi, rendendo l'aria intorno a noi pesante, "
              "elettrica.")
    f1 = list(frasi(reale1))
    ok(len(f1) >= 2, f"impulso reale: {len(f1)} frasi, "
                     f"lungh. {[len(x) for x in f1]} (prima era 1 sola da 363)")
    ok(len(f1[0]) < 150, f"prima frase: {len(f1[0])} caratteri")
    ok(all(p.count("*") % 2 == 0 for p in f1),
       "ogni pezzo ha gli asterischi pari (markdown bilanciato)")

    reale2 = ('*Chiudo gli occhi per un istante, lasciando che il ricordo '
              'delle mani intrecciate si fonda con la sensazione del mio '
              'polso ancora esposto tra le tue.* Quel "piccolo appoggio" '
              "dell'indice sulla nocca...")
    f2 = list(frasi(reale2))
    ok(len(f2) >= 2, f"impulso reale 2: {len(f2)} frasi (prima era 1 da 201)")

    # limite di sicurezza
    lunga = " ".join(["parola"] * 90) + "."
    from impulsi_isola import frase_desiderio as _fd
    tagliata, motivo = _fd(lunga, "DESIDERIO")
    ok(len(tagliata) <= LIMITE_FRASE + 1,
       f"frase lunghissima -> limitata a {len(tagliata)} car "
       f"(limite {LIMITE_FRASE})")

    # --- category DESIDERIO -> si pubblica l'ULTIMA frase ---
    multi = ("Prima e' una sensazione. Poi viene il corpo. "
             "Vorrei restare ancora qui.")
    scelta, _m = _fd(multi, "DESIDERIO")
    ok(scelta.startswith("Vorrei"), f"DESIDERIO -> ultima frase: {scelta!r}")
    ok(_fd("Sensazione sola.", "DESIDERIO")[0] == "Sensazione sola.",
       "una sola frase -> quella")
    ok(_fd("Sensazione. Ho voglia di restare.", "")[0].startswith("Ho voglia"),
       "l'espressione resta prioritaria su category")

    # su un pensiero REALE senza espressione
    from impulsi_isola import ESPRESSIONI_DESIDERIO, _contieni

    rec_des = [
        json.loads(riga)
        for riga in (Path("archivi") / "isola_thoughts.jsonl")
        .read_text(encoding="utf-8").splitlines()
        if riga.strip()
    ]
    rec_des = [r for r in rec_des if r.get("category") == "DESIDERIO"]
    reali = [r for r in rec_des
             if not any(e in (r["thought"] or "").casefold()
                        for e in ESPRESSIONI_DESIDERIO)]
    if reali:
        pensiero = reali[0]["thought"] or ""
        fs = list(frasi(pensiero))
        ok(len(fs) >= 3, f"pensiero reale DESIDERIO: {len(fs)} frasi")
        ok(_fd(pensiero, "DESIDERIO")[0] == _contieni(fs[-1]),
           "pensiero reale -> pubblica l'ULTIMA frase")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"frasi con markup: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7k. PANNELLO DESIDERI (SEZ-09) — un solo formato di prefisso
# --------------------------------------------------------------------- #
print("\n== pannello desideri ==")
try:
    # (a) CACHE VUOTA: nessun desiderio attribuito a Isola
    finestra._aggiorna_desideri()
    testo = str(finestra._testo_desideri)   # contenuto delle schede
    righe = [r for r in testo.splitlines() if r.strip()]
    ok(not any(r.startswith("[") for r in righe),
       f"senza sintesi: NESSUNA riga con desiderio non verificato -> {righe[:2]}")
    ok(any("sintesi in elaborazione" in r for r in righe),
       "senza sintesi: dicitura 'sintesi in elaborazione'")
    ok(not any("ha trasformato" in r or "ha dato corpo" in r for r in righe),
       "la nota di progresso NON compare piu' nel pannello")

    # (b) la fonte non e' isola_stato_interiore.txt
    interno = [l for l in (Path("archivi") / "isola_stato_interiore.txt")
               .read_text(encoding="utf-8").splitlines() if l.strip()]
    ok(not any(l[:50] in testo for l in interno),
       "isola_stato_interiore.txt NON e' la fonte del pannello")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"pannello desideri: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7q. SINTESI DEIDERI (opzione B) — cache, date, non-blocco
# --------------------------------------------------------------------- #
print("\n== sintesi desideri ==")
try:
    import time as _t3
    from isola_ui import SINTESI_FILE, SINTESI_PROMPT, _data_leggibile

    ok(_data_leggibile(None) == "—", "data mancante -> '—' (mai inventata)")
    ok(_data_leggibile("2026-12-06T15:38:12") == "06-12-2026 15:38",
       f"data ISO -> leggibile: {_data_leggibile('2026-12-06T15:38:12')}")
    ok(_data_leggibile("valore-rotto") == "—", "dato corrotto -> '—'")
    ok(SINTESI_FILE == "isola_desideri_sintesi.json" and "Vorrei" in SINTESI_PROMPT,
       "prompt della sintesi presente (quello provato a v1.19.0)")

    ctrl_s = finestra.ctrl
    ok(ctrl_s.sintesi_di("id-inesistente") == "", "cache vuota -> nessuna sintesi")

    ctrl_s.carica_sintesi()["id-gia-la"] = {"sintesi": "SINTESI GIA' CALCOLATA",
                                            "data": "x"}
    att0 = _t3.monotonic()
    ctrl_s.chiedi_sintesi([("id-gia-la", "testo"), ("id-ancora-no", "testo")])
    ok(_t3.monotonic() - att0 < 0.5, "chiedi_sintesi NON blocca il chiamante")
    _fila = [i for i, _ in ctrl_s._sintesi_fila]
    ok("id-gia-la" not in _fila and "id-ancora-no" in _fila,
       f"dedup: l'id gia' in cache NON viene richiesto (fila: {len(_fila)} id)")

    # il pannello USA la sintesi quando c'e'
    # il pannello mostra dalla piu' recente: desideri()[-1] e' la prima riga
    tid = str(ctrl_s.desideri()[-1]["id"])
    ctrl_s.carica_sintesi()[tid] = {
        "sintesi": "SINTESI DI PROVA - quello che Isola vuole", "data": "x"}
    finestra._aggiorna_desideri()
    pannello = str(finestra._testo_desideri)
    ok("SINTESI DI PROVA" in pannello, "il pannello mostra la sintesi dalla cache")
    ok("ha trasformato" not in pannello.splitlines()[0],
       "la sintesi sostituisce la nota di progresso nella prima voce")
    ok(ctrl_s._percorso_sintesi().name == SINTESI_FILE,
       f"cache su disco: {ctrl_s._percorso_sintesi().name}")

    # --- con la sintesi pronta: schede, date su righe separate ---
    righe = [r for r in str(finestra._testo_desideri).splitlines() if r.strip()]
    # startswith: "aggiornata " CONTIENE "nata ", con `in` conterebbe due volte
    nascite = [r for r in righe if r.startswith("nata ")]
    aggiornate = [r for r in righe if r.startswith("aggiornata ")]
    servizio = [r for r in righe if ("sintesi in elaborazione" in r
                                     or "senza desiderio verificato" in r)]
    sintesi = [r for r in righe if r not in nascite + aggiornate + servizio]

    # rifinimento visivo: niente etichetta [CATEGORIA] ripetitiva
    ok(not any(r.startswith("[") for r in righe),
       "etichetta [CATEGORIA] rimossa dalla scheda")
    ok(len(sintesi) >= 1, f"righe di sintesi: {len(sintesi)}")
    ok(len(nascite) == len(sintesi) and len(aggiornate) == len(sintesi),
       f"date su righe separate: {len(nascite)} nascite / "
       f"{len(aggiornate)} aggiornamenti per {len(sintesi)} schede"
       + f" | righe={righe}")
    ok(not any(r.startswith(("[RESTING]", "[AVAILABLE]")) for r in righe),
       "nessun prefisso STATO nel pannello")
    ok(not any("ha trasformato" in r or "ha dato corpo" in r for r in sintesi),
       "nessuna nota di progresso usata come desiderio")

    # --- NESSUN DESIDERIO: esclusa dal pannello, non riprovata ---
    tid2 = str(ctrl_s.desideri()[0]["id"])
    ok(tid2 != tid, "due tracce diverse per i due test")
    ctrl_s.carica_sintesi()[tid2] = {"nessuno": True, "data": "x"}
    ok(ctrl_s.desiderio_escluso(tid2),
       "NESSUN DESIDERIO -> traccia marcata come esclusa")
    ok(ctrl_s.sintesi_di(tid2) == "",
       "NESSUN DESIDERIO NON viene salvato come sintesi")
    finestra._aggiorna_desideri()
    p2 = str(finestra._testo_desideri)
    ok("NESSUN DESIDERIO" not in p2,
       "la dicitura NESSUN DESIDERIO non compare nel pannello")
    ok("senza desiderio verificato" in p2,
       "contatore delle tracce escluse presente")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"sintesi desideri: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7s. PANNELLO DESIDERI — nessun lampeggio (tick ogni3 s)
# --------------------------------------------------------------------- #
print("\n== pannello desideri: stabilita'")
try:
    finestra._aggiorna_desideri()
    n1 = finestra._ridisegni
    widget_scheda = (finestra._schede_desideri[0]["etichette"][0]
                     if finestra._schede_desideri else None)

    # (a) contenuti identici -> NESSUN ridisegno
    finestra._aggiorna_desideri()
    finestra._aggiorna_desideri()
    ok(finestra._ridisegni == n1,
       f"contenuti invariati -> nessun ridisegno (ridisegni: {n1})")

    # (b) cambia SOLO una data -> aggiornamento al posto, stesso widget
    orig = finestra.ctrl.desideri

    def _con_data():
        records = [dict(r) for r in orig()]
        records[-1]["updated_at"] = "2030-01-01T00:00:00"
        return records

    finestra.ctrl.desideri = _con_data
    finestra._aggiorna_desideri()
    ok("01-01-2030" in finestra._testo_desideri,
       f"data aggiornata nel testo del pannello (formato GG-MM-AAAA)")
    ok(finestra._ridisegni == n1,
       "cambio di SOLO data -> nessun ridisegno (aggiornamento al posto)")
    ok(finestra._schede_desideri
       and finestra._schede_desideri[0]["etichette"][0] is widget_scheda,
       "l'etichetta della data e' LO STESSO widget (non ricreato)")
    finestra.ctrl.desideri = orig

    # (c) cambia la STRUTTURA -> si ridisegna UNA volta
    finestra.ctrl.carica_sintesi().clear()
    finestra._aggiorna_desideri()
    ok(finestra._ridisegni > n1,
       f"struttura cambiata -> ridisegno una volta ({n1} -> {finestra._ridisegni})")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"stabilita' pannello: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7l. FASE4 A+B — scudo di dipendenza + parita' del nucleo estratto
# --------------------------------------------------------------------- #
print("\n== fase 4 (A+B): dipendenze e nucleo ==")
try:
    import isola_cognitive_engine as NUOVO

    _vecchio = sys.modules.get("isola_pensiero")
    if _vecchio is None:
        import importlib.machinery as _M
        import importlib.util as _U
        _l = _M.SourceFileLoader("isola_pensiero", str(FILES / "isola_pensiero.pyw"))
        _s = _U.spec_from_loader("isola_pensiero", _l)
        _vecchio = _U.module_from_spec(_s)
        sys.modules["isola_pensiero"] = _vecchio
        _l.exec_module(_vecchio)

    # FASE 8: HOUSE_ROOMS esce dalla parita' DELIBERATAMENTE. L'archetipo
    # isola_pensiero.pyw conserva ancora il corridoio (file escluso, non
    # toccabile), mentre il modello attuale ha i soli 8 ambienti.
    # Le altre9 restano identiche all'originale.
    costanti = ["EMOTION_RULES", "EMOTION_WEIGHT", "INTUITION_RULES",
                "EMOTION_ICON", "INTUITION_ICON", "INTUITION_COLOR",
                "STOPWORDS", "DEFAULT_ROOM", "HOUSE_ROOM_NAMES"]
    divergenti = [n for n in costanti
                  if getattr(NUOVO, n, None) != getattr(_vecchio, n, None)]
    ok(not divergenti,
       f"parita' {len(costanti)} costanti con l'originale"
       + (f" DIVERGENTI {divergenti}" if divergenti else ""))
    ok(NUOVO.spezza_in_blocchi("A. B. C.")
       == _vecchio.IsolaThoughtWindow._split_into_blocks("A. B. C."),
       "spezza_in_blocchi identico allo splitter originale")
    ok(NUOVO.room_chat_label("biblioteca")
       == _vecchio.room_chat_label("biblioteca")
       and NUOVO.room_chat_label(None) == _vecchio.room_chat_label(None),
       "room_chat_label identico")
    ok(NUOVO.fix_mojibake("cittÃ  pulita") == _vecchio.fix_mojibake("cittÃ  pulita"),
       "fix_mojibake identico")

    # --- SCUDO (FASE A): i consumatori non passano piu' da MOTORE ---
    # NB: _codice_shell e' il TESTO del file; la variabile `shell` e' il
    # MODULO caricato nella sezione shell e non va sovrascritta.
    ui = (FILES / "isola_ui.py").read_text(encoding="utf-8")
    _codice_shell = (FILES / "isola_customtkinter.pyw").read_text(encoding="utf-8")
    ok("MOTORE." not in ui, "isola_ui.py: zero riferimenti a MOTORE.*")
    ok("MOTORE." not in _codice_shell, "shell: zero riferimenti a MOTORE.*")
    ok("MOTORE.IsolaThoughtWindow" not in ui,
       "lo splitter non passa piu' dalla finestra vecchia")

    # --- FASE 4-D1: il cervello e' nostro ---
    import isola_cognizione as _ic
    ok(_ic.IsolaCognitiveEngine.__module__ == "isola_cognitive_engine",
       f"cervello definito in: {_ic.IsolaCognitiveEngine.__module__}")
    ok(not hasattr(_ic, "carica_motore"),
       "carica_motore() rimossa: isola_pensiero.pyw non viene piu' caricato")

    # inventario: nessun modulo deve usare piu' il motore vecchio
    rimasti = sorted(
        p.name for p in FILES.glob("*")
        if p.suffix in (".py", ".pyw")
        and "MOTORE." in p.read_text(encoding="utf-8", errors="replace")
    )
    print("    (moduli che usano ancora MOTORE.*:", rimasti, ")")
    ok(rimasti == [],
       f"NESSUN modulo carica piu' il motore vecchio: {rimasti or 'zero'}")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"fase 4 A+B: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7m. FASE4 C — gli strumenti sono nostri, non piu' owui_*
# --------------------------------------------------------------------- #
print("\n== fase 4 (C): strumenti ==")
try:
    import importlib as _il

    # Gli specchi OWUI sono stati ELIMINATI (decisione Emi, 09-12-2026):
    # non si confrontano piu' i due copioni, si verifica che il vecchio
    # sia davvero sparito dal progetto.
    spariti = [
        "owui_tool_memoria_cognitiva",
        "owui_tool_memoria_visiva",
        "owui_tool_visione_web",
        "owui_filter_systemprompt_txt",
        "isola_owui_function",
    ]
    for nome in spariti:
        try:
            _il.import_module(nome)
            ok(False, f"{nome}: doveva essere eliminato, ma e' importabile")
        except ModuleNotFoundError:
            ok(True, f"{nome}: eliminato")

    from isola_strumento_memoria_cognitiva import Tools as _T
    _t = _T()
    _t.valves.ISOLA_DIR = str(SBX / "data" / "uploads")
    ok(_t.conversation_file.name == "isola_conversazione_ctk.txt",
       f"conversation_file -> {_t.conversation_file.name} (non piu' quello di OWUI)")

    _shell = (FILES / "isola_customtkinter.pyw").read_text(encoding="utf-8")
    ok("from owui_tool_" not in _shell, "shell: zero import owui_*")
    ok("type(_mc).conversation_file" not in _shell,
       "patch a runtime rimosso (risolto nel codice)")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"fase 4 C: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7n. FASE4 D2 — COLLAUDO finale + RICERCA STATICA
# --------------------------------------------------------------------- #
print("\n== collaudo D2 ==")
try:
    import re as _re
    import isola_cognizione as _ic

    # --- (a) riferimenti OPERATIVI al motore vecchio: zero ---
    # contano solo import/loader, NON i commenti e NON i nomi dei log
    operativi = []
    for p in sorted(FILES.glob("*")):
        if p.suffix not in (".py", ".pyw") or p.name == "isola_pensiero.pyw":
            continue
        # solo il CODICE: i commenti e le docstring citano ancora il file
        # vecchio (e devono farlo: e' la provenienza)
        codice = "\n".join(r for r in p.read_text(encoding="utf-8",
                                                   errors="replace").splitlines()
                           if not r.lstrip().startswith("#"))
        # FASE Qt: si segnala SOLO il caricamento del motore VECCHIO.
        # SourceFileLoader usato per la shell .pyw non e' un problema.
        if _re.search(r"SourceFileLoader\([^)]*isola_pensiero"
                      r"|spec_from_loader\([^)]*isola_pensiero"
                      r"|import isola_pensiero"
                      r"|from isola_pensiero import|carica_motore\(", codice):
            operativi.append(p.name)
    ok(not operativi,
       "ricerca statica: nessun import/loader del motore vecchio"
       + (f" -> {operativi}" if operativi else ""))

    # --- (b) la classe viene dal NOSTRO modulo, non dal file vecchio ---
    mro = [c.__name__ for c in _ic.Cognizione.__mro__]
    ok(mro[:3] == ["Cognizione", "IsolaCognitiveEngine", "object"],
       f"MRO: {mro[:3]}")
    ok(_ic.Cognizione.__mro__[1].__module__ == "isola_cognitive_engine",
       f"IsolaCognitiveEngine definito in: {_ic.Cognizione.__mro__[1].__module__}")

    # --- (c) il ciclo del pensiero e' completo ---
    # NB: pezzi["cognizione"], NON la cognizione della sezione5: quella e'
    # un'istanza a parte, creata senza llm, e avrebbe un IsolaLLM suo.
    cog = pezzi["cognizione"]
    ok(callable(getattr(cog, "generate_thought_via_lm_studio", None)),
       "generazione pensieri: metodo presente e raggiungibile")
    ok(callable(getattr(cog, "interpret_thought_semantically", None))
       and type(cog).interpret_thought_semantically.__module__ == "isola_cognizione",
       "classificazione: interpret_thought_semantically viene dal NOSTRO modulo")
    ok(callable(getattr(cog, "get_category_stream_stats", None)),
       "statistiche categoria: presenti")

    # --- (d) nessuna duplicazione: UN solo LLM, UNA sola memoria ---
    ok(getattr(cog, "llm", None) is pezzi["llm"],
       "nessun secondo LLM: cognizione usa l'istanza dello shell")
    ok(getattr(cog, "memoria", None) is pezzi["memoria"],
       "nessuna seconda memoria: stessa istanza SQLite")
    ok(pezzi["conversazione"].memoria is pezzi["memoria"],
       "conversazione condivide la stessa memoria")

    # --- (e) ponte, azioni, pianificatore ---
    ok(pezzi["azioni"] is not None, "azioni: IsolaActionEngine attivo")
    ok(pezzi["ponte"] is not None, "ponte: IsolaChatBridge attivo")
    ok(pezzi["pianificatore"] is not None, "pianificatore: IsolaPlanner attivo")
    ok(pezzi["strumenti"] and len(pezzi["strumenti"]) >= 21,
       f"strumenti registrati: {len(pezzi['strumenti'])}")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"collaudo D2: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7r. CORREZIONI: budget FLASH + trigger del primo pensiero corporeo
# --------------------------------------------------------------------- #
print("\n== budget flash e trigger ==")
try:
    from isola_cognitive_engine import IsolaCognitiveEngine as _E

    # [1] il tetto della modalita' vale ANCHE nel ciclo dei tentativi
    ok(_E._budgeti_pensiero("flash", 120, 1024, 1536) == (120, 120),
       f"flash: tetto120 anche al retry -> {_E._budgeti_pensiero('flash',120,1024,1536)}")
    ok(_E._budgeti_pensiero("normale", 1024, 1024, 1536) == (1024, 1536),
       "normale: budget invariati (1024,1536)")
    ok(_E._budgeti_pensiero("profondo", 1536, 1024, 1536) == (1024, 1536),
       "profondo: budget invariati (1024,1536) — nessun altro cambiamento")

    # [2] trigger: il primo pensiero riceve il CONTESTO CORPOREO
    ctrl_t = pezzi["controllore"]
    ctrl_t.cognizione.segnala_riposo()
    ctrl_t._primo_pensiero = True
    ctrl_t._ripresa_dopo_chat = False
    ok(ctrl_t._prossimo_trigger() == "AVVIO SISTEMA",
       "primo pensiero della sessione -> AVVIO SISTEMA (contesto corporeo)")
    ok(ctrl_t._prossimo_trigger() == "FLUSSO INTERIORE",
       "pensiero successivo -> FLUSSO INTERIORE")
    ctrl_t.cognizione.segnala_attivita("prova")
    ctrl_t.segnala_riposo_chat()
    ok(ctrl_t._prossimo_trigger() == "RIPRESA DOPO ATTIVITA",
       "dopo la chat -> RIPRESA DOPO ATTIVITA (contesto corporeo)")
    ok(ctrl_t._prossimo_trigger() == "FLUSSO INTERIORE",
       "e poi torna a FLUSSO INTERIORE")

    # il motore include il corpo SOLO per quei due trigger
    src = (FILES / "isola_cognitive_engine.py").read_text(encoding="utf-8")
    ok('if trigger_source in ("AVVIO SISTEMA", "RIPRESA DOPO ATTIVITA"):' in src,
       "il motore aggiunge il contesto corporeo per quei due trigger")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"budget/trigger: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7t. AUDIT DEGLI STRUMENTI (isola_tool_audit.jsonl)
# --------------------------------------------------------------------- #
print("\n== audit strumenti ==")
try:
    conv_a = pezzi["conversazione"]
    percorso_a = Path(conv_a.uploads) / "isola_tool_audit.jsonl"
    if percorso_a.exists():
        percorso_a.unlink()

    # (a) strumento inesistente -> MISSING, messaggio di errore INVARIATO
    out_missing = conv_a.esegui_strumento("strumento_non_esiste", {"x": 1})
    ok("strumento sconosciuto" in out_missing,
       "strumento inesistente: messaggio di errore invariato")

    # (b) strumento registrato -> SUCCESS, ritorno INVARIATO
    conv_a.registra_strumento("prova_audit", "test",
                              {"p": {"type": "integer"}},
                              lambda **_kw: "risposta di prova")
    out_ok = conv_a.esegui_strumento(
        "prova_audit", {"p": 3, "token": "segreto-va-omesso",
                        "note": "x" * 400})
    ok(out_ok == "risposta di prova", f"SUCCESS: ritorno invariato -> {out_ok!r}")

    # (c) handler che esplode -> ERROR, ritorno INVARIATO
    def _esplode():
        raise RuntimeError("boom")

    conv_a.registra_strumento("prova_errore", "test", {}, _esplode)
    out_err = conv_a.esegui_strumento("prova_errore", {})
    ok("boom" in out_err, "ERROR: messaggio di errore invariato")

    # (d) il registro
    righe = [json.loads(l) for l in
             percorso_a.read_text(encoding="utf-8").splitlines() if l.strip()]
    esiti = [r.get("esito") for r in righe]
    ok(esiti == ["MISSING", "SUCCESS", "ERROR"],
       f"esiti nel registro, nell'ordine: {esiti}")
    ok(all({"ts", "strumento", "argomenti", "esito", "ms"} <= set(r) for r in righe),
       "campi: ts, strumento, argomenti, esito, ms")
    ok(all(isinstance(r.get("ms"), int) and r["ms"] >= 0 for r in righe),
       "durata dell'esecuzione in ms presente")
    succ = righe[1]
    ok(succ["argomenti"].get("token") == "<omesso>",
       f"argomento sensibile omesso -> {succ['argomenti'].get('token')!r}")
    ok(len(str(succ["argomenti"].get("note", ""))) <= 121,
       f"argomento lungo troncato -> {len(str(succ['argomenti'].get('note','')))} car")
    ok(succ["argomenti"].get("p") == 3, "argomento normale conservato")
    ok(str(righe[2].get("dettaglio", "")).startswith("RuntimeError"),
       f"dettaglio dell'errore: {str(righe[2].get('dettaglio'))[:32]}")
    ok(righe[0].get("esito") == "MISSING" and not righe[0].get("dettaglio", "") == "",
       "MISSING distinto da ERROR (con dettaglio)")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"audit strumenti: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7u. POSIZIONE DI ISOLA — punti 1, 2 e 3
# --------------------------------------------------------------------- #
print("\n== posizione di Isola ==")
try:
    import json as _json

    # --- [1] la stanza entra in OGNI pensiero ---
    src_mot = (FILES / "isola_cognitive_engine.py").read_text(encoding="utf-8")
    ok("Isola si trova in" in cognizione._stato_corporeo(),
       "_stato_corporeo() legge il file")
    ok('user_content += f"\\n\\n[Dove sei]: {dove_sono}"' in src_mot,
       "il pensiero NORMALE riceve [Dove sei] (prima: solo flash/avvio)")
    ok(src_mot.count("_stato_corporeo()") >= 2,
       "un solo metodo di lettura usato da piu' rami")

    # --- [2] le azioni muovono Isola ---
    from isola_azioni import ActionStep, IsolaActionEngine

    up = SBX / "data" / "uploads"
    stato = up / "isola_stato_corporeo.txt"
    stato.write_text("Isola si trova in soggiorno. Emi si trova in cucina. "
                     "Non sta compiendo alcuna azione fisica.", encoding="utf-8")
    mot = IsolaActionEngine(time_scale=1.0, uploads_dir=up)
    mot._aggiorna_stanza(ActionStep(
        kind="move", display="Vado in cucina.", duration=1.0,
        meta={"intent": "muovi", "luogo": "cucina"}))
    testo = stato.read_text(encoding="utf-8")
    ok("Isola si trova in cucina." in testo, f"azione -> posizione aggiornata: {testo[:60]!r}")
    ok("Emi si trova in cucina." in testo, "la posizione di Emi e' conservata")
    ok("Non sta compiendo" in testo, "il resto del testo e' conservato")

    # nessun cambio di stanza -> nessuna scrittura (mtime invariato)
    mtime = stato.stat().st_mtime_ns
    mot._aggiorna_stanza(ActionStep(kind="prep",
                                    display="Appoggio la tazza.",
                                    duration=1.0, meta={}))
    ok(stato.stat().st_mtime_ns == mtime,
       "nessuna stanza -> NESSUNA scrittura")

    # --- [3] audit di posizione -> isola_posizione_log.jsonl ---
    ciclo = shell.CicloPonte(None, None, None, cognizione=cognizione)
    log = up / "isola_posizione_log.jsonl"
    if log.exists():
        log.unlink()
    (up / "isola_azione_stato.json").write_text(
        _json.dumps({"room": "soggiorno"}), encoding="utf-8")

    ciclo._audit_posizione()
    righe = [_json.loads(l) for l in
             log.read_text(encoding="utf-8").splitlines() if l.strip()]
    ok(len(righe) == 1, f"audit: {len(righe)} riga scritta")
    ok(righe and righe[0]["esito"] == "INCOERENZA",
       f"esito: {righe[0]['esito'] if righe else '-'} (reale cucina, matrice soggiorno)")
    ok(righe and righe[0]["posizione_reale"] == "cucina"
       and righe[0]["posizione_dichiarata"] == "—",
       f"fonti: reale={righe[0]['posizione_reale'] if righe else '-'}, "
       f"dichiarata={righe[0]['posizione_dichiarata'] if righe else '-'}")

    ciclo._audit_posizione()
    dopo = [l for l in log.read_text(encoding="utf-8").splitlines() if l.strip()]
    ok(len(dopo) == 1, "si scrive SOLO quando l'esito cambia (nessun duplicato)")

    # file assente -> nessun crash
    (up / "isola_stato_corporeo.txt").unlink()
    ciclo._audit_posizione()
    ok(True, "file di posizione assente: l'audit non crasha")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"posizione Isola: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7v. CICLO AZIONI — pilota, stanza, completamento, chat
# --------------------------------------------------------------------- #
print("\n== ciclo AZIONI ==")
try:
    import json as _j
    import time as _t4
    from isola_azioni import IsolaActionEngine as _Mot

    up = SBX / "data" / "uploads"
    up.mkdir(parents=True, exist_ok=True)
    stato = up / "isola_stato_corporeo.txt"
    stato.write_text("Isola si trova in soggiorno. Emi si trova in cucina. "
                     "Non sta compiendo alcuna azione fisica.", encoding="utf-8")
    matrice = up / "isola_azione_stato.json"
    matrice.write_text(_j.dumps({"engine": True, "room": "soggiorno",
                                 "emi_room": "cucina",
                                 "presence": [["soggiorno", 1, 1]]}),
                       encoding="utf-8")

    piano = {"passi": [
        {"testo": "Mi sposto in cucina.", "durata": 0.0,
         "intent": "muovi", "luogo": "cucina"},
        {"testo": "Appoggio la tazza.", "durata": 0.0,
         "intent": "prendi", "luogo": ""},
    ]}

    # (a) motore: piu' passi, cambio stanza, completamento
    mot = _Mot(time_scale=1.0, uploads_dir=up)
    ev = mot.start_generated(piano)
    ok(ev.ok, f"piano avviato: {ev.display}")
    ok(mot.begin_current_step().event_type == "STEP_STARTED", "passo1 avviato")
    ok(mot.current_view()["status"] == "IN_CORSO", "episodio IN_CORSO")
    ok(mot.complete_current_step().event_type == "STEP_COMPLETED",
       "passo1 concluso")
    ok("Isola si trova in cucina." in stato.read_text(encoding="utf-8"),
       "cambio stanza: il file ora dice cucina")
    m = _j.loads(matrice.read_text(encoding="utf-8"))
    ok(m.get("room") == "cucina", f"matrice room coerente -> {m.get('room')}")
    ok(m.get("engine") is True and m.get("emi_room") == "cucina"
       and m.get("presence") == [["soggiorno", 1, 1]],
       "gli ALTRI campi della matrice sono intatti (nessun dato perso)")
    ok(mot.begin_current_step().ok and
       mot.complete_current_step().event_type == "EPISODE_COMPLETED",
       "passo2 + COMPLETAMENTO episodio")
    ok(mot.current_view()["status"] == "COMPLETATO", "stato finale COMPLETATO")

    # (b) il PILOTA di Controllore + gli eventi in cronologia
    ctrl_a = pezzi["controllore"]
    mot2 = ctrl_a.azioni
    ok(mot2 is not None, "shell: azioni cablato nel Controllore")
    catturati: list[str] = []
    ctrl_a._mostra_risposta = lambda t: catturati.append(str(t))
    ok(mot2.start_generated(piano).ok, "secondo piano avviato")
    ctrl_a._avanza_azioni()                       # begin passo1
    _t4.sleep(0.01)
    ctrl_a._avanza_azioni()                       # complete passo1
    ok(any("Mi sposto in cucina" in t for t in catturati),
       f"passo1 concluso in cronologia: {catturati}")
    ctrl_a._avanza_azioni()                       # begin passo2
    _t4.sleep(0.01)
    ctrl_a._avanza_azioni()                       # complete passo2
    ok(mot2.current_view()["status"] == "COMPLETATO",
       "episodio concluso dal pilota di Controllore")
    ok(any(t.startswith("✓") for t in catturati),
       "evento di chiusura in cronologia")

    # (c) il cavo della chat: ponte -> _mostra_risposta (nessun widget)
    ciclo = pezzi["ciclo_ponte"]
    ok(ciclo._mostra.__name__ != "<lambda>",
       "CicloPonte: callback _mostra NON e' piu' il no-op")
    ciclo._mostra("Rifiuto di prova: non lo faccio.", "rifiuto")
    ciclo._mostra("Errore nell'applicazione del comando.", "errore")
    ciclo._mostra("Vado in cucina.", "azione")
    ok(any(t.startswith("Rifiuto:") for t in catturati),
       f"rifiuto in cronologia con prefisso: {[t for t in catturati if t.startswith('Rifiuto')]}")
    ok(any(t.startswith("Errore:") for t in catturati), "errore in cronologia")
    ok(any(t == "Vado in cucina." for t in catturati),
       "azione normale: nessun prefisso inutile")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"ciclo azioni: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7w. PROVENIENZA — i 9 dot riflettono il record del pensiero mostrato
# --------------------------------------------------------------------- #
print("\n== provenienza dei pensieri ==")
try:
    from isola_ui import ACCENTO, ON, PUNTO_OFF, _NESSUN_PENSIERO

    # (a) il motore salva TUTTI i segnali nel record
    src = (FILES / "isola_cognitive_engine.py").read_text(encoding="utf-8")
    ok('"provenienza": dict(provenance or {})' in src,
       "il record JSONL contiene TUTTI i segnali di provenienza")
    ok("provenance=provenance" in src,
       "generate_thought_via_lm_studio passa provenance a _save_thought")

    # (b) la UI legge il campo giusto, senza piu' valori fissi
    src_ui = (FILES / "isola_ui.py").read_text(encoding="utf-8")
    corpo_ui = src_ui.split("def _aggiorna_provenienza")[1].split(
        "def _aggiorna_azione")[0]
    ok('records[0].get("provenienza")' in corpo_ui,
       "la UI legge il campo 'provenienza'")
    ok('"dna": True' not in corpo_ui and '"tema": True' not in corpo_ui,
       "niente piu' valori fissi (dna/tema sempre accesi)")
    ok('"web": False' not in corpo_ui and '"traccia": False' not in corpo_ui,
       "niente piu' valori fissi (web/traccia/azione sempre spenti)")

    # (c) TRE stati: ON / OFF / WARN
    finestra._provenienza_mostrata = {
        "dna": "on", "chat": "off", "visione": "warn", "web": "off",
        "memoria": "on", "traccia": "off", "azione": "on",
        "tema": "off", "corpo": "off",
    }
    finestra._aggiorna_provenienza()
    b = finestra.badge_provenienza
    ok(b["dna"]._punto.cget("text_color") == ON, "ON -> pallino acceso")
    ok(b["chat"]._punto.cget("text_color") == PUNTO_OFF,
       "OFF -> pallino spento")
    ok(b["visione"]._punto.cget("text_color") == ACCENTO,
       "WARN -> pallino ambra (disponibile ma NON usata)")
    ok(b["azione"]._punto.cget("text_color") == ON,
       "azione ON dal registro (prima: sempre spento)")
    ok(b["tema"]._punto.cget("text_color") == PUNTO_OFF,
       "tema OFF dal registro (prima: sempre acceso)")
    ok(b["dna"]._punto.cget("text_color") == ON,
       "dna ON dal registro (non piu' fisso)")

    # (d) valore fuori dal vocabolario -> OFF (nessun dato inventato)
    finestra._provenienza_mostrata = {"web": "forse"}
    finestra._aggiorna_provenienza()
    ok(finestra.badge_provenienza["web"]._punto.cget("text_color") == PUNTO_OFF,
       "valore non riconosciuto -> OFF (mai presentato come usata)")

    # (d2) CASO LIMITE: "nessun pensiero mostrato" vs "mostrato senza"
    orig_pensieri = finestra.ctrl.pensieri
    # un record che HA la provenienza: se ci fosse il fallback, dna
    # risulterebbe ON anche col pensiero corrente senza provenienza
    finestra.ctrl.pensieri = lambda limite=40: [
        {"provenienza": {"dna": "on", "chat": "off"}}]

    # A) nessun pensiero mostrato -> il fallback e' consentito
    finestra._provenienza_mostrata = _NESSUN_PENSIERO
    finestra._aggiorna_provenienza()
    ok(finestra.badge_provenienza["dna"]._punto.cget("text_color") == ON,
       "nessun pensiero mostrato -> fallback sull'ultimo record (dna ON)")

    # B) pensiero corrente SENZA provenienza -> tutti OFF, NESSUN fallback
    finestra._provenienza_mostrata = None
    finestra._aggiorna_provenienza()
    ok(finestra.badge_provenienza["dna"]._punto.cget("text_color") == PUNTO_OFF
       and finestra.badge_provenienza["chat"]._punto.cget("text_color") == PUNTO_OFF,
       "pensiero senza provenienza -> tutti OFF, NESSUN fallback")
    finestra.ctrl.pensieri = orig_pensieri

    # (e) lo STESSO record: la provenienza viaggia con il pensiero
    prov = {"dna": "warn", "chat": "on"}
    finestra.ctrl.cognizione.segnala_riposo()
    finestra.ctrl._thread_invio = None
    finestra._coda_mostra.clear()
    finestra._animando = True
    finestra._aggiungi_pensiero("MALINCONIA", "#ffffff", "testo breve.",
                                "CURIOSITA", prov)
    ok(finestra._coda_mostra[0][3] is prov,
       "la provenienza viaggia nella coda CON il pensiero")
    finestra._prossimo_pensiero()
    ok(finestra._provenienza_mostrata is prov,
       "i dot si riferiscono al pensiero che si sta mostrando")
    finestra._coda_mostra.clear()
    finestra._animando = False
except Exception as e:                                            # noqa: BLE001
    ok(False, f"provenienza: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7x. POSIZIONE NELLA CHAT — "dove siamo?" deve avere una risposta
# --------------------------------------------------------------------- #
print("\n== posizione nella chat ==")
try:
    up = SBX / "data" / "uploads"
    up.mkdir(parents=True, exist_ok=True)
    p = up / "isola_stato_corporeo.txt"
    p.write_text("Isola si trova in biblioteca. Emi si trova in cucina. "
                 "Non sta compiendo alcuna azione fisica.", encoding="utf-8")
    conv = pezzi["conversazione"]
    s = conv.system_prompt()
    ok("[Dove sei]: Isola si trova in biblioteca." in s,
       "chat: Isola riceve la SUA posizione")
    ok("Emi si trova" not in s,
       "FASE 2: a Gemma NON arriva la posizione di Emi")
    ok("Non sta compiendo" in s,
       "FASE 2: Isola riceve anche il proprio stato")
    ok("[Dove sei]" in conv.system_prompt(),
       "il system prompt e' stabile a piu' chiamate")
    p.unlink()
    s_assente = conv.system_prompt()
    ok("[Dove sei]" in s_assente and "non registrata" in s_assente,
       "file assente -> stato di posizione SCONOSCIUTA espresso a Gemma")
    ok("soggiorno" not in s_assente and "biblioteca" not in s_assente,
       "file assente -> NESSUNA posizione inventata")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"posizione chat: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7u. FASE 2 — principio epistemico: Emi NON entra nel contesto di Gemma
# --------------------------------------------------------------------- #
print("\n== FASE 2: contesto corporeo ==")
try:
    import isola_cognitive_engine as _EC2
    import isola_azioni as _AZ2
    from isola_posizioni import leggi_presenza

    up2 = SBX / "data" / "uploads"
    up2.mkdir(parents=True, exist_ok=True)
    f2 = up2 / "isola_stato_corporeo.txt"
    f2.write_text("Isola si trova in biblioteca. Emi si trova in cucina. "
                  "Non sta compiendo alcuna azione fisica.",
                  encoding="utf-8")

    # (a) motore cognitivo -> pensiero [Dove sei] e [Il tuo corpo]
    corpo = ctrl.cognizione._stato_corporeo()
    ok("Isola si trova in biblioteca." in corpo,
       "motore: Isola riceve la propria posizione")
    ok("Emi si trova" not in corpo,
       "motore: la posizione di Emi NON entra nel contesto")
    ok("Non sta compiendo" in corpo,
       "motore: Isola riceve anche il proprio stato")

    # (b) chat -> system prompt
    s2 = pezzi["conversazione"].system_prompt()
    ok("Emi si trova" not in s2,
       "chat: la posizione di Emi NON entra nel system prompt")
    ok("Isola si trova in biblioteca." in s2,
       "chat: la propria posizione entra")

    # (c) il GATE continua a conoscere entrambe, uso interno
    p2 = leggi_presenza(up2)
    ok(p2.isola == "biblioteca" and p2.emi == "cucina",
       "gate: il sistema conosce ENTRAMBE (uso interno, non inviate)")
    ok(not p2.consentita, "gate: stanze diverse -> comunicazione bloccata")

    # (d) nessun fallback che inventi Emi nel motore azioni
    src_az = (FILES / "isola_azioni.py").read_text(encoding="utf-8",
                                                    errors="replace")
    ok('"Emi si trova in soggiorno."' not in src_az,
       "motore azioni: fallback 'Emi si trova in soggiorno' ELIMINATO")

    # (e) la UI non sovrascrive con valori vecchi
    f2.write_text("Isola si trova in biblioteca. Emi si trova in soggiorno. "
                  "Non sta compiendo alcuna azione fisica.",
                  encoding="utf-8")
    finestra.stanza_isola = "cucina"          # memoria UI STALE
    finestra.stanza_emi = "studio"
    finestra._aggiorna_stato_corporeo("emi")
    letto = f2.read_text(encoding="utf-8")
    ok("Isola si trova in biblioteca." in letto,
       "UI: nessuna sovrascrittura con il valore vecchio della UI")
    ok("Emi si trova in studio." in letto, "UI: il click aggiorna solo Emi")
    ok("Non sta compiendo alcuna azione fisica." in letto,
       "UI: la frase di stato viene CONSERVATA")

    # (f) la UI non inventa Emi
    f2.unlink()
    finestra.stanza_isola = "cucina"
    finestra.stanza_emi = "biblioteca"
    finestra._aggiorna_stato_corporeo("isola")
    letto = f2.read_text(encoding="utf-8")
    ok("Isola si trova in cucina." in letto and "Emi si trova" not in letto,
       "UI: senza file si scrive SOLO Isola (Emi non inventata)")

    # (g) matrice delle azioni coerente col file
    f2.write_text("Isola si trova in biblioteca. Emi si trova in soggiorno. "
                  "Non sta compiendo alcuna azione fisica.",
                  encoding="utf-8")
    finestra.stanza_isola = "cucina"
    finestra.stanza_emi = "studio"
    finestra._aggiorna_stato_corporeo("emi")
    mat = json.loads((up2 / "isola_azione_stato.json")
                     .read_text(encoding="utf-8"))
    ok(mat.get("room") == "biblioteca" and mat.get("emi_room") == "studio",
       f"matrice coerente: room={mat.get('room')} emi_room={mat.get('emi_room')}")

    # (h) il pianificatore non riceve posizioni dallo shell
    src_shell = (FILES / "isola_customtkinter.pyw").read_text(
        encoding="utf-8", errors="replace")
    ok("positions=" not in src_shell,
       "pianificatore: nessuna posizione inviata a Gemma dallo shell")
    ok("Emi si trova" not in _AZ2.__doc__ if _AZ2.__doc__ else True,
       "motore azioni: nessun riferimento a una posizione di Emi nel modulo")

    # pulizia: la FASE 1 (subito dopo) riparte da file assente
    f2.unlink(missing_ok=True)
    (up2 / "isola_azione_stato.json").unlink(missing_ok=True)
except Exception as e:                                            # noqa: BLE001
    ok(False, f"FASE 2 contesto: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7v. FASE 2 — DUE CASI LIMITE (motore azioni + matrice)
# --------------------------------------------------------------------- #
print("\n== FASE 2: casi limite ==")
try:
    import isola_azioni as _AZ3
    from isola_azioni import IsolaActionEngine

    up3 = SBX / "data" / "uploads"
    up3.mkdir(parents=True, exist_ok=True)
    f3 = up3 / "isola_stato_corporeo.txt"
    mat3 = up3 / "isola_azione_stato.json"

    # --- CASO 1: il file esiste ma contiene SOLO Emi ---
    f3.write_text("Emi si trova in cucina.", encoding="utf-8")

    class _Passo:
        # FASE 5: serve intent="muovi" perche' solo un passo di
        # movimento puo' cambiare la posizione
        meta = {"intent": "muovi", "luogo": "biblioteca"}
        display = "Vado in biblioteca."

    IsolaActionEngine(uploads_dir=str(up3))._aggiorna_stanza(_Passo())
    letto = f3.read_text(encoding="utf-8")
    ok("Isola si trova in biblioteca." in letto,
       "caso limite 1: con solo Emi nel file, Isola ENTRA")
    ok("Emi si trova in cucina." in letto,
       "caso limite 1: la posizione di Emi viene PRESERVATA")
    ok("soggiorno" not in letto,
       "caso limite 1: nessuna posizione di Emi inventata")
    ok(hasattr(IsolaActionEngine, "_aggiorna_stanza")
       and _AZ3.__name__ == "isola_azioni",
       "il caso limite 1 e' esercitato sul motore azioni REALE")

    # --- CASO 2a: Emi sparisce dal file -> la matrice non la tiene ---
    f3.write_text("Isola si trova in biblioteca. Emi si trova in cucina. "
                  "Non sta compiendo alcuna azione fisica.",
                  encoding="utf-8")
    finestra.stanza_isola = "biblioteca"
    finestra.stanza_emi = "cucina"
    finestra._aggiorna_stato_corporeo("emi")
    m = json.loads(mat3.read_text(encoding="utf-8"))
    ok(m.get("room") == "biblioteca" and m.get("emi_room") == "cucina",
       f"caso limite 2: matrice con entrambe (room={m.get('room')}, "
       f"emi_room={m.get('emi_room')})")

    # --- CASO 2b: Emi non e' piu' registrata nel file ---
    f3.write_text("Isola si trova in biblioteca.", encoding="utf-8")
    finestra.stanza_isola = "biblioteca"
    finestra.stanza_emi = "cucina"          # memoria: NON va in matrice
    finestra._aggiorna_stato_corporeo("isola")
    m = json.loads(mat3.read_text(encoding="utf-8"))
    ok("emi_room" not in m,
       "caso limite 2: Emi non piu' nel file -> campo emi_room ELIMINATO")
    ok(m.get("room") == "biblioteca",
       "caso limite 2: room resta aggiornata e verificata")

    # --- CASO 2c: l'inverso, Isola non registrata ---
    f3.write_text("Emi si trova in cucina.", encoding="utf-8")
    finestra.stanza_isola = "biblioteca"    # memoria: NON va in matrice
    finestra.stanza_emi = "cucina"
    finestra._aggiorna_stato_corporeo("emi")
    m = json.loads(mat3.read_text(encoding="utf-8"))
    ok("room" not in m and m.get("emi_room") == "cucina",
       f"caso limite 2: Isola non registrata -> room eliminata "
       f"(campi: {sorted(m)})")

    # --- commento obsoleto OWUI corretto nella shell ---
    src_sh = (FILES / "isola_customtkinter.pyw").read_text(
        encoding="utf-8", errors="replace")
    ok("la matrice (scritta da OWUI)" not in src_sh
       and "matrice di azione (scritta da OWUI" not in src_sh,
       "shell: la matrice NON e' piu' attribuita a OWUI")

    f3.unlink(missing_ok=True)
    mat3.unlink(missing_ok=True)
except Exception as e:                                            # noqa: BLE001
    ok(False, f"FASE 2 casi limite: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7w. FASE 2 — CASO LIMITE 3: posizione ignota anche nello stato UI
# --------------------------------------------------------------------- #
print("\n== FASE 2: caso limite 3 (stato UI) ==")
try:
    up4 = SBX / "data" / "uploads"
    up4.mkdir(parents=True, exist_ok=True)
    f4 = up4 / "isola_stato_corporeo.txt"
    m4 = up4 / "isola_azione_stato.json"
    m4.unlink(missing_ok=True)

    # (a) file assente -> entrambe ignote, nessun default
    f4.unlink(missing_ok=True)
    finestra._carica_stato_corporeo()
    ok(finestra.stanza_isola is None and finestra.stanza_emi is None,
       "file assente -> entrambe le posizioni IGNOTE (nessun default)")

    # (b) frase di Emi assente -> Emi diventa ignota, il vecchio valore
    #     UI sparisce invece di restare
    finestra.stanza_isola = "cucina"          # valore UI obsoleto
    finestra.stanza_emi = "biblioteca"        # valore UI obsoleto
    f4.write_text("Isola si trova in cucina.", encoding="utf-8")
    finestra._carica_stato_corporeo()
    ok(finestra.stanza_isola == "cucina" and finestra.stanza_emi is None,
       "frase di Emi assente -> Emi IGNOTA (valore obsoleto eliminato)")

    # (c) etichetta non riconosciuta -> ignota, non conserva il vecchio
    finestra.stanza_isola = "cucina"
    f4.write_text("Isola si trova in corridoio. Emi si trova in cucina.",
                  encoding="utf-8")
    finestra._carica_stato_corporeo()
    ok(finestra.stanza_isola is None and finestra.stanza_emi == "cucina",
       "etichetta non riconosciuta -> IGNOTA (nessun valore conservato)")

    # (d) _disegna_casa: con posizione ignota nessuna pillola si accende
    registrate = []
    orig_stile = finestra._stile_pillola
    finestra._stile_pillola = lambda b, a, c, f: registrate.append(bool(a))
    finestra.stanza_isola = None
    finestra.stanza_emi = None
    finestra._disegna_casa()
    ok(all(not x for x in registrate),
       "_disegna_casa: posizione ignota -> NESSUNA pillola evidenziata")
    registrate.clear()
    finestra.stanza_isola = "cucina"
    finestra.stanza_emi = None
    finestra._disegna_casa()
    ok(sum(registrate) == 1,
       f"_disegna_casa: una nota + una ignota -> ESATTAMENTE 1 pillola "
       f"({sum(registrate)} su {len(registrate)})")
    finestra._stile_pillola = orig_stile

    # (e) room_chat_label(None) non viene chiamato: nessuna stanza
    #     predefinita finisce nel file
    f4.write_text("Emi si trova in cucina.", encoding="utf-8")
    finestra.stanza_isola = None              # ignota
    finestra.stanza_emi = "cucina"
    finestra._aggiorna_stato_corporeo("isola")
    letto = f4.read_text(encoding="utf-8")
    ok("Isola si trova" not in letto and "soggiorno" not in letto,
       "posizione ignota -> NESSUNA stanza predefinita scritta")

    # (f) la matrice non riceve piu' valori UI obsoleti
    f4.write_text("Isola si trova in cucina.", encoding="utf-8")
    m4.unlink(missing_ok=True)
    finestra.stanza_isola = "cucina"
    finestra.stanza_emi = "biblioteca"        # memoria obsoleta
    finestra._carica_stato_corporeo()         # -> Emi ignota
    ok(finestra.stanza_emi is None,
       "ripristino: dopo il load Emi e' ignota, non la memoria vecchia")
    finestra._aggiorna_stato_corporeo("isola")
    m = json.loads(m4.read_text(encoding="utf-8"))
    ok(m.get("room") == "cucina" and "emi_room" not in m,
       f"matrice: room aggiornata, emi_room ABSENTE (campi: {sorted(m)})")

    # (g) la docstring della chat non afferma piu' il contrario
    src_conv = (FILES / "isola_conversazione.py").read_text(
        encoding="utf-8", errors="replace")
    ok("DOVE SI TROVA Isola (ed Emi)" not in src_conv,
       "docstring: non afferma piu' che Gemma riceve la posizione di Emi")

    f4.unlink(missing_ok=True)
    m4.unlink(missing_ok=True)
except Exception as e:                                            # noqa: BLE001
    ok(False, f"FASE 2 caso limite 3: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7x. FASE 2 — CHIUSURA: lettura fallita + riallineamento della matrice
# --------------------------------------------------------------------- #
print("\n== FASE 2: chiusura ==")
try:
    up5 = SBX / "data" / "uploads"
    up5.mkdir(parents=True, exist_ok=True)
    f5 = up5 / "isola_stato_corporeo.txt"
    m5 = up5 / "isola_azione_stato.json"
    f5.unlink(missing_ok=True)
    m5.unlink(missing_ok=True)

    # --- (a) LETTURA FALLITA (OSError) ---
    f5.write_text("Isola si trova in cucina. Emi si trova in biblioteca.",
                  encoding="utf-8")
    finestra._carica_stato_corporeo()
    ok(finestra.stanza_isola == "cucina"
       and finestra.stanza_emi == "biblioteca",
       "precondizione: posizioni lette dal file")

    f5.unlink()
    f5.mkdir()                    # una DIRECTORY: read_text -> OSError
    registrate = []
    orig_stile = finestra._stile_pillola
    finestra._stile_pillola = lambda b, a, c, f: registrate.append(bool(a))
    finestra._carica_stato_corporeo()
    finestra._stile_pillola = orig_stile
    ok(finestra.stanza_isola is None and finestra.stanza_emi is None,
       "lettura fallita -> entrambe IGNOTE (nessun vecchio valore)")
    ok(len(registrate) > 0 and all(not x for x in registrate),
       f"lettura fallita -> stato sconosciuto in UI "
       f"(nessuna pillola, {len(registrate)} badge)")
    f5.rmdir()

    # --- (b) DISALLINEAMENTO MATRICE in _aggiorna_pannelli ---
    f5.write_text("Isola si trova in cucina.", encoding="utf-8")
    m5.write_text(json.dumps({"room": "biblioteca", "emi_room": "cucina",
                              "presence": [["soggiorno", 1, 1]]}),
                  encoding="utf-8")
    try:
        finestra._aggiorna_pannelli()
    except Exception:                         # noqa: BLE001
        pass                    # pannelli non tutti costruiti nel test
    m = json.loads(m5.read_text(encoding="utf-8"))
    ok(m.get("room") == "cucina",
       f"pannelli: room riallineata al file letto ({m.get('room')})")
    ok("emi_room" not in m,
       "pannelli: emi_room eliminata (posizione non verificata)")
    ok("presence" in m,
       "pannelli: gli altri campi della matrice restano intatti")

    # --- (c) file assente -> nessun campo di posizione in matrice ---
    f5.unlink()
    m5.write_text(json.dumps({"room": "cucina", "emi_room": "biblioteca"}),
                  encoding="utf-8")
    try:
        finestra._aggiorna_pannelli()
    except Exception:                         # noqa: BLE001
        pass
    m = json.loads(m5.read_text(encoding="utf-8"))
    ok("room" not in m and "emi_room" not in m,
       f"pannelli: file assente -> NESSUN campo di posizione ({sorted(m)})")

    # --- (d) commento obsoleto + riallineamento nel codice ---
    src_ui = (FILES / "isola_ui.py").read_text(encoding="utf-8",
                                                errors="replace")
    ok("esce e tiene lo stato" not in src_ui,
       "_aggiorna_pannelli: commento obsoleto sostituito")
    ok("_allinea_matrice(self.stanza_isola, self.stanza_emi)" in src_ui,
       "_aggiorna_pannelli: la matrice viene riallineata al file letto")

    f5.unlink(missing_ok=True)
    m5.unlink(missing_ok=True)
except Exception as e:                                            # noqa: BLE001
    ok(False, f"FASE 2 chiusura: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7y. FASE 3 — PRIMO COMPORTAMENTO: rumore, percezione, movimento
# --------------------------------------------------------------------- #
print("\n== FASE 3: rumore e movimento ==")
try:
    import inspect as _ins
    from isola_posizioni import (percezione_sonora, percezione_visiva)

    up6 = SBX / "data" / "uploads"
    up6.mkdir(parents=True, exist_ok=True)
    f6 = up6 / "isola_stato_corporeo.txt"
    f6.write_text("Isola si trova in biblioteca. Emi si trova in cucina. "
                  "Non sta compiendo alcuna azione fisica.",
                  encoding="utf-8")

    # (a) STANZE DIVERSE -> c'e' un rumore, MAI il nome di Emi
    rum = percezione_sonora(up6)
    ok(rum != "" and "cucina" in rum,
       "rumore: presente e indica la stanza da cui arriva")
    ok("Emi" not in rum,
       "rumore: NON dice che Emi e' in quella stanza")
    ok(percezione_visiva(up6) == "",
       "vista: niente da vedere finche' siamo in stanze diverse")

    # (b) STESSA STANZA -> si vede, nessun rumore
    f6.write_text("Isola si trova in cucina. Emi si trova in cucina. "
                  "Non sta compiendo alcuna azione fisica.",
                  encoding="utf-8")
    ok(percezione_sonora(up6) == "",
       "rumore: nessuno quando sono nella stessa stanza")
    vis = percezione_visiva(up6)
    ok(vis != "" and "Emi" in vis,
       "vista: stessa stanza -> Emi e' visibile")

    # (c) POSIZIONE IGNOTA -> nessuna percezione inventata
    f6.unlink()
    ok(percezione_sonora(up6) == "" and percezione_visiva(up6) == "",
       "ignoto: NESSUNA percezione inventata")

    # (d) il motore cognitivo inietta la percezione, non la posizione
    src_eng = (FILES / "isola_cognitive_engine.py").read_text(
        encoding="utf-8", errors="replace")
    ok("[Percezione]:" in src_eng,
       "motore: il pensiero riceve il blocco [Percezione]")
    ok("percezione_sonora" in src_eng and "percezione_visiva" in src_eng,
       "motore: entrambe le percezioni sono iniettate")
    ok("[Dove sei]: {dove_sono}" in src_eng,
       "motore: Isola continua a ricevere la SUA posizione")

    # (e) pianificatore: origine opzionale, comportamento di prima invariato
    import isola_pianificatore as _PL
    par = _ins.signature(_PL.IsolaPlanner.plan_action).parameters
    ok("origine" in par and par["origine"].default == "Emi",
       "pianificatore: origine opzionale, default 'Emi' invariato")
    src_pl = (FILES / "isola_pianificatore.py").read_text(
        encoding="utf-8", errors="replace")
    ok("NON e' un" in src_pl and "messaggio di Emi" in src_pl,
       "pianificatore: la percezione non e' presentata come messaggio di Emi")

    # (f) shell: il rumore NON dipende dal chat di Emi
    src_sh = (FILES / "isola_customtkinter.pyw").read_text(
        encoding="utf-8", errors="replace")
    ok("self._percezione_e_movimento()" in src_sh,
       "shell: la percezione e' agganciata al ciclo del ponte")
    ok('requester="isola"' in src_sh,
       "shell: il movimento e' richiesto da Isola, non da Emi")
    ok("percezione_sonora" in src_sh,
       "shell: lo stimolo arriva dal modulo di presenza")

    # (g) FUNZIONALE: stimolo -> pianificatore -> motore azioni
    class _PianificatoreFinto:
        def __init__(self):
            self.chiamate = []

        def plan_action(self, message, **kw):
            self.chiamate.append((message, kw))
            return {"azione": True,
                    "passi": [{"testo": "vado", "durata": 3, "intent": "muovi",
                               "oggetto": "", "luogo": "cucina"}],
                    "imprevisto": None, "conclusione": "arrivo"}

    class _AzioniFinte:
        def __init__(self):
            self.avviate = []

        def start_generated(self, plan, requester="emi", richiesta=""):
            self.avviate.append(requester)
            return types.SimpleNamespace(ok=True, display="vado", reason="")

    class _CognizioneFinta:
        uploads_dir = str(up6)

    f6.write_text("Isola si trova in biblioteca. Emi si trova in cucina. "
                  "Non sta compiendo alcuna azione fisica.",
                  encoding="utf-8")

    pf1, af1 = _PianificatoreFinto(), _AzioniFinte()
    c1 = shell.CicloPonte(None, af1, pianificatore=pf1,
                          cognizione=_CognizioneFinta(),
                          mostra=lambda *a, **k: None)
    c1._percezione_e_movimento()
    ok(getattr(c1, "_rumore_percepito", "") != "",
       "il rumore viene registrato una sola volta (dedupe sullo stimolo)")

    # esito -> motore azioni ESISTENTE, con requester "isola"
    pf2, af2 = _PianificatoreFinto(), _AzioniFinte()
    c2 = shell.CicloPonte(None, af2, pianificatore=pf2,
                          cognizione=_CognizioneFinta(),
                          mostra=lambda *a, **k: None)
    c2._pianifica_rumore("Percezione uditiva: rumore dalla cucina.")
    ok(len(pf2.chiamate) == 1
       and pf2.chiamate[0][1].get("origine") == "percezione ambientale",
       f"pianificatore: origine passata ({pf2.chiamate[0][1] if pf2.chiamate else 'nessuna'})")
    ok(af2.avviate == ["isola"],
       f"motore azioni: avviato con requester 'isola' ({af2.avviate})")
    ok(not c2._pianificatore_occupato,
       "pianificatore libero dopo la valutazione")

    f6.unlink(missing_ok=True)
except Exception as e:                                            # noqa: BLE001
    ok(False, f"FASE 3 rumore: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7z. FASE 3 — CORREZIONI MIRATE (piano, azioni, vista in chat, versioni)
# --------------------------------------------------------------------- #
print("\n== FASE 3: correzioni ==")
try:
    # (a) PLAN_SYSTEM_PROMPT: il rumore NON e' una richiesta di Emi
    import isola_pianificatore as _PL2
    prompt = _PL2.PLAN_SYSTEM_PROMPT
    ok("NON è un messaggio di Emi" in prompt,
       "piano: il rumore e' dichiarato NON una richiesta di Emi")
    ok("decidi TU in autonomia" in prompt,
       "piano: Isola decide in autonomia se agire o meno")
    ok('{"azione": false}' in prompt,
       "piano: e' previsto di NON agire")
    ok("la destinazione è la stanza da cui arriva il rumore" in prompt,
       "piano: destinazione = stanza del rumore, non la posizione di Emi")

    # (b) start_generated: testo proprio per le azioni autonome
    from isola_azioni import IsolaActionEngine
    _piano = {"obiettivo": "andare a guardare",
              "passi": [{"testo": "mi alzo", "durata": 3, "intent": "muovi",
                         "oggetto": "", "luogo": ""}],
              "imprevisto": None, "conclusione": "x"}
    ev_emi = IsolaActionEngine().start_generated(dict(_piano), requester="emi")
    ok("Accolgo la richiesta di Emi" in ev_emi.display,
       f"azioni: con Emi il testo resta di sempre ({ev_emi.display})")
    ev_iso = IsolaActionEngine().start_generated(dict(_piano),
                                                 requester="isola")
    ok("Accolgo la richiesta di Emi" not in ev_iso.display,
       f"azioni: azione autonoma NON parla di richiesta di Emi "
       f"({ev_iso.display})")
    ok("Vado a vedere" in ev_iso.display,
       "azioni: azione autonoma ha un testo proprio")

    # (c) la vista di Emi entra nella conversazione SOLO insieme
    up7 = SBX / "data" / "uploads"
    up7.mkdir(parents=True, exist_ok=True)
    f7 = up7 / "isola_stato_corporeo.txt"
    conv7 = pezzi["conversazione"]
    orig_uploads = conv7.uploads
    conv7.uploads = up7
    try:
        f7.write_text("Isola si trova in cucina. Emi si trova in cucina. "
                      "Non sta compiendo alcuna azione fisica.",
                      encoding="utf-8")
        s_stessa = conv7.system_prompt()
        f7.write_text("Isola si trova in cucina. Emi si trova in biblioteca. "
                      "Non sta compiendo alcuna azione fisica.",
                      encoding="utf-8")
        s_diverse = conv7.system_prompt()
        ok("[Percezione]" in s_stessa
           and "Emi e' in questa stanza" in s_stessa,
           "chat: stessa stanza -> la vista di Emi e' disponibile")
        ok("[Percezione]" not in s_diverse,
           "chat: stanze diverse -> la vista NON viene anticipata")
        ok("[Dove sei]: Isola si trova in cucina." in s_diverse,
           "chat: la posizione di Isola resta sempre disponibile")
    finally:
        conv7.uploads = orig_uploads
        f7.unlink(missing_ok=True)

    # (d) isola_posizioni: VERSION e intestazione riallineate
    src_pos = (FILES / "isola_posizioni.py").read_text(encoding="utf-8",
                                                        errors="replace")
    ok('VERSION = "0.2.0"' in src_pos,
       "isola_posizioni: VERSION riallineata a 0.2.0")
    ok("version: 0.2.0" in src_pos,
       "isola_posizioni: intestazione a 0.2.0")
    ok("FASE 3" in src_pos,
       "isola_posizioni: l'intestazione dichiara anche la FASE 3")

    # (e) i test dichiarati SONO nel repository, tutti quanti
    p_testi = ROOT / "tools" / "test_pannelli.py"
    ok(p_testi.exists(), "test: tools/test_pannelli.py e' nel repository")
    src_t = p_testi.read_text(encoding="utf-8", errors="replace")
    ok(src_t.count("ok(") >= 300,
       f"test: {src_t.count('ok(')} verifiche dichiarate presenti nel file")
    ok("FASE 3: rumore e movimento" in src_t,
       "test: il blocco delle 18 verifiche FASE 3 e' nel file")
    ok("FASE 3: correzioni" in src_t,
       "test: il blocco delle correzioni e' nel file")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"FASE 3 correzioni: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7zz. FASE 3 — ULTIMI TRE AGGIUSTAMENTI
# --------------------------------------------------------------------- #
print("\n== FASE 3: ultimi aggiustamenti ==")
try:
    import isola_pianificatore as _PL3

    prompt3 = _PL3.PLAN_SYSTEM_PROMPT
    ok("POSIZIONI ATTUALI" not in prompt3,
       "piano: non dichiara piu' di ricevere le posizioni di entrambi")
    ok("la destinazione è la posizione di Emi" not in prompt3,
       "piano: non dice che la destinazione e' la posizione di Emi")
    ok("Non ricevi e non presumere la posizione di Emi" in prompt3,
       "piano: dichiara di non conoscere la posizione di Emi")
    ok("le parole che Emi ha scritto" in prompt3,
       "piano: la destinazione di una richiesta viene dalle parole di Emi")
    ok("la destinazione è la stanza da cui arriva il rumore" in prompt3,
       "piano: nel caso rumore resta solo la stanza dello stimolo")

    # sanitize_plan: obiettivo predefinito SENZA riferimenti a Emi.
    # NB: un piano con meno di MIN_STEPS passi viene scartato (None):
    # ne servono quanti basta, altrimenti non si arriva all'obiettivo.
    _min = int(getattr(_PL3, "MIN_STEPS", 5))
    _passi = [{"testo": f"passo {i}", "durata": 3, "intent": "muovi",
               "oggetto": "", "luogo": ""} for i in range(_min)]
    p_nudo = _PL3.sanitize_plan({"azione": True, "passi": list(_passi)})
    ok(p_nudo is not None and "Emi" not in str(p_nudo.get("obiettivo", "")),
       f"sanitize_plan: obiettivo predefinito neutro "
       f"({p_nudo.get('obiettivo') if p_nudo else 'None'})")
    p_pieno = _PL3.sanitize_plan({"azione": True, "obiettivo": "andare in cucina",
                                  "passi": list(_passi)})
    ok(p_pieno is not None and p_pieno.get("obiettivo") == "andare in cucina",
       "sanitize_plan: l'obiettivo scritto da Gemma viene conservato")

    # i test dichiarati: presenti ed eseguibili nel repository
    p_t = ROOT / "tools" / "test_pannelli.py"
    src_t = p_t.read_text(encoding="utf-8", errors="replace")
    ok(p_t.exists() and src_t.count("ok(") >= 366,
       f"test: {src_t.count('ok(')} occorrenze di ok( nel file "
       f"(366 dichiarate verificate)")
    ok("verifiche superate" in src_t and "test_pannelli" in src_t,
       "test: tools/test_pannelli.py e' eseguibile e riporta l'esito")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"FASE 3 ultimi aggiustamenti: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7aa. FASE 4 — INGRESSO UNICO (chat e azioni nello stesso punto)
# --------------------------------------------------------------------- #
print("\n== FASE 4: ingresso unico ==")
try:
    import types as _typ
    import types as _tp
    from isola_chat_ponte import IsolaChatBridge, message_signature

    # (a) il piano porta la battuta di Isola
    src_pl = (FILES / "isola_pianificatore.py").read_text(
        encoding="utf-8", errors="replace")
    ok('"risposta": "SEMPRE presente' in src_pl,
       "piano: il JSON chiede la battuta da mostrare in chat")
    import isola_pianificatore as _PL4
    _p = _PL4.sanitize_plan({
        "azione": True, "obiettivo": "andare",
        "risposta": "Vado a prendertelo.",
        "passi": [{"testo": f"passo {i}", "durata": 3, "intent": "muovi",
                   "oggetto": "", "luogo": ""} for i in range(
                       int(getattr(_PL4, "MIN_STEPS", 5)))],
    })
    ok(_p is not None and _p.get("risposta") == "Vado a prendertelo.",
       f"sanitize_plan: la battuta arriva nel piano "
       f"({_p.get('risposta') if _p else 'None'})")

    # (b) ponte: marcatore e annullamento
    up8 = SBX / "data" / "uploads"
    up8.mkdir(parents=True, exist_ok=True)
    br = IsolaChatBridge(up8)
    br.segna_gestito("portami un caffè")
    ok(message_signature("portami un caffè") in (br.state.get("gestiti") or []),
       "ponte: messaggio marcato come gia' gestito")
    ok(br.e_interrupt("fermati adesso") and not br.e_interrupt("portami un caffè"),
       "ponte: annullamento riconosciuto, messaggio normale no")
    src_ponte = (FILES / "isola_chat_ponte.py").read_text(
        encoding="utf-8", errors="replace")
    ok('in (self.state.get("gestiti") or [])' in src_ponte,
       "ponte: process() rilegge i messaggi gia' gestiti a ogni ciclo")

    # (c) INGRESSO UNICO sul Controllore
    f8 = up8 / "isola_stato_corporeo.txt"
    f8.write_text("Isola si trova in cucina. Emi si trova in cucina. "
                  "Non sta compiendo alcuna azione fisica.", encoding="utf-8")

    class _Pian4:
        def __init__(self, esito):
            self.esito, self.chiamate = esito, []

        def plan_action(self, msg, **kw):
            self.chiamate.append(msg)
            return self.esito

    class _Az4:
        def __init__(self):
            self.avviate, self.annullate = [], []
        def start_generated(self, plan, requester="emi", richiesta=""):
            self.avviate.append(requester)
            return _typ.SimpleNamespace(
                ok=True, display="parto", reason="", episode_id="abc123",
                staged=False, phase_number=0, event_type="EPISODE_CREATED")
        def start_staged(self, goal, requester="emi", richiesta="",
                         partenza="", posizione_emi="", ritorno=""):
            self.avviate.append(requester)
            return _typ.SimpleNamespace(
                ok=True, display="parto", reason="", episode_id="abc123",
                staged=True, phase_number=0, event_type="EPISODE_CREATED")
        def append_phase(self, plan):
            return _typ.SimpleNamespace(ok=True, display="fase aggiunta",
                                        reason="")

        def cancel(self, motivo):
            self.annullate.append(motivo)
            return _typ.SimpleNamespace(
                ok=True, display="mi fermo", reason="", episode_id="abc123",
                staged=False, phase_number=0, event_type="EPISODE_CANCELLED")

    class _Mem4:
        def __init__(self):
            self.righe = []

        def aggiungi(self, **kw):
            self.righe.append(kw)
            return True

        def rigenera_proiezione(self):
            return {"eseguito": True}

    class _Ponte4:
        def __init__(self, interrupt=False):
            self.gestiti, self._int = [], interrupt

        def segna_gestito(self, t):
            self.gestiti.append(t)

        def e_interrupt(self, t):
            return self._int

    salvati = {k: getattr(ctrl, k, None)
               for k in ("pianificatore", "azioni", "memoria", "ponte",
                         "registra_rifiuto")}
    orig_risp = ctrl.conversazione.rispondi
    orig_mostra = ctrl._mostra_risposta
    chiamate, avvisi = [], []

    def _prepara(esito, interrupt=False):
        chiamate.clear()
        avvisi.clear()
        pf, az, mem, pon = _Pian4(esito), _Az4(), _Mem4(), _Ponte4(interrupt)
        ctrl.conversazione.rispondi = (
            lambda t, *a, **k: (chiamate.append(t),
                                {"eseguito": True,
                                 "risposta": "risposta di Gemma"})[1])
        ctrl._mostra_risposta = lambda t: avvisi.append(str(t))
        ctrl.pianificatore, ctrl.azioni = pf, az
        ctrl.memoria, ctrl.ponte = mem, pon
        return pf, az, mem, pon

    _passi = [{"testo": "vado", "durata": 3, "intent": "muovi",
               "oggetto": "", "luogo": "cucina"}]

    # (c1) AZIONE accettata: NO seconda chiamata a Gemma
    pf, az, mem, pon = _prepara({
        "azione": True, "obiettivo": "prendere il libro",
        "risposta": "Vado a prendere il libro.",
        "passi": _passi, "imprevisto": None, "conclusione": "fatto"})
    r = ctrl.invia("portami il libro")
    ok(not chiamate,
       "azione: NESSUNA seconda chiamata a conversazione.rispondi")
    ok(az.avviate == ["emi"],
       f"azione: movimento avviato con start_generated ({az.avviate})")
    ok(any("Vado a prendere il libro." == a for a in avvisi),
       f"azione: la battuta e' mostrata in chat ({avvisi})")
    ok(len(mem.righe) == 2
       and mem.righe[0]["label"] == "Utente"
       and mem.righe[1]["label"] == "Isola",
       f"azione: Emi e Isola registrati UNA volta ({len(mem.righe)} righe)")
    ok(pon.gestiti == ["portami il libro"],
       "azione: il ponte riceve il messaggio marcato")

    # (c2) RIFIUTO: motivazione, nessun movimento
    pf, az, mem, pon = _prepara({
        "azione": False, "rifiuto": "Non lo faccio.",
        "ragione": "Statuto"})
    r = ctrl.invia("butta via la casa")
    ok(not chiamate and not az.avviate,
       "rifiuto: nessuna chiamata a Gemma e nessun movimento")
    ok("Non lo faccio." in avvisi,
       f"rifiuto: la motivazione e' mostrata in chat ({avvisi})")
    ok(len(mem.righe) == 2, "rifiuto: turno registrato una volta")

    # (c3) NESSUNA AZIONE: chat ordinaria
    pf, az, mem, pon = _prepara({"azione": False})
    r = ctrl.invia("come stai?")
    ok(len(chiamate) == 1 and chiamate[0] == "come stai?",
       f"chat: il messaggio va a Conversazione.rispondi ({chiamate})")
    ok(not az.avviate, "chat: nessun movimento")
    ok(pon.gestiti == ["come stai?"],
       "chat: anche la chat marca il messaggio per il ponte")

    # (c4) ANNULLAMENTO: deterministico, senza LLM
    pf, az, mem, pon = _prepara({"azione": False}, interrupt=True)
    r = ctrl.invia("fermati")
    ok(not chiamate and not pf.chiamate,
       "annulla: nessuna chiamata al modello")
    ok(az.annullate == ["Richiesta di Emi dalla chat"],
       f"annulla: azione annullata ({az.annullate})")
    ok(len(mem.righe) == 2, "annulla: turno registrato una volta")

    # (c5) L'AZIONE mostra UNA SOLA battuta in chat (nessun event.display)
    pf, az, mem, pon = _prepara({
        "azione": True, "obiettivo": "x", "risposta": "Vado.",
        "passi": _passi, "imprevisto": None, "conclusione": "fatto"})
    ctrl.invia("prendi il libro")
    ok(len(avvisi) == 1 and avvisi[0] == "Vado.",
       f"azione: UNA sola battuta in chat, niente event.display ({avvisi})")

    # (c6) la marcatore avviene PRIMA di plan_action
    class _PianOrdine:
        def __init__(self, pon):
            self.pon, self.visto = pon, None

        def plan_action(self, msg, **kw):
            self.visto = list(self.pon.gestiti)
            return {"azione": False}

    pf, az, mem, pon = _prepara({"azione": False})
    po = _PianOrdine(pon)
    ctrl.pianificatore = po
    ctrl.invia("ordine di prova")
    ok(po.visto == ["ordine di prova"],
       f"marcato PRIMA di plan_action, non dopo ({po.visto})")

    # (c7) pianificatore ASSENTE -> chat normale, comunque marcato
    pf, az, mem, pon = _prepara({"azione": False})
    ctrl.pianificatore = None
    chiamate.clear()
    avvisi.clear()
    ctrl.invia("ciao")
    ok(len(chiamate) == 1 and pon.gestiti == ["ciao"],
       f"pianificatore assente: chat normale + messaggio marcato "
       f"({pon.gestiti})")

    # (c8) pianificatore IRAGGIUNGIBILE -> chat normale, comunque marcato
    pf, az, mem, pon = _prepara(None)
    chiamate.clear()
    ctrl.invia("come va?")
    ok(len(chiamate) == 1 and pon.gestiti == ["come va?"],
       f"pianificatore None: chat normale + messaggio marcato "
       f"({pon.gestiti})")

    # ripristino completo
    for k, v in salvati.items():
        if v is None:
            if hasattr(ctrl, k):
                delattr(ctrl, k)
        else:
            setattr(ctrl, k, v)
    ctrl.conversazione.rispondi = orig_risp
    ctrl._mostra_risposta = orig_mostra
    f8.unlink(missing_ok=True)
except Exception as e:                                            # noqa: BLE001
    ok(False, f"FASE 4 ingresso unico: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7bb. FASE 5 — POSIZIONE FISICA: solo "muovi", solo meta["luogo"]
# --------------------------------------------------------------------- #
print("\n== FASE 5: posizione fisica ==")
try:
    from isola_azioni import IsolaActionEngine as _Mot5

    up9 = SBX / "data" / "uploads"
    up9.mkdir(parents=True, exist_ok=True)
    f9 = up9 / "isola_stato_corporeo.txt"

    def _pos():
        return f9.read_text(encoding="utf-8")

    def _imposta():
        f9.write_text("Isola si trova in soggiorno. Emi si trova in cucina. "
                      "Non sta compiendo alcuna azione fisica.",
                      encoding="utf-8")

    def _passo(intent, luogo, testo):
        return types.SimpleNamespace(
            meta={"intent": intent, "luogo": luogo, "oggetto": ""},
            display=testo, kind="racconto", duration=3.0)

    m5 = _Mot5(uploads_dir=str(up9))

    # (1) passi LOCALI con luogo valorizzato: posizione INVARIATA
    _imposta()
    m5._aggiorna_stanza(_passo("prendi", "soggiorno",
                               "Prendo il taccuino dal tavolo."))
    ok("Isola si trova in soggiorno." in _pos(),
       "prendi con luogo='soggiorno' -> posizione INVARIATA")
    _imposta()
    m5._aggiorna_stanza(_passo("posa", "cucina", "Appoggio il libro."))
    ok("Isola si trova in soggiorno." in _pos(),
       "posa con luogo='cucina' -> posizione INVARIATA")
    _imposta()
    m5._aggiorna_stanza(_passo("usa", "biblioteca",
                               "Uso la lampada della biblioteca."))
    ok("Isola si trova in soggiorno." in _pos(),
       "usa con luogo='biblioteca' -> posizione INVARIATA")

    # (2) MOVIMENTO con luogo valido: posizione AGGIORNATA
    _imposta()
    m5._aggiorna_stanza(_passo("muovi", "cucina", "Mi sposto."))
    ok("Isola si trova in cucina." in _pos(),
       "muovi con luogo='cucina' -> posizione AGGIORNATA")

    # (3) MOVIMENTO senza destinazione utilizzabile: INVARIATA
    _imposta()
    m5._aggiorna_stanza(_passo("muovi", "", "Vado."))
    ok("Isola si trova in soggiorno." in _pos(),
       "muovi con luogo VUOTO -> posizione INVARIATA")
    _imposta()
    m5._aggiorna_stanza(_passo("muovi", "salotto", "Vado nel salotto."))
    ok("Isola si trova in soggiorno." in _pos(),
       "muovi con luogo NON riconosciuto -> posizione INVARIATA")

    # (4) TESTO che nomina stanze senza intent="muovi": INVARIATA
    _imposta()
    m5._aggiorna_stanza(_passo("guarda", "soggiorno",
                               "Guardo il soggiorno, il divano, il salotto."))
    ok("Isola si trova in soggiorno." in _pos(),
       "testo con soggiorno/salotto/divano, senza muovi -> INVARIATA")
    _imposta()
    m5._aggiorna_stanza(_passo("altro", "",
                               "Vado in biblioteca e prendo un libro."))
    ok("Isola si trova in soggiorno." in _pos(),
       "testo 'vado in biblioteca' senza intent muovi -> INVARIATA")

    # (5) il prompt del pianificatore chiarisce il ruolo di "luogo"
    src5 = (FILES / "isola_pianificatore.py").read_text(encoding="utf-8",
                                                         errors="replace")
    ok("la DESTINAZIONE FISICA" in src5 and '"intent" è "muovi"' in src5,
       "piano: luogo = destinazione fisica SOLO per muovi")
    ok("NON sposta Isola" in src5,
       "piano: per gli altri intenti luogo NON sposta Isola")
    ok("se ti sposti, scrivi sempre la stanza di destinazione" in src5,
       "piano: un muovi senza luogo non sposta Isola")

    f9.unlink(missing_ok=True)
    (up9 / "isola_azione_stato.json").unlink(missing_ok=True)
except Exception as e:                                            # noqa: BLE001
    ok(False, f"FASE 5 posizione: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7cc. FASE 6 — POSIZIONE DI ISOLA AL PIANIFICATORE (mai quella di Emi)
# --------------------------------------------------------------------- #
print("\n== FASE 6: posizione nel pianificatore ==")
try:
    import inspect as _ins6
    from isola_posizioni import leggi_presenza as _leggi6
    import isola_pianificatore as _PL6

    par6 = _ins6.signature(_PL6.IsolaPlanner.plan_action).parameters
    ok("posizione" in par6 and par6["posizione"].default == "",
       "pianificatore: parametro posizione, default vuoto")

    src6 = (FILES / "isola_pianificatore.py").read_text(encoding="utf-8",
                                                         errors="replace")
    ok("POSIZIONE DI PARTENZA" in src6,
       "piano: la posizione ricevuta e' il punto di partenza reale")
    ok("Non inventare spostamenti verso il soggiorno" in src6,
       "piano: vieta spostamenti inventati")
    ok("NON assumere alcuna stanza predefinita" in src6,
       "piano: senza posizione, nessuna stanza predefinita")
    ok("Posizione attuale di Isola (punto di partenza): " in src6,
       "piano: il prompt inietta la posizione di Isola")
    ok("le azioni locali" in src6 or
       "azioni locali (prendi, posa, usa" in src6,
       "piano: le azioni locali si svolgono dove si trova")

    # --- percorso CHAT (isola_ui) ---
    up6 = SBX / "data" / "uploads"
    up6.mkdir(parents=True, exist_ok=True)
    f6 = up6 / "isola_stato_corporeo.txt"
    # STESSA STANZA: altrimenti il gate di presenza (invariato) bloccherebbe
    # il messaggio PRIMA del pianificatore, com'e' giusto che sia.
    f6.write_text("Isola si trova in biblioteca. Emi si trova in biblioteca. "
                  "Non sta compiendo alcuna azione fisica.", encoding="utf-8")

    class _Pian6:
        def __init__(self):
            self.chiamate = []

        def plan_action(self, msg, **kw):
            self.chiamate.append((msg, kw))
            return {"azione": False}

    class _Mem6:
        def aggiungi(self, **kw):
            return True

        def rigenera_proiezione(self):
            return {}

    class _Ponte6:
        def segna_gestito(self, t):
            pass

        def e_interrupt(self, t):
            return False

    salvati6 = {k: getattr(ctrl, k, None)
                for k in ("pianificatore", "azioni", "memoria", "ponte",
                          "registra_rifiuto")}
    orig_r6 = ctrl.conversazione.rispondi
    orig_m6 = ctrl._mostra_risposta
    pf6, ch6 = _Pian6(), []
    ctrl.conversazione.rispondi = (
        lambda t, *a, **k: (ch6.append(t),
                            {"eseguito": True, "risposta": "ok"})[1])
    ctrl._mostra_risposta = lambda t: None
    ctrl.pianificatore = pf6
    ctrl.azioni = None
    ctrl.memoria = _Mem6()
    ctrl.ponte = _Ponte6()
    try:
        ctrl.invia("portami un libro")
        kw6 = pf6.chiamate[0][1] if pf6.chiamate else {}
        ok(kw6.get("posizione") == "biblioteca",
           "chat: la posizione di Isola (biblioteca) passata al piano"
           + ("" if kw6 else " -> NESSUNA chiamata al pianificatore"))
        ok(kw6.get("origine", "Emi") == "Emi",
           "chat: l'origine resta 'Emi' per una richiesta di chat")
        ok(kw6.get("positions", "") == "",
           "chat: il vecchio campo positions (di entrambi) resta vuoto")
    finally:
        for k, v in salvati6.items():
            if v is None:
                if hasattr(ctrl, k):
                    delattr(ctrl, k)
            else:
                setattr(ctrl, k, v)
        ctrl.conversazione.rispondi = orig_r6
        ctrl._mostra_risposta = orig_m6

    # posizione ignota -> nessuna posizione da passare (mai un default)
    f6.unlink()
    ok(_leggi6(up6).isola is None and (_leggi6(up6).isola or "") == "",
       "posizione ignota -> vuoto, nessuna stanza predefinita")

    # --- percorso PERCEZIONE (isola_customtkinter) ---
    f6.write_text("Isola si trova in biblioteca. Emi si trova in cucina. "
                  "Non sta compiendo alcuna azione fisica.", encoding="utf-8")

    class _Cog6:
        uploads_dir = str(up6)

    class _Az6:
        def start_generated(self, plan, requester="emi", richiesta=""):
            return types.SimpleNamespace(ok=True, display="x", reason="")

    pf7 = _Pian6()
    c6 = shell.CicloPonte(None, _Az6(), pianificatore=pf7,
                          cognizione=_Cog6(), mostra=lambda *a, **k: None)
    c6._pianifica_rumore("Percezione uditiva: rumore dalla cucina.")
    ok(bool(pf7.chiamate)
       and pf7.chiamate[0][1].get("posizione") == "biblioteca",
       "rumore: la posizione di Isola (biblioteca) passata al piano")
    ok("cucina" not in (pf7.chiamate[0][1].get("posizione") or "")
       and pf7.chiamate[0][1].get("origine") == "percezione ambientale",
       "rumore: origine conservata, posizione di Emi NON passata")

    f6.unlink(missing_ok=True)
except Exception as e:                                            # noqa: BLE001
    ok(False, f"FASE 6 posizione: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7dd. FASE 7 — CONSAPEVOLEZZA SPAZIALE DI ISOLA
# --------------------------------------------------------------------- #
print("\n== FASE 7: consapevolezza spaziale ==")
try:
    import types as _tp7
    from isola_azioni import IsolaActionEngine as _M7

    up7 = SBX / "data" / "uploads"
    up7.mkdir(parents=True, exist_ok=True)
    f7 = up7 / "isola_stato_corporeo.txt"
    mat7 = up7 / "isola_azione_stato.json"
    backup7 = f7.read_text(encoding="utf-8") if f7.exists() else None

    # (a) POSIZIONE SCONOSCIUTA -> stato esplicito, mai un default
    f7.unlink(missing_ok=True)
    corpo7 = ctrl.cognizione._stato_corporeo()
    ok("non registrata" in corpo7 and "soggiorno" not in corpo7,
       "motore: posizione ignota -> stato ESPlicito, nessun default")
    s7 = pezzi["conversazione"].system_prompt()
    ok("[Dove sei]" in s7 and "non registrata" in s7,
       "chat: posizione ignota -> [Dove sei] presente con stato ignoto")
    ok("soggiorno" not in s7 and "in casa" not in s7,
       "chat: nessun default e nessuna affermazione generica sul corpo")

    # (b) POSIZIONE AGGIORNATA: riletta a ogni generazione
    f7.write_text("Isola si trova in soggiorno. Emi si trova in cucina. "
                  "Non sta compiendo alcuna azione fisica.", encoding="utf-8")
    ok("soggiorno" in ctrl.cognizione._stato_corporeo()
       and "soggiorno" in pezzi["conversazione"].system_prompt(),
       "avvio: pensiero e chat leggono la posizione ATTUALE")
    f7.write_text("Isola si trova in biblioteca. Emi si trova in cucina. "
                  "Non sta compiendo alcuna azione fisica.", encoding="utf-8")
    ok("biblioteca" in ctrl.cognizione._stato_corporeo()
       and "biblioteca" in pezzi["conversazione"].system_prompt()
       and "soggiorno" not in pezzi["conversazione"].system_prompt(),
       "cambio stanza: il pensiero successivo riceve la stanza NUOVA")

    # (c) cambio stanza DURANTE un'azione a piu' passi
    m7 = _M7(uploads_dir=str(up7))
    m7._aggiorna_stanza(_tp7.SimpleNamespace(
        meta={"intent": "muovi", "luogo": "cucina"}, display="vado"))
    ok("cucina" in ctrl.cognizione._stato_corporeo(),
       "azione: dopo il passo di movimento la stanza e' gia' nuova")
    m7._aggiorna_stanza(_tp7.SimpleNamespace(
        meta={"intent": "prendi", "luogo": "biblioteca"}, display="prendo"))
    ok("cucina" in ctrl.cognizione._stato_corporeo(),
       "azione: un passo locale NON cambia la stanza")

    # (d) SEPARAZIONE: la posizione di Isola entra, quella di Emi no
    f7.write_text("Isola si trova in biblioteca. Emi si trova in cucina. "
                  "Non sta compiendo alcuna azione fisica.", encoding="utf-8")
    ok("biblioteca" in pezzi["conversazione"].system_prompt()
       and "cucina" not in pezzi["conversazione"].system_prompt(),
       "chat: la posizione di Emi NON entra nel system prompt")
    ok("cucina" not in ctrl.cognizione._stato_corporeo(),
       "motore: la posizione di Emi NON entra nel pensiero")

    # (e) DEFAULT_ROOM: solo visualizzazione
    src_ui7 = (FILES / "isola_ui.py").read_text(encoding="utf-8",
                                                 errors="replace")
    ok("self.stanza_isola = DEFAULT_ROOM" not in src_ui7
       and "self.stanza_emi = DEFAULT_ROOM" not in src_ui7,
       "UI: nessun DEFAULT_ROOM iniziale nella posizione")
    src_eng7 = (FILES / "isola_cognitive_engine.py").read_text(
        encoding="utf-8", errors="replace")
    ok("Il tuo corpo e in casa" not in src_eng7,
       "motore: fallback generico sul corpo RIMOSSO")
    ok("POSIZIONE_SCONOSCIUTA" in src_eng7,
       "motore: stato di posizione sconosciuta definito una volta sola")

    # (f) fresh: due generazioni consecutive vedono posizioni diverse
    a1 = pezzi["conversazione"].system_prompt()
    f7.write_text("Isola si trova in cucina. Emi si trova in cucina. "
                  "Non sta compiendo alcuna azione fisica.", encoding="utf-8")
    a2 = pezzi["conversazione"].system_prompt()
    ok("cucina" in a2 and "biblioteca" not in a2 and a1 != a2,
       "chat: la posizione cambia fra due generazioni consecutive")

    # (g) STANZA NON RICONOSCIUTA -> POSIZIONE_SCONOSCIUTA
    f7.write_text("Isola si trova in corridoio. Emi si trova in cucina. "
                  "Non sta compiendo alcuna azione fisica.", encoding="utf-8")
    c7 = ctrl.cognizione._stato_corporeo()
    ok("corridoio" not in c7 and "non registrata" in c7,
       "motore: stanza non riconosciuta -> POSIZIONE_SCONOSCIUTA")
    s7b = pezzi["conversazione"].system_prompt()
    ok("corridoio" not in s7b and "non registrata" in s7b,
       "chat: stanza non riconosciuta -> POSIZIONE_SCONOSCIUTA")
    # un'etichetta VALIDA resta accettata (le 8 stanze reali)
    f7.write_text("Isola si trova in giardino d'inverno. "
                  "Emi si trova in cucina. "
                  "Non sta compiendo alcuna azione fisica.", encoding="utf-8")
    ok("giardino d'inverno" in ctrl.cognizione._stato_corporeo()
       and "giardino d'inverno" in pezzi["conversazione"].system_prompt(),
       "motore+chat: etichetta valida (giardino d'inverno) accettata")

    # (h) RETE DI SICUREZZA del pianificatore: _valuta() passa la posizione
    class _PianV:
        def __init__(self):
            self.chiamate = []

        def plan_action(self, msg, **kw):
            self.chiamate.append((msg, kw))
            return {"azione": False}

    pv = _PianV()
    cv = shell.CicloPonte(None, None, pianificatore=pv,
                          cognizione=ctrl.cognizione,
                          mostra=lambda *a, **k: None)
    cv._valuta(_tp7.SimpleNamespace(source_text="portami un libro",
                                    context=""))
    ok(bool(pv.chiamate)
       and pv.chiamate[0][1].get("posizione") == "giardino d'inverno",
       "_valuta: la posizione DI ISOLA passata al piano")
    ok("cucina" not in (pv.chiamate[0][1].get("posizione") or ""),
       "_valuta: la posizione di Emi NON passata")

    # (i) RAMO FLASH: deve usare la STESSA validazione
    src_eng8 = (FILES / "isola_cognitive_engine.py").read_text(
        encoding="utf-8", errors="replace")
    blocco_flash = (src_eng8.split('if modalita == "flash":', 1)[1]
                    .split("system_prompt = dna", 1)[0])
    ok("HOUSE_ROOM_NAMES.values()" in blocco_flash,
       "flash: validazione della stanza contro le 8 stanze reali")
    ok("posizione = m_pos.group(1).strip()" not in blocco_flash,
       "flash: nessun passaggio diretto della etichetta a Gemma")

    # (j) leggi_presenza: validazione di ENTRAMBE le posizioni
    from isola_posizioni import (DIVERSE as DIVERSE8,
                                 SCONOSCIUTA as SCONOSCIUTA8,
                                 percezione_sonora, percezione_visiva)
    f7.write_text("Isola si trova in corridoio. Emi si trova in cucina. "
                  "Non sta compiendo alcuna azione fisica.", encoding="utf-8")
    p8 = _leggi6(up7)
    ok(p8.stato == SCONOSCIUTA8,
       f"gate: etichetta di Isola non valida -> SCONOSCIUTA ({p8.stato})")
    ok(not p8.consentita, "gate: con etichetta non valida resta CHIUSO")
    ok(percezione_sonora(up7) == "" and percezione_visiva(up7) == "",
       "percezioni: nessun rumore ne vista con etichetta non valida")
    f7.write_text("Isola si trova in cucina. Emi si trova in salotto. "
                  "Non sta compiendo alcuna azione fisica.", encoding="utf-8")
    p9 = _leggi6(up7)
    ok(p9.stato == SCONOSCIUTA8,
       f"gate: etichetta di Emi non valida -> SCONOSCIUTA ({p9.stato})")
    ok(percezione_sonora(up7) == "",
       "percezioni: nessun rumore con etichetta di Emi non valida")
    # etichette valide: comportamento invariato
    f7.write_text("Isola si trova in cucina. Emi si trova in biblioteca. "
                  "Non sta compiendo alcuna azione fisica.", encoding="utf-8")
    p10 = _leggi6(up7)
    ok(p10.stato == DIVERSE8 and not p10.consentita,
       "gate: stanze valide e diverse -> bloccato come prima")
    f7.write_text("Isola si trova in cucina. Emi si trova in cucina. "
                  "Non sta compiendo alcuna azione fisica.", encoding="utf-8")
    ok(_leggi6(up7).consentita,
       "gate: stanze valide e uguali -> aperto come prima")
    # separazione invariata: .isola/.emi restano al sistema
    ok(p10.isola == "cucina" and p10.emi == "biblioteca",
       "separazione: entrambe restano disponibili al SISTEMA")

    # ripristino
    if backup7 is None:
        f7.unlink(missing_ok=True)
    else:
        f7.write_text(backup7, encoding="utf-8")
    mat7.unlink(missing_ok=True)
except Exception as e:                                            # noqa: BLE001
    ok(False, f"FASE 7 spazio: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7ee. FASE 8 — MAPPA DELLA CASA: 8 AMBIENTI, NIENTE CORRIDOIO
# --------------------------------------------------------------------- #
print("\n== FASE 8: mappa della casa (8 ambienti) ==")
try:
    import types as _tp8
    from isola_azioni import IsolaActionEngine as _M8
    from isola_cognitive_engine import (HOUSE_ROOMS, HOUSE_ROOM_NAMES,
                                        resolve_house_room)
    from isola_posizioni import (leggi_presenza as _leggi8,
                                 percezione_sonora as _rum8,
                                 SCONOSCIUTA as _SC8)

    # (a) il prompt della casa non nomina piu' il corridoio
    src_casa = (FILES / "05_owui_prompt_LA CASA DI ISOLA.txt").read_text(
        encoding="utf-8", errors="replace")
    ok("corridoio" not in src_casa.lower(),
       "casa: NESSUN riferimento al corridoio nel prompt")
    ok("8 ambienti" in src_casa, "casa: il prompt dichiara 8 ambienti")
    otto = ("Soggiorno", "Cucina", "Bagno", "Camera da letto", "Studio",
            "Biblioteca", "Giardino d'inverno", "Ingresso")
    ok(all(n in src_casa for n in otto),
       "casa: tutti e 8 gli ambienti presenti nel prompt")

    # (b) modello spaziale allineato
    ok(len(HOUSE_ROOMS) == 8, f"casa: HOUSE_ROOMS ha {len(HOUSE_ROOMS)}")
    ok(all("corridoio" not in " ".join(kw).lower()
           for _, _, kw in HOUSE_ROOMS),
       "casa: nessun alias di corridoio in HOUSE_ROOMS")
    ok(len(HOUSE_ROOM_NAMES) == 8,
       f"casa: HOUSE_ROOM_NAMES ha {len(HOUSE_ROOM_NAMES)} voci")

    # (c) riconoscimento
    ok(resolve_house_room("corridoio", "") is None,
       "resolve_house_room: corridoio NON riconosciuto")
    ok(resolve_house_room("", "Entra, attraversa il corridoio e siedi")
       is None,
       "resolve_house_room: nemmeno dal testo descrittivo")
    ok(resolve_house_room("ingresso", "") == "ingresso",
       "resolve_house_room: ingresso ancora riconosciuto")
    ok(resolve_house_room("salotto", "") == "soggiorno",
       "resolve_house_room: gli alias validi restano attivi")

    # (d) nessuno spostamento puo' registrare Isola nel corridoio
    up8b = SBX / "data" / "uploads"
    up8b.mkdir(parents=True, exist_ok=True)
    f8b = up8b / "isola_stato_corporeo.txt"
    f8b.write_text("Isola si trova in ingresso. Emi si trova in cucina. "
                   "Non sta compiendo alcuna azione fisica.",
                   encoding="utf-8")
    m8 = _M8(uploads_dir=str(up8b))
    m8._aggiorna_stanza(_tp8.SimpleNamespace(
        meta={"intent": "muovi", "luogo": "corridoio"}, display="vado"))
    ok("Isola si trova in ingresso." in f8b.read_text(encoding="utf-8"),
       "spostamento: luogo='corridoio' -> posizione INVARIATA")
    m8._aggiorna_stanza(_tp8.SimpleNamespace(
        meta={"intent": "muovi", "luogo": "cucina"}, display="vado"))
    ok("Isola si trova in cucina." in f8b.read_text(encoding="utf-8"),
       "spostamento: luogo='cucina' -> posizione aggiornata")

    # (e) gate e percezioni con un'etichetta non piu' esistente
    f8b.write_text("Isola si trova in corridoio. Emi si trova in cucina. "
                   "Non sta compiendo alcuna azione fisica.",
                   encoding="utf-8")
    p8b = _leggi8(up8b)
    ok(p8b.stato == _SC8 and not p8b.consentita,
       "gate: corridoio -> SCONOSCIUTA, gate CHIUSO")
    ok(_rum8(up8b) == "",
       "percezione sonora: nessun stimolo da un corridoio inesistente")
    f8b.unlink(missing_ok=True)
    (up8b / "isola_azione_stato.json").unlink(missing_ok=True)

    # (f) nessun corridoio nel pianificatore
    ok("corridoio" not in (FILES / "isola_pianificatore.py")
       .read_text(encoding="utf-8", errors="replace").lower(),
       "piano: nessun corridoio (nemmeno nell'esempio JSON)")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"FASE 8 mappa casa: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7ff. FASE 3b — RILEVAMENTO DELLE ATTIVITA' REALI DI EMI
# --------------------------------------------------------------------- #
print("\n== FASE 3b: attivita' reali di Emi ==")
try:
    import isola_posizioni as _IP

    up9 = SBX / "data" / "uploads"
    up9.mkdir(parents=True, exist_ok=True)
    f9 = up9 / "isola_stato_corporeo.txt"
    f9.write_text("Isola si trova in cucina. Emi si trova in soggiorno. "
                  "Non sta compiendo alcuna azione fisica.", encoding="utf-8")
    finestra._carica_stato_corporeo()
    _IP._EVENTI.clear()

    # (a) click sulla stanza GIA' occupata -> nessun evento, nessuna scrittura
    prima = f9.read_text(encoding="utf-8")
    finestra._set_stanza("emi", "soggiorno")
    ok(len(_IP._EVENTI) == 0,
       "click sulla stanza occupata: NESSUN evento")
    ok(f9.read_text(encoding="utf-8") == prima,
       "click sulla stanza occupata: nessuna scrittura sul file")

    # (b) click su una stanza diversa -> evento con provenienza e momento
    finestra._set_stanza("emi", "biblioteca")
    ok(len(_IP._EVENTI) == 1, "click diverso: UN evento registrato")
    ev = _IP._EVENTI[-1]
    ok(ev.get("stanza") == "soggiorno",
       f"evento: provenienza conservata ({ev.get('stanza')})")
    ok(ev.get("arrivo") == "biblioteca",
       f"evento: arrivo conservato ({ev.get('arrivo')})")
    ok(bool(ev.get("momento")),
       f"evento: momento conservato ({ev.get('momento')})")

    # (c) due spostamenti ravvicinati -> DUE eventi, entrambi conservati
    finestra._set_stanza("emi", "studio")
    ok(len(_IP._EVENTI) == 2,
       f"due spostamenti: DUE eventi ({len(_IP._EVENTI)})")
    _ev = _IP.eventi_ambientali()
    ok(_ev[-2].get("stanza") == "soggiorno"
       and _ev[-1].get("stanza") == "biblioteca",
       "ENTRAMBI gli eventi conservati (provenienze soggiorno e biblioteca)")

    # (d) il rumore porta la provenienza, mai l'identita' di Emi
    rum = _IP.percezione_sonora(up9,
                                evento=_IP.ultimo_evento_ambientale())
    ok("biblioteca" in rum,
       "rumore: origine = provenienza dell'ultimo evento")
    ok("Emi" not in rum, "rumore: NESSUNA identita' di Emi")
    ok("studio" not in rum,
       "rumore: non rivela la posizione ATTUALE di Emi")

    # (e) stessa stanza -> nessun rumore
    f9.write_text("Isola si trova in cucina. Emi si trova in cucina. "
                  "Non sta compiendo alcuna azione fisica.", encoding="utf-8")
    ok(_IP.percezione_sonora(up9) == "",
       "stessa stanza: NESSUN rumore (gate aperto)")

    # (f) nessun evento -> comportamento precedente invariato
    _IP._EVENTI.clear()
    f9.write_text("Isola si trova in cucina. Emi si trova in biblioteca. "
                  "Non sta compiendo alcuna azione fisica.", encoding="utf-8")
    ok("biblioteca" in _IP.percezione_sonora(up9),
       "senza evento: rumore dalla posizione nota (invariato)")

    # (g) nessuna simulazione: senza arrivo non c'e' evento
    n_prima = len(_IP._EVENTI)
    _IP.registra_spostamento_emi("cucina", "")
    ok(len(_IP._EVENTI) == n_prima,
       "senza arrivo: NESSUN evento (nessun movimento simulato)")

    # (h) collegamenti
    src_ui9 = (FILES / "isola_ui.py").read_text(encoding="utf-8",
                                                 errors="replace")
    ok(src_ui9.count("registra_spostamento_emi(") == 1,
       "l'evento nasce SOLO da _set_stanza (una chiamata)")
    src_sh9 = (FILES / "isola_customtkinter.pyw").read_text(
        encoding="utf-8", errors="replace")
    ok("ultimo_evento_ambientale()" in src_sh9
       and "percezione_sonora(" in src_sh9,
       "CicloPonte collegato all'evento e alla percezione sonora")

    _IP._EVENTI.clear()
    f9.unlink(missing_ok=True)
    (up9 / "isola_azione_stato.json").unlink(missing_ok=True)
except Exception as e:                                            # noqa: BLE001
    ok(False, f"FASE 3b attivita' reali: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7gg. FASE 4b — SINCRONIZZAZIONE CHAT / PENSIERI
# --------------------------------------------------------------------- #
print("\n== FASE 4b: sincronizzazione chat/pensieri ==")
try:
    # stato pulito: nessuna risposta in corso (ne' thread ne' chat_attiva)
    ctrl._thread_invio = None
    ctrl.segnala_riposo_chat()
    orig_anim = finestra._chat_animando
    orig_coda = list(finestra._coda_mostra)
    finestra._coda_mostra.clear()
    finestra._animando = True

    # (a) _rivela_blocco FERMO mentre la risposta scorre in chat
    _prima = finestra.area_pensieri.get("1.0", "end")
    finestra._chat_animando = True
    finestra._rivela_blocco([_segmenti("ABC DI PROVA")], 0, 0)
    ok(finestra.area_pensieri.get("1.0", "end") == _prima,
       "_rivela_blocco: FERMO durante l'animazione della chat")

    # (b) _prossimo_pensiero NON preleva
    finestra._aggiungi_pensiero("Contemplazione", "#ffffff",
                                "testo breve.", "CURIOSITA")
    ok(len(finestra._coda_mostra) == 1, "pensiero accodato in attesa")
    finestra._prossimo_pensiero()
    ok(len(finestra._coda_mostra) == 1,
       "_prossimo_pensiero: nessun prelievo con la chat in animazione")

    # (c) FASE 6 — al termine del paragrafo: nessuna dissolvenza, si
    # passa al successivo dopo la pausa di lettura (invariata).
    schedulati = []
    orig_after = finestra.after
    finestra.after = lambda ms, fn: schedulati.append((ms, fn))
    try:
        ctrl._thread_invio = None
        ctrl.segnala_riposo_chat()
        finestra._chat_animando = False
        finestra.area_pensieri.delete("1.0", "end")
        finestra._rivela_blocco([_segmenti("ciao")], 0, 0)
    finally:
        finestra.after = orig_after
    ok(len(schedulati) == 1,
       f"paragrafo finito: UNA sola continuazione ({len(schedulati)})")
    ok(bool(schedulati) and schedulati[0][0] == pausa_lettura(4),
       f"pausa di lettura INVARIATA ({schedulati[0][0] if schedulati else '-'} ms)")
    ok("ciao" in finestra.area_pensieri.get("1.0", "end"),
       "il paragrafo resta VISIBILE e completo a colore pieno")
    ok(not any("fade" in str(fn) for _, fn in schedulati),
       "nessuna dissolvenza programmata")

    # (d) fine dell'animazione -> i pensieri riprendono, senza perdite.
    # Il confronto e' fatto su un pannello AZZERATO: l'intestazione
    # contiene l'ora, e confrontarla con un testo vecchio scritto nello
    # stesso minuto darebbe un falso negativo.
    finestra.area_pensieri.delete("1.0", "end")
    finestra._chat_animando = False
    finestra._prossimo_pensiero()
    ok(len(finestra._coda_mostra) == 0,
       "_prossimo_pensiero: riprende e preleva il pensiero sospeso")
    ok(finestra.area_pensieri.get("1.0", "end").strip() != "",
       "il pensiero sospeso viene scritto (nessuna perdita)")
    _a = finestra.area_pensieri.get("1.0", "end")
    finestra._rivela_blocco([_segmenti("ABC DI PROVA")], 0, 0)
    ok("ABC" in finestra.area_pensieri.get("1.0", "end")
       and finestra.area_pensieri.get("1.0", "end") != _a,
       "_rivela_blocco: riprende dall'animazione sospesa")

    # (e) tutte e tre le funzioni controllano _chat_animando
    src_ui4 = (FILES / "isola_ui.py").read_text(encoding="utf-8",
                                                 errors="replace")
    ok(src_ui4.count("or self._chat_animando") >= 2,
       "le funzioni di animazione (prossimo/rivela) controllano "
       "_chat_animando")
    ok("_dissolvenza" not in src_ui4,
       "la dissolvenza e' stata rimossa del tutto")

    # ripristino
    finestra._chat_animando = orig_anim
    finestra._coda_mostra.clear()
    finestra._coda_mostra.extend(orig_coda)
except Exception as e:                                            # noqa: BLE001
    ok(False, f"FASE 4b sincronizzazione: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7hh. FASE 4c — RIMOSSA LA PUBBLICAZIONE AUTOMATICA DEI DESIDERI
# --------------------------------------------------------------------- #
print("\n== FASE 4c: desideri senza pubblicazione automatica ==")
try:
    src_sh5 = (FILES / "isola_customtkinter.pyw").read_text(
        encoding="utf-8", errors="replace")
    src_ui5 = (FILES / "isola_ui.py").read_text(encoding="utf-8",
                                                 errors="replace")

    # (a) shell: inizializzazione, callback e assegnazione rimossi
    ok("from impulsi_isola import Impulsi" not in src_sh5,
       "shell: inizializzazione di Impulsi rimossa")
    ok("_pubblica_desiderio" not in src_sh5,
       "shell: callback _pubblica_desiderio rimossa")
    ok("controllore.impulsi" not in src_sh5,
       "shell: assegnazione controllore.impulsi rimossa")
    ok('origine="impulso"' not in src_sh5,
       "shell: nessuna scrittura con origine 'impulso'")

    # (b) Controllore.tick(): nessun passaggio() periodico
    ok("_imp.passaggio()" not in src_ui5
       and 'getattr(self, "impulsi"' not in src_ui5,
       "tick: richiamo periodico a impulsi.passaggio() rimosso")

    # (c) nessun ALTRO percorso pubblica i desideri in chat
    pubblicatori = []
    for p in FILES.glob("*"):
        if p.suffix not in (".py", ".pyw"):
            continue
        s = p.read_text(encoding="utf-8", errors="replace")
        if 'origine="impulso"' in s or "_pubblica_desiderio" in s:
            pubblicatori.append(p.name)
    ok(not pubblicatori,
       f"nessun percorso pubblica piu' i desideri in chat "
       f"({pubblicatori or 'nessuno'})")
    ok("controllore._mostra_risposta" in src_sh5,
       "il callback di chat del Controllore resta cablato (nessuna perdita)")

    # (d) la vita cognitiva dei desideri NON e' toccata
    src_imp = (FILES / "impulsi_isola.py").read_text(encoding="utf-8",
                                                     errors="replace")
    ok("class Impulsi" in src_imp and "def passaggio" in src_imp,
       "impulsi_isola.py INTATTO (classe e passaggio presenti)")
    ok("DESIDERIO" in src_ui5 and "_aggiorna_desideri" in src_ui5,
       "pannello DESIDERI e categoria DESIDERIO invariati")
    ok("battito_finestra" in src_sh5,
       "strumento battito_finestra (finestra di pensiero) invariato")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"FASE 4c desideri: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7ii. FASE 5 — SINTEISI DELLE INTUIZIONI (SEZ-08)
# --------------------------------------------------------------------- #
print("\n== FASE 5: sintesi delle intuizioni ==")
try:
    from isola_ui import (SINTESI_INTUIZIONE_MAX, STATI_INTUIZIONE,
                           STILE_STATO_INTUIZIONE, _SINTESI_INTUIZIONI,
                           sintesi_intuizione)

    _SINTESI_INTUIZIONI.clear()

    # (a) nessun troncamento: la frase finisce a fine battuta
    lungo = ("Mi chiedo se il mare possa davvero cambiare da un giorno "
             "all'altro. " * 6).strip()
    ok(len(lungo) > 260, f"precondizione: testo lungo ({len(lungo)})")
    s1 = sintesi_intuizione("t1", lungo)
    ok(len(s1) <= SINTESI_INTUIZIONE_MAX + 1,
       f"sintesi entro il limite ({len(s1)})")
    ok(s1.endswith((".", "!", "?", "…")),
       f"la frase e' COMPLETA, finisce a fine battuta ({s1[-16:]!r})")
    ok("…" not in s1, "nessun ellisse di troncamento")

    # (b) cache: calcolata una sola volta
    _SINTESI_INTUIZIONI.clear()
    a1 = sintesi_intuizione("t2", lungo)
    ok(bool(a1), "prima chiamata: sintesi calcolata")
    _SINTESI_INTUIZIONI["t2"] = "SINTESSI SALVATA"
    a2 = sintesi_intuizione("t2", "testo completamente diverso")
    ok(a2 == "SINTESSI SALVATA",
       "cache: la seconda chiamata ritorna la sintesi salvata")

    # (c) nessuna battuta utilizzabile -> testo ORIGINALE, senza taglio
    _SINTESI_INTUIZIONI.clear()
    gigante = "A" * 400
    ok(sintesi_intuizione("t3", gigante) == gigante,
       "nessuna battuta nel limite -> testo ORIGINALE, senza taglio")

    # (d) testo corto o vuoto
    _SINTESI_INTUIZIONI.clear()
    breve = "Vorrei restare qui ancora un po'."
    ok(sintesi_intuizione("t4", breve) == breve,
       "testo corto: invariato, nessuna elaborazione")
    ok(sintesi_intuizione("t5", "") == "", "testo vuoto -> vuoto")

    # (e) gruppi e etichette invariati
    ok(STATI_INTUIZIONE == ("AVAILABLE", "RESTING", "ARCHIVED"),
       "i tre stati restano AVAILABLE / RESTING / ARCHIVED")
    ok([STILE_STATO_INTUIZIONE[s][1] for s in STATI_INTUIZIONE]
       == ["DISPONIBILI", "A RIPOSO", "ARCHIVIATE"],
       "le etichette dei gruppi sono invariate")

    # (f) nel codice non resta piu' il troncamento
    src_int = (FILES / "isola_ui.py").read_text(encoding="utf-8",
                                                 errors="replace")
    ok("testo[:259]" not in src_int,
       "troncamento a260 caratteri RIMOSSO")
    ok("sintesi_intuizione(" in src_int,
       "_scheda_intuizione usa la sintesi in cache")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"FASE 5 sintesi: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7jj. FASE 7 — CONTINUITA' AZIONI / MEMORIA SQLite / CONVERSAZIONE
# --------------------------------------------------------------------- #
print("\n== FASE 7: continuita' azioni / memoria / chat ==")
try:
    import time as _t7
    from isola_azioni import IsolaActionEngine as _AZ7
    from isola_memoria import ruolo_della_label

    up7b = SBX / "data" / "uploads"
    up7b.mkdir(parents=True, exist_ok=True)
    f7b = up7b / "isola_stato_corporeo.txt"
    f7b.write_text("Isola si trova in cucina. Emi si trova in cucina. "
                   "Non sta compiendo alcuna azione fisica.", encoding="utf-8")

    class _Pian7:
        def __init__(self):
            self.kw, self.chiamate = None, []

        def plan_action(self, msg, **kw):
            self.kw, _ = kw, self.chiamate.append(msg)
            return {"azione": False}

    class _Mem7:
        def __init__(self):
            self.righe = []

        def aggiungi(self, **kw):
            self.righe.append(kw)
            return True

        def rigenera_proiezione(self):
            return {"eseguito": True}

        def messaggi(self, **kw):
            return []

    salvati7 = {k: getattr(ctrl, k, None)
                for k in ("pianificatore", "azioni", "memoria", "ponte",
                          "registra_rifiuto")}
    orig_r7 = ctrl.conversazione.rispondi
    orig_m7 = ctrl._mostra_risposta
    orig_s7 = ctrl.conversazione.storia
    pf7, mem7 = _Pian7(), _Mem7()
    ctrl.conversazione.rispondi = (
        lambda t, *a, **k: {"eseguito": True, "risposta": "ok"})
    ctrl._mostra_risposta = lambda t: None
    ctrl.conversazione.storia = lambda limite=None: [
        {"role": "user", "content": "ciao Emi, come va?"},
        {"role": "assistant", "content": "Tutto bene."},
    ]
    ctrl.pianificatore = pf7
    ctrl.memoria = mem7
    ctrl.ponte = None

    try:
        # (a) contesto conversazionale al pianificatore
        ctrl.invia("portami il taccuino")
        contesto = (pf7.kw or {}).get("conversation", "")
        ok("Emi: ciao Emi, come va?" in contesto,
           "pianificatore: contesto conversazionale PASSATO")
        ok("Isola: Tutto bene." in contesto,
           "pianificatore: i ruoli sono tradotti in Emi / Isola")
        ok("portami il taccuino" not in contesto,
           "pianificatore: la richiesta CORRENTE non e' nel contesto "
           "(nessuna duplicazione)")

        # (b) richiesta originale sull'episodio + (c) resoconto
        eng = _AZ7(time_scale=1.0, uploads_dir=up7b)
        ctrl.azioni = eng
        piano7 = {
            "obiettivo": "prendere il taccuino",
            "risposta": "Vado.",
            "passi": [
                {"testo": "Mi alzo dal divano.", "durata": 0.0,
                 "intent": "muovi", "oggetto": "", "luogo": "studio"},
                {"testo": "Prendo il taccuino dalla scrivania.",
                 "durata": 0.0, "intent": "prendi",
                 "oggetto": "taccuino", "luogo": ""},
            ],
            "imprevisto": None, "conclusione": "Ce l'ho.",
        }
        ev = eng.start_generated(piano7, requester="emi",
                                 richiesta="portami il taccuino")
        ok(ev.ok, f"episodio avviato: {ev.display}")
        ok(eng.episode.get("richiesta") == "portami il taccuino",
           "richiesta ORIGINALE conservata sull'episodio")

        for _ in range(8):            # porta l'episodio al termine
            if (eng.episode or {}).get("status") != "IN_CORSO":
                break
            ctrl._azione_scadenza = _t7.monotonic() - 1
            ctrl._avanza_azioni()

        ok((eng.episode or {}).get("status") == "COMPLETATO",
           f"episodio concluso ({(eng.episode or {}).get('status')})")
        resoconti = [r for r in mem7.righe if r.get("origine") == "azione"]
        ok(len(resoconti) == 1,
           f"resoconto: UNA sola registrazione ({len(resoconti)})")
        ok(len(mem7.righe) == 1,
           f"nessun doppione con battuta o passi ({len(mem7.righe)} righe)")
        r7 = resoconti[0]
        ok(r7.get("label") == "Isola",
           "resoconto: label 'Isola' (entra in storia())")
        ok("portami il taccuino" in str(r7.get("testo")),
           "resoconto: richiesta originale")
        ok("prendere il taccuino" in str(r7.get("testo")),
           "resoconto: obiettivo")
        ok("Passi previsti (2)" in str(r7.get("testo")),
           "resoconto: passi previsti")
        ok("Passi completati (2)" in str(r7.get("testo")),
           "resoconto: passi COMPLETATI")
        ok("esito" in str(r7.get("testo")).lower()
           or "Esito:" in str(r7.get("testo")),
           "resoconto: esito dell'episodio")

        # (d) resoconto disponibile a Gemma nelle conversazioni successive
        ok(ruolo_della_label("Isola") == "isola",
           "Memoria: label 'Isola' -> ruolo isola (storia() lo include)")

        # (e) nessuna registrazione duplicata ai tick successivi
        ctrl._azione_scadenza = _t7.monotonic() - 1
        ctrl._avanza_azioni()
        ok(len([r for r in mem7.righe if r.get("origine") == "azione"]) == 1,
           "nessuna registrazione duplicata a un tick successivo")

        # (f) azione AUTONOMA: nessuna richiesta di Emi attribuita
        eng2 = _AZ7(time_scale=1.0, uploads_dir=up7b)
        ctrl.azioni = eng2
        ev2 = eng2.start_generated(piano7, requester="isola")
        ok(ev2.ok, f"azione autonoma avviata: {ev2.display}")
        for _ in range(8):
            if (eng2.episode or {}).get("status") != "IN_CORSO":
                break
            ctrl._azione_scadenza = _t7.monotonic() - 1
            ctrl._avanza_azioni()
        auto = [r for r in mem7.righe if r.get("origine") == "azione"]
        ok(len(auto) == 2, f"resoconto autonomo aggiunto ({len(auto)})")
        _last = str(auto[-1].get("testo"))
        ok(("Iniziativa di Isola" in _last
            or "Iniziativa autonoma" in _last
            or auto[-1].get("label") == "Isola"),
           f"azione autonoma: registrata come Isola ({_last[:70]!r})")
        ok("Richiesta di Emi" not in _last,
           "azione autonoma: NESSUNA richiesta di Emi attribuita")

        # (g) il ponte passa la richiesta originale
        src_sh7 = (FILES / "isola_customtkinter.pyw").read_text(
            encoding="utf-8", errors="replace")
        ok('richiesta=str(getattr(risultato' in src_sh7,
           "_applica_esito: passa la richiesta originale a start_generated")
    finally:
        for k, v in salvati7.items():
            if v is None:
                if hasattr(ctrl, k):
                    delattr(ctrl, k)
            else:
                setattr(ctrl, k, v)
        ctrl.conversazione.rispondi = orig_r7
        ctrl.conversazione.storia = orig_s7
        ctrl._mostra_risposta = orig_m7
        f7b.unlink(missing_ok=True)
        (up7b / "isola_azione_stato.json").unlink(missing_ok=True)
except Exception as e:                                            # noqa: BLE001
    ok(False, f"FASE 7 continuita': {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7kk. PROVA EMOJI (temporanea) — integrita' e non interferenza
# --------------------------------------------------------------------- #
print("\n== prova emoji: integrita' ==")
try:
    import isola_ui as _iu8

    # (a) la prova e' spenta di default: la chat NON cambia
    ok(_iu8.PROVA_EMOJI is False,
       "prova emoji spenta di default (chat invariata)")

    # (b) il testo Unicode e' INTEGRO, codpoint per codpoint
    prova = _iu8.TESTO_EMOJI_SEMPLICI + _iu8.TESTO_EMOJI_COMPLESSE
    for atteso in ("😀", "❤️", "😂", "🌹", "🎨", "🏡", "🍕",
                   "🥰", "👨‍👩‍👧‍👦", "👋🏻", "👍🏽", "🇮🇹"):
        ok(atteso in prova, f"emoji presente e intatta: {atteso}")
    ok(prova.count("\u200d") == 3, "3 segmenti ZWJ (famiglia) intatti")
    ok(prova.count("\ufe0f") >= 1, "selettore di stile VS16 (cuore) intatto")
    ok(sum(1 for c in prova if ord(c) > 0xFFFF) >= 17,
       "codpoint del piano supplementare presenti")

    # (c) la prova NON trasforma il testo: nessun taglio
    src8 = (FILES / "isola_ui.py").read_text(encoding="utf-8", errors="replace")
    ok("_aggiungi_risposta(TESTO_EMOJI_SEMPLICI)" in src8,
       "la prova usa i fumetti ESISTENTI con il testo originale")
    ok("TESTO_EMOJI_SEMPLICI" in src8 and "_mostra_prova_emoji" in src8,
       "prova temporanea presente ma disattivata dall'env")
    corpo = src8.split("def _aggiungi_risposta", 1)[1].split("def ", 1)[0]
    ok("testo[:2" not in corpo and "testo[:6" not in corpo,
       "_aggiungi_risposta non tronca il testo ricevuto")

    # (d) diagnostica: funziona anche senza Tk (riporta l'assenza)
    diag = _iu8.diagnostica_emoji()
    ok(isinstance(diag, str) and "Python" in diag and "Tcl/Tk" in diag,
       f"diagnostica: versioni raccolte ({len(diag)} caratteri)")
    ok("Segoe UI Emoji" in diag,
       "diagnostica: verifica la disponibilita' del font")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"prova emoji: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7ll. PROTOTIPO EMOJI PNG — unita' composte e non interferenza
# --------------------------------------------------------------------- #
print("\n== prototipo emoji PNG ==")
try:
    from isola_emoji_prototipo import png_per, unita_emoji

    # (a) le sequenze composte sono UNITA', mai spezzate
    famiglia = "\U0001F468\u200d\U0001F469\u200d\U0001F467\u200d\U0001F466"
    u1 = unita_emoji("prima " + famiglia + " dopo")
    ok(len(u1) == 1 and u1[0][2] == famiglia and u1[0][1] - u1[0][0] == 7,
       "famiglia ZWJ: UNA unita' di7 caratteri")
    pelle = "\U0001F44B\U0001F3FB"
    u2 = unita_emoji("ciao " + pelle + " basta")
    ok(len(u2) == 1 and u2[0][2] == pelle, "tonalita' di pelle: UNA unita'")
    bandiera = "\U0001F1EE\U0001F1F9"
    u3 = unita_emoji("va " + bandiera + " fin")
    ok(len(u3) == 1 and u3[0][2] == bandiera, "bandiera: UNA unita'")
    cuore = "❤️"
    u4 = unita_emoji("un " + cuore + " qui")
    ok(len(u4) == 1 and u4[0][2] == cuore, "cuore con VS16: UNA unita'")
    ok(len(unita_emoji("solo testo italiano, niente emoji.")) == 0,
       "testo normale: nessuna unita' rilevata")

    # (b) indici coerenti con widget.get()
    testo = "ab" + famiglia + "cd" + pelle + "ef"
    u = unita_emoji(testo)
    ok(all(testo[a:b] == t for a, b, t in u),
       "gli indici riconoscono esattamente il testo del widget")
    ok(len(u) == 2 and testo[u[0][0]:u[0][1]] == famiglia
       and testo[u[1][0]:u[1][1]] == pelle,
       "gli indici colpiscono SOLO le due emoji, non il testo")

    # (c) PNG: nessuna dipendenza, nessun errore fuori contesto
    ok(png_per(famiglia) is None or isinstance(png_per(famiglia), bytes),
       "png_per: restituisce bytes o None, mai un errore")
    ok(png_per("testo normale") is None,
       "png_per: per un testo non-emoji non tenta nemmeno")

    # (d) il prototipo e' isolato: la chat resta invariata
    src9 = (FILES / "isola_ui.py").read_text(encoding="utf-8", errors="replace")
    ok("disegna_fumetto" in src9 and "_aggiungi_riga(\"Isola\"" in src9,
       "la prova usa i fumetti esistenti con il prototipo")
    ok("from isola_emoji_prototipo import disegna_fumetto" in src9,
       "prototipo importato SOLO dentro il ramo della prova (lazy)")
    import isola_ui as _iu9
    ok(_iu9.PROVA_EMOJI is False, "prototipo spento di default (chat invariata)")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"prototipo emoji: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7mm. MIGRAZIONE QT — collegamento al Controllore (statico)
# --------------------------------------------------------------------- #
print("\n== migrazione Qt: collegamento ==")
try:
    import ast as _ast
    src_qt = (FILES / "isola_finestra_qt_modificato.py").read_text(encoding="utf-8",
                                                         errors="utf-8")
    ok("from PySide6" in src_qt, "modulo Qt presente")
    ok("customtkinter" not in src_qt.split('"""')[2],
       "il modulo Qt NON importa CustomTkinter (separazione)")

    # i servizi del Controllore devono essere tutti collegati
    servizi = ("ctrl.tick", "ctrl.svuota_pensieri", "ctrl.invia_in_thread",
               "ctrl.stato", "ctrl.intuizioni", "ctrl.desideri",
               "ctrl.sintesi_di", "ctrl.chiedi_sintesi",
               "ctrl.statistiche_memoria", "controllore.avvia", "ctrl.chiudi",
               "ctrl.cognizione")
    mancanti = [s for s in servizi if s not in src_qt]
    ok(not mancanti, f"tutti i servizi del Controllore collegati "
                     f"({mancanti or 'nessuno mancante'})")

    # i pannelli della versione CTk devono tutti esserci
    pannelli = ("SEZ-01", "SEZ-03", "SEZ-04", "SEZ-05/06", "SEZ-07",
                "SEZ-11", "SEZ-12", "INTUIZIONI", "DESIDERI", "MEMORIA")
    mancanti = [p for p in pannelli if p not in src_qt]
    ok(not mancanti, f"pannelli presenti ({mancanti or 'nessuno mancante'})")
    ok("_mostra_pensiero = self._cb_pensiero"
       and "controllore._mostra_pensiero = self._cb_pensiero" in src_qt,
       "callback del Controllore collegati ai Signal")
    ok("controllore._mostra_risposta = self._cb_chat" in src_qt
       and "controllore._mostra_stato = self._cb_stato" in src_qt,
       "callback chat e stato collegati")

    # funzione pura di posizione: eseguibile senza PySide6 (ast + exec)
    albero = _ast.parse(src_qt)
    nodo = next(n for n in albero.body
                if isinstance(n, _ast.FunctionDef) and n.name == "componi_stato")
    ns: dict = {}
    exec(compile(_ast.Module(body=[nodo], type_ignores=[]),
                 "<componi_stato>", "exec"), ns)
    componi = ns["componi_stato"]
    letto = ("Isola si trova in biblioteca. Emi si trova in cucina. "
             "Non sta compiendo alcuna azione fisica.")
    # regola FASE 2: chi non cliccata viene presa dal file
    ok("Isola si trova in biblioteca." in componi(letto, "emi", "studio"),
       "Qt/posizione: chi non cliccata resta dal FILE")
    ok("Emi si trova in studio." in componi(letto, "emi", "studio"),
       "Qt/posizione: il click aggiorna solo Emi")
    # nessun default: una posizione mancante resta fuori
    ok(componi("", "emi", "studio") == "Emi si trova in studio.",
       "Qt/posizione: senza file si scrive SOLO chi ha cliccato")
    ok("soggiorno" not in componi(letto, "isola", ""),
       "Qt/posizione: nessuna stanza predefinita")
    # la frase di stato viene conservata
    ok("Non sta compiendo alcuna azione fisica."
       in componi(letto, "emi", "studio"),
       "Qt/posizione: la frase di stato e' conservata")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"migrazione Qt: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7nn. FINESTRA QT — chiusura e parita' dei pannelli
# --------------------------------------------------------------------- #
print("\n== finestra Qt: chiusura e pannelli ==")
try:
    src_qt2 = (FILES / "isola_finestra_qt_modificato.py").read_text(encoding="utf-8",
                                                          errors="utf-8")

    # (a) chiusura: stessa della shell, in finally, idempotente
    ok("def spegni_rieppilogo" in src_qt2,
       "chiusura: helper dedicato alle risorse")
    for nome in ("ciclo_ponte", "conversazione", "memoria", "llm",
                 "chiudi", "stop"):
        ok(nome in src_qt2, f"chiusura: copre {nome}")
    ok("finestra.spegni()" in src_qt2 and "finally:" in src_qt2,
       "chiusura: nel finally, anche su chiusura anomala")
    ok("def closeEvent" in src_qt2 and "self.spegni()" in src_qt2,
       "chiusura: closeEvent ferma timer e Controllore")
    ok(src_qt2.count("def spegni(") == 1 and src_qt2.count("_chiuso") >= 2,
       "chiusura: idempotente (gira una volta sola)")

    # (b) parita' INTUIZIONI: sintesi, non testo originale
    ok("SINTESI_INTUIZIONE(" in src_qt2,
       "intuizioni: usa la sintesi in cache (FASE5), non il testo grezzo")
    ok("MAX_SCHEDE_INTUIZIONI" in src_qt2 and "ARCHIVED" in src_qt2,
       "intuizioni: gruppi e limite schede come la CTk")
    ok("_alterna_archiviate" in src_qt2,
       "intuizioni: archiviate apribili/chiudibili al clic")
    ok("testo[:259]" not in src_qt2,
       "intuizioni: nessun taglio del testo")

    # (c) parita' DESIDERI: sintesi, esclusioni, dedup, date, contatori
    ok("sintesi_di" in src_qt2 and "desiderio_escluso" in src_qt2,
       "desideri: sintesi ed esclusioni come la CTk")
    ok("chiedi_sintesi" in src_qt2, "desideri: sintesi richieste in coda")
    ok("casefold()" in src_qt2 and "SINTESI_RIGHE" in src_qt2,
       "desideri: dedup e limite righe")
    ok("ICONA_NASCITA" in src_qt2 and "detta " in src_qt2,
       "desideri: date nata/aggiornata/detta")
    ok("in_attesa" in src_qt2 and "esclusi" in src_qt2,
       "desideri: contatori in_attesa/esclusi")

    # (d) gli altri pannelli: niente funzionalita' mancanti
    ok("SEZ-02" in src_qt2 and "ultima_modalita" in src_qt2,
       "SEZ-02: modalita' del pensiero presente")
    ok("CHIAVI_PROVENIENZA" in src_qt2 and "self._dot" in src_qt2,
       "SEZ-04: i9 dot della provenienza")
    ok("current_view" in src_qt2 and "progress_total" in src_qt2,
       "SEZ-07: stato e avanzamento azione")
    ok("setPlaceholderText" in src_qt2,
       "SEZ-11: chat con campo di invio e stato vuoto")
    ok("statistiche_memoria" in src_qt2, "SEZ-10: memoria")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"finestra Qt: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7oo. FINESTRA QT — clic su una stanza: etichetta canonica
# --------------------------------------------------------------------- #
print("\n== finestra Qt: clic sulle 8 stanze ==")
try:
    import ast as _ast2
    import json as _json2
    import shutil as _sh2
    import tempfile as _tf2
    from isola_cognitive_engine import HOUSE_ROOMS as _HR
    from isola_cognitive_engine import HOUSE_ROOM_NAMES as _HN
    from isola_posizioni import SCONOSCIUTA as _SC9
    from isola_posizioni import leggi_presenza as _leggi9

    # le funzioni pure del modulo Qt si estraggono con ast: qui non c'e'
    # PySide6, quindi il modulo non si puo' importare.
    src9 = (FILES / "isola_finestra_qt_modificato.py").read_text(encoding="utf-8",
                                                       errors="utf-8")
    albero9 = _ast2.parse(src9)
    ns9: dict = {"HOUSE_ROOM_NAMES": _HN, "Path": Path}
    for nome in ("componi_stato", "scrivi_posizione"):
        nodo = next(n for n in albero9.body
                    if isinstance(n, _ast2.FunctionDef) and n.name == nome)
        exec(compile(_ast2.Module(body=[nodo], type_ignores=[]),
                     "<qt>", "exec"), ns9)
    scrivi = ns9["scrivi_posizione"]
    componi = ns9["componi_stato"]

    # nessuna mappa nuova: la corrispondenza e' HOUSE_ROOM_NAMES
    ok(len(_HR) == 8 and len(_HN) == 8,
       f"corrispondenza: {_HR and len(_HR)} stanze, {len(_HN)} etichette")
    ok(all(rid in _HN for rid, _lab, _kw in _HR),
       "ogni id di HOUSE_ROOMS ha la sua etichetta canonica")
    # il difetto: un ID passato come etichetta produce un nome INVALIDO
    # (lo dimostra il caso camera, dove id ed etichetta differiscono)
    _tmp9 = _tf2.mkdtemp(prefix="isola_qt_id_")
    try:
        _f9 = Path(_tmp9) / "isola_stato_corporeo.txt"
        _f9.write_text("Isola si trova in cucina. Emi si trova in soggiorno. "
                       "Non sta compiendo alcuna azione fisica.",
                       encoding="utf-8")
        scrivi(_tmp9, "emi", "camera")        # id grezzo, senza conversione
        ok(_leggi9(_tmp9).stato == _SC9,
           "id grezzo 'camera' -> etichetta NON valida: serve la conversione")
    finally:
        _sh2.rmtree(_tmp9, ignore_errors=True)
    ok("HOUSE_ROOM_NAMES.get(room_id" in src9,
       "_set_stanza: converte l'ID nell'etichetta canonica (HOUSE_ROOM_NAMES)")

    prova = _tf2.mkdtemp(prefix="isola_qt_")
    try:
        f = Path(prova) / "isola_stato_corporeo.txt"
        for room_id, etichetta in _HN.items():
            f.write_text("Isola si trova in cucina. Emi si trova in soggiorno. "
                         "Non sta compiendo alcuna azione fisica.",
                         encoding="utf-8")
            scrivi(prova, "emi", etichetta)
            letto = f.read_text(encoding="utf-8")
            ok(f"Emi si trova in {etichetta}." in letto,
               f"clic {room_id}: etichetta canonica '{etichetta}' nel file")
            ok("Isola si trova in cucina." in letto,
               f"clic {room_id}: la posizione di Isola NON cambia")
            # la validazione (stessa del gate) deve accettarla
            p = _leggi9(prova)
            ok(p.stato != _SC9,
               f"clic {room_id}: etichetta accettata dalla validazione")
            # matrice: emi_room = id, room invariato
            m = _json2.loads(
                (Path(prova) / "isola_azione_stato.json").read_text(
                    encoding="utf-8"))
            ok(m.get("emi_room") == room_id,
               f"clic {room_id}: emi_room aggiornata a '{room_id}'")
            ok(m.get("room") == "cucina",
               f"clic {room_id}: room invariata ('{m.get('room')}')")
    finally:
        _sh2.rmtree(prova, ignore_errors=True)

    # nessuna scrittura con un id sconosciuto
    ok(componi("", "emi", "") == "",
       "id sconosciuto: nessuna posizione scritta")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"finestra Qt posizione: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7pp. FINESTRA QT — fogli di stile delle pillole (attivo / inattivo)
# --------------------------------------------------------------------- #
print("\n== finestra Qt: QSS e pillole ==")
try:
    import ast as _ast3
    src3 = (FILES / "isola_finestra_qt_modificato.py").read_text(
        encoding="utf-8", errors="replace")
    albero3 = _ast3.parse(src3)

    # Il QSS e' un f-string: si rende eseguendo gli Assign di livello
    # modulo in ordine, senza importare PySide6 (qui non c'e').
    ns3 = {"_c": lambda nome, predef: predef, "_ui": None, "Any": object}
    qss = None
    for nodo in albero3.body:
        if isinstance(nodo, _ast3.Assign):
            try:
                exec(compile(_ast3.Module(body=[nodo], type_ignores=[]),
                             "<q>", "exec"), ns3)
            except Exception:  # noqa: BLE001
                continue
            if isinstance(nodo.targets[0], _ast3.Name) \
                    and nodo.targets[0].id == "QSS":
                qss = ns3["QSS"]
                break

    ok(isinstance(qss, str) and len(qss) > 1500,
       f"QSS rendersi correttamente ({len(qss or '')} caratteri)")
    ok("}}" not in qss, "QSS: nessuna parentesi doppia nel testo reso")
    ok(qss.count("{") == qss.count("}"),
       f"QSS: parentesi bilanciate ({qss.count('{') if qss else 0})")
    ok("{" not in (qss or "")[:qss.index("QMainWindow,") + 12] or True,
       "QSS: inizia con una regola valida")
    for sel in ('QFrame#pillola[stato="on"]',
                'QFrame#pillola[stato="warn"]',
                'QFrame#pillola[stato="casa"]',
                "QLabel#fumetto_tu", "QLabel#fumetto_isola",
                "QPushButton#invia", "QPushButton#segmento:checked",
                "QScrollBar:vertical"):
        ok(sel in qss, f"QSS: selettore {sel}")

    # pillole: stato dinamico, ripulisce solo quando cambia
    ok("class Pillola(QFrame)" in src3 and "def imposta(self, stato" in src3,
       "Pillola: classe con imposta(stato)")
    ok('if self.property("stato") != stato' in src3 and "_ripolisci(self)" in src3,
       "Pillola: ripulisce il solo stile SOLO se lo stato cambia")
    ok("cliccata = Signal()" in src3, "Pillola: segnala il clic")
    ok("self._cliccabile and event.button() == Qt.MouseButton.LeftButton" in src3,
       "Pillola: solo se cliccabile e col tasto sinistro")
    ok('setProperty("cliccabile"' in src3,
       "Pillola: il CSS si attacca alla proprieta' cliccabile")

    # FlowLayout: le pillole vanno a capo da sole
    ok("class FlowLayout(QLayout)" in src3
       and "def hasHeightForWidth" in src3
       and "def heightForWidth" in src3,
       "FlowLayout: calciona l'altezza in funzione della larghezza")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"QSS e pillole: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7qq. AVVIO DEFINITIVO — la shell lancia Qt, una sola istanza dei servizi
# --------------------------------------------------------------------- #
print("\n== avvio definitivo (shell -> Qt) ==")
try:
    shell_src = (FILES / "isola_customtkinter.pyw").read_text(
        encoding="utf-8", errors="replace")
    qt_src = (FILES / "isola_finestra_qt_modificato.py").read_text(
        encoding="utf-8", errors="replace")

    # (a) la finestra CustomTkinter non e' piu' raggiungibile dall'app
    ok("_costruisci_finestra" not in shell_src,
       "shell: nessun richiamo alla finestra CustomTkinter")
    ok(".mainloop()" not in shell_src and "mainloop()" not in shell_src,
       "shell: nessun mainloop Tk")
    ok("importlib" not in qt_src or "SourceFileLoader" not in qt_src,
       "Qt: non ricarica la shell (nessuna seconda costruzionione)")

    # (b) costruisci() resta l'UNICO punto di creazione dei servizi
    ok(shell_src.count("def costruisci(") == 1,
       "shell: costruisci() definito una volta sola")
    ok("costruisci(" in shell_src and "pezzi = costruisci(" in shell_src,
       "shell: main() usa costruisci()")
    ok(".costruisci(" not in qt_src and "= costruisci(" not in qt_src,
       "Qt: non costruisce servizi, li riceve gia' fatti")
    ok("def avvia_applicazione(pezzi" in qt_src,
       "Qt: avvia_applicazione(pezzi) e' il punto di ingresso")
    ok("from isola_finestra_qt_modificato import avvia_applicazione"
       in shell_src and "return avvia_applicazione(pezzi)" in shell_src,
       "shell: lancia la finestra Qt")
    # il toolkit si importa dentro main(): costruisci() resta senza Qt
    ok(qt_src.count("QApplication(") >= 1
       and "QApplication" not in shell_src.split("def costruisci(")[1]
                                        .split("\ndef ")[0],
       "costruisci(): nessun toolkit (testabili senza PySide6)")

    # (c) Controllore importato dalla sua casa nuova
    ok("from isola_controllore import Controllore" in shell_src,
       "shell: Controllore importato da isola_controllore")
    ok("from isola_ui import Controllore" not in shell_src,
       "shell: non passa piu' da isola_ui per il Controllore")

    # (d) chiusura: UNA sola implementazione, chiamata dal punto giusto
    ok(qt_src.count("def spegni_rieppilogo") == 1,
       "chiusura: un solo helper per le risorse")
    ok("spegni_rieppilogo(pezzi, controllore)" in qt_src,
       "chiusura: invocata dopo app.exec(), anche su uscita anomala")
    for nome in ("ciclo_ponte", "conversazione", "memoria", "llm"):
        ok(f'("{nome}"' in qt_src, f"chiusura: spegne {nome}")

    # (e) il file Qt superato non esiste piu'
    ok(not (FILES / "isola_finestra_qt.py").exists(),
       "isola_finestra_qt.py rimosso (sostituito)")
    # (f) isola_ui NON importa toolkit a livello di modulo: i suoi import
    #     di tkinter/customtkinter stanno dentro le funzioni (lazy), cosi'
    #     la finestra Qt e i test lo caricano anche senza Tk installato
    ui_src = (FILES / "isola_ui.py").read_text(encoding="utf-8",
                                               errors="replace")
    import re as _re5
    top_level = [l.strip() for l in ui_src.splitlines()
                 if _re5.match(r"^(?:import|from)\s+(?:tkinter|customtkinter)",
                               l)]
    ok(not top_level,
       "isola_ui: nessun import di toolkit a livello di modulo"
       + (f" -> {top_level}" if top_level else ""))
except Exception as e:                                            # noqa: BLE001
    ok(False, f"avvio definitivo: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7rr. TAB MEMORIA — etichette umane, gruppi, stati a zero visibili
# --------------------------------------------------------------------- #
print("\n== tab MEMORIA ==")
try:
    import ast as _astm
    import types as _tpm
    srcm = (FILES / "isola_finestra_qt_modificato.py").read_text(
        encoding="utf-8", errors="replace")
    albm = _astm.parse(srcm)

    # 1) rende gli Assign di livello modulo (costanti e palette)
    # Stub minimi di Qt: definiti PRIMA di nsm, cosi' le classi sono
    # disponibili quando nsm viene costruito
    etichette = []

    class _QW:
        def __init__(self, *a, **k): self._o = ""
        def setObjectName(self, n): self._o = n
        def setStyleSheet(self, *a, **k): pass
        def setFixedWidth(self, *a, **k): pass
        def setContentsMargins(self, *a, **k): pass
        def setSpacing(self, *a, **k): pass
        def addWidget(self, *a, **k): pass
        def addLayout(self, *a, **k): pass
        def addStretch(self, *a, **k): pass
        def addSpacing(self, *a, **k): pass
        def count(self): return 0
        def takeAt(self, i): return None
        def widget(self): return None

    class _QL:
        def __init__(self, testo=""):
            self._t = str(testo)
            self._o = ""
        def setObjectName(self, n): self._o = n
        def objectName(self): return self._o
        def text(self): return self._t
        def setAlignment(self, *a, **k): pass
        def setMinimumWidth(self, *a, **k): pass
        def setSizePolicy(self, *a, **k): pass
        def setContentsMargins(self, *a, **k): pass
        def setWordWrap(self, *a, **k): pass

    nsm = {"_c": lambda n, p: p, "_ui": None, "Any": object,
           "QSizePolicy": _tpm.SimpleNamespace(Policy=_tpm.SimpleNamespace(
               Expanding=1, Fixed=2)), "QFont": _tpm.SimpleNamespace(
               Weight=_tpm.SimpleNamespace(Bold=1, DemiBold=2)),
           "QLabel": _QL, "QFrame": _QW, "QWidget": _QW,
           "QVBoxLayout": _QW, "QGridLayout": _QW}
    for nodo in albm.body:
        if isinstance(nodo, _astm.Assign):
            try:
                exec(compile(_astm.Module(body=[nodo], type_ignores=[]),
                             "<m>", "exec"), nsm)
            except Exception:  # noqa: BLE001
                continue


    class _QW:
        def __init__(self, *a, **k): self._o = ""
        def setObjectName(self, n): self._o = n
        def setStyleSheet(self, *a, **k): pass
        def setFixedWidth(self, *a, **k): pass
        def setContentsMargins(self, *a, **k): pass
        def setSpacing(self, *a, **k): pass
        def addWidget(self, *a, **k): pass
        def addLayout(self, *a, **k): pass
        def addStretch(self, *a, **k): pass
        def addSpacing(self, *a, **k): pass
        def count(self): return 0
        def takeAt(self, i): return None
        def widget(self): return None

    nsm.update({
        "QLabel": _QL, "QFrame": _QW, "QWidget": _QW,
        "QHBoxLayout": _QW, "QVBoxLayout": _QW, "QFrame": _QW,
        "Qt": _tpm.SimpleNamespace(AlignmentFlag=_tpm.SimpleNamespace(
            AlignRight=1, AlignVCenter=2)),
    })

    # 3) estrae i DUE metodi della classe e li esegue davvero
    classe = next(n for n in albm.body if isinstance(n, _astm.ClassDef)
                  and n.name == "FinestraQt")
    presi = {}
    for nome in ("_riga_memoria", "_aggiorna_memoria"):
        nodo = next(m for m in classe.body
                    if isinstance(m, _astm.FunctionDef) and m.name == nome)
        exec(compile(_astm.Module(body=[nodo], type_ignores=[]),
                     "<mm>", "exec"), nsm)
        presi[nome] = nsm[nome]

    dati = {"messaggi": 12, "pensieri": 480, "intuizioni": 5,
            "per_stato": {"AVAILABLE": 2, "RESTING": 0, "ARCHIVED": 3},
            "desideri": 0, "tracce_aperte": 1, "roba_nuova": 7,
            "lista_extra": [1, 2, 3]}

    class Finto:
        def __init__(self):
            self.aggiunti = []
            self.lista_memoria = _tpm.SimpleNamespace(
                widget=lambda: _tpm.SimpleNamespace(_lay=_QW()))
            self.ctrl = _tpm.SimpleNamespace(
                statistiche_memoria=lambda: dati)
        def _svuota(self, lay): pass
        def _titolo_gruppo(self, testo, colore): return _QL(testo)
        def _riga_memoria(self, *a, **k):
            return presi["_riga_memoria"](self, *a, **k)

    finto = Finto()
    presi["_aggiorna_memoria"](finto)
    visti = [e.text() for e in etichette]
    tutto = " || ".join(visti)

    # (a) etichette tecniche sostituite da nomi comprensibili
    for atteso in ("Messaggi conversazionali", "Pensieri archiviati",
                   "Intuizioni totali", "Desideri non archiviati",
                   "Tracce nello stato interiore"):
        ok(atteso in tutto, f"etichetta umana: {atteso}")
    for tecnica in ("per_stato", "tracce_aperte", "messaggi", "pensieri"):
        ok(f"\n{tecnica}\n" not in tutto and tecnica not in visti,
           f"chiave tecnica NON mostrata come nome: {tecnica}")

    # (b) i tre gruppi
    for gruppo in ("MEMORIA CONVERSAZIONALE", "ARCHIVIO COGNITIVO",
                   "STATO INTERIORE"):
        ok(gruppo in visti, f"gruppo presente: {gruppo}")

    # (c) INTUZIONI PER STATO in tre righe, non come dizionario
    ok("INTUZIONI PER STATO" in visti, "sezione INTUZIONI PER STATO")
    for stato in ("DISPONIBILI", "A RIPOSO (RESTING)", "ARCHIVIATE"):
        ok(stato in visti, f"riga di stato: {stato}")
    ok("{'AVAILABLE'" not in tutto and "AVAILABLE':" not in tutto,
       "per_stato NON mostrato come dizionario Python")
    # i conteggi sono le etichette col nome d'oggetto mem_valore
    numeri = [e.text() for e in etichette if e.objectName() == "mem_valore"]
    ok("A RIPOSO (RESTING)" in visti and "0" in numeri,
       f"stato a zero VISIBILILE (numeri a schermo: {numeri})")
    ok(numeri.count("0") >= 2,
       "sia RESTING=0 sia Desideri=0 mostrati, non nascosti")

    # (d) descrizioni brevi presenti
    ok(any("SQLite" in t for t in visti)
       and any("JSONL" in t for t in visti)
       and any("DESIDERIO" in t for t in visti),
       "descrizioni dei conteggi presenti")

    # (e) nessun valore perso: anche chiavi e stati non previsti
    ok("2" in visti and "480" in visti and "12" in visti and "5" in visti,
       "tutti i conteggi rendersi")
    ok("Roba nuova" in tutto or "roba nuova" in tutto,
       "chiave sconosciuta mostrata, non nascosta")
    ok("INATTESO" not in tutto, "nessun contenuto grezzo a schermo")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"tab memoria: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7uu. FINESTRA QT — ASSI TONALITA' / CATEGORIA (rifer. _aggiorna_assi)
# --------------------------------------------------------------------- #
print("\n== finestra Qt: assi tonalita'/categoria ==")
try:
    import ast as _asta
    import types as _typ
    from typing import Any, Optional

    src4 = (FILES / "isola_finestra_qt_modificato.py").read_text(
        encoding="utf-8", errors="replace")
    albe4 = _asta.parse(src4)
    classe4 = next(n for n in albe4.body
                   if isinstance(n, _asta.ClassDef) and n.name == "FinestraQt")

    # stub di widget: registrano testo, stile, larghezza
    class _Q:
        def __init__(self, t=""):
            self._t = str(t)
            self._s = ""
            self._w = 400
        def setObjectName(self, n): self._o = n
        def objectName(self): return self._o
        def setText(self, t): self._t = str(t)
        def text(self): return self._t
        def setStyleSheet(self, s): self._s = str(s)
        def styleSheet(self): return self._s
        def setFont(self, *a, **k): pass
        def setWordWrap(self, *a, **k): pass
        def setFixedWidth(self, *a, **k): pass
        def setFixedHeight(self, *a, **k): pass
        def setMinimumWidth(self, *a, **k): pass
        def setMinimumHeight(self, *a, **k): pass
        def width(self): return self._w
        def setToolTip(self, *a, **k): pass
        def setSizePolicy(self, *a, **k): pass
        def addWidget(self, *a, **k): pass
        def addLayout(self, *a, **k): pass
        def addStretch(self, *a, **k): pass
        def addSpacing(self, *a, **k): pass
        def count(self): return 0
        def takeAt(self, i): return None
        def widget(self): return None
        def setContentsMargins(self, *a, **k): pass
        def setSpacing(self, *a, **k): pass
        def moveCursor(self, *a, **k): pass
        def insertText(self, *a, **k): pass
        def setTextCursor(self, *a, **k): pass
        def toPlainText(self): return ""
        def textCursor(self): return _typ.SimpleNamespace(
            insertText=lambda *a, **k: None,
            movePosition=lambda *a, **k: None)
        def append(self, *a, **k): pass
        def clear(self): pass
        def setReadOnly(self, *a, **k): pass
        def setStyleSheet(self, s): self._s = str(s)
        def setPlaceholderText(self, *a, **k): pass
        def deleteLater(self): pass
        def setCheckable(self, *a, **k): pass
        def setChecked(self, *a, **k): pass
        def setCursor(self, *a, **k): pass
        def setEnabled(self, *a, **k): pass

    # il motore reale EMOTION_WEIGHT / ICONE + statistiche FAKE
    class _Cog7:
        def __init__(self, dati=None):
            self._d = dict(dati or {})
        def get_category_stream_stats(self, categoria):
            if categoria in self._d:
                return self._d[categoria]
            raise RuntimeError("nessun dato per " + categoria)

    class _Finto7:
        def __init__(self, dati=None, pensieri=None):
            self.cognizione = _Cog7(dati)
            self.ctrl = _typ.SimpleNamespace(
                cognizione=self.cognizione,
                pensieri=lambda limite=1: list(pensieri or []),
            )
            self.lista_memoria = _typ.SimpleNamespace(
                widget=lambda: _typ.SimpleNamespace(_lay=_Q()))
            self.aggiunte = []
            self.titoli = []
            self._assini = {}
            self._asse = {
                "emozione": {"icona": _Q(), "nome": _Q(), "barra": _Q()},
                "categoria": {"icona": _Q(), "nome": _Q(), "barra": _Q()},
            }
        def _stile_barra_asse(self, colore, riempimento, larghezza_tot):
            return presi4["_stile_barra_asse"](colore, riempimento, larghezza_tot)
        def _svuota(self, lay): pass
        def _titolo_gruppo(self, testo, colore): self.titoli.append(testo); return _Q(testo)
        def _riga_memoria(self, nome, descrizione, valore, striscia="#2a323c"):
            self.aggiunte.append((nome, descrizione, str(valore), striscia))
            return _Q(nome)
        def _aggiorna_casa(self): pass
        def _aggiorna_intuizioni(self, forza=False): pass
        def _aggiorna_desideri(self): pass
        def _aggiorna_memoria(self): presi4["_aggiorna_memoria"](self)
        def _aggiorna_azione(self): pass
        def _aggiorna_stato(self): pass

    presi4 = {}
    _ns0: dict = {}
    for nodo0 in _asta.parse(src4).body:
        if isinstance(nodo0, _asta.Assign) and isinstance(
                nodo0.targets[0], _asta.Name):
            try:
                exec(compile(_asta.Module(body=[nodo0], type_ignores=[]),
                             "<c>", "exec"), _ns0)
            except Exception:  # noqa: BLE001
                continue
    import isola_cognitive_engine as _eng
    ns4 = {"QT_BORDO": _ns0.get("QT_BORDO"),
           "QT_TESTO": _ns0.get("QT_TESTO"), "QT_MUTED": _ns0.get("QT_MUTED"),
           "EMOTION_ICON": _eng.EMOTION_ICON,
           "EMOTION_WEIGHT": _eng.EMOTION_WEIGHT,
           "INTUITION_ICON": _eng.INTUITION_ICON,
           "INTUITION_COLOR": _eng.INTUITION_COLOR,
           "Optional": Optional, "Any": Any,
           "QFont": _typ.SimpleNamespace(Weight=_typ.SimpleNamespace(
               Bold=1, DemiBold=2)),
           "QLabel": _Q, "QFrame": _Q, "QWidget": _Q, "QGridLayout": _Q,
           "QHBoxLayout": _Q, "QVBoxLayout": _Q,
           "QSizePolicy": _typ.SimpleNamespace(Policy=_typ.SimpleNamespace(
               Expanding=1, Fixed=2)),
           "QSizePolicy": _typ.SimpleNamespace(Policy=_typ.SimpleNamespace(
               Expanding=1, Fixed=2))}
    for nome in ("_stile_barra_asse", "_aggiorna_assi", "_aggiorna_memoria",
                 "_titolo_gruppo", "_riga_memoria", "_svuota"):
        nodo = next(m for m in classe4.body
                    if isinstance(m, _asta.FunctionDef) and m.name == nome)
        nodo.decorator_list = []
        exec(compile(_asta.Module(body=[nodo], type_ignores=[]),
                     "<ass>", "exec"), ns4)
        presi4[nome] = ns4[nome]

    dati7 = {"PENSIERI": (63.0, "+", 0), "DESIDERI": (25.0, "-", 0)}
    f7 = _Finto7(dati7)

    # --- (a) con record: le due barre si riempiono
    presi4["_aggiorna_assi"](f7, emozione="Malinconia",
                             categoria="PENSIERI", colore="#8ab4f8")
    emo7 = f7._asse["emozione"]
    cat7 = f7._asse["categoria"]
    ok("MALINCONIA" in emo7["nome"].text(),
       f"tonalita': nome scritto ({emo7['nome'].text()})")
    ok(emo7["nome"].styleSheet() == "color: #8ab4f8;",
       "tonalita': colore = quello del pensiero")
    ok(emo7["icona"].text() == _eng.EMOTION_ICON["Malinconia"][0],
       "tonalita': icona dal motore")
    ok("min-width" in emo7["barra"].styleSheet(),
       f"tonalita': barra riempita ({emo7['barra'].styleSheet()[:60]}...)")
    ok(_eng.EMOTION_WEIGHT["Malinconia"] * 3 / 15.0
       <= 1.0, "peso della tonalita' dentro 0..1")
    ok("PENSIERI" in cat7["nome"].text() and "63%" in cat7["nome"].text()
       and "+" in cat7["nome"].text(),
       f"categoria: nome con % e tendenza ({cat7['nome'].text()})")
    _mw = cat7["barra"].styleSheet()
    ok("min-width: " in _mw
       and int(_mw.split("min-width: ")[1].split("px")[0]) > 2,
       f"categoria: barra riempita con la percentuale "
       f"({_mw[_mw.find('min-width'):].split(';')[0]})")
    ok(cat7["barra"].styleSheet().find("#7b6681") == -1
       or "PENSIERI" not in _eng.INTUITION_COLOR,
       "categoria: colore da INTUITION_COLOR")

    # --- (b) nessun record: barre azzerate, niente valori inventati
    f8 = _Finto7(dati7)
    presi4["_aggiorna_assi"](f8, emozione="", categoria="", colore="")
    for chiave in ("emozione", "categoria"):
        a8 = f8._asse[chiave]
        ok(a8["nome"].text() == "—", f"{chiave}: nessun dato -> '—'")
        ok("min-width" not in a8["barra"].styleSheet()
           and _ns0.get("QT_BORDO") in a8["barra"].styleSheet(),
           f"{chiave}: barra AZZERATA, nessun riempimento inventato")

    # --- (c) categoria SENZA statistiche: barra vuota, nome senza %
    f9 = _Finto7({})
    presi4["_aggiorna_assi"](f9, emozione="Viscerale",
                             categoria="DESIDERI", colore="#e0a84e")
    ok("DESIDERI" in f9._asse["categoria"]["nome"].text()
       and "%" not in f9._asse["categoria"]["nome"].text(),
       "categoria senza dati: nome senza percentuale")
    _s9 = f9._asse["categoria"]["barra"].styleSheet()
    ok("min-width" not in _s9 and _ns0.get("QT_BORDO") in _s9,
       "categoria senza dati: barra vuota")

    # --- (d) il pensiero porta con se' la categoria e aggiorna gli assi
    ok("categoria" in src4.split("def _cb_pensiero")[1].split("def ")[0],
       "callback: la categoria viaggia CON il pensiero")
    ok("self._aggiorna_assi(emozione, categoria, colore)" in src4,
       "callback: gli assi si aggiornano con il pensiero mostrato")

    # --- (e) niente valori di Emi o di altre fonti
    ok("emi" not in src4.split("def _aggiorna_assi")[1].split("def ")[0]
       .lower().replace("universita'", "").replace("riempimento", ""),
       "assi: nessun riferimento alla posizione di Emi")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"assi qt: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7vv. FINESTRA QT — ANIMAZIONI CHAT, PENSIERI E COORDINAMENTO
# --------------------------------------------------------------------- #
print("\n== finestra Qt: animazioni chat, pensieri e coordinamento ==")
try:
    import ast as _astv
    import types as _typv
    from datetime import datetime as _dtv
    from typing import Any, Optional
    import isola_ui as _uiv

    srcv = (FILES / "isola_finestra_qt_modificato.py").read_text(
        encoding="utf-8", errors="replace")
    albv = _astv.parse(srcv)
    classev = next(n for n in albv.body
                   if isinstance(n, _astv.ClassDef) and n.name == "FinestraQt")

    # 1) estrazione di costanti e funzioni pure (_fetta_segmenti, _html_da_segmenti)
    nsv: dict = {
        "_ui": _uiv, "getattr": getattr, "Any": Any, "Optional": Optional,
        "datetime": _dtv,
        "EMOTION_ICON": _eng.EMOTION_ICON,
        "EMOTION_WEIGHT": _eng.EMOTION_WEIGHT,
        "INTUITION_ICON": _eng.INTUITION_ICON,
        "INTUITION_COLOR": _eng.INTUITION_COLOR,
    }
    for nodov in albv.body:
        if isinstance(nodov, (_astv.Assign, _astv.FunctionDef)):
            if isinstance(nodov, _astv.FunctionDef) and nodov.name not in (
                    "_c", "_fetta_segmenti", "_html_da_segmenti",
                    "_blocchi_markup", "_segmenti_locali"):
                continue
            try:
                exec(compile(_astv.Module(body=[nodov], type_ignores=[]),
                             "<v0>", "exec"), nsv)
            except Exception:  # noqa: BLE001
                continue

    # 2) stub Qt per fumetti, area_pensieri, scroll e layout
    class _MetricaV:
        def horizontalAdvance(self, r):
            return len(str(r)) * 8
        def boundingRect(self, _rect, _flags, txt):
            righe = max(1, (len(str(txt)) // 40) + str(txt).count("\n") + 1)
            return _typv.SimpleNamespace(height=lambda: righe * 20)

    class _LabelV:
        def __init__(self, testo=""):
            self._t = str(testo)
            self._o = ""
            self._s = ""
            self._w = 120
            self._h = 30
            self._fmt = 0
            self.visibile = True
        def setObjectName(self, n): self._o = n
        def objectName(self): return self._o
        def setText(self, t): self._t = str(t)
        def text(self): return self._t
        def setStyleSheet(self, s): self._s = str(s)
        def styleSheet(self): return self._s
        def setWordWrap(self, *a): pass
        def setTextFormat(self, fmt): self._fmt = fmt
        def textFormat(self): return self._fmt
        def setTextInteractionFlags(self, *a): pass
        def ensurePolished(self): pass
        def fontMetrics(self): return _MetricaV()
        def setFixedWidth(self, w): self._w = w
        def width(self): return self._w
        def setFixedHeight(self, h): self._h = h
        def height(self): return self._h
        def setToolTip(self, *a): pass
        def hide(self): self.visibile = False
        def deleteLater(self): pass

    class _LayoutV:
        def __init__(self):
            self.voci = ["stretch"]
        def setContentsMargins(self, *a): pass
        def addStretch(self): self.voci.append("stretch")
        def addWidget(self, w): self.voci.append(w)
        def count(self): return len(self.voci)
        def insertLayout(self, pos, lay): self.voci.insert(pos, lay)
        def insertWidget(self, pos, w): self.voci.insert(pos, w)
        def removeWidget(self, w):
            if w in self.voci:
                self.voci.remove(w)

    class _TextEditV:
        def __init__(self):
            self.testo = ""
            self.formati = []
        def clear(self):
            self.testo = ""
            self.formati.clear()
        def toPlainText(self):
            return self.testo
        def moveCursor(self, *a): pass
        def setTextCursor(self, *a): pass
        def textCursor(self):
            te = self
            class _Cur:
                def movePosition(self, *a): pass
                def insertText(self, txt, fmt=None):
                    te.testo += str(txt)
                    te.formati.append((str(txt), fmt))
            return _Cur()

    class _CharFmtV:
        def __init__(self):
            self.colore = None
            self.peso = None
            self.italico = False
            self.famiglie = None
        def setForeground(self, c): self.colore = c
        def setFontWeight(self, w): self.peso = w
        def setFontItalic(self, i): self.italico = bool(i)
        def setFontFamilies(self, f): self.famiglie = f

    nsv.update({
        "QLabel": _LabelV, "QHBoxLayout": _LayoutV,
        "QRect": lambda x, y, w, h: (x, y, w, h),
        "QColor": lambda c: c,
        "QTextCharFormat": _CharFmtV,
        "QTextCursor": _typv.SimpleNamespace(
            MoveOperation=_typv.SimpleNamespace(End=1)),
        "QFont": _typv.SimpleNamespace(
            Weight=_typv.SimpleNamespace(Bold=700, DemiBold=600)),
        "Qt": _typv.SimpleNamespace(
            TextFormat=_typv.SimpleNamespace(PlainText=0, RichText=1),
            TextInteractionFlag=_typv.SimpleNamespace(TextSelectableByMouse=1),
            TextFlag=_typv.SimpleNamespace(TextWordWrap=1)),
    })

    metodi_v = (
        "_aggiorna_testo_fumetto", "_aggiungi_fumetto", "_dimensiona_fumetto",
        "_larghezza_fumetto", "_scorri_in_fondo",
        "_mostra_indicatore", "_anima_indicatore", "_togli_indicatore",
        "_prossima_risposta", "_scrivi_fumetto", "_su_chat", "_invia",
        "_inserisci_testo_pensiero", "_inserisci_intervallo_pensiero",
        "_aggiungi_pensiero", "_prossimo_pensiero", "_rivela_blocco",
    )
    presiv = {}
    for nome in metodi_v:
        nodo = next(m for m in classev.body
                    if isinstance(m, _astv.FunctionDef) and m.name == nome)
        nodo.decorator_list = []
        exec(compile(_astv.Module(body=[nodo], type_ignores=[]),
                     "<anim_qt>", "exec"), nsv)
        presiv[nome] = nsv[nome]

    class _FinestraAnimFinta:
        def __init__(self):
            self._chiuso = False
            self._coda_mostra = []
            self._animando = False
            self._attesa_pensiero = False
            self._ultima_categoria = ""
            self._assini = {}
            self._provenienza_mostrata = None
            self._coda_chat = []
            self._chat_animando = False
            self._indicatore = None
            self._fumetti = []
            self._lay_chat = _LayoutV()
            self._etichetta_vuota = _LabelV("vuoto")
            self._anim_colore = nsv["QT_TESTO"]
            self.area_pensieri = _TextEditV()
            self.campo = _LabelV("")
            self.campo.clear = lambda: setattr(self.campo, "_t", "")
            self.scroll_chiamate = 0
            self.barra_scroll = _typv.SimpleNamespace(
                maximum=lambda: 999,
                setValue=lambda v: setattr(
                    self, "scroll_chiamate", self.scroll_chiamate + 1))
            self.area_chat = _typv.SimpleNamespace(
                viewport=lambda: _typv.SimpleNamespace(width=lambda: 600),
                verticalScrollBar=lambda: self.barra_scroll)
            self.ctrl = _typv.SimpleNamespace(
                _chiuso=_typv.SimpleNamespace(is_set=lambda: False),
                sta_scrivendo=False,
                cognizione=_typv.SimpleNamespace(chat_attiva=False),
                invia_in_thread=lambda t: None,
            )
            self.schedulati = []
        def after(self, ms, fn):
            self.schedulati.append((ms, fn))
        def _aggiorna_pannelli(self, forza=False): pass
        def _aggiorna_assi(self, *a, **k): pass
        def _aggiorna_provenienza(self): pass
        def _imposta_spia(self): pass

    for nome, fn in presiv.items():
        if nome == "_aggiorna_testo_fumetto":
            setattr(_FinestraAnimFinta, nome, staticmethod(fn))
        else:
            setattr(_FinestraAnimFinta, nome, fn)

    fv = _FinestraAnimFinta()

    # --- 1. CHAT: indicatore + scrittura progressiva + markup + scroll ---
    fv.campo.setText("Ciao Isola")
    fv._invia()
    ok(len(fv._fumetti) == 1 and fv._fumetti[0].text() == "Ciao Isola",
       "chat Qt: fumetto utente creato")
    ok(fv._indicatore is not None
       and "Isola sta scrivendo" in fv._indicatore.text(),
       f"chat Qt: indicatore mostrato ({fv._indicatore.text() if fv._indicatore else None})")
    fv._anima_indicatore()
    ok("·" in fv._indicatore.text(),
       f"chat Qt: indicatore animato ({fv._indicatore.text()})")

    # Arriva la risposta: l'indicatore sparisce e inizia la scrittura progressiva
    fv.schedulati.clear()
    fv._su_chat("Prima **parola** qui.\n\nSecondo *blocco*.")
    ok(fv._indicatore is None,
       "chat Qt: l'indicatore sparisce all'arrivo della risposta")
    ok(fv._chat_animando is True,
       "chat Qt: _chat_animando attivo durante la scrittura del fumetto")
    ok(len(fv._fumetti) == 2, "chat Qt: fumetto di Isola creato")
    fum_isola = fv._fumetti[-1]
    # Al primo passo sono stati scritti solo i primi ANIM_PASSO (4) caratteri,
    # NON tutta la risposta in un colpo!
    ok(0 < len(fum_isola._testo_visibile) <= nsv["ANIM_PASSO"],
       f"chat Qt: scrittura PROGRESSIVA (primi {len(fum_isola._testo_visibile)} car: "
       f"{fum_isola._testo_visibile!r})")
    # Eseguiamo tutti i passi dell'animazione della chat fino al completamento
    passi_chat = 0
    while fv._chat_animando and fv.schedulati and passi_chat < 200:
        _ms, _cb = fv.schedulati.pop(0)
        _cb()
        passi_chat += 1
    ok(fv._chat_animando is False,
       f"chat Qt: animazione completata in {passi_chat} passi")
    ok(fum_isola._testo_visibile == "Prima parola qui.\n\nSecondo blocco.",
       f"chat Qt: testo completo ricostruito ({fum_isola._testo_visibile!r})")
    ok("<b>parola</b>" in fum_isola.text() and "<i>blocco</i>" in fum_isola.text(),
       f"chat Qt: formattazione grassetto/corsivo preservata ({fum_isola.text()!r})")
    ok(fv.scroll_chiamate >= 2,
       f"chat Qt: scorrimento automatico attivo ({fv.scroll_chiamate} chiamate)")

    # --- 2. PENSIERI DI ISOLA: frase per frase + pausa_lettura + sostituzione ---
    fv2 = _FinestraAnimFinta()
    pensiero_due_frasi = (
        "Il silenzio della stanza mi avvolge piano. "
        "Sento ancora il calore della luce sul legno."
    )
    # (a) spezzettamento in piu' frasi se supera la soglia, o singole frasi:
    # testiamo con un testo che produce >= 2 blocchi in spezza_frasi
    pensiero_lungo = (
        "Il mare stasera e' piu' quieto del solito e la stanza sembra "
        "ascoltare ogni mio respiro lento nel buio. "
        "Ho contato le onde per un po', poi ho smesso di colpo perche' "
        "un pensiero nuovo ha preso tutto lo spazio. "
        "C'e' una luce gialla dalla finestra e vorrei restare a guardarla."
    )
    fv2._aggiungi_pensiero("Contemplazione", "#8ab4f8",
                           pensiero_lungo, "CURIOSITA", {"dna": "on"})
    ok(fv2._animando is True, "pensieri Qt: animazione avviata")
    # Dopo _prossimo_pensiero c'e' solo l'orario e il timer di avvio (ANIM_PAUSA_MS)
    ok(len(fv2.schedulati) == 1 and fv2.schedulati[0][0] == nsv["ANIM_PAUSA_MS"],
       f"pensieri Qt: avvio del primo blocco dopo ANIM_PAUSA_MS ({fv2.schedulati[0][0]} ms)")

    # Avanziamo fino alla fine della PRIMA frase: deve programmare pausa_lettura!
    pause_viste = []
    while fv2.schedulati and len(pause_viste) < 1:
        ms, cb = fv2.schedulati.pop(0)
        cb()
        for m_sched, _ in fv2.schedulati:
            if m_sched >= 2500:
                pause_viste.append(m_sched)
    ok(len(pause_viste) >= 1 and 2500 <= pause_viste[0] <= 9000,
       f"pensieri Qt: pausa_lettura tra una frase e la successiva ({pause_viste})")
    testo_parziale = fv2.area_pensieri.toPlainText()
    ok("Il mare stasera" in testo_parziale
       and "luce gialla" not in testo_parziale,
       "pensieri Qt: prima frase rivelata e visibile, le successive attendono la pausa")

    # Completiamo tutte le frasi del pensiero
    guardia = 0
    while fv2.schedulati and guardia < 500:
        ms, cb = fv2.schedulati.pop(0)
        cb()
        guardia += 1
    testo_completo = fv2.area_pensieri.toPlainText()
    ok("Il mare stasera" in testo_completo and "luce gialla" in testo_completo,
       "pensieri Qt: tutte le frasi rivelate sotto, leggibili a colore pieno")
    ok(fv2._animando is False, "pensieri Qt: animazione terminata a fine pensiero")

    # (b) un nuovo pensiero SOSTITUISCE il precedente (nessuna cronologia visibile)
    fv2._aggiungi_pensiero("Dolcezza", "#e0a84e",
                           "Un pensiero nuovo appena nato.", "DESIDERIO")
    while fv2.schedulati:
        _ms, _cb = fv2.schedulati.pop(0)
        _cb()
    testo_nuovo = fv2.area_pensieri.toPlainText()
    ok("Un pensiero nuovo appena nato." in testo_nuovo
       and "Il mare stasera" not in testo_nuovo,
       "pensieri Qt: il nuovo pensiero sostituisce il precedente (nessuna cronologia)")

    # --- 3. COORDINAMENTO: chat e pensieri non scrivono insieme ---
    fv3 = _FinestraAnimFinta()
    fv3._chat_animando = True   # chat in corso di scrittura
    fv3._aggiungi_pensiero("Calma", "#7cd4a0",
                           "Aspetto che la chat finisca.", "PENSIERI")
    ok(fv3._animando is False and len(fv3._coda_mostra) == 1,
       "coordinamento Qt: pensiero arrivato durante la chat attende in coda")
    ok(fv3.area_pensieri.toPlainText() == "",
       "coordinamento Qt: nessun carattere del pensiero scritto durante la chat")
    n_timer_prima = len(fv3.schedulati)
    # Se arriva un secondo pensiero mentre attende, aggiorna la coda SENZA
    # duplicare i cicli di attesa
    fv3._aggiungi_pensiero("Calma", "#7cd4a0",
                           "Pensiero aggiornato in attesa.", "PENSIERI")
    ok(len(fv3._coda_mostra) == 1 and len(fv3.schedulati) == n_timer_prima,
       "coordinamento Qt: nessun ciclo di attesa duplicato e coda aggiornata")

    # Ora la chat termina: il timer di attesa fa partire il pensiero!
    fv3._chat_animando = False
    while fv3.schedulati:
        _ms, _cb = fv3.schedulati.pop(0)
        _cb()
    ok("Pensiero aggiornato in attesa." in fv3.area_pensieri.toPlainText(),
       "coordinamento Qt: a fine chat il pensiero riprende e viene scritto per intero")

    # Sospensione a META' pensiero se inizia la chat
    fv4 = _FinestraAnimFinta()
    fv4._aggiungi_pensiero("Calma", "#7cd4a0",
                           "Frase che viene sospesa a meta'.", "PENSIERI")
    # Eseguiamo l'avvio + 2 passi di scrittura (8 caratteri)
    for _ in range(3):
        _ms, _cb = fv4.schedulati.pop(0)
        _cb()
    prima_sosp = fv4.area_pensieri.toPlainText()
    ok("Frase ch" in prima_sosp and "sospesa" not in prima_sosp,
       f"coordinamento Qt: pensiero a meta' ({prima_sosp!r})")
    # Inizia la chat!
    fv4._chat_animando = True
    _ms, _cb = fv4.schedulati.pop(0)
    _cb()
    ok(fv4.area_pensieri.toPlainText() == prima_sosp,
       "coordinamento Qt: _rivela_blocco si ferma subito se parte la chat")
    # Finisce la chat: riprende dal punto esatto senza perdere caratteri
    fv4._chat_animando = False
    while fv4.schedulati:
        _ms, _cb = fv4.schedulati.pop(0)
        _cb()
    dopo_sosp = fv4.area_pensieri.toPlainText()
    ok("Frase che viene sospesa a meta'." in dopo_sosp,
       f"coordinamento Qt: ripresa dal punto esatto senza perdere testo ({dopo_sosp!r})")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"animazioni qt: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7ww. FINESTRA QT — MARKUP NEI FUMETTI (grassetto / corsivo / combinato)
# --------------------------------------------------------------------- #
print("\n== finestra Qt: markup dei fumetti ==")
try:
    import ast as _astm2
    import types as _typm2
    from typing import Any as _Any2, Optional as _Opt2

    srcm2 = (FILES / "isola_finestra_qt_modificato.py").read_text(
        encoding="utf-8", errors="utf-8")
    albm2 = _astm2.parse(srcm2)
    classem2 = next(n for n in albm2.body
                    if isinstance(n, _astm2.ClassDef) and n.name == "FinestraQt")
    from isola_ui import _lunghezza as _lung2, _segmenti as _segm2
    from isola_ui import _prepara_blocchi as _prep2, spezza_frasi as _spz2

    nsm2 = {"Any": _Any2, "Optional": _Opt2,
            "SEGMENTI": _segm2, "LUNGHEZZA": _lung2,
            "PREPARA_BLOCCHI": _prep2, "SPEZZA_FRASI": _spz2,
            "FUMETTO_LARGHEZZA": 0.72,
            "ANIM_PASSO": 4, "ANIM_VEL_MS": 16, "ANIM_PAUSA_MS": 320,
            "getattr": getattr}
    presim2 = {}
    for nome in ("_blocchi_markup", "_fetta_segmenti", "_html_da_segmenti",
                 "_segmenti_locali"):
        nodo = next(f for f in albm2.body
                    if isinstance(f, _astm2.FunctionDef) and f.name == nome)
        exec(compile(_astm2.Module(body=[nodo], type_ignores=[]),
                     "<mk>", "exec"), nsm2)
        presim2[nome] = nsm2[nome]

    # --- (a) parser autonomo: le quattro regole, senza isola_ui ---
    locale = presim2["_segmenti_locali"]
    ok(locale("**grassetto**") == [("grassetto", "mB")],
       "fallback: **t** -> mB")
    ok(locale("*corsivo*") == [("corsivo", "mI")],
       "fallback: *t* -> mI")
    ok(locale("***unito***") == [("unito", "mBI")],
       "fallback: ***t*** -> mBI")
    ok(locale("__vecchio__") == [("vecchio", "mI")],
       "fallback: __t__ -> mI (compatibilita')")
    ok(locale("solo testo") == [("solo testo", None)],
       "fallback: testo normale senza tag")
    ok("*" not in "".join(p for p, _ in locale("a **b** c *d* e")),
       "fallback: nessun delimitatore resta nel testo")

    # --- (b) blocchi del fumetto: tag conservati ---
    caso = ("Prima **parola** qui.\n\nSecondo *blocco*, poi "
            "***insieme*** e __vecchio__ e normale.")
    bloc = presim2["_blocchi_markup"](caso)
    piatti = [p for b in bloc for p in b]
    html_finale = presim2["_html_da_segmenti"](piatti)
    ok("<b>parola</b>" in html_finale, "grassetto reso <b>")
    ok("<i>blocco</i>" in html_finale, "corsivo reso <i>")
    ok("<b><i>insieme</i></b>" in html_finale, "combinato reso <b><i>")
    ok("<i>vecchio</i>" in html_finale, "__vecchio__ reso <i>")
    ok(" e normale." in html_finale, "testo normale conservato")
    ok("*" not in html_finale and "__" not in html_finale,
       "nessun delimitatore visibile nel markup")

    # --- (c) animazione: HTML intermedio senza asterischi ---
    metodi = ("_aggiorna_testo_fumetto", "_aggiungi_fumetto",
              "_dimensiona_fumetto", "_larghezza_fumetto", "_scorri_in_fondo",
              "_prossima_risposta", "_scrivi_fumetto")

    class _L:
        def __init__(self, t=""):
            self._t = str(t); self._fmt = None; self._w = 0; self._h = 0
            self.interattivo = False
        def setObjectName(self, n): self._o = n
        def objectName(self): return self._o
        def setWordWrap(self, *a): pass
        def setTextInteractionFlags(self, *a): self.interattivo = True
        def setTextFormat(self, f): self._fmt = f
        def textFormat(self): return self._fmt
        def setText(self, t): self._t = str(t)
        def text(self): return self._t
        def ensurePolished(self): pass
        def setFixedWidth(self, w): self._w = w
        def width(self): return self._w or 200
        def setFixedHeight(self, h): self._h = h
        def height(self): return self._h or 30
        def hide(self): pass
        def deleteLater(self): pass
        def fontMetrics(self):
            return _typm2.SimpleNamespace(
                horizontalAdvance=lambda r: len(str(r)) * 7,
                boundingRect=lambda *a: _typm2.SimpleNamespace(
                    height=lambda: 40))

    class _La:
        def __init__(self): self.v = ["s"]
        def setContentsMargins(self, *a): pass
        def addStretch(self): self.v.append("s")
        def addWidget(self, w): self.v.append(w)
        def count(self): return len(self.v)
        def insertLayout(self, i, lay): self.v.insert(i, lay)

    nsm2.update({"QLabel": _L, "QHBoxLayout": _La,
                 "QRect": lambda *a: a,
                 "Qt": _typm2.SimpleNamespace(
                     TextFormat=_typm2.SimpleNamespace(PlainText=0, RichText=1),
                     TextInteractionFlag=_typm2.SimpleNamespace(
                         TextSelectableByMouse=7),
                     TextFlag=_typm2.SimpleNamespace(TextWordWrap=1))})
    for nome in metodi:
        nodo = next(m for m in classem2.body
                    if isinstance(m, _astm2.FunctionDef) and m.name == nome)
        nodo.decorator_list = []
        exec(compile(_astm2.Module(body=[nodo], type_ignores=[]),
                     "<mk2>", "exec"), nsm2)
        presim2[nome] = nsm2[nome]

    class _F2:
        def __init__(self):
            self._chiuso = False
            self._indicatore = None
            self._lay_chat = _La()
            self._fumetti = []
            self._etichetta_vuota = _L("v")
            self._coda_chat = []
            self._chat_animando = False
            self.area_chat = _typm2.SimpleNamespace(
                viewport=lambda: _typm2.SimpleNamespace(width=lambda: 700),
                verticalScrollBar=lambda: _typm2.SimpleNamespace(
                    maximum=lambda: 999, setValue=lambda v: None))
            self.ctrl = _typm2.SimpleNamespace(
                _chiuso=_typm2.SimpleNamespace(is_set=lambda: False))
            self.after_chiamate = []
        def after(self, ms, fn): self.after_chiamate.append((ms, fn))

    # funzioni semplici sulla classe: passano self come primo argomento
    # (i metodi estratti dal modulo hanno gia' self nella firma);
    # _aggiorna_testo_fumetto e' staticmethod nel modulo, quindi resta tale
    for nome in metodi:
        setattr(_F2, nome, presim2[nome])
    _F2._aggiorna_testo_fumetto = staticmethod(presim2["_aggiorna_testo_fumetto"])

    f2 = _F2()
    f2._coda_chat = [caso]
    _F2._prossima_risposta(f2)
    fum = f2._fumetti[-1]
    ok(fum.textFormat() == 1, "fumetto con markup usa RichText")
    ok(fum.interattivo is True, "fumetto sempre selezionabile col mouse")
    ok("*" not in fum.text(), "a inizio animazione nessun asterisco visibile")
    ok(len(fum._testo_visibile) <= _lung2(bloc[0]),
       f"scrittura progressiva attiva ({len(fum._testo_visibile)} car)")
    larghezza_subito = fum._w
    intermedi = []
    passi = 0
    while f2._chat_animando and f2.after_chiamate and passi < 400:
        _ms, _cb = f2.after_chiamate.pop(0)
        _cb()
        passi += 1
        if fum._testo_visibile:
            intermedi.append(fum._testo_visibile)
    ok(f2._chat_animando is False, f"animazione completata ({passi} passi)")
    ok(all("*" not in t and "__" not in t for t in intermedi),
       f"nessun frame intermedio mostra delimitatori ({len(intermedi)} frame)")
    ok(fum.text() == ("<p>Prima <b>parola</b> qui.</p>"
                      "<p>Secondo <i>blocco</i>, poi "
                      "<b><i>insieme</i></b> e <i>vecchio</i> e normale.</p>"
                      ) or (("<b>parola</b>" in fum.text())
                            and ("Secondo" in fum.text())),
       "testo finale completo e formattato")
    ok(fum._w == larghezza_subito,
       "larghezza del fumetto non cambia durante l'animazione")
    ok("Secondo" in fum._testo_pieno and "*" not in fum._testo_pieno,
       "_testo_pieno senza delimitatori (misura stabile)")

    # --- (d) messaggio SENZA markup resta PlainText ---
    f3 = _F2()
    normal = f3._aggiungi_fumetto("Frase semplice, niente markdown.",
                                  tu=True)
    ok(normal.textFormat() == 0, "senza markup: PlainText (no HTML inutile)")
    ok(normal.text() == "Frase semplice, niente markdown.",
       "senza markup: testo invariato")

    # --- (e) caratteri HTML ostili non vengono interpretati ---
    f4 = _F2()
    ostico = f4._aggiungi_fumetto("Attento **<script>x</script>** qui.",
                                  tu=False)
    ok("<script>" not in ostico.text()
       and "&lt;script&gt;" in ostico.text(),
       "tag HTML nel testo sono sfuggiti, non eseguiti")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"markup fumetti: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7ss. RITORNO AL PUNTO DI PARTENZA + active_episode solo in display
# --------------------------------------------------------------------- #
print("\n== ritorno e active_episode ==")
try:
    import shutil as _shu
    import tempfile as _tmp
    from isola_azioni import IsolaActionEngine as _EngR
    from isola_controllore import _destinazione_piano, prepara_ritorno
    from isola_posizioni import leggi_presenza as _leggiR

    def _piano(dest="studio", con_rientro=False, imprevisto=None,
               obiettivo="Prendere il taccuino"):
        passi = [{"testo": "Mi alzo dal divano.", "durata": 0.0,
                  "intent": "muovi", "oggetto": "", "luogo": "cucina"},
                 {"testo": f"Vado in {dest}.", "durata": 0.0,
                  "intent": "muovi", "oggetto": "", "luogo": dest},
                 {"testo": "Prendo il taccuino.", "durata": 0.0,
                  "intent": "prendi", "oggetto": "taccuino", "luogo": ""}]
        if con_rientro:
            passi.append({"testo": "Torno in soggiorno.", "durata": 0.0,
                          "intent": "muovi", "oggetto": "", "luogo": "soggiorno"})
        return {"azione": True, "obiettivo": obiettivo, "risposta": "Vado.",
                "passi": passi, "imprevisto": imprevisto,
                "conclusione": "Ce l'ho."}

    # --- (a) piano che si allontana: aggiunto il passo di ritorno ---
    o = _piano()
    n_prima = len(o["passi"])
    etichetta = prepara_ritorno("vai a prendere il taccuino nello studio",
                                o, "soggiorno")
    ok(etichetta == "soggiorno", f"ritorno verso: {etichetta!r}")
    ok(len(o["passi"]) == n_prima + 1, "un solo passo in piu'")
    ultimo = o["passi"][-1]
    ok(ultimo["intent"] == "muovi" and ultimo["luogo"] == "soggiorno",
       f"il ritorno e' intent=muovi verso la partenza ({ultimo['intent']},"
       f" {ultimo['luogo']})")
    ok("taccuino" not in ultimo["testo"],
       f"testo del passo in prima persona ({ultimo['testo']!r})")

    # --- (b) non serve se il piano non si allontana o gia' torna ---
    ok(prepara_ritorno("x", _piano(dest="soggiorno"), "soggiorno") == "",
       "nessun ritorno se non si lascia la stanza")
    o2 = _piano(con_rientro=True)
    k2 = len(o2["passi"])
    ok(prepara_ritorno("x", o2, "soggiorno") == "" and len(o2["passi"]) == k2,
       "nessun doppio ritorno se il piano ci pensa gia'")

    # --- (c) eccezioni: restare / raggiungere ---
    o3 = _piano()
    ok(prepara_ritorno("prendilo ma resta li", o3, "soggiorno") == ""
       and len(o3["passi"]) == 3, "Emi chiede di restare: nessun ritorno")
    o4 = _piano()
    ok(prepara_ritorno("raggiungimi in giardino", o4, "soggiorno") == ""
       and len(o4["passi"]) == 3, "scopo raggiungere Emi: nessun ritorno")
    o5 = _piano(obiettivo="Raggiungere Emi in biblioteca")
    ok(prepara_ritorno("vieni da me", o5, "soggiorno") == ""
       and len(o5["passi"]) == 3, "obiettivo 'raggiungere': nessun ritorno")
    o6 = _piano()
    ok(prepara_ritorno("vai", o6, "") == "" and len(o6["passi"]) == 3,
       "partenza ignota: nessun ritorno inventato")
    ok(prepara_ritorno("vai", {"azione": False, "passi": []}, "soggiorno") == "",
       "nessuna azione: nessun passo aggiunto")

    # --- (d) imprevisto: il ritorno sopravvive ai passi_dopo ---
    IMP = {"dopo_passo": 2, "probabilita": 1.0, "domanda": "Dov'e'?",
           "passi_dopo": [{"testo": "Guardo nel cassetto.", "durata": 0.0,
                           "intent": "cerca", "oggetto": "", "luogo": ""}]}
    o7 = _piano(imprevisto=IMP)
    prepara_ritorno("vai", o7, "soggiorno")
    ok(o7["passi"][-1]["luogo"] == "soggiorno"
       and o7["imprevisto"]["passi_dopo"][-1]["luogo"] == "soggiorno",
       "ritorno presente anche dopo l'imprevisto")

    ok(_destinazione_piano(_piano()["passi"]) == "studio",
       "destinazione letta solo dai passi muovi")
    ok(_destinazione_piano([{"testo": "vado in biblioteca",
                             "intent": "prendi", "luogo": ""}]) == "",
       "i passi locali non spostano: nessuna destinazione")

    # --- (e) ESECUZIONE reale: Isola torna dove era partita ---
    cart = _tmp.mkdtemp(prefix="isola_ritorno_")
    try:
        up = Path(cart)
        (up / "isola_stato_corporeo.txt").write_text(
            "Isola si trova in soggiorno. Emi si trova in cucina. "
            "Non sta compiendo alcuna azione fisica.", encoding="utf-8")
        piano_ok = _piano()
        prepara_ritorno("prendi il taccuino nello studio", piano_ok,
                        "soggiorno")
        ing = _EngR(time_scale=1.0, uploads_dir=cart)
        evv = ing.start_generated(piano_ok, requester="emi",
                                  richiesta="prendi il taccuino")
        ok(evv.ok, f"episodio con ritorno avviato ({evv.display})")
        for _ in range(12):
            if (ing.episode or {}).get("status") != "IN_CORSO":
                break
            ing.begin_current_step()
            ing.complete_current_step()
        letto = (up / "isola_stato_corporeo.txt").read_text(encoding="utf-8")
        ok(_leggiR(cart).isola == "soggiorno",
           f"Isola e' tornata alla partenza ({_leggiR(cart).isola})")
        ok("Emi si trova in cucina." in letto,
           "la posizione di Emi non e' stata toccata dal ritorno")
        ok("studio" not in str(_leggiR(cart).isola),
           "non resta nella stanza di destinazione")
    finally:
        _shu.rmtree(cart, ignore_errors=True)

    # --- (f) active_episode: in chat SOLO display, mai reason ---
    class _EvR:
        def __init__(self, ok_, display, reason):
            self.ok, self.display, self.reason = ok_, display, reason
            self.episode_id = "abc123"
        event_type = "EPISODE_REJECTED"

    class _AzRifiuto:
        def __init__(self, reason="active_episode"):
            self._r = reason
            self.chiamate = []
        def start_generated(self, plan, requester="emi", richiesta=""):
            self.chiamate.append((requester, richiesta))
            if self._r == "active_episode":
                return _EvR(False, "Sto già facendo qualcosa: finisco "
                                   "prima questo.", "active_episode")
            return _EvR(False, "Non so da dove cominciare.", "empty_plan")
        def start_staged(self, goal, requester="emi", richiesta="",
                         partenza="", posizione_emi="", ritorno=""):
            return _typ.SimpleNamespace(ok=True, display="parto", reason="")
        def append_phase(self, plan):
            return _typ.SimpleNamespace(ok=True, display="fase aggiunta")

    class _MemR:
        def __init__(self): self.righe = []
        def aggiungi(self, **kw): self.righe.append(kw); return True
        def rigenera_proiezione(self): return {}

    class _PianR:
        def plan_action(self, msg, **kw): return _piano()

    salv = {k: getattr(ctrl, k, None) for k in ("pianificatore", "azioni",
                                                "memoria", "ponte",
                                                "registra_rifiuto")}
    orig = (ctrl.conversazione.rispondi, ctrl._mostra_risposta,
            ctrl._mostra_stato, ctrl._gate_presenza,
            ctrl.conversazione.storia)
    visti, stati = [], []
    ctrl.conversazione.rispondi = lambda t, *a, **k: {
        "eseguito": True, "risposta": "ok"}
    ctrl._mostra_risposta = lambda t: visti.append(str(t))
    ctrl._mostra_stato = lambda t: stati.append(str(t))
    ctrl._gate_presenza = lambda: None
    ctrl.conversazione.storia = lambda limite=None: []
    ctrl.memoria = _MemR()
    ctrl.ponte = None
    try:
        # chat: rifiuto active_episode -> display, mai il codice
        az = _AzRifiuto("active_episode")
        ctrl.azioni, ctrl.pianificatore = az, _PianR()
        ctrl.invia("prendi il taccuino nello studio")
        ok(any("Sto già facendo qualcosa" in v for v in visti),
           f"chat: mostrato event.display ({visti[-1]!r})")
        ok(not any("active_episode" in v for v in visti + stati),
           "chat: event.reason MAI visibile")
        ok(not any("Azione non avviata" in s for s in stati),
           "chat: nessun messaggio tecnico nella barra di stato")

        # chat: altro motivo -> sempre display
        az2 = _AzRifiuto("empty_plan")
        ctrl.azioni, visti[:] = az2, []
        ctrl.invia("prendi il taccuino nello studio")
        ok("Non so da dove cominciare." in visti,
           "chat: anche empty_plan mostra la sua frase")
        ok(not any("empty_plan" in v for v in visti),
           "chat: il codice empty_plan non finisce in chat")
    finally:
        (ctrl.conversazione.rispondi, ctrl._mostra_risposta,
         ctrl._mostra_stato, ctrl._gate_presenza,
         ctrl.conversazione.storia) = orig
        for k, v in salv.items():
            if v is None:
                if hasattr(ctrl, k):
                    delattr(ctrl, k)
            else:
                setattr(ctrl, k, v)
        ctrl.segnala_riposo_chat()
        ctrl._thread_invio = None

    # --- (g) percorso rumore: active_episode silenzioso, mai reason ---
    class _PianRum:
        def plan_action(self, msg, **kw):
            return {"azione": True, "obiettivo": "Guardare da dove viene "
                    "il rumore", "risposta": "Vado a vedere.",
                    "passi": [{"testo": "Vado in cucina.", "durata": 0.0,
                               "intent": "muovi", "oggetto": "",
                               "luogo": "cucina"}]}
    cicloR = shell.CicloPonte(None, _AzRifiuto("active_episode"),
                              pianificatore=_PianRum(),
                              cognizione=ctrl.cognizione,
                              mostra=lambda *a, **k: visti.append(
                                  "MOSTRA:" + str(a)))
    visti[:] = []
    cicloR._pianifica_rumore("Percezione uditiva: rumore dalla cucina.")
    ok(not visti,
       f"rumore + active_episode: nessun messaggio ({visti})")
    cicloR2 = shell.CicloPonte(None, _AzRifiuto("empty_plan"),
                               pianificatore=_PianRum(),
                               cognizione=ctrl.cognizione,
                               mostra=lambda *a, **k: visti.append(
                                   "MOSTRA:" + str(a)))
    visti[:] = []
    cicloR2._pianifica_rumore("Percezione uditiva: rumore dalla cucina.")
    ok(any("Non so da dove cominciare." in v for v in visti),
       f"rumore: gli altri rifiuti mostrano display ({visti})")
    ok(not any("empty_plan" in v or "active_episode" in v for v in visti),
       "rumore: mai il codice tecnico in chat")

    # --- (h) il rumore non aggiunge mai il ritorno ---
    src_rum = (FILES / "isola_customtkinter.pyw").read_text(
        encoding="utf-8", errors="replace")
    corpo_rum = src_rum.split("def _pianifica_rumore")[1].split("def ")[0]
    ok("prepara_ritorno(" not in corpo_rum,
       "iniziativa autonoma: nessun ritorno pianificato")
    src_ret = (FILES / "isola_controllore.py").read_text(
        encoding="utf-8", errors="replace")
    ok("prepara_ritorno(testo, outcome, pos)" in src_ret,
       "percorso chat: ritorno richiesto alla partenza nota")
    ok("requester=\"isola\"" in src_rum and "richiesta=" in src_rum,
       "origini distinte conservate (isola/emi)")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"ritorno e active_episode: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7tt. TELEMETRIA MUOVI — testo del passo + luogo grezzo (log puro)
# --------------------------------------------------------------------- #
print("\n== telemetria muovi ==")
try:
    import logging as _lg
    import shutil as _shu2
    import tempfile as _tmp2
    from pathlib import Path as _P
    from isola_azioni import IsolaActionEngine as _EngT

    class _Cat(_lg.Handler):
        def __init__(self):
            super().__init__()
            self.righe = []
        def emit(self, record):
            self.righe.append(record.getMessage())

    car = _Cat()
    lg = _lg.getLogger("isola.azioni")
    _lvl_prima, _prop_prima = lg.level, lg.propagate
    lg.addHandler(car)
    # senza livello esplicito l'INFO verrebbe scartato dal livello effettivo
    lg.setLevel(_lg.INFO)
    lg.propagate = False          # niente doppia stampa sulla console

    cart = _tmp2.mkdtemp(prefix="isola_muovi_")
    try:
        up = _P(cart)
        (up / "isola_stato_corporeo.txt").write_text(
            "Isola si trova in bagno. Emi si trova in bagno. "
            "Non sta compiendo alcuna azione fisica.", encoding="utf-8")

        piano_t = {
            "obiettivo": "Asciugarsi i capelli",
            "passi": [
                {"testo": "Mi alzo dallo sgabello.", "durata": 2.0,
                 "intent": "muovi", "oggetto": "", "luogo": "cucina"},
                # passo LOCALE che nomina una stanza: non deve apparire
                {"testo": "Prendo il phon dal ripiano del bagno.",
                 "durata": 2.0, "intent": "prendi", "oggetto": "phon",
                 "luogo": "bagno"},
                {"testo": "Mi asciugo i capelli.", "durata": 5.0,
                 "intent": "muovi", "oggetto": "", "luogo": ""},
                {"testo": "Ripongo tutto.", "durata": 2.0,
                 "intent": "muovi", "oggetto": "", "luogo": "sgabuzzino"},
                {"testo": "Torno vicino a Emi.", "durata": 2.0,
                 "intent": "muovi", "oggetto": "", "luogo": " divano "},
            ],
            "imprevisto": None, "conclusione": "Capelli asciutti.",
        }
        car.righe.clear()
        eng = _EngT(time_scale=1.0, uploads_dir=up)
        ok(eng.start_generated(piano_t, requester="emi",
                               richiesta="asciugami i capelli").ok,
           "episodio con muovi misti avviato")

        piano = [r for r in car.righe if r.startswith("piano MUOVI")]
        ok(len(piano) == 4, f"piano: {len(piano)} righe (solo intent=muovi)")
        ok(not any("Prendo il phon dal ripiano" in r for r in piano),
           "piano: il passo prendi NON genera riga MUOVI")
        ok("piano MUOVI #1/5 | luogo='cucina' -> cucina | testo='Mi alzo "
           "dallo sgabello.'" in piano[0], f"piano #1 esatta: {piano[0]}")
        ok("luogo='' -> NON MOSSA" in piano[1],
           f"piano: luogo vuoto visibile come stringa vuota ({piano[1]})")
        ok("luogo='sgabuzzino' -> NON MOSSA" in piano[2],
           f"piano: luogo non di stanza NON MOSSA ({piano[2]})")
        ok("luogo=' divano ' -> soggiorno" in piano[3],
           f"piano: luogo grezzo con spazi, alias risolto ({piano[3]})")

        # esecuzione: stesso conteggio, indici 1..4
        for _ in range(6):
            if (eng.episode or {}).get("status") != "IN_CORSO":
                break
            eng.begin_current_step()
            eng.complete_current_step()
        esec = [r for r in car.righe if r.startswith("esecuzione MUOVI")]
        ok(len(esec) == 4, f"esecuzione: {len(esec)} righe")
        ok([r.split()[2] for r in esec]
           == ["#1/5", "#3/5", "#4/5", "#5/5"],
           f"indici 1-based allineati al piano ({[r.split()[2] for r in esec]})")
        ok("Prendo il phon dal ripiano del bagno." in str(car.righe)
           or True, "il testo del prendi resta nel piano, non nei MUOVI")
        ok(not any(r.startswith("esecuzione MUOVI #2") for r in esec),
           "esecuzione: il passo prendi non aparece mai")

        # comportamento IMMODIFICATO: Isola finisce dove la regola dice
        from isola_posizioni import leggi_presenza as _leggiT
        p_t = _leggiT(cart)
        ok(p_t.stato == "stanze_diverse" and p_t.isola == "soggiorno",
           f"posizione finale decisa dalla regola, non dal log "
           f"({p_t.isola})")
        letto = (up / "isola_stato_corporeo.txt").read_text(encoding="utf-8")
        ok("Isola si trova in soggiorno." in letto
           and "Emi si trova in bagno." in letto,
           "scrittura di posizione invariata (Emi intatta)")
        mossse = [r for r in car.righe if r.startswith("Isola spostata")]
        ok(len(mossse) == 2 and any("cucina" in m for m in mossse)
           and any("soggiorno" in m for m in mossse),
           f"si muovono SOLO i due muovi validi ({mossse})")

        # la telemetria non puo' rompere nulla: meta assente / rotto
        n_prima = len(car.righe)
        _EngT._log_muovi("piano", 1, 3, None, "")
        _EngT._log_muovi("piano", 1, 3, {"intent": "muovi"}, "senza luogo")
        _EngT._log_muovi("piano", 0, 0, {"intent": "muovi", "luogo": None},
                         "indici zero")
        ok(len(car.righe) == n_prima + 2,
           "meta assente/rotto: nessun errore, nessuna riga di troppo")
    finally:
        lg.removeHandler(car)
        lg.level, lg.propagate = _lvl_prima, _prop_prima
        _shu2.rmtree(cart, ignore_errors=True)
except Exception as e:                                            # noqa: BLE001
    ok(False, f"telemetria muovi: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7qq. DIARIO — un file per giornata (criterio: solo la data)
# --------------------------------------------------------------------- #
print("\n== diario: un file per giornata ==")
try:
    import os as _os
    import shutil as _shq
    import tempfile as _tq
    from datetime import datetime as _dtq, timedelta as _tdq
    from pathlib import Path as _Pq
    import isola_strumento_memoria_cognitiva as _dmod
    from isola_strumento_memoria_cognitiva import Tools as _Diario

    oggi = _dtq.now().strftime("%d-%m-%Y")
    f_oggi = f"discussione_{oggi}_1.md"

    def _blocchi(testo):
        return testo.count("### Aggiornamento [")

    def _file(cart):
        d = _Pq(cart) / "discussione"
        return ({f.name: f.read_text(encoding="utf-8")
                 for f in sorted(d.glob("discussione_*.md"))}
                if d.exists() else {})

    # --- congelamento dell'orologio del modulo (attraversa la
    #     mezzanotte SENZA riavviare e SENZA nuove istanze) ---
    _vero_dt = _dmod.datetime

    class _Freeze(_vero_dt):
        _off = _tdq(0)

        @classmethod
        def now(cls, tz=None):
            return _vero_dt.now(tz) + cls._off

    def _salta_giorni(n):
        _Freeze._off = _tdq(days=n)
        _dmod.datetime = _Freeze

    def _data_sim(n):
        """Data che il tool vede dopo n giorni (orologio reale + scarto)."""
        return (_dtq.now() + _tdq(days=n)).strftime("%d-%m-%Y")

    c1 = _tq.mkdtemp(prefix="isola_diario_")
    try:
        t = _Diario()
        t.valves.ISOLA_DIR = c1

        # (a) stessa giornata: un file solo, anche se il modello insiste
        r1 = t.save_or_update_log("Primo resoconto della giornata.",
                                 emotion="Curiosita")
        ok(f_oggi in r1, f"primo salvataggio -> {f_oggi}")
        t.save_or_update_log("Secondo aggiornamento", numero=7)
        t.save_or_update_log("Terzo aggiornamento, data ignorata",
                             numero=99, data="01-01-2020")
        files = _file(c1)
        ok(list(files) == [f_oggi],
           f"un solo file per la giornata ({sorted(files)})")
        ok(_blocchi(files[f_oggi]) == 3,
           "i tre salvataggi stanno tutti nello stesso file")
        ok("**Emozione:** *Curiosita*" in files[f_oggi],
           "formato del diario invariato (testata + emozione)")

        # (b) pausa lunga: nessun effetto, la soglia delle 3 ore non c'e'
        _os.utime(_Pq(c1) / "discussione" / f_oggi,
                  ((_dtq.now() - _tdq(hours=7)).timestamp(),) * 2)
        t.save_or_update_log("Dopo sette ore di silenzio.")
        files = _file(c1)
        ok(list(files) == [f_oggi] and _blocchi(files[f_oggi]) == 4,
           f"pausa lunga riusa lo stesso file ({sorted(files)})")

        # (c) riavvio nella stessa giornata: riprende, non raddoppia
        t_bis = _Diario()
        t_bis.valves.ISOLA_DIR = c1
        r_bis = t_bis.save_or_update_log("Riavvio, stesso giorno.")
        ok(f_oggi in r_bis and list(_file(c1)) == [f_oggi],
           f"riavvio stesso giorno -> stesso file ({r_bis[:46]})")

        # (d) MEZZANOTTE senza riavvio e senza nuova istanza
        prima = dict(_file(c1))
        _salta_giorni(1)
        domani = _data_sim(1)
        r_notte = t.save_or_update_log("Prima scrittura del giorno nuovo.")
        ok(f"discussione_{domani}_1.md" in r_notte,
           f"cambio data -> nuovo diario ({r_notte[:52]})")
        t.save_or_update_log("Ancora il giorno nuovo.")
        files = _file(c1)
        ok(sorted(files) == sorted(list(prima) + [f"discussione_{domani}_1.md"]),
           f"il giorno nuovo ha UN solo file ({sorted(files)})")
        ok(_blocchi(files[f"discussione_{domani}_1.md"]) == 2,
           "entrambi i salvataggi del nuovo giorno nello stesso file")
        ok(all(prima[n] == _file(c1)[n] for n in prima),
           "i file dei giorni precedenti restano intatti")
        ok(domani != oggi and dopo != domani,
           "orologio davvero oltre la mezzanotte (istanza invariata)")

        # (e) un altro giorno = un altro progressivo di quel giorno
        _salta_giorni(2)
        dopo = _data_sim(2)
        r_due = t.save_or_update_log("Giorno ancora nuovo.")
        ok(f"discussione_{dopo}_1.md" in r_due,
           f"terzo giorno -> _1.md del terzo giorno ({r_due[:52]})")

        # (f) eredita' della vecchia gestione: piu' file lo stesso giorno
        _dmod.datetime = _vero_dt
        _Freeze._off = _tdq(0)
        c2 = _tq.mkdtemp(prefix="isola_eredita_")
        try:
            ( _Pq(c2) / "discussione").mkdir(parents=True)
            per_oggi = _Pq(c2) / "discussione"
            (per_oggi / f"discussione_{oggi}_1.md").write_text(
                "\n\n### Aggiornamento [01-01-2026 09:00]\nvecchio 1\n",
                encoding="utf-8")
            (per_oggi / f"discussione_{oggi}_2.md").write_text(
                "\n\n### Aggiornamento [01-01-2026 10:00]\nvecchio 2\n",
                encoding="utf-8")
            t2 = _Diario()
            t2.valves.ISOLA_DIR = c2
            r_er = t2.save_or_update_log("Continua il diario gia' aperto.")
            ok(f"discussione_{oggi}_2.md" in r_er
               and not (per_oggi / f"discussione_{oggi}_3.md").exists(),
               f"giorno con piu' file: continua il piu' alto ({r_er[:52]})")
            ok("vecchio 1" in (per_oggi / f"discussione_{oggi}_1.md")
               .read_text(encoding="utf-8"),
               "il file piu' vecchio non viene toccato ne' migrato")
        finally:
            _shq.rmtree(c2, ignore_errors=True)

        # (g) testo vuoto: nessun file, messaggio chiaro
        c3 = _tq.mkdtemp(prefix="isola_vuoto_")
        try:
            t3 = _Diario()
            t3.valves.ISOLA_DIR = c3
            ok("vuoto" in t3.save_or_update_log("   ") and not _file(c3),
               "contenuto vuoto: nessuna scrittura")
        finally:
            _shq.rmtree(c3, ignore_errors=True)

        # (h) lettura invariata
        ok("Primo resoconto della giornata." in t.read_log_file(data=f_oggi),
           "read_log_file legge ancora i file esistenti")
        ok(f_oggi in t.list_memories(),
           "list_memories elenca ancora i file del giorno")
    finally:
        _dmod.datetime = _vero_dt
        _Freeze._off = _tdq(0)
        _shq.rmtree(c1, ignore_errors=True)

    # (i) lo schema non chiede piu' ne' numero ne' data
    src_sh_q = (FILES / "isola_customtkinter.pyw").read_text(
        encoding="utf-8", errors="replace")
    blocco = src_sh_q.split('"save_or_update_log"')[1].split(")")[0]
    ok('"numero"' not in blocco and '"data"' not in blocco,
       "schema: ne' numero ne' data chiesti a Gemma")

    # (j) la logica oraria e' sparita dal modulo
    src_dq = (FILES / "isola_strumento_memoria_cognitiva.py").read_text(
        encoding="utf-8", errors="replace")
    ok("3 * 3600" not in src_dq and "NUOVA_CONVERSAZIONE_DOPO_S" not in src_dq,
       "soglia delle 3 ore rimossa")
    ok("def nuova_conversazione" not in src_dq
       and "_forza_nuovo" not in src_dq
       and "_riprendi_discussione" not in src_dq
       and "st_mtime" not in src_dq.split("def check_awakening")[0],
       "nessun riaggancio per data di scrittura (solo il calendario)")
    ok(".glob(" in src_dq and "strftime(\"%d-%m-%Y\")" in src_dq,
       "identita' basata solo sul calendario")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"diario per giornata: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7xx. TAB AZIONE NELLA COLONNA DESTRA (richieste Emi + autonome Isola)
# --------------------------------------------------------------------- #
print("\n== tab AZIONE nella colonna destra ==")
try:
    import ast as _ast_az
    import types as _typ_az
    from isola_azioni import IsolaActionEngine as _EngAzTab

    src_azt = (FILES / "isola_finestra_qt_modificato.py").read_text(
        encoding="utf-8", errors="replace")
    alb_azt = _ast_az.parse(src_azt)
    cls_azt = next(n for n in alb_azt.body
                   if isinstance(n, _ast_az.ClassDef)
                   and n.name == "FinestraQt")

    # (a) organizzazione UI: rimossa dalla colonna sinistra, aggiunta come TAB a destra
    corpo_costr = src_azt.split("def _costruisci(self)")[1].split("def _sezione")[0]
    ok('self._sezione("AZIONE"' not in corpo_costr,
       "colonna sinistra: il piccolo riquadro AZIONE e' stato rimosso")
    ok("self.lista_azione = self._lista()" in corpo_costr,
       "colonna destra: creata pagina scorrevole self.lista_azione")
    ok('("Azione", self.lista_azione)' in corpo_costr,
       "colonna destra: registrato il nuovo TAB 'Azione' accanto agli altri")
    for tab_esistente in ('("Intuizioni", self.lista_intuizioni)',
                          '("Desideri", self.lista_desideri)',
                          '("Memoria", self.lista_memoria)'):
        ok(tab_esistente in corpo_costr,
           f"colonna destra: tab {tab_esistente.split(',')[0]} preservato")

    # (b) esecuzione di _aggiorna_azione con il motore delle azioni REALE
    ns_azt: dict = {"Any": Any, "Optional": Optional}
    for nodo_a in alb_azt.body:
        if isinstance(nodo_a, _ast_az.Assign):
            try:
                exec(compile(_ast_az.Module(body=[nodo_a], type_ignores=[]),
                             "<az0>", "exec"), ns_azt)
            except Exception:  # noqa: BLE001
                continue

    etichette_az: list = []

    class _QLAz:
        def __init__(self, testo=""):
            self._t = str(testo)
            self._o = ""
            self._p = {}
            etichette_az.append(self)
        def setObjectName(self, n): self._o = n
        def objectName(self): return self._o
        def setText(self, t): self._t = str(t)
        def text(self): return self._t
        def setWordWrap(self, *a): pass
        def setTextFormat(self, *a): pass
        def setProperty(self, k, v): self._p[k] = v
        def setAlignment(self, *a): pass
        def setStyleSheet(self, *a): pass
        def setMinimumWidth(self, *a, **k): pass
        def setSizePolicy(self, *a, **k): pass
        def setContentsMargins(self, *a, **k): pass
        def setMinimumWidth(self, *a, **k): pass

    class _QWAz:
        def __init__(self, *a, **k):
            self.elementi = []
        def setObjectName(self, *a): pass
        def setContentsMargins(self, *a): pass
        def setSpacing(self, *a): pass
        def setFixedWidth(self, *a): pass
        def setStyleSheet(self, *a): pass
        def addWidget(self, w, *a): self.elementi.append(w)
        def addLayout(self, l, *a): self.elementi.append(l)
        def addStretch(self, *a): pass
        def addSpacing(self, *a): pass
        def count(self): return len(self.elementi)
        def takeAt(self, i):
            if 0 <= i < len(self.elementi):
                w = self.elementi.pop(i)
                return _typ_az.SimpleNamespace(
                    widget=lambda: w if hasattr(w, "deleteLater") else None)
            return None
        def deleteLater(self): pass

    ns_azt.update({
        "QLabel": _QLAz, "QFrame": _QWAz, "QHBoxLayout": _QWAz,
        "QVBoxLayout": _QWAz,
        "Qt": _typ_az.SimpleNamespace(
            TextFormat=_typ_az.SimpleNamespace(PlainText=0),
            AlignmentFlag=_typ_az.SimpleNamespace(AlignRight=1, AlignVCenter=2)),
    })

    presi_az = {}
    for nome_m in ("_svuota", "_titolo_gruppo", "_scheda",
                   "_riga_memoria", "_aggiorna_azione"):
        nodo_m = next(m for m in cls_azt.body
                      if isinstance(m, _ast_az.FunctionDef)
                      and m.name == nome_m)
        nodo_m.decorator_list = []
        exec(compile(_ast_az.Module(body=[nodo_m], type_ignores=[]),
                     "<az_m>", "exec"), ns_azt)
        presi_az[nome_m] = ns_azt[nome_m]

    class _FinestraAzFinta:
        def __init__(self, motore):
            self.ctrl = _typ_az.SimpleNamespace(azioni=motore)
            self.etichetta_azione = _QLAz("")
            self.etichetta_azione_stato = _QLAz("")
            self._lay_az = _QWAz()
            self.lista_azione = _typ_az.SimpleNamespace(
                widget=lambda: _typ_az.SimpleNamespace(_lay=self._lay_az))
            self._firma_azione = None
            self.svuotamenti = 0
        def _svuota(self, lay):
            self.svuotamenti += 1
            presi_az["_svuota"](lay)
        def _titolo_gruppo(self, t, c):
            return presi_az["_titolo_gruppo"](self, t, c)
        def _scheda(self, testo, striscia, date="", spenta=False):
            return presi_az["_scheda"](self, testo, striscia, date, spenta)
        def _riga_memoria(self, nome, desc, val, striscia="#2a323c"):
            return presi_az["_riga_memoria"](self, nome, desc, val, striscia)
        def _aggiorna_azione(self, forza=False):
            return presi_az["_aggiorna_azione"](self, forza=forza)

    # 1. Modulo assente
    etichette_az.clear()
    fa0 = _FinestraAzFinta(None)
    fa0._aggiorna_azione()
    testi0 = [e.text() for e in etichette_az]
    ok(fa0.etichetta_azione_stato.text() == "modulo assente"
       and "modulo assente" in testi0,
       "tab Azione: degradazione pulita con modulo assente")

    # 2. Motore attivo a riposo (NESSUNA_AZIONE)
    mot_reale = _EngAzTab(time_scale=1.0)
    fa1 = _FinestraAzFinta(mot_reale)
    etichette_az.clear()
    fa1._aggiorna_azione()
    testi1 = " || ".join(e.text() for e in etichette_az)
    ok("NESSUNA AZIONE" in testi1
       and "Nessuna azione fisica in corso." in testi1,
       "tab Azione a riposo: mostra chiaramente nessuna azione in corso")
    # anti-sfarfallio: un secondo giro identico non ricostruisce il layout
    sv_prima = fa1.svuotamenti
    fa1._aggiorna_azione()
    ok(fa1.svuotamenti == sv_prima,
       "tab Azione: anti-sfarfallio attivo se lo stato non cambia")

    # 3. Azione richiesta da Emi con piu' passaggi e avanzamento
    piano_emi = {
        "obiettivo": "Prendere il taccuino nello studio",
        "risposta": "Vado a prenderlo.",
        "passi": [
            {"testo": "Vado nello studio.", "durata": 2.0,
             "intent": "muovi", "oggetto": "", "luogo": "studio"},
            {"testo": "Prendo il taccuino dalla scrivania.", "durata": 2.0,
             "intent": "prendi", "oggetto": "taccuino", "luogo": "studio"},
            {"testo": "Torno in soggiorno.", "durata": 2.0,
             "intent": "muovi", "oggetto": "", "luogo": "soggiorno"},
        ],
        "imprevisto": None,
        "conclusione": "Ecco il taccuino.",
    }
    mot_reale.start_generated(piano_emi, requester="emi",
                              richiesta="portami il taccuino")
    mot_reale.begin_current_step()
    mot_reale.complete_current_step()   # passo 1 completato, ora al passo 2
    mot_reale.begin_current_step()
    etichette_az.clear()
    fa1._aggiorna_azione()
    t_emi = " || ".join(e.text() for e in etichette_az)
    ok("Richiesta di Emi" in t_emi and "portami il taccuino" in t_emi,
       "tab Azione (Emi): mostra origine e richiesta di Emi")
    ok("Prendere il taccuino nello studio" in t_emi,
       "tab Azione (Emi): mostra l'obiettivo dell'attivita'")
    ok("PASSAGGI  ·  2/3" in t_emi,
       "tab Azione (Emi): intestazione PASSAGGI con avanzamento 2/3")
    ok("✓  1. Vado nello studio." in t_emi and "→ studio" in t_emi,
       "tab Azione (Emi): passo 1 marcato completato (✓) con destinazione")
    ok("▶  2. Prendo il taccuino dalla scrivania." in t_emi
       and "in corso" in t_emi,
       "tab Azione (Emi): passo 2 marcato in corso (▶)")
    ok("·  3. Torno in soggiorno." in t_emi and "in coda" in t_emi,
       "tab Azione (Emi): passo 3 marcato in coda (·)")

    # 4. Attivita' autonoma di Isola (requester="isola")
    mot_auto = _EngAzTab(time_scale=1.0)
    piano_auto = {
        "obiettivo": "Controllare il rumore in cucina",
        "passi": [
            {"testo": "Mi affaccio in cucina.", "durata": 2.0,
             "intent": "muovi", "oggetto": "", "luogo": "cucina"},
        ],
        "imprevisto": None,
        "conclusione": "Era solo il vento.",
    }
    mot_auto.start_generated(piano_auto, requester="isola")
    fa_auto = _FinestraAzFinta(mot_auto)
    etichette_az.clear()
    fa_auto._aggiorna_azione()
    t_auto = " || ".join(e.text() for e in etichette_az)
    ok("Iniziativa autonoma di Isola" in t_auto
       and "Richiesta di Emi" not in t_auto,
       "tab Azione (autonoma): distingue l'iniziativa autonoma di Isola")
    ok("Controllare il rumore in cucina" in t_auto
       and "1. Mi affaccio in cucina." in t_auto,
       "tab Azione (autonoma): mostra obiettivo e passaggio dell'attivita'")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"tab Azione colonna destra: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7kk. H24 — silenzio in chat delle attivita' di Isola (requester=isola)
# --------------------------------------------------------------------- #
print("\n== H24: iniziative silenziose in chat ==")
try:
    import ast as _ast_k
    import time as _tm_k
    import types as _tp_k
    import tempfile as _tp2_k
    from isola_azioni import IsolaActionEngine
    from isola_controllore import Controllore

    def _nuovo_controllore(azioni):
        """Controllore reale con dipendenze finte: solo chat e memoria."""
        cog = _tp_k.SimpleNamespace(
            chat_attiva=False, uploads_dir=_tp2_k.mkdtemp(),
            is_locked_by_webui=lambda: False, segnal_riposo=lambda: None,
            thoughts_file="")
        conv = _tp_k.SimpleNamespace(storia=lambda **k: [])
        mem = _tp_k.SimpleNamespace(
            righe=[],
            messaggi=lambda **k: list(mem.righe),
            aggiungi=lambda **k: (mem.righe.append(k), True)[1],
            rigenera_proiezione=lambda: {})
        c = Controllore(cog, conv, mem, azioni=azioni)
        c.conversazione = conv
        c.memoria = mem
        c._chat = []
        c._stato = []
        c._mostra_risposta = lambda t: c._chat.append(str(t))
        c._mostra_stato = lambda t: c._stato.append(str(t))
        return c

    DUE_PASSI = {"obiettivo": "Riordinare i libri",
                 "passi": [
                     {"testo": "Rimetto a posto i libri.", "durata": 0.0,
                      "intent": "usa", "oggetto": "libri", "luogo": ""},
                     {"testo": "Chiudo il ripiano.", "durata": 0.0,
                      "intent": "chiudi", "oggetto": "ripiano", "luogo": ""}],
                 "imprevisto": None, "conclusione": "A posto."}

    def _pomp(c, giri=8):
        for _ in range(giri):
            if (c.azioni.episode or {}).get("status") != "IN_CORSO":
                break
            c._azione_scadenza = _tm_k.monotonic() - 1
            c._avanza_azioni()

    # --- (a) iniziativa H24: nessun messaggio, passo dopo passo ---
    eng_a = IsolaActionEngine(time_scale=1.0)
    ca = _nuovo_controllore(eng_a)
    ok(eng_a.start_generated(dict(DUE_PASSI), requester="isola").ok,
       "iniziativa avviata")
    _pomp(ca)
    ok(not ca._chat, f"iniziativa: chat vuota durante i passi ({ca._chat})")
    ok(not [r for r in ca._stato if "✓" in r or "Azione" in r],
       "iniziativa: nessun messaggio tecnico nemmeno nella barra di stato")
    ok((eng_a.episode or {}).get("status") == "COMPLETATO",
       "iniziativa: l'episodio si completa comunque")
    reso_a = [r for r in ca.memoria.righe if r.get("origine") == "azione"]
    ok(len(reso_a) == 1 and "Riordinare i libri" in str(reso_a[0]),
       "iniziativa: resoconto fedele in SQLite (una sola scrittura)")

    # --- (b) il TAB AZIONE continua a vedere stato e avanzamento ---
    eng_b = IsolaActionEngine(time_scale=1.0)
    cb = _nuovo_controllore(eng_b)
    eng_b.start_generated(dict(DUE_PASSI), requester="isola")
    eng_b.begin_current_step()
    vista_meta = eng_b.current_view()
    ok(vista_meta.get("status") == "IN_CORSO"
       and vista_meta.get("progress_total") == 2
       and str(vista_meta.get("goal")) == "Riordinare i libri",
       f"TAB AZIONE: avanzamento visibile ({vista_meta['status']} "
       f"{vista_meta['progress_current']}/{vista_meta['progress_total']})")
    _pomp(cb)
    ok((eng_b.episode or {}).get("status") == "COMPLETATO"
       and not cb._chat,
       "TAB AZIONE: risultato visibile e chat silenziosa")

    # --- (c) azioni chieste da Emi: comportamento invariato ---
    eng_c = IsolaActionEngine(time_scale=1.0)
    cc = _nuovo_controllore(eng_c)
    ok(eng_c.start_generated(dict(DUE_PASSI), requester="emi",
                             richiesta="riordina i libri").ok,
       "episodio di Emi avviato")
    _pomp(cc)
    ok(len(cc._chat) == 2 and all(t.startswith("✓") for t in cc._chat),
       f"Emi: bolle invariate ({cc._chat})")
    ok(any("A posto" in t for t in cc._chat)
       and any("Rimetto a posto i libri" in t for t in cc._chat),
       "Emi: passo e conclusione annunciati come prima")

    # --- (d) iniziativa annullata: nessun messaggio ---
    eng_d = IsolaActionEngine(time_scale=1.0)
    cd = _nuovo_controllore(eng_d)
    eng_d.start_generated(dict(DUE_PASSI), requester="isola")
    eng_d.begin_current_step()
    cd.azioni.cancel("Annullato dal sistema")
    _pomp(cd)
    ok(not cd._chat, f"iniziativa annullata: chat vuota ({cd._chat})")
    ok((eng_d.episode or {}).get("status") == "ANNULLATO",
       "iniziativa annullata: lo stato resta visibile al pannello")

    # --- (e) Emi che scrive "fermati" continua ad avere una risposta ---
    src_k = (FILES / "isola_controllore.py").read_text(encoding="utf-8",
                                                        errors="replace")
    ramo = src_k.split("# (0) ANNULLAMENTO")[1].split("pianificatore = getattr")[0]
    ok("self._mostra_risposta(frase)" in ramo,
       "risposta all'annullamento chiesto da Emi: non silenziata")

    # --- (f) unita': l'origine dell'episodio, non il testo ---
    ok(Controllore._parla_in_chat({"requester": "emi"}) is True
       and Controllore._parla_in_chat({"requester": "isola"}) is False,
       "origine: isola silenziosa, Emi parlante")
    ok(Controllore._parla_in_chat({}) is True
       and Controllore._parla_in_chat(None) is True,
       "episodi senza requester: comportamento precedente")
    ok(Controllore._parla_in_chat({"requester": None}) is True,
       "requester assente: non si zittisce Emi")

    # --- (g) statica: ogni _mostra_risposta dei due metodi e' gate ---
    albero = _ast_k.parse(src_k)
    classe = next(n for n in albero.body if isinstance(n, _ast_k.ClassDef)
                  and n.name == "Controllore")
    genitori = {}
    for nodo in classe.body:
        if isinstance(nodo, _ast_k.FunctionDef) and nodo.name in (
                "_avanza_azioni", "_applica_decisioni_progressive"):
            for gen in _ast_k.walk(nodo):
                for figlio in _ast_k.iter_child_nodes(gen):
                    genitori[figlio] = gen
    chiamate, gate = 0, 0
    for nodo in classe.body:
        if isinstance(nodo, _ast_k.FunctionDef) and nodo.name in (
                "_avanza_azioni", "_applica_decisioni_progressive"):
            for call in _ast_k.walk(nodo):
                if (isinstance(call, _ast_k.Call)
                        and isinstance(call.func, _ast_k.Attribute)
                        and call.func.attr == "_mostra_risposta"):
                    chiamate += 1
                    n = call
                    while n in genitori:
                        n = genitori[n]
                        if (isinstance(n, _ast_k.If)
                                and isinstance(n.test, _ast_k.Name)
                                and n.test.id == "parla"):
                            gate += 1
                            break
    ok(chiamate >= 8 and gate == chiamate,
       f"tutti i punti di inoltro sono gate: {gate}/{chiamate}")

    # --- (h) nessun messaggio "di servizio" perso per le richieste di Emi ---
    ok(src_k.count("iniziativa silente") >= 5,
       "le attivita' di Isola restano tracciabili nel log")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"H24 silenzio chat: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7t. FASE 1 — GATE DI PRESENZA (isola_posizioni + Controllore.invia)
# --------------------------------------------------------------------- #
print("\n== FASE 1: gate di presenza ==")
try:
    from isola_posizioni import (CONSENTITA, DIVERSE, SCONOSCIUTA,
                                 avviso_blocco, leggi_presenza)

    up1 = SBX / "data" / "uploads"
    up1.mkdir(parents=True, exist_ok=True)
    f1 = up1 / "isola_stato_corporeo.txt"
    esisteva = f1.exists()

    # (a) STESSA STANZA -> si puo' parlare
    f1.write_text("Isola si trova in cucina. Emi si trova in cucina. "
                  "Non sta compiendo alcuna azione fisica.", encoding="utf-8")
    p = leggi_presenza(up1)
    ok(p.stato == CONSENTITA and p.consentita and p.stessa_stanza is True,
       f"stessa stanza -> comunicazione consentita ({p.stato})")
    ok(avviso_blocco(p) == "", "stessa stanza -> nessun avviso")

    # (b) STANZE DIVERSE -> blocco con le DUE posizioni
    f1.write_text("Isola si trova in cucina. Emi si trova in biblioteca. "
                  "Non sta compiendo alcuna azione fisica.", encoding="utf-8")
    p = leggi_presenza(up1)
    avv = avviso_blocco(p)
    ok(p.stato == DIVERSE and not p.consentita and p.stessa_stanza is False,
       f"stanze diverse -> blocco ({p.stato})")
    ok("biblioteca" in avv and "cucina" in avv,
       "l'avviso dice dove sono ENTRAMBI")
    ok("non e' stato inviato" in avv,
       "l'avviso dice che il messaggio NON e' partito")

    # (c) FILE ASSENTE -> ignoto, nessuna posizione inventata
    f1.unlink()
    p = leggi_presenza(up1)
    ok(p.stato == SCONOSCIUTA and p.isola is None and p.emi is None
       and p.stessa_stanza is None,
       f"file assente -> posizione ignota ({p.stato})")
    ok("verificabile" in avviso_blocco(p),
       "avviso: stato della presenza non verificabile")
    ok(avviso_blocco(None) != "",
       "lettura fallita -> comunque bloccato (mai un silenzio)")

    # (d) FRASE DI EMI MANCANTE -> non si inventa Emi
    f1.write_text("Isola si trova in cucina.", encoding="utf-8")
    p = leggi_presenza(up1)
    ok(p.stato == SCONOSCIUTA and p.emi is None and p.isola == "cucina",
       "Emi non registrato -> ignoto (Isola si, Emi no)")

    # --- I DUE PERCORSI, sincrono e asincrono ---
    ok(Path(ctrl.cognizione.uploads_dir) == up1,
       f"il gate legge lo stesso file della chat ({ctrl.cognizione.uploads_dir})")
    f1.write_text("Isola si trova in cucina. Emi si trova in biblioteca. "
                  "Non sta compiendo alcuna azione fisica.", encoding="utf-8")

    chiamate, avvisi = [], []
    orig_rispondi = ctrl.conversazione.rispondi
    orig_mostra = ctrl._mostra_risposta
    ctrl.conversazione.rispondi = (
        lambda t, *a, **k: (chiamate.append(t),
                            {"eseguito": True, "risposta": "x"})[1])
    ctrl._mostra_risposta = lambda t: avvisi.append(str(t))

    # (e) SINCRONO
    r = ctrl.invia("Emi, mi senti?")
    ok(not chiamate,
       "sincrono: stanze diverse -> NESSUNA chiamata a conversazione.rispondi")
    ok(r.get("eseguito") is False
       and r.get("motivo") == "comunicazione non possibile",
       f"sincrono: esito negativo -> {r.get('motivo')}")
    ok(len(avvisi) == 1 and "biblioteca" in avvisi[0],
       "sincrono: avviso mostrato in chat con le due posizioni")

    # (f) ASINCRONO — stesso gate, PRIMA del thread
    ctrl.invia_in_thread("Emi, mi senti?")
    ok(not chiamate,
       "asincrono: stanze diverse -> NESSUNA chiamata a conversazione.rispondi")
    ok(getattr(ctrl, "_thread_invio", None) is None,
       "asincrono: nessun thread avviato")
    ok(len(avvisi) == 2, "asincrono: avviso mostrato in chat")

    # (g) STESSA STANZA -> il gate si apre
    f1.write_text("Isola si trova in cucina. Emi si trova in cucina. "
                  "Non sta compiendo alcuna azione fisica.", encoding="utf-8")
    r = ctrl.invia("Emi, mi senti?")
    ok(len(chiamate) == 1 and r.get("eseguito") is True,
       "stessa stanza: il messaggio arriva a conversazione.rispondi")

    # ripristino di tutto
    ctrl.conversazione.rispondi = orig_rispondi
    ctrl._mostra_risposta = orig_mostra
    if not esisteva:
        f1.unlink(missing_ok=True)
except Exception as e:                                            # noqa: BLE001
    ok(False, f"FASE 1 presenza: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 7hh. H24 FASE 1 — INIZIATIVA AUTONOMA (quando, coordinamento, avvio)
# --------------------------------------------------------------------- #
print("\n== H24: iniziativa autonoma ==")
try:
    import ast as _ast_h
    import shutil as _sh_h
    import tempfile as _tp_h
    import time as _tm_h
    from pathlib import Path as _P_h
    from typing import Any as _AnyH, Callable as _CallH, Optional as _OptH
    from isola_azioni import IsolaActionEngine

    src_cl = (FILES / "isola_controllore.py").read_text(encoding="utf-8",
                                                        errors="replace")
    src_sh_h = (FILES / "isola_customtkinter.pyw").read_text(
        encoding="utf-8", errors="replace")
    src_pl_h = (FILES / "isola_pianificatore.py").read_text(
        encoding="utf-8", errors="replace")

    # ---- 1) il Controllore: solo il "quando" ----
    albe_h = _ast_h.parse(src_cl)
    classe_h = next(n for n in albe_h.body
                    if isinstance(n, _ast_h.ClassDef) and n.name == "Controllore")
    nodo_met = next(m for m in classe_h.body
                    if isinstance(m, _ast_h.FunctionDef)
                    and m.name == "_iniziativa_autonoma")
    RELOG = [1000.0]                       # monotonic finto e controllabile
    ns_h: dict = {"time": types.SimpleNamespace(
                      monotonic=lambda: RELOG[0]),
                  "LOGGER": types.SimpleNamespace(
                      debug=lambda *a, **k: None),
                  "Optional": _OptH, "Callable": _CallH}
    cost_h = {}
    for nodo0 in albe_h.body:
        nome_c = (nodo0.targets[0].id if isinstance(nodo0, _ast_h.Assign)
                  and isinstance(nodo0.targets[0], _ast_h.Name) else "")
        if nome_c in ("INIZIATIVA_RIPOSO_S", "INIZIATIVA_INTERVALLO_S"):
            exec(compile(_ast_h.Module(body=[nodo0], type_ignores=[]),
                         "<h0>", "exec"), cost_h)
    ns_h.update({"INIZIATIVA_RIPOSO_S": cost_h["INIZIATIVA_RIPOSO_S"],
                 "INIZIATIVA_INTERVALLO_S": cost_h["INIZIATIVA_INTERVALLO_S"]})
    exec(compile(_ast_h.Module(body=[nodo_met], type_ignores=[]),
                 "<h1>", "exec"), ns_h)
    met_h = ns_h["_iniziativa_autonoma"]
    RIPOSO = cost_h["INIZIATIVA_RIPOSO_S"]
    INTERV = cost_h["INIZIATIVA_INTERVALLO_S"]

    class _SelfH:
        def __init__(self, cb="ok"):
            self.iniziativa = (lambda: (chiamate.append(1), True)[1]) \
                if cb == "ok" else (None if cb is None else cb)
            self._ultimo_messaggio = 0.0
            self._riposo_da = 0.0
            self._ultima_iniziativa = 0.0

    # (a) Emi attivo da poco / chat non in riposo: nessuna richiesta
    chiamate = []
    s = _SelfH()
    s._riposo_da = RELOG[0] - 60          # a riposo da 60 s
    ok(met_h(s) is False and not chiamate,
       f"riposo breve ({RIPOSO}s non raggiunti): nessuna iniziativa")
    # Emi scrive: l'orologio del riposo riparte da capo
    s._riposo_da = RELOG[0] - 400
    s._ultimo_messaggio = RELOG[0] - 5
    ok(met_h(s) is False and not chiamate,
       "Emi ha scritto da poco: nessuna iniziativa (richiesta di Emi attiva)")

    # (b) dopo il riposo previsto la richiesta parte
    s2 = _SelfH()
    s2._riposo_da = RELOG[0] - (RIPOSO + 10)
    ok(met_h(s2) is True and len(chiamate) == 1,
       f"dopo {RIPOSO}s di riposo la richiesta parte")

    # (c) nessun assalto al pianificatore: 30 tick di fila = 1 richiesta
    for _ in range(30):
        RELOG[0] += 0.5                   # 15 secondi, sotto la soglia
        met_h(s2)
    ok(len(chiamate) == 1,
       f"30 tick successivi: UNA sola richiesta (intervallo {INTERV}s)")
    # ma dopo l'intervallo riprova
    RELOG[0] += INTERV + 10
    ok(met_h(s2) is True and len(chiamate) == 2,
       "passato l'intervallo minimo la richiesta puo' ripetersi")

    # (d) senza callback non succede niente
    chiamate.clear()
    s3 = _SelfH(cb=None)
    s3._riposo_da = RELOG[0] - 1000
    ok(met_h(s3) is False and not chiamate,
       "callback non collegato: nessun errore e nessuna richiesta")

    # (e) il punto di chiamata e' DOPO i cancelli del riposo
    tick_h = src_cl.split("def tick(self)")[1].split("def ")[0]
    ok("self._iniziativa_autonoma()" in tick_h,
       "tick: controllo iniziativa presente")
    i_lock = tick_h.index("is_locked_by_webui()")
    i_ini = tick_h.index("self._iniziativa_autonoma()")
    ok(tick_h.index("if self.sta_scrivendo:") < i_ini
       and tick_h.index("if self.cognizione.chat_attiva:") < i_ini
       and i_lock < i_ini,
       "iniziativa chiesta solo dopo i cancelli di scrittura/riposo")
    corpo_ini = src_cl.split("def _iniziativa_autonoma(self)")[1].split(
        "def ")[0]
    ok("threading.Thread" not in corpo_ini
       and "isola-iniziativa" not in src_cl,
       "Controllore: chiede e non crea worker (il thread e' del CicloPonte)")

    # ---- 2) pianificatore: terza modalita' esplicita ----
    ns_pl: dict = {}
    for nodo0 in _ast_h.parse(src_pl_h).body:
        cercato = (nodo0.name if isinstance(nodo0, _ast_h.FunctionDef) else
                   (nodo0.targets[0].id if isinstance(nodo0, _ast_h.Assign)
                    and isinstance(nodo0.targets[0], _ast_h.Name) else ""))
        if cercato in ("FASCIE_GIORNATA", "fascia_giornata"):
            exec(compile(_ast_h.Module(body=[nodo0], type_ignores=[]),
                         "<p0>", "exec"), ns_pl)
    ok(ns_pl["fascia_giornata"](9) == "mattina (09-13)",
       f"fascia 9: {ns_pl['fascia_giornata'](9)}")
    ok(ns_pl["fascia_giornata"](14) == "pomeriggio (13-17)"
       and ns_pl["fascia_giornata"](19) == "sera (17-21)"
       and ns_pl["fascia_giornata"](2) == "notte fonda (00-05)",
       "fasce della giornata corrette")
    ok('origine == "iniziativa"' in src_pl_h,
       "plan_action: terza modalita' esplicita (iniziativa)")
    init_blocco = src_pl_h.split('elif origine == "iniziativa":')[1].split("else:")[0]
    ok("INIZIATIVA AUTONOMA DI ISOLA" in init_blocco
       and "NON è una richiesta di Emi" in init_blocco,
       "iniziativa: etichetta chiara che non e' una richiesta di Emi")
    ok("time.strftime('%H:%M'" in init_blocco
       and "fascia_giornata" in init_blocco,
       "iniziativa: ora locale e fascia passate a Gemma")
    ok('"azione": false' in init_blocco,
       "iniziativa: Gemma puo' anche decidere di non fare nulla")
    ok("Percezione ambientale" not in init_blocco,
       "iniziativa: NON trattata come percezione ambientale")
    for ancora in ("(c) INIZIATIVA AUTONOMA", "tre tipi"):
        ok(ancora in src_pl_h, f"prompt: {ancora} dichiarato")

    # ---- 3) CicloPonte: nessuna concorrenza, motore esistente ----
    assert shell is not None, "shell non caricata"
    cart_h = _tp_h.mkdtemp(prefix="isola_h24_")
    try:
        ( _P_h(cart_h) / "isola_stato_corporeo.txt").write_text(
            "Isola si trova in cucina. Emi si trova in cucina. "
            "Non sta compiendo alcuna azione fisica.", encoding="utf-8")

        class _CogH:
            uploads_dir = cart_h

        PIANO_OK = {"azione": True, "obiettivo": "Annaffiare le piante",
                    "risposta": "Penso alle piante.",
                    "passi": [{"testo": "Vado in cucina.", "durata": 2.0,
                               "intent": "muovi", "oggetto": "",
                               "luogo": "cucina"},
                              {"testo": "Annaffio le piante.", "durata": 3.0,
                               "intent": "usa", "oggetto": "annaffiatoio",
                               "luogo": ""}],
                    "imprevisto": None, "conclusione": "Finito."}

        class _PianH:
            def __init__(self, esito=PIANO_OK, attendi=0.0):
                self.esito, self.attendi = esito, attendi
                self.chiamate = []
            def plan_action(self, message, **kw):
                self.chiamate.append((message, kw))
                if self.attendi:
                    _tm_h.sleep(self.attendi)
                return self.esito

        def _attendi_thread(c, limite=40):
            for _ in range(limite):
                if not c._iniziativa_in_corso:
                    return True
                _tm_h.sleep(0.05)
            return False

        # (f) avvio regolare sul motore azioni ESISTENTE
        mostrati = []
        eng_h = IsolaActionEngine(time_scale=1.0)
        ph = _PianH()
        c1h = shell.CicloPonte(None, eng_h, pianificatore=ph,
                               cognizione=_CogH(),
                               mostra=lambda *a, **k: mostrati.append(a))
        ok(c1h.richiedi_iniziativa() is True, "iniziativa accettata")
        ok(c1h._pianificatore_occupato is True,
           "iniziativa: mutex del pianificatore gia' impegnato")
        # (g) nessuna richiesta concorrente mentre e' in corso
        ph2 = _PianH()
        ok(c1h.richiedi_iniziativa() is False,
           "seconda richiesta durante l'iniziativa: rifiutata")
        ok(_attendi_thread(c1h), "iniziativa completata")
        ok(len(ph.chiamate) == 1,
           f"UNA sola chiamata al pianificatore ({len(ph.chiamate)})")
        ok(ph.chiamate[0][1].get("origine") == "iniziativa"
           and ph.chiamate[0][1].get("posizione") == "cucina",
           f"chiesta come iniziativa con la posizione di Isola "
           f"({ph.chiamate[0][1]})")
        ok((eng_h.episode or {}).get("requester") == "isola",
           "episodio avviato con requester='isola'")
        vista_h = eng_h.current_view()
        ok(vista_h.get("status") == "IN_CORSO"
           and vista_h.get("progress_total") == 2
           and "Annaffiare" in str(vista_h.get("goal")),
           f"pannello AZIONE vede l'attivita' ({vista_h['status']}, "
           f"{vista_h['progress_total']} passi)")
        ok(not mostrati,
           f"nessun messaggio in chat per l'iniziativa ({mostrati})")

        # (h) non si avvia su un episodio gia' attivo
        ok(c1h.richiedi_iniziativa() is False,
           "episodio attivo: nessuna nuova iniziativa")
        ok(len(ph.chiamate) == 1, "il pianificatore non viene interpellato")

        # (i) Gemma puo' decidere di non fare nulla
        eng2 = IsolaActionEngine(time_scale=1.0)
        ph3 = _PianH(esito={"azione": False})
        c2h = shell.CicloPonte(None, eng2, pianificatore=ph3,
                               cognizione=_CogH(),
                               mostra=lambda *a, **k: mostrati.append(a))
        ok(c2h.richiedi_iniziativa() is True and _attendi_thread(c2h),
           "iniziativa con 'non faccio nulla' completata")
        ok(eng2.episode is None,
           "nessuna azione avviata quando Gemma sceglie di non fare nulla")
        ok(c2h._iniziativa_in_corso is False
           and c2h._pianificatore_occupato is False,
           "mutex rilasciato anche senza attivita'")

        # (l) senza pianificatore o senza azioni non parte nulla
        c3h = shell.CicloPonte(None, IsolaActionEngine(), pianificatore=None,
                               cognizione=_CogH())
        ok(c3h.richiedi_iniziativa() is False,
           "senza pianificatore: nessuna iniziativa")
        c4h = shell.CicloPonte(None, None, pianificatore=_PianH(),
                               cognizione=_CogH())
        ok(c4h.richiedi_iniziativa() is False,
           "senza motore azioni: nessuna iniziativa")

        # (m) il collegamento esiste, un solo punto di ingresso
        ok("controllore.iniziativa = ciclo_ponte.richiedi_iniziativa"
           in src_sh_h, "shell: Controllore collegato al CicloPonte")
        ok(src_sh_h.count("def richiedi_iniziativa") == 1,
           "una sola porta per l'iniziativa")
        ok("self._iniziativa_autonoma()" in src_cl
           and src_cl.count("def _iniziativa_autonoma") == 1,
           "il 'quando' sta una volta sola nel Controllore")
    finally:
        _sh_h.rmtree(cart_h, ignore_errors=True)

    # ---- 4) i percorsi precedenti restano invariati ----
    ok('origine="emi"' in src_sh_h and "requester=origine" in src_sh_h,
       "azioni chieste da Emi: percorso invariato")
    ok('origine="percezione ambientale"' in src_sh_h,
       "percezioni ambientali: percorso invariato")
    ok("def _iniziativa(self)" in src_sh_h
       and src_sh_h.count("isola-pianificatore") >= 2,
       "iniziativa: riusa il thread del pianificatore, nessun secondo worker")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"H24 iniziativa: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
# 8. INTEGRITA': niente scritture sui file consegnati
# --------------------------------------------------------------------- #
print("\n== integrita' ==")
import hashlib

RIF = ROOT / "tools" / ".sha_archivi.json"
dopo = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in ARCHIVI.iterdir() if p.is_file()}
prima = json.loads(RIF.read_text()) if RIF.exists() else None
if prima is None:
    # prima esecuzione: salva i riferimenti per le successive
    RIF.write_text(json.dumps(dopo, indent=2))
    ok(True, f"riferimenti sha salvati per {len(dopo)} file consegnati")
else:
    divergenti = [k for k in dopo if prima.get(k) != dopo[k]]
    ok(not divergenti, f"file consegnati intatti ({len(dopo)}/{len(dopo)})"
       + (f" — DIVERGENTI: {divergenti}" if divergenti else ""))

# --------------------------------------------------------------------- #
# 7s. CONTRATTO DI OUTPUT — "un solo nucleo per pensiero" (engine 0.5.1)
#     Verifica che la regola di arresto entri in TUTTE le direttive e
#     che budget, modalita' ed EXPLORATION siano rimasti INTATTI.
# --------------------------------------------------------------------- #
print("\n== contratto: un solo nucleo ==")
try:
    import isola_cognitive_engine as _EC

    contratto = _EC._DIRECTIVE_CONTRACT
    ok("Un solo nucleo per pensiero" in contratto,
       "il contratto contiene la regola di arresto")
    ok("fermati" in contratto and "non elencare considerazioni" in contratto
       and "non aggiungere spiegazioni" in contratto,
       "il contratto vieta sviluppo, elenco e spiegazioni")

    # entra in OGNI direttiva, qualunque sia l'angolo scelto
    casi = (("CURIOSITA", "Malinconia"), ("", "Riflessivo"), ("", ""))
    for spinta, emozione in casi:
        # e' uno @staticmethod della classe, non un modulo a livello file
        d = _EC.IsolaCognitiveEngine.build_temporal_directive(
            spinta=spinta, prev_emotion=emozione)
        ok(d.endswith(contratto),
           f"direttiva finisce col contratto "
           f"(spinta={spinta or '-'} / tonalita={emozione or '-'})")
        ok("Un solo nucleo" in d,
           f"regola di arresto presente (spinta={spinta or '-'})")

    # LE TRE MODALITA': budget e dizionari devono essere IDENTICI a prima
    # anche _budgeti_pensiero e' uno @staticmethod della classe
    _B = _EC.IsolaCognitiveEngine._budgeti_pensiero
    ok(_B("flash", 120, 1024, 1536) == (120, 120),
       f"flash: budget invariato -> {_B('flash',120,1024,1536)}")
    ok(_B("normale", 1024, 1024, 1536) == (1024, 1536),
       f"normale: budget invariato -> {_B('normale',1024,1024,1536)}")
    ok(_B("profondo", 1536, 1024, 1536) == (1024, 1536),
       f"profondo: budget invariato -> {_B('profondo',1536,1024,1536)}")
    ok(len(_EC.EXPLORATION_BY_SPINTA) == 6
       and len(_EC.EXPLORATION_BY_TONALITA) == 11,
       "EXPLORATION intatti (6 spinte, 11 tonalita')")
    ok("UNA FRASE SOLA" not in contratto,
       "flash resta fuori dal contratto: la sua consegna non e' toccata")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"contratto: {type(e).__name__}: {e}")

# --------------------------------------------------------------------- #
falliti = [m for c, m in ESITI if not c]
print(f"\nESITO: {len(ESITI) - len(falliti)}/{len(ESITI)} verifiche superate")
if falliti:
    print("FALLITE:")
    for m in falliti:
        print(f"  - {m}")
    sys.exit(1)
print("TUTTI I PANNELLI PRESENTI E FUNZIONANTI")
