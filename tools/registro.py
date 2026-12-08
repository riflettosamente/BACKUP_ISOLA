"""Genera public/files/registro.json E src/data/registro.ts (contenuti inclusi nel bundle).
La versione viene PARSATA dal file: fonte unica, la preview non puo' divergere."""
import base64, datetime, hashlib, json, os, re

BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "public", "files"))
OUT_JSON = os.path.join(BASE, "registro.json")
OUT_TS = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src", "data", "registro.ts"))
SALTA = {"LEGGIMI.txt", "registro.json"}

# sha (16 hex) dei file CONSEGNATI da Emi: tools/consegnati.json.
# Se il valore differisce (o il file non c'e' proprio), la riga esce con
# "cambiato": nella preview va in cima con l'etichetta NUOVO, cosi' si
# vede subito cosa riscaricare dopo una modifica.
CONSEGNATI = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "consegnati.json")
try:
    with open(CONSEGNATI, encoding="utf-8") as _fh:
        _consegnati = {k: v for k, v in json.load(_fh).items()
                       if not k.startswith("_")}
except Exception:                                                 # noqa: BLE001
    _consegnati = {}

PAT_DOC = re.compile(r"(?im)^\s*version:\s*([0-9][0-9A-Za-z.\-+]*)")
PAT_BAN = re.compile(r"(?i)versione[:\s]+v?([0-9][0-9A-Za-z.\-+]*)")

MIME = {".py": "text/x-python", ".pyw": "text/x-python", ".txt": "text/plain",
        ".md": "text/markdown", ".json": "application/json"}

def versione(t):
    m = PAT_DOC.search(t) or PAT_BAN.search(t)
    return m.group(1) if m else None

voci, contenuti = [], {}
for root, dirs, names in os.walk(BASE):
    # MAI nel registro: un test che importa i moduli da public/files/
    # crea __pycache__ e il conteggio salta (23 -> 26, documentato in
    # PREVIEW.md §6). Si pota alla radice, non si filtra dopo.
    dirs[:] = [d for d in dirs if d != "__pycache__"]
    dirs.sort()
    for nome in sorted(names):
        if nome in SALTA:
            continue
        p = os.path.join(root, nome)
        rel = os.path.relpath(p, BASE).replace(os.sep, "/")
        dati = open(p, "rb").read()
        try:
            testo = dati.decode("utf-8")
        except UnicodeDecodeError:
            testo = ""
        ext = os.path.splitext(nome)[1].lower()
        sha = hashlib.sha256(dati).hexdigest()
        voci.append({
            "nome": rel,
            "versione": versione(testo) if testo else None,
            "byte": len(dati), "righe": dati.count(b"\n"),
            "sha": sha,
            "data": datetime.datetime.fromtimestamp(os.path.getmtime(p)).strftime("%d-%m-%Y"),
            "tipo": "aggiornamento" if rel.startswith("revisioni/") else "originale",
            "mime": MIME.get(ext, "text/plain"),
            # true = modificato rispetto a cio' che Emi ha consegnato,
            # oppure file nuovo mai consegnato
            "cambiato": _consegnati.get(rel) != sha[:16],
        })
        contenuti[rel] = f"data:{MIME.get(ext, 'text/plain')};base64," + base64.b64encode(dati).decode()

voci.sort(key=lambda v: (0 if v["tipo"] == "aggiornamento" else 1, v["nome"].lower()))
out = {
    "aggiornato": datetime.datetime.now().isoformat(timespec="seconds"),
    "totale": len(voci),
    "aggiornamenti": sum(1 for v in voci if v["tipo"] == "aggiornamento"),
    "file": voci,
}
json.dump(out, open(OUT_JSON, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

ts = ["// GENERATO da tools/registro.py — non modificare a mano.",
      f"export const aggiornato = {json.dumps(out['aggiornato'])};",
      "export type Voce = { nome: string; versione: string | null; byte: number; righe: number; sha: string; data: string;"
      " tipo: 'originale' | 'aggiornamento'; mime: string; cambiato: boolean };",
      "export const voci: Voce[] = " + json.dumps(voci, ensure_ascii=False) + ";",
      "export const contenuti: Record<string, string> = {"]
for rel, url in contenuti.items():
    ts.append(f"  {json.dumps(rel)}: {json.dumps(url)},")
ts.append("};")
os.makedirs(os.path.dirname(OUT_TS), exist_ok=True)
open(OUT_TS, "w", encoding="utf-8").write("\n".join(ts) + "\n")

print(f"registro.json + src/data/registro.ts scritti: {len(voci)} file, {out['aggiornamenti']} aggiornamenti")
for v in voci:
    print(f"  {v['tipo']:<13} {v['nome']:<36} v {v['versione'] or '—':<16} {v['byte']:>7} B")

# --- verifica di parita' fra Motore e Function (specchi di stanze/richiamo) ---
try:
    import subprocess, sys
    r = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "verifica_pari.py")],
                       capture_output=True, text=True)
    riga = (r.stdout or "").strip().splitlines()
    print(riga[-1] if riga else "verifica parita': nessun esito")
    if r.returncode != 0:
        for x in riga[1:]:
            print("   ", x)
except Exception as e:
    print("verifica parita' non eseguita:", e)
