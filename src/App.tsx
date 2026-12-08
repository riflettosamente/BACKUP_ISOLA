import Registro from "./components/Registro";

export default function App() {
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
        <div className="mx-auto flex w-full max-w-[54rem] items-center justify-between gap-4 px-6 py-4 sm:px-8">
          <span className="label text-[#EFE6D4]">Isola</span>
          <span className="label text-[#EFE6D4]/40">registro file · versioni</span>
        </div>
      </header>

      <main className="relative">
        <Registro />
      </main>

      <footer className="relative border-t border-[#EFE6D4]/12">
        <div className="mx-auto flex w-full max-w-[54rem] flex-col gap-2 px-6 py-8 sm:flex-row sm:items-end sm:justify-between sm:px-8">
          <p className="font-display text-[1.5rem] leading-none font-black tracking-[-0.02em] text-[#EFE6D4]">
            Isola<span className="text-[#B08A55]">.</span>
          </p>
          <p className="max-w-[34rem] font-mono text-[0.72rem] leading-relaxed text-[#EFE6D4]/45">
            registro generato da files/registro.json · la versione è letta dal file stesso · nessun contenuto
            viene mostrato qui.
          </p>
        </div>
      </footer>
    </div>
  );
}
