import { redirect } from "next/navigation";

/**
 * La preview del registro e' un file unico generato da Vite:
 *   1. python3 tools/registro.py      -> public/files/registro.json + src/data/registro.ts
 *   2. npx vite build                 -> dist/index.html  (inlined: JS + CSS + dati)
 *   3. cp dist/index.html public/preview.html
 * (tutto insieme: tools/build_preview.sh)
 * Qui non si fa altro che inviarci: nessun contenuto dei file viene renderizzato da Next.
 */
export const dynamic = "force-dynamic";

export default function HomePage() {
  redirect("/preview.html");
}
