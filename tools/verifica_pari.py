"""Verifica che i due "specchi" (Motore <-> Function di OpenWebUI) combacino.

Le due copie NON si possono unire in un modulo solo: una Tool di OpenWebUI
e' un file singolo incollato nell'interfaccia, e il Motore e' un .pyw. I dati
sono quindi duplicati per vincolo di piattaforma — qui si verifica che non
divergano.

Uso:  python3 tools/verifica_pari.py     (exit 1 se c'e' deriva)
"""
import ast, pathlib, sys

BASE = pathlib.Path(__file__).resolve().parent.parent / "public" / "files"

def values(path, *names):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    out, wanted = {}, set(names)
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for tgt in node.targets:
                if isinstance(tgt, ast.Name) and tgt.id in wanted:
                    try:
                        out[tgt.id] = ast.literal_eval(node.value)
                    except Exception:
                        pass
    return out

motor = values(BASE / "isola_pensiero.pyw", "HOUSE_ROOMS", "HOUSE_ROOM_NAMES", "SUMMON_PATTERNS")
funct = values(BASE / "isola_owui_function.py", "_POSITION_KEYWORDS", "_ROOM_ID_BY_LABEL", "_SUMMON_PATTERNS")

problemi = []
names = motor.get("HOUSE_ROOM_NAMES", {})          # id -> etichetta in chat
rooms = motor.get("HOUSE_ROOMS", [])               # (id, etichetta-interna, keyword)
f_kw = dict(funct.get("_POSITION_KEYWORDS", []))    # etichetta -> keyword
f_map = funct.get("_ROOM_ID_BY_LABEL", {})          # etichetta -> id (solo le due diverse)

# 1) elenco stanze: la Function deve conoscere esattamente le etichette del Motore
if set(f_kw) != set(names.values()):
    problemi.append(
        f"stanze -> solo motore {sorted(set(names.values()) - set(f_kw))} | "
        f"solo function {sorted(set(f_kw) - set(names.values()))}"
    )

# 2) traduzione etichetta->id: deve coprire tutte le etichette diverse dall'id
attese = {lab for rid, lab in names.items() if rid != lab}
for lab in attese:
    if f_map.get(lab) not in {rid for rid, l in names.items() if l == lab}:
        problemi.append(f"_ROOM_ID_BY_LABEL[{lab!r}] = {f_map.get(lab)!r} non coerente col Motore")
for lab in set(f_map) - attese:
    problemi.append(f"_ROOM_ID_BY_LABEL[{lab!r}] in eccesso (il Motore non la usa)")

# 3) keyword per stanza (la Function le usa per leggere le dichiarazioni di Emi)
m_kw = {names[r[0]]: set(r[2]) for r in rooms if r[0] in names}
for lab in sorted(set(f_kw) & set(m_kw)):
    mancanti = m_kw[lab] - set(f_kw[lab])
    extra = set(f_kw[lab]) - m_kw[lab]
    if mancanti:
        problemi.append(f"stanza {lab!r}: keyword solo nel Motore {sorted(mancanti)}")
    if extra:
        problemi.append(f"stanza {lab!r}: keyword solo nella Function {sorted(extra)}")

# 4) richiamo (il messaggio che attraversa la distanza)
m_s, f_s = list(motor.get("SUMMON_PATTERNS", [])), list(funct.get("_SUMMON_PATTERNS", []))
if set(m_s) != set(f_s):
    problemi.append(f"richiamo -> solo motore {sorted(set(m_s)-set(f_s))} | solo function {sorted(set(f_s)-set(m_s))}")
elif m_s != f_s:
    problemi.append("richiamo: stesse parole, ordine diverso")

print(f"stanze: motore={len(names)} function={len(f_kw)} | richiamo: motore={len(m_s)} function={len(f_s)}")
if problemi:
    print("DERIVA RILEVATA:")
    for x in problemi:
        print("  -", x)
    sys.exit(1)
print("OK: i due specchi combaciano")
