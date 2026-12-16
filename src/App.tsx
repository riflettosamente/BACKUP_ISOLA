import { useState } from "react";
import Registro from "./components/Registro";
import Verifica from "./components/Verifica";

type Scheda = "registro" | "verifica";

const SCHEDE: { id: Scheda; etichetta: string }[] = [
  { id: "registro", etichetta: "registro" },
  { id: "verifica", etichetta: "verifica" },
];

export default function App() {
  const [scheda, setScheda] = useState<Scheda>("registro");

  // Il registro sta in 54rem (una colonna stretta, da catalogo);
  // il documento si allarga a 74rem perché ha tabelle larghe.
  const larghezza = scheda === "verifica" ? "max-w-[74rem]" : "max-w-[54rem]";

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
          className={`mx-auto flex w-full ${larghezza} items-center justify-between gap-6 px-6 py-4 sm:px-8`}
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
        {scheda === "registro" ? <Registro /> : <Verifica />}
      </main>

      <footer className="relative border-t border-[#EFE6D4]/12">
        <div
          className={`mx-auto flex w-full ${larghezza} flex-col gap-2 px-6 py-8 sm:flex-row sm:items-end sm:justify-between sm:px-8`}
        >
          <p className="font-display text-[1.5rem] leading-none font-black tracking-[-0.02em] text-[#EFE6D4]">
            Isola<span className="text-[#B08A55]">.</span>
          </p>
          <p className="max-w-[34rem] font-mono text-[0.72rem] leading-relaxed text-[#EFE6D4]/45">
            {scheda === "registro"
              ? "registro generato da files/registro.json · la versione è letta dal file stesso · nessun contenuto viene mostrato qui."
              : "docs/VERIFICA.md · analisi statica del progetto · nessun file sorgente è stato modificato durante la verifica."}
          </p>
        </div>
      </footer>
    </div>
  );
}
