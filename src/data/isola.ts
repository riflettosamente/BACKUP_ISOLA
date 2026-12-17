// Le sorgenti di Isola vivono in /isola alla radice del progetto:
// sono i file che si modificano, quindi NON vengono copiati qui.
// import.meta.glob li legge a ogni build: cambio un .py → rinfresca
// l'app senza rigenerare nessun file.
const grezzo = import.meta.glob("../../isola/*.{py,pyw,txt}", {
  query: "?raw",
  import: "default",
  eager: true,
}) as Record<string, string>;

export type Gruppo = "codice" | "prompt" | "analisi";

export type Sorgente = {
  nome: string;
  estensione: string;
  gruppo: Gruppo;
  versione: string | null;
  descrizione: string;
  righe: number;
  byte: number;
  testo: string;
};

const esci = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

/** Prima riga utile: docstring, titolo `ISOLA // …`, oppure prima riga di testo. */
function descrivi(nome: string, testo: string): string {
  const righe = testo.split(/\r?\n/).slice(0, 24);
  for (const grezza of righe) {
    const t = grezza.trim();
    if (!t) continue;

    // docstring su più righe: la riga dopo i """ è il titolo
    if (t.startsWith('"""') || t.startsWith("'''")) {
      const stessaRiga = t.slice(3).replace(/"""\s*$/, "").trim();
      if (stessaRiga) return pulisci(nome, stessaRiga);
      continue;
    }
    if (t.startsWith("#")) {
      const c = t.replace(/^#+\s*/, "").trim();
      if (!c || /^={3,}$|^-{3,}$/.test(c)) continue;
      return pulisci(nome, c);
    }
    if (/^version:/i.test(t)) continue;
    // niente docstring e la riga è codice: meglio nessuna descrizione
    if (/^(import|from|#!)/.test(t) || /[=()]/.test(t)) return "";
    return pulisci(nome, t);
  }
  return "";
}

function pulisci(nome: string, s: string): string {
  return s
    .replace(new RegExp(`^${esci(nome)}\\s*[—–-]\\s*`), "")
    .replace(/^ISOLA\s*\/\/\s*/i, "")
    .replace(/\s*[-–]\s*(versione|v)\s*v?\d[\d.a-z-]*$/i, "")
    .trim();
}

/** `version:` in testa al file, oppure `- Versione x.y.z` nel titolo. */
function versione(testo: string): string | null {
  const testa = testo.slice(0, 800);
  const esplicita = /^version:\s*([0-9][0-9.]*)/im.exec(testa);
  if (esplicita) return esplicita[1];
  const nelTitolo = /(?:versione|v)\s*([0-9]+(?:\.[0-9]+)+)/i.exec(testa);
  return nelTitolo ? nelTitolo[1] : null;
}

function gruppoDi(nome: string): Gruppo {
  if (/^ANALISI_/.test(nome)) return "analisi";
  if (/\.txt$/.test(nome)) return "prompt";
  return "codice";
}

const ordine: Record<Gruppo, number> = { codice: 0, prompt: 1, analisi: 2 };

export const sorgenti: Sorgente[] = Object.entries(grezzo)
  .map(([chiave, testo]) => {
    const nome = chiave.split("/").pop() ?? chiave;
    const corpo = testo.replace(/\r\n/g, "\n");
    return {
      nome,
      estensione: nome.includes(".") ? nome.split(".").pop()!.toLowerCase() : "",
      gruppo: gruppoDi(nome),
      versione: versione(corpo),
      descrizione: descrivi(nome, corpo),
      righe: corpo.endsWith("\n")
        ? corpo.split("\n").length - 1
        : corpo.split("\n").length,
      byte: new TextEncoder().encode(corpo).length,
      testo: corpo,
    };
  })
  .sort(
    (a, b) =>
      ordine[a.gruppo] - ordine[b.gruppo] ||
      a.nome.localeCompare(b.nome, "it", { numeric: true }),
  );

export const aggiornato = new Date();

export const totale = {
  file: sorgenti.length,
  righe: sorgenti.reduce((n, s) => n + s.righe, 0),
  byte: sorgenti.reduce((n, s) => n + s.byte, 0),
  moduli: sorgenti.filter((s) => s.gruppo === "codice").length,
};
