import { useMemo, useState } from "react";
import { sorgenti, totale, type Gruppo, type Sorgente } from "../data/isola";

const fmt = (b: number) =>
  b < 1024 ? `${b} B` : b < 1048576 ? `${(b / 1024).toFixed(1)} kB` : `${(b / 1048576).toFixed(2)} MB`;

const ETICHETTE: Record<Gruppo, string> = {
  codice: "codice",
  prompt: "prompt",
  analisi: "analisi",
};

/** Shell di avvio: main() costruisce i servizi e apre la finestra Qt. */
const ENTRY = "isola_customtkinter.pyw";

export default function Sorgenti() {
  const [filtro, setFiltro] = useState("");
  // Apre sulla shell di avvio: main() costruisce i servizi e apre
  // la finestra PySide6 (isola_finestra_qt_modificato.avvia_applicazione).
  const [scelto, setScelto] = useState<string>(
    () =>
      sorgenti.find((s) => s.nome === ENTRY)?.nome ?? sorgenti[0]?.nome ?? "",
  );
  const [msg, setMsg] = useState<string | null>(null);

  const elenco = useMemo(() => {
    const q = filtro.trim().toLowerCase();
    if (!q) return sorgenti;
    return sorgenti.filter(
      (s) =>
        s.nome.toLowerCase().includes(q) ||
        s.descrizione.toLowerCase().includes(q) ||
        s.versione?.toLowerCase().includes(q),
    );
  }, [filtro]);

  const sel: Sorgente | undefined =
    sorgenti.find((s) => s.nome === scelto) ?? elenco[0];

  const gruppi = (["codice", "prompt", "analisi"] as Gruppo[]).map((g) => ({
    g,
    voci: elenco.filter((s) => s.gruppo === g),
  }));

  const numeri = useMemo(
    () =>
      sel
        ? Array.from({ length: sel.righe }, (_, i) => i + 1).join("\n")
        : "",
    [sel],
  );

  const copia = async () => {
    if (!sel) return;
    try {
      await navigator.clipboard.writeText(sel.testo);
      setMsg(`✓ «${sel.nome}» negli appunti (${sel.righe} righe)`);
    } catch {
      setMsg("Copia bloccata dal browser: apri la pagina a tutta pagina e riprova.");
    }
    window.setTimeout(() => setMsg(null), 4000);
  };

  const scarica = () => {
    if (!sel) return;
    const url = URL.createObjectURL(
      new Blob([sel.testo], { type: "text/plain;charset=utf-8" }),
    );
    const a = document.createElement("a");
    a.href = url;
    a.download = sel.nome;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 60000);
    setMsg(`✓ «${sel.nome}» salvato`);
    window.setTimeout(() => setMsg(null), 4000);
  };

  return (
    <div className="mx-auto w-full max-w-[78rem] px-6 pt-14 pb-24 sm:px-8">
      <header className="border-b border-[#EFE6D4]/15 pb-7">
        <p className="label text-[#B08A55]">Isola · sorgenti</p>
        <h1 className="mt-4 font-display text-[clamp(2.2rem,6.5vw,3.8rem)] leading-[0.92] font-black tracking-[-0.03em] text-[#EFE6D4]">
          Il codice
          <span className="block font-normal italic text-[#B08A55]">
            pyside6 · lm studio · gemma4
          </span>
        </h1>
        <p className="mt-5 font-mono text-[0.78rem] text-[#EFE6D4]/55">
          {totale.file} file · {totale.moduli} moduli python ·{" "}
          <span className="num">{totale.righe.toLocaleString("it-IT")}</span> righe ·{" "}
          {fmt(totale.byte)} · versioni lette dai file
          <br />
          <span className="text-[#EFE6D4]/40">avvio:</span>{" "}
          <span className="text-[#B08A55]">{ENTRY}</span>{" "}
          <span className="text-[#EFE6D4]/40">
            → isola_finestra_qt_modificato.avvia_applicazione() → LM Studio
            localhost:1234 · gemma4-12b
          </span>
        </p>

        <div className="mt-5 flex flex-wrap items-center gap-3">
          <label className="flex min-w-[14rem] flex-1 items-center gap-3 border border-[#EFE6D4]/20 px-3 py-2 focus-within:border-[#B08A55]">
            <span className="label shrink-0 text-[#EFE6D4]/40">cerca</span>
            <input
              value={filtro}
              onChange={(e) => setFiltro(e.target.value)}
              placeholder="nome, versione, descrizione…"
              className="w-full bg-transparent font-mono text-[0.8rem] text-[#EFE6D4] placeholder:text-[#EFE6D4]/30 focus:outline-none"
            />
            {filtro && (
              <button
                onClick={() => setFiltro("")}
                aria-label="Svuota il filtro"
                className="label shrink-0 text-[#EFE6D4]/40 transition-colors hover:text-[#C4562A]"
              >
                ×
              </button>
            )}
          </label>
          <span className="label text-[#EFE6D4]/45">
            {elenco.length} di {sorgenti.length}
          </span>
        </div>
      </header>

      <div className="mt-8 grid grid-cols-1 gap-8 lg:grid-cols-[17rem_minmax(0,1fr)] lg:gap-10">
        {/* colonna stretta: l'indice dei moduli */}
        <nav aria-label="Elenco dei file" className="min-w-0">
          <div className="lg:sticky lg:top-6 lg:max-h-[calc(100vh-7rem)] lg:overflow-y-auto">
            {elenco.length === 0 && (
              <p className="border border-dashed border-[#EFE6D4]/20 px-4 py-6 font-mono text-[0.78rem] text-[#EFE6D4]/45">
                nessun file corrisponde a «{filtro}»
              </p>
            )}
            {gruppi.map(
              ({ g, voci }) =>
                voci.length > 0 && (
                  <div key={g} className="mb-5">
                    <p className="label mb-2 border-b border-[#EFE6D4]/12 pb-2 text-[#EFE6D4]/40">
                      {ETICHETTE[g]} · {voci.length}
                    </p>
                    <ul>
                      {voci.map((s) => {
                        const on = s.nome === sel?.nome;
                        return (
                          <li key={s.nome}>
                            <button
                              onClick={() => setScelto(s.nome)}
                              className={`block w-full border-l-2 py-2 pr-2 pl-3 text-left transition-colors duration-150 ${
                                on
                                  ? "border-[#B08A55] bg-[#B08A55]/10"
                                  : "border-transparent hover:border-[#EFE6D4]/25 hover:bg-[#EFE6D4]/[0.04]"
                              }`}
                            >
                              <span
                                className={`block truncate font-mono text-[0.78rem] ${
                                  on ? "text-[#EFE6D4]" : "text-[#EFE6D4]/70"
                                }`}
                                title={s.nome}
                              >
                                {s.nome}
                              </span>
                              <span className="num mt-0.5 flex items-baseline gap-2 font-mono text-[0.68rem] text-[#EFE6D4]/35">
                                <span className={s.versione ? "text-[#B08A55]" : ""}>
                                  {s.versione ? `v ${s.versione}` : "—"}
                                </span>
                                <span>{s.righe} righe</span>
                              </span>
                            </button>
                          </li>
                        );
                      })}
                    </ul>
                  </div>
                ),
            )}
          </div>
        </nav>

        {/* il foglio: gutter numerato + testo, un solo scorrimento */}
        <section className="min-w-0">
          {sel ? (
            <>
              <div className="flex flex-wrap items-start justify-between gap-4 border-b border-[#EFE6D4]/15 pb-4">
                <div className="min-w-0">
                  <h2 className="truncate font-mono text-[0.95rem] text-[#EFE6D4]">
                    {sel.nome}
                  </h2>
                  <p className="mt-1.5 max-w-[46rem] text-[0.84rem] leading-relaxed text-[#EFE6D4]/55">
                    {sel.descrizione || "—"}
                  </p>
                  <p className="num mt-2 font-mono text-[0.7rem] text-[#EFE6D4]/40">
                    {sel.estensione} · {sel.righe} righe · {fmt(sel.byte)} ·{" "}
                    {sel.versione ? `v ${sel.versione}` : "senza versione"}
                  </p>
                </div>
                <div className="flex shrink-0 gap-2">
                  <button
                    onClick={() => void copia()}
                    className="label border border-[#B08A55]/70 px-3.5 py-2 text-[#B08A55] transition-colors duration-150 hover:bg-[#B08A55] hover:text-[#08171A]"
                  >
                    copia
                  </button>
                  <button
                    onClick={scarica}
                    className="label border border-[#EFE6D4]/25 px-3.5 py-2 text-[#EFE6D4]/70 transition-colors duration-150 hover:border-[#B08A55] hover:text-[#B08A55]"
                  >
                    ↓ salva
                  </button>
                </div>
              </div>

              {msg && (
                <p className="mt-3 font-mono text-[0.76rem] text-[#C4562A]">{msg}</p>
              )}

              <div className="mt-4 flex max-h-[68vh] overflow-auto border border-[#EFE6D4]/12 bg-[#061316]">
                <div
                  aria-hidden="true"
                  className="num sticky left-0 shrink-0 border-r border-[#EFE6D4]/10 bg-[#061316] py-3 pr-3 pl-3 text-right font-mono text-[0.72rem] leading-[1.55] whitespace-pre text-[#EFE6D4]/25 select-none"
                >
                  {numeri}
                </div>
                <pre className="min-w-0 grow py-3 pr-4 pl-3 font-mono text-[0.72rem] leading-[1.55] whitespace-pre text-[#EFE6D4]/85">
                  {sel.testo}
                </pre>
              </div>
            </>
          ) : (
            <p className="border border-dashed border-[#EFE6D4]/20 px-4 py-8 font-mono text-[0.8rem] text-[#EFE6D4]/45">
              Nessun file selezionato.
            </p>
          )}
        </section>
      </div>
    </div>
  );
}
