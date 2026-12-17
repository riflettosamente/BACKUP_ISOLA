import { useState } from "react";
import Sorgenti from "./components/Sorgenti";
import Verifica from "./components/Verifica";

type Scheda = "sorgenti" | "verifica";

// Due contenuti e due larghezze: il foglio delle sorgenti affianca
// indice e codice (78rem), il documento di verifica ha tabelle larghe
// (74rem). Il Registro e' stato tolto: non parla piu' del progetto.
const SCHEDE: { id: Scheda; etichetta: string }[] = [
  { id: "sorgenti", etichetta: "sorgenti" },
  { id: "verifica", etichetta: "verifica" },
];

const LARGHEZZA: Record<Scheda, string> = {
  sorgenti: "max-w-[78rem]",
  verifica: "max-w-[74rem]",
};

export default function App() {
  const [scheda, setScheda] = useState<Scheda>("sorgenti");

  return (
    <div className="relative min-h-screen bg-[#08171A] text-[#EFE6D4]">
      {/* materia: solo vignettatura CSS, nessuna immagine */}
      <div
        className="pointer-events-none fixed inset-0"
        style={{
          background:
            "radial-gradient(120% 90% at 50% 0%, rgba(8,23,26,0.72) 0%, rgba(8,23,26,0.93) 55%, #08171A 100%)",
        }}
      />

      <header className="relative border-b border-[#EFE6D4]/12">
        <div
          className={`mx-auto flex w-full ${LARGHEZZA[scheda]} items-center justify-between gap-6 px-6 py-4 sm:px-8`}
        >
          <span className="label text-[#EFE6D4]">Isola</span>

          <div className="flex items-end gap-5" role="tablist" aria-label="Sezioni">
            {SCHEDE.map((s) => {
              const on = s.id === scheda;
              return (
                <button
                  key={s.id}
                  role="tab"
                  aria-selected={on}
                  onClick={() => setScheda(s.id)}
                  className={`label -mb-[17px] border-b-2 pb-[15px] transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-[#B08A55] ${
                    on
                      ? "border-[#B08A55] text-[#EFE6D4]"
                      : "border-transparent text-[#EFE6D4]/40 hover:text-[#EFE6D4]/75"
                  }`}
                >
                  {s.etichetta}
                </button>
              );
            })}
          </div>
        </div>
      </header>

      <main className="relative">
        {scheda === "sorgenti" ? <Sorgenti /> : <Verifica />}
      </main>

      <footer className="relative border-t border-[#EFE6D4]/12">
        <div
          className={`mx-auto flex w-full ${LARGHEZZA[scheda]} flex-col gap-2 px-6 py-8 sm:flex-row sm:items-end sm:justify-between sm:px-8`}
        >
          <p className="font-display text-[1.5rem] leading-none font-black tracking-[-0.02em] text-[#EFE6D4]">
            Isola<span className="text-[#B08A55]">.</span>
          </p>
          <p className="max-w-[34rem] font-mono text-[0.72rem] leading-relaxed text-[#EFE6D4]/45">
            {scheda === "sorgenti"
              ? "sorgenti prese da /isola · modificate un .py e ricarica: l'indice si rilegge da solo."
              : "docs/VERIFICA.md · analisi completa del progetto · il testo è integralmente qui, nessun taglio."}
          </p>
        </div>
      </footer>
    </div>
  );
}
