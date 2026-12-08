import { readFile } from "node:fs/promises";
import path from "node:path";

/**
 * Download dei file del registro.
 *
 * Perche' esiste: il Blob + <a> programmatico viene bloccato in silenzio
 * quando la preview e' dentro un riquadro (iframe). Qui il SERVER manda
 * Content-Disposition: attachment, quindi il browser avvia il download da
 * solo, senza dipendere da alcun permesso del riquadro.
 *
 * I contenuti restano anche nel bundle (PREVIEW.md §1): questa rota e'
 * una via PIU' affidabile, non l'unica.
 */
export const dynamic = "force-dynamic";

const MIME: Record<string, string> = {
  ".py": "text/x-python",
  ".pyw": "text/x-python",
  ".txt": "text/plain",
  ".md": "text/markdown",
  ".json": "application/json",
};

export async function GET(request: Request) {
  const { searchParams } = new URL(request.url);
  const nome = searchParams.get("nome") ?? "";

  // difesa: niente traversal, niente separatori di percorso
  if (!nome || nome.includes("..") || nome.includes("/") || nome.includes("\\")) {
    return new Response("nome non valido", { status: 400 });
  }

  const base = path.join(process.cwd(), "public", "files");
  const pieno = path.resolve(base, nome);
  if (!pieno.startsWith(base + path.sep)) {
    return new Response("percorso non consentito", { status: 400 });
  }

  let dati: Buffer;
  try {
    dati = await readFile(pieno);
  } catch {
    return new Response("file assente", { status: 404 });
  }

  const ext = path.extname(nome).toLowerCase();
  const mime = MIME[ext] ?? "application/octet-stream";
  // fallback ASCII (le virgole/apici restano lecite tra virgole doppie)
  const ascii = nome.replace(/[^\x20-\x7e]/g, "_").replace(/["\\]/g, "_");

  return new Response(new Uint8Array(dati), {
    headers: {
      "Content-Type": `${mime};charset=utf-8`,
      "Content-Disposition": `attachment; filename="${ascii}"; filename*=UTF-8''${encodeURIComponent(nome)}`,
      "Cache-Control": "no-store",
      "X-Content-Type-Options": "nosniff",
    },
  });
}
