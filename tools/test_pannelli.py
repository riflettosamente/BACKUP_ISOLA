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

# --- scostamento di versione: isola_ui.py v0.5.0 senza il parametro ---
# Riproduce l'errore reale su Windows:
#   TypeError: Controllore.__init__() got an unexpected keyword argument 'azioni'
if shell is not None:
    try:
        class _ControlloreV050:
            """Firma ESATTA di isola_ui.py v0.5.0: niente `azioni`."""

            def __init__(self, cognizione, conversazione, memoria, *,
                         mostra_pensiero=None, mostra_risposta=None,
                         mostra_stato=None, pausa_ms=None,
                         attesa_riposo_ms=None, rand=None):
                self.cognizione = cognizione
                self.conversazione = conversazione
                self.memoria = memoria

        _vero = shell.Controllore
        shell.Controllore = _ControlloreV050
        try:
            _p = shell.costruisci(base_dir=str(SBX))
            ok(_p["controllore"].azioni is _p["azioni"],
               "compatibilità: con isola_ui v0.5.0 (senza parametro) lo shell assegna .azioni")
        finally:
            shell.Controllore = _vero
    except Exception as e:                                        # noqa: BLE001
        ok(False, f"compatibilità v0.5.0: {type(e).__name__}: {e}")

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
    from isola_ui import (FADE_COLORI, LUNGHEZZA_FRASE, pausa_lettura,
                          spezza_frasi)

    ok(len(FADE_COLORI) == 5, f"dissolvenza a {len(FADE_COLORI)} colori (originale)")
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

    # --- il publisher DELLO SHELL scrive davvero ---
    _imp_shell = pezzi["controllore"].impulsi
    ok(_imp_shell is not None, "lo shell ha collegato controllore.impulsi")
    _esito = str(_imp_shell.pubblica("Vorrei guardare il mare stasera."))
    ok(_esito == "pubblicato", f"publisher: {_esito}")
    _mess = pezzi["memoria"].messaggi(origine="impulso")
    ok(len(_mess) >= 1 and "mare" in _mess[0]["testo"],
       f"impulso registrato in isola.db ({len(_mess)})")
    _txt2 = (_up2 / "isola_conversazione_ctk.txt").read_text(encoding="utf-8")
    ok("mare stasera" in _txt2, "impulso nella proiezione _ctk (visibile al ponte)")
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

    costanti = ["EMOTION_RULES", "EMOTION_WEIGHT", "INTUITION_RULES",
                "EMOTION_ICON", "INTUITION_ICON", "INTUITION_COLOR",
                "STOPWORDS", "HOUSE_ROOMS", "DEFAULT_ROOM", "HOUSE_ROOM_NAMES"]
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

    coppie = [
        ("owui_tool_memoria_cognitiva", "isola_strumento_memoria_cognitiva"),
        ("owui_tool_memoria_visiva", "isola_strumento_memoria_visiva"),
        ("owui_tool_visione_web", "isola_strumento_visione_web"),
    ]
    for vecchio, nuovo in coppie:
        o = _il.import_module(vecchio)
        n = _il.import_module(nuovo)
        mo = {k for k in dir(o.Tools)
              if not k.startswith("_") and callable(getattr(o.Tools, k))}
        mn = {k for k in dir(n.Tools)
              if not k.startswith("_") and callable(getattr(n.Tools, k))}
        ok(mo == mn, f"{nuovo}: stessi strumenti di {vecchio} ({len(mn)})")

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
        if _re.search(r"SourceFileLoader\(|spec_from_loader\(|import isola_pensiero"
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
    mot._aggiorna_stanza(ActionStep(kind="move", display="Vado in cucina.",
                                    duration=1.0, meta={"luogo": "cucina"}))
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
        {"testo": "Mi sposto in cucina.", "durata": 0.0, "luogo": "cucina"},
        {"testo": "Appoggio la tazza.", "durata": 0.0},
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
    ok("[Dove sei]: Isola si trova in biblioteca. Emi si trova in cucina." in s,
       "chat: Isola ed Emi ricevono la posizione")
    ok("Non sta compiendo" not in s,
       "solo le due frasi di posizione (lo stato azioni non entra)")
    ok("[Dove sei]" in conv.system_prompt(),
       "il system prompt e' stabile a piu' chiamate")
    p.unlink()
    ok("[Dove sei]" not in conv.system_prompt(),
       "file assente -> NESSUNA posizione inventata")
except Exception as e:                                            # noqa: BLE001
    ok(False, f"posizione chat: {type(e).__name__}: {e}")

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
falliti = [m for c, m in ESITI if not c]
print(f"\nESITO: {len(ESITI) - len(falliti)}/{len(ESITI)} verifiche superate")
if falliti:
    print("FALLITE:")
    for m in falliti:
        print(f"  - {m}")
    sys.exit(1)
print("TUTTI I PANNELLI PRESENTI E FUNZIONANTI")
