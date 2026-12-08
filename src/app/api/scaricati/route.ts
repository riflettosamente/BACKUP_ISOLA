import { mkdir, readFile, writeFile } from "node:fs/promises";
import path from "node:path";

/**
 * Memoria dei file già prelevati, LATO SERVER.
 *
 * Serviva perché il localStorage del browser non basta: se la preview
 * gira in un riquadro con permessi stretti, la marcazione va perduta e
 * al refresh tutti i distintivi NUOVO tornano fuori.
 *
 * Stato in data/scaricati.json (fuori da public/: il registro non lo
 * vede). Un solo utente (Emi): nessuna chiave, nessun utente.
 */
const FILE = path.join(process.cwd(), "data", "scaricati.json");

async function carica(): Promise<Record<string, string>> {
  try {
    const testo = await readFile(FILE, "utf8");
    const dati = JSON.parse(testo);
    return dati && typeof dati === "object" ? (dati as Record<string, string>) : {};
  } catch {
    return {};
  }
}

export async function GET() {
  return Response.json(await carica());
}

export async function POST(request: Request) {
  try {
    const corpo = (await request.json()) as { nome?: string; sha?: string };
    if (!corpo?.nome || !corpo?.sha) {
      return Response.json({ ok: false }, { status: 400 });
    }
    const m = await carica();
    m[corpo.nome] = corpo.sha;
    await mkdir(path.dirname(FILE), { recursive: true });
    await writeFile(FILE, JSON.stringify(m, null, 2), "utf8");
    return Response.json({ ok: true, totale: Object.keys(m).length });
  } catch {
    return Response.json({ ok: false }, { status: 500 });
  }
}
