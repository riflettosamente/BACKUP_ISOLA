import { useRef, useState } from "react";

type Riga = { id: string; nome: string; byte: number; url: string; err?: string };

const ENDPOINT = "https://haste.zneix.eu/documents";

const fmt = (b: number) =>
  b < 1024 ? `${b} B` : b < 1048576 ? `${(b / 1024).toFixed(1)} kB` : `${(b / 1048576).toFixed(2)} MB`;

/** Carica un file su un servizio paste (CORS aperto, verificato) e ne ottiene il link. */
export default function Carica() {
  const [righe, setRighe] = useState<Riga[]>([]);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [drag, setDrag] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  const carica = async (lista: FileList | File[] | null) => {
    if (!lista) return;
    const file = Array.from(lista).slice(0, 6);
    if (!file.length) return;
    setBusy(true);
    setMsg(null);

    for (const f of file) {
      const id = `${f.name}#${Date.now()}#${Math.random().toString(36).slice(2, 6)}`;
      try {
        const testo = await f.text();
        if (!testo.trim()) throw new Error("file vuoto");
        const ctrl = new AbortController();
        const timer = window.setTimeout(() => ctrl.abort(), 30000);
        const res = await fetch(ENDPOINT, {
          method: "POST",
          headers: { "Content-Type": "text/plain;charset=utf-8" },
          body: testo,
          signal: ctrl.signal,
        });
        window.clearTimeout(timer);
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const json = (await res.json()) as { key?: string };
        if (!json.key) throw new Error("risposta senza chiave");
        const url = `https://haste.zneix.eu/${json.key}`;
        setRighe((r) => [...r, { id, nome: f.name, byte: f.size, url }]);
        try {
          await navigator.clipboard.writeText(url);
          setMsg(`✓ «${f.name}» caricato, link negli appunti`);
        } catch {
          setMsg(`caricato: ${f.name}`);
        }
      } catch (e) {
        const motivo = (e as Error)?.name === "AbortError" ? "timeout 30 s" : String((e as Error)?.message ?? e);
        setRighe((r) => [...r, { id, nome: f.name, byte: f.size, url: "", err: motivo }]);
      }
    }
    setBusy(false);
  };

  const copia = async (url: string) => {
    try {
      await navigator.clipboard.writeText(url);
      setMsg("✓ link negli appunti");
    } catch {
      setMsg("copia bloccata: seleziona il link e copialo a mano");
    }
  };

  return (
    <section className="border-b border-[#EFE6D4]/12 py-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="label text-[#EFE6D4]/70">Carica per l'analisi</h2>
        <span className="label text-[#B08A55]">{righe.length} in coda</span>
      </div>

      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDrag(true);
        }}
        onDragLeave={() => setDrag(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDrag(false);
          void carica(e.dataTransfer.files);
        }}
        className={`mt-3 flex flex-wrap items-center justify-between gap-3 border px-4 py-3 transition-colors duration-150 ${
          drag ? "border-[#B08A55] bg-[#B08A55]/10" : "border-[#EFE6D4]/20"
        }`}
      >
        <span className="font-mono text-[0.76rem] text-[#EFE6D4]/55">
          {busy ? "caricamento…" : "trascina qui i file, oppure"}
        </span>
        <button
          onClick={() => inputRef.current?.click()}
          disabled={busy}
          className="label border border-[#B08A55]/70 px-4 py-2 text-[#B08A55] transition-colors duration-150 hover:bg-[#B08A55] hover:text-[#08171A] disabled:opacity-40"
        >
          ↑ scegli i file
        </button>
        <input
          ref={inputRef}
          type="file"
          multiple
          className="sr-only"
          onChange={(e) => {
            void carica(e.target.files);
            e.target.value = "";
          }}
        />
      </div>

      {msg && <p className="mt-3 font-mono text-[0.76rem] text-[#B08A55]">{msg}</p>}

      {righe.length > 0 && (
        <ul className="mt-3 border-t border-[#EFE6D4]/15">
          {righe.map((r) => (
            <li key={r.id} className="flex items-center gap-3 border-b border-[#EFE6D4]/10 py-2.5">
              <span className="min-w-0 flex-1 truncate font-mono text-[0.82rem] text-[#EFE6D4]">
                {r.nome}
              </span>
              <span className="num shrink-0 font-mono text-[0.74rem] text-[#EFE6D4]/40">{fmt(r.byte)}</span>
              {r.url ? (
                <>
                  <span className="hidden max-w-[16rem] truncate font-mono text-[0.72rem] text-[#B08A55] md:inline">
                    {r.url}
                  </span>
                  <button
                    onClick={() => void copia(r.url)}
                    className="label shrink-0 border border-[#B08A55]/70 px-3 py-1.5 text-[#B08A55] transition-colors duration-150 hover:bg-[#B08A55] hover:text-[#08171A]"
                  >
                    copia link
                  </button>
                </>
              ) : (
                <span className="label shrink-0 text-[#C4562A]">✗ {r.err}</span>
              )}
            </li>
          ))}
        </ul>
      )}

      <p className="mt-3 max-w-[52rem] text-[0.8rem] leading-relaxed text-[#EFE6D4]/45">
        Il contenuto passa a un servizio pubblico e diventa un <span className="text-[#EFE6D4]/70">link
        temporaneo</span>: non usarlo per file sensibili. Poi incolla qui <span className="font-mono">il link</span> —
        una riga — e il file lo scarico io. Non serve incollare il contenuto.
      </p>
    </section>
  );
}
