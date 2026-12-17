"""Ispezione SOLETTURA di webui.db. Non stampa NESSUN contenuto:
solo nomi di tabelle, colonne, conteggi e date estreme."""
import sqlite3, sys

PERCORSO = r"F:\OPEN WebUI\data\webui.db"
if len(sys.argv) > 1:
    PERCORSO = sys.argv[1]

print("file          :", PERCORSO)
con = sqlite3.connect(f"file:{PERCORSO}?mode=ro", uri=True)   # SOLO LETTURA
cur = con.cursor()

tabelle = [r[0] for r in cur.execute(
    "SELECT name FROM sqlite_master WHERE type='table' "
    "ORDER BY name").fetchall()]
print("tabelle       :", len(tabelle))

for t in tabelle:
    n = cur.execute(f"SELECT COUNT(*) FROM [{t}]").fetchone()[0]
    cols = [c[1] for c in cur.execute(f"PRAGMA table_info([{t}])").fetchall()]
    print(f"\n--- {t}  ({n} righe)")
    print("    colonne:", ", ".join(cols))

# solo dove cercare la cronologia: nessun testo
for t in tabelle:
    cols = [c[1] for c in cur.execute(f"PRAGMA table_info([{t}])").fetchall()]
    if not any("chat" in c.lower() or "message" in c.lower() or "content" in c.lower()
               for c in cols):
        continue
    try:
        a, b = cur.execute(
            f"SELECT MIN(id), MAX(id) FROM [{t}]").fetchone()
        print(f"\n>>> {t}: id da {a} a {b}")
    except Exception:
        pass
con.close()
print("\nFINE — nessun contenuto letto")