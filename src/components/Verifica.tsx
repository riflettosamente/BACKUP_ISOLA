import { useEffect, useMemo, useRef, useState } from "react";
import { marked } from "marked";
import testo from "../../docs/VERIFICA.md?raw";

marked.setOptions({ gfm: true });

/** Slug riproducibile e unico: serve per l'indice e per lo scroll spy. */
function slug(titolo: string, visti: Set<string>): string {
  const base = titolo
    .toLowerCase()
    .replace(/[*`_]/g, "")
    .replace(/[^a-z0-9àèéìòù]+/g, "-")
    .replace(/^-+|-+$/g, "") || "sezione";
  let id = base;
  let n = 2;
  while (visti.has(id)) id = `${base}-${n++}`;
  visti.add(id);
  return id;
}

type Voce = { id: string; testo: string };

/** Indice laterale costruito dai `##` del documento. */
function indizza(t: string): Voce[] {
  const visti = new Set<string>();
  const out: Voce[] = [];
  for (const riga of t.split("\n")) {
    const m = /^##\s+(.*)$/.exec(riga);
    if (!m) continue;
    const pulito = m[1].replace(/[*`]/g, "").trim();
    out.push({ id: slug(pulito, visti), testo: pulito });
  }
  return out;
}

export default function Verifica() {
  const sezioni = useMemo(() => indizza(testo), []);

  const html = useMemo(() => {
    const r = marked.parse(testo);
    if (typeof r !== "string") return "";
    // marked non assegna gli id: li iniettiamo noi, in ordine, con lo
    // stesso slug usato per l'indice — così link e scroll spy puntano
    // agli stessi anchor.
    let i = 0;
    return r.replace(/<h2>/g, () =>
      i < sezioni.length ? `<h2 id="${sezioni[i++].id}">` : "<h2>",
    );
  }, [sezioni]);
  const [attivo, setAttivo] = useState<string>(sezioni[0]?.id ?? "");
  const contenitore = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const nodi = Array.from(
      document.querySelectorAll<HTMLElement>("#verifica-doc h2"),
    );
    if (!nodi.length) return;
    const io = new IntersectionObserver(
      (entries) => {
        const visibili = entries
          .filter((e) => e.isIntersecting)
          .map((e) => e.target as HTMLElement);
        if (visibili.length) setAttivo(visibili[0].id);
      },
      { rootMargin: "-8% 0px -68% 0px", threshold: 0 },
    );
    nodi.forEach((n) => io.observe(n));
    return () => io.disconnect();
  }, [html]);

  const [msg, setMsg] = useState<string | null>(null);

  const avvisa = (t: string) => {
    setMsg(t);
    window.setTimeout(() => setMsg(null), 4000);
  };

  const copia = async () => {
    try {
      await navigator.clipboard.writeText(testo);
      avvisa("✓ docs/VERIFICA.md intero negli appunti");
    } catch {
      avvisa("Copia bloccata dal browser: apri la pagina a tutta pagina e riprova.");
    }
  };

  const scarica = () => {
    const url = URL.createObjectURL(
      new Blob([testo], { type: "text/markdown;charset=utf-8" }),
    );
    const a = document.createElement("a");
    a.href = url;
    a.download = "VERIFICA.md";
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 60000);
    avvisa("✓ VERIFICA.md salvato");
  };

  return (
    <>
      {/* barra del documento: quante righe sono, e due vie per leggerle
          pure fuori dalla pagina (il testo NON viene tagliato) */}
      <div className="mx-auto w-full max-w-[74rem] px-6 pt-10 sm:px-8">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#EFE6D4]/15 pb-4">
          <p className="label text-[#B08A55]">Isola · verifica</p>
          <div className="flex flex-wrap gap-2">
            <button
              onClick={() => void copia()}
              className="label border border-[#B08A55]/70 px-3.5 py-2 text-[#B08A55] transition-colors duration-150 hover:bg-[#B08A55] hover:text-[#08171A]"
            >
              copia il md
            </button>
            <button
              onClick={scarica}
              className="label border border-[#EFE6D4]/25 px-3.5 py-2 text-[#EFE6D4]/70 transition-colors duration-150 hover:border-[#B08A55] hover:text-[#B08A55]"
            >
              ↓ salva verifica.md
            </button>
          </div>
        </div>
        <p className="num mt-3 font-mono text-[0.72rem] text-[#EFE6D4]/45">
          docs/VERIFICA.md · {testo.split("\n").length.toLocaleString("it-IT")} righe ·{" "}
          {new TextEncoder().encode(testo).length.toLocaleString("it-IT")} caratteri ·{" "}
          {sezioni.length} sezioni nell'indice
          {msg && <span className="ml-3 text-[#C4562A]">{msg}</span>}
        </p>
      </div>

    <div className="mx-auto grid w-full max-w-[74rem] grid-cols-1 gap-10 px-6 pt-8 pb-10 sm:px-8 lg:grid-cols-[13.5rem_minmax(0,1fr)] lg:gap-12">
      {/* Indice: nascosto sotto lg, dove la colonna non ci sta */}
      <nav
        aria-label="Indice del documento"
        className="hidden lg:block"
      >
        <div className="sticky top-8">
          <p className="label mb-4 border-b border-[#EFE6D4]/12 pb-3 text-[#EFE6D4]/40">
            indice
          </p>
          <ul className="space-y-2">
            {sezioni.map((s) => {
              const on = s.id === attivo;
              return (
                <li key={s.id}>
                  <a
                    href={`#${s.id}`}
                    className={`block border-l-2 pl-3 font-mono text-[0.72rem] leading-snug transition-colors ${
                      on
                        ? "border-[#B08A55] text-[#EFE6D4]"
                        : "border-transparent text-[#EFE6D4]/45 hover:border-[#EFE6D4]/25 hover:text-[#EFE6D4]/80"
                    }`}
                  >
                    {s.testo}
                  </a>
                </li>
              );
            })}
          </ul>
        </div>
      </nav>

      <div
        id="verifica-doc"
        ref={contenitore}
        className="min-w-0 overflow-x-auto"
        dangerouslySetInnerHTML={{ __html: html }}
      />
      {/* scroll-m sugli anchor: la pagina scorre dolce (index.css) e
          l'intestazione non resta sotto il bordo */}
      <style>{`#verifica-doc h2 { scroll-margin-top: 1.5rem; }`}</style>
    </div>
    </>
  );
}
