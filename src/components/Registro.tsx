import { useEffect, useState } from "react";
import { aggiornato, contenuti, voci, type Voce } from "../data/registro";
// Base incorporata: data/scaricati.json viaggia dentro il bundle.
import scaricatiBase from "../../data/scaricati.json";
import Carica from "./Carica";

const fmt = (b: number) =>
  b < 1024 ? `${b} B` : b < 1048576 ? `${(b / 1024).toFixed(1)} kB` : `${(b / 1048576).toFixed(2)} MB`;

const scaricabile = (v: Voce) => Boolean(contenuti[v.nome]);

const nomeFile = (v: Voce) => v.nome.replace(/^revisioni\//, "");

function testoDi(v: Voce): string {
  const url = contenuti[v.nome];
  if (!url) return "";
  try {
    // atob restituisce byte GREZZI (Latin-1): un "è" UTF-8 uscirebbe
    // come "Ã¨" negli appunti. Si decodifica in UTF-8, come fa già
    // il download via Uint8Array.
    const bin = atob(url.slice(url.indexOf(",") + 1));
    const arr = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i += 1) arr[i] = bin.charCodeAt(i);
    return new TextDecoder("utf-8").decode(arr);
  } catch {
    return "";
  }
}

/** Copia negli appunti: l'unica via che funziona anche dentro un riquadro bloccato. */
async function copia(v: Voce): Promise<boolean> {
  const testo = testoDi(v);
  if (!testo) return false;
  try {
    await navigator.clipboard.writeText(testo);
    return true;
  } catch {
    try {
      const ta = document.createElement("textarea");
      ta.value = testo;
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      const ok = document.execCommand("copy");
      ta.remove();
      return ok;
    } catch {
      return false;
    }
  }
}

/** Esito del salvataggio: serve a NON fallire in silenzio. */
type Esito = "salvato" | "scheda" | "annullato" | "errore";

/**
 * Salva il file. TRE percorsi in ordine, e l'esito torna sempre
 * indietro cosi' il messaggio puo' dire cosa e' successo:
 *   1. showSaveFilePicker -> finestra "Salva con nome" del sistema
 *   2. dentro un riquadro  -> scheda nuova col file (Ctrl+S)
 *   3. ancora + download   -> barra dei download del browser
 */
async function scarica(v: Voce): Promise<Esito> {
  const url = contenuti[v.nome];
  if (!url) return "errore";
  try {
    const meta = url.slice(0, url.indexOf(","));
    const mime = meta.slice(5, meta.indexOf(";")) || "text/plain";
    const bin = atob(url.slice(url.indexOf(",") + 1));
    const arr = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i += 1) arr[i] = bin.charCodeAt(i);
    const nome = nomeFile(v);

    // 1) finestra di salvataggio NATIVA: non puo' passare inosservata.
    //    Richiede un contesto sicuro (https o localhost).
    const w = window as unknown as {
      showSaveFilePicker?: (o: unknown) => Promise<{
        createWritable: () => Promise<{
          write: (d: Uint8Array) => Promise<void>;
          close: () => Promise<void>;
        }>;
      }>;
    };
    if (typeof w.showSaveFilePicker === "function") {
      try {
        const handle = await w.showSaveFilePicker({ suggestedName: nome });
        const ws = await handle.createWritable();
        await ws.write(arr);
        await ws.close();
        return "salvato";
      } catch (e) {
        // l'utente ha annullato il dialogo: fermi qui
        if (e instanceof DOMException && e.name === "AbortError") {
          return "annullato";
        }
        // qualsiasi altro problema: si prova il percorso successivo
      }
    }

    // 2) dentro un riquadro i browser bloccano in silenzio i download
    //    programmatici: scheda nuova col file, salva con Ctrl+S.
    if (typeof window !== "undefined" && window.self !== window.top) {
      return window.open(url, "_blank") ? "scheda" : "errore";
    }

    // 3) download da Blob: parte la barra dei download del browser.
    const href = URL.createObjectURL(
      new Blob([arr], { type: `${mime};charset=utf-8` }),
    );
    const a = document.createElement("a");
    a.href = href;
    a.download = nome;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.setTimeout(() => URL.revokeObjectURL(href), 60000);
    return "salvato";
  } catch {
    try {
      return window.open(url, "_blank") ? "scheda" : "errore";
    } catch {
      return "errore";
    }
  }
}

/** Cosa scrivere nel riquadro messaggi dopo un tentativo. */
function messaggioEsito(esito: Esito, nome: string): string {
  switch (esito) {
    case "salvato":
      return `✓ «${nome}» salvato. Se non vedi la barra dei download, guarda in fondo alla finestra del browser.`;
    case "scheda":
      return `«${nome}» si e' aperto in una scheda nuova: Ctrl+S per salvarlo, poi chiudi la scheda.`;
    case "annullato":
      return `Salvataggio annullato. Riprova, oppure tasto destro sul tasto -> «Salva collegamento con nome».`;
    default:
      return `Non sono riuscito a salvare «${nome}». Tasto destro sul tasto -> «Salva collegamento con nome», oppure il tasto «copia» qui accanto.`;
  }
}

export default function Registro() {
  // --- file che Emi ha GIA' scaricati ---
  // Il distintivo NUOVO deve dire cosa MANCA adesso: sparisce appena
  // il file viene preso (download o copia), e ritorna se poi lo
  // modifico di nuovo (lo sha cambia).
  // TRE memorie, in ordine: base incorporata -> browser -> server.
  // La base incorporata serve alla preview STATICA: senza server e con
  // un riquadro che blocca il localStorage, i distintivi NUOVO
  // tornerebbero tutti fuori a ogni refresh.
  const [scaricati, setScaricati] = useState<Record<string, string>>(() => {
    const base: Record<string, string> = { ...scaricatiBase };
    delete base._note;
    try {
      const locale = JSON.parse(
        localStorage.getItem("isola.scaricati") || "{}",
      ) as Record<string, string>;
      return { ...base, ...locale };
    } catch {
      /* localStorage non disponibile: vale la base incorporata */
      return base;
    }
  });
  // La memoria puo' contenere lo sha COMPLETO (64 hex, cosa scrive
  // segnaScaricato) oppure il prefisso di 16 hex (formato storico di
  // data/scaricati.json). Si accettano entrambi: altrimenti il
  // confronto e' sempre diverso e tutti i file "cambiato" escono NUOVO.
  const giaVisto = (f: Voce) => {
    const s = scaricati[f.nome];
    return s === f.sha || s === f.sha.slice(0, 16);
  };
  const nuovo = (f: Voce) => f.cambiato && !giaVisto(f);
  const segnaScaricato = (f: Voce) => {
    try {
      // forma funzionale: nel download di massa le chiamate si
      // sovrappongono e con lo stato "fermo" si perderebbero
      setScaricati((prev) => {
        const m = { ...prev, [f.nome]: f.sha };
        localStorage.setItem("isola.scaricati", JSON.stringify(m));
        return m;
      });
    } catch {
      /* localStorage non disponibile: la lista resta com'e' */
    }
    // memoria LATO SERVER: sopravvive a un riquadro che blocca il
    // localStorage e a un cambio di browser. Al refresh i distintivi
    // NON tornano fuori.
    fetch("/api/scaricati", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ nome: f.nome, sha: f.sha }),
    }).catch(() => {});
  };

  // all'avvio si fondono le due memorie: server (persistente) + browser.
  // Se la prima richiesta fallisce (server non ancora pronto) si riprova:
  // altrimenti i distintivi ricompaiono a ogni refresh.
  const [memoriaServer, setMemoriaServer] = useState(-1);
  useEffect(() => {
    let vivo = true;
    let tentativi = 0;
    const carica = () => {
      fetch("/api/scaricati")
        .then((r) => r.json())
        .then((dati: Record<string, string>) => {
          if (!vivo) return;
          if (dati && typeof dati === "object" && !Array.isArray(dati)) {
            setScaricati((prev) => ({ ...dati, ...prev }));
            setMemoriaServer(Object.keys(dati).length);
          } else if (tentativi < 4) {
            tentativi += 1;
            window.setTimeout(carica, 1500);
          } else {
            setMemoriaServer(-2); // raggiunto ma vuoto
          }
        })
        .catch(() => {
          if (!vivo) return;
          if (tentativi < 4) {
            tentativi += 1;
            window.setTimeout(carica, 1500);
          } else {
            setMemoriaServer(-3); // non raggiungibile
          }
        });
    };
    carica();
    return () => {
      vivo = false;
    };
  }, []);

  /** Scarica TUTTI i file nuovi, uno dopo l'altro (700 ms di scarto:
   *  i browser bloccano i download simultanei e chiedono il permesso
   *  al primo). Usa la rota /api/download; se la preview e' aperta in
   *  locale (nessuna rota) cade sul Blob, come il tasto singolo. */
  const scaricaTutti = () => {
    const lista = voci.filter(nuovo);
    if (lista.length === 0) {
      setMsg("Nessun file nuovo da scaricare.");
      return;
    }
    setMsg(
      `Scarico ${lista.length} file… se il browser chiede il permesso per più download, consentilo.`,
    );
    lista.forEach((f, i) => {
      window.setTimeout(() => {
        try {
          // rotta !== true: se la sonda non ha ancora risposto (null)
          // si preferisce il Blob, che funziona sempre dal bundle.
          if (rotta !== true) {
            void scarica(f);
          } else {
            const a = document.createElement("a");
            a.href = `/api/download?nome=${encodeURIComponent(f.nome)}`;
            a.download = nomeFile(f);
            document.body.appendChild(a);
            a.click();
            a.remove();
          }
        } catch {
          /* ogni file e' indipendente: uno non parte, partono gli altri */
        }
        segnaScaricato(f);
        if (i === lista.length - 1) {
          window.setTimeout(
            () => setMsg(`✓ ${lista.length} file scaricati — distintivi rimossi.`),
            900,
          );
        }
      }, i * 700);
    });
  };

  const aggiornamenti = voci.filter((v) => v.tipo === "aggiornamento");
  // In cima i file MODIFICATI rispetto a cio' che Emi ha consegnato:
  // sono quelli da riscaricare subito (etichetta NUOVO, in rosso).
  const modificati = voci.filter(nuovo);
  const ordinato: Voce[] = [...voci].sort((a, b) => {
    const na = nuovo(a) ? 1 : 0;
    const nb = nuovo(b) ? 1 : 0;
    if (na !== nb) return nb - na;
    if (a.tipo !== b.tipo) return a.tipo === "aggiornamento" ? -1 : 1;
    return 0;
  });
  const inIframe = typeof window !== "undefined" && window.self !== window.top;
  const [msg, setMsg] = useState<string | null>(null);
  const [copiato, setCopiato] = useState<string | null>(null);

  // Esiste la rota server /api/download? Se si' il download lo fa il
  // server (Content-Disposition: attachment) ed e' automatico. Se no
  // (preview aperta con vite in locale) si cade sul Blob, come prima.
  const [rotta, setRotta] = useState<boolean | null>(null);
  useEffect(() => {
    let vivo = true;
    // La sonda deve dire "la rota ESISTE e manda un allegato", non
    // "il server risponde 200": un SPA fallback risponde index.html a
    // ogni richiesta e la rota non c'e'. In quel caso (e col 404) rotta
    // resta false e il download cade sul Blob del bundle.
    const eAllegato = (r: Response) => {
      const dis = (r.headers.get("content-disposition") || "").toLowerCase();
      const tip = r.headers.get("content-type") || "";
      return dis.includes("attachment") || !/^text\/html/i.test(tip);
    };
    fetch("/api/download?nome=isola_llm.py", { method: "HEAD" })
      .then((r) => vivo && setRotta(r.ok && eAllegato(r)))
      .catch(() => vivo && setRotta(false));
    return () => {
      vivo = false;
    };
  }, []);

  const apriPiena = () => {
    const w = window.open(window.location.href, "_blank");
    if (!w) {
      setMsg("Popup bloccato: consenti i pop-up di questa pagina, oppure tasto destro sul tasto → «Apri in una nuova scheda».");
    }
  };

  const copiaFile = async (f: Voce) => {
    const ok = await copia(f);
    if (ok) {
      segnaScaricato(f);
      setCopiato(f.nome);
      setMsg(null);
      window.setTimeout(() => setCopiato(null), 2500);
    } else {
      setMsg("Copia bloccata dal browser: apri la pagina a tutta pagina e riprova.");
    }
  };

  // --- coda di eliminazione (il browser non può cancellare: prepara il comando) ---
  const [daEliminare, setDaEliminare] = useState<string[]>(() => {
    try {
      return JSON.parse(localStorage.getItem("isola.elimina") || "[]") as string[];
    } catch {
      return [];
    }
  });

  const segna = (nome: string) => {
    setDaEliminare((prev) => {
      const next = prev.includes(nome) ? prev.filter((x) => x !== nome) : [...prev, nome];
      try {
        localStorage.setItem("isola.elimina", JSON.stringify(next));
      } catch {
        /* niente */
      }
      return next;
    });
  };

  const copiaComandi = async () => {
    const testo = daEliminare.map((n) => `ELIMINA ${n}`).join("\n");
    try {
      await navigator.clipboard.writeText(testo);
      setMsg(`✓ ${daEliminare.length} comando/i copiati: incollali in chat e li eseguo`);
    } catch {
      setMsg("Copia bloccata: seleziona i nomi qui sotto e copiali a mano.");
    }
  };

  // --- rapporto di analisi per l'assistente ---
  const analizza = async () => {
    const righe = voci.map(
      (f, i) =>
        `${String(i + 1).padStart(2, "0")} ${f.nome} | v${f.versione ?? "—"} | ${f.righe ?? "?"} righe | ` +
        `${fmt(f.byte)} | sha ${f.sha.slice(0, 12)} | ${f.tipo}`,
    );
    const coda = daEliminare.length
      ? `\n\nDA ELIMINARE:\n${daEliminare.map((n) => `- ${n}`).join("\n")}`
      : "";
    const testo =
      `ANALIZZA REGISTRO ISOLA · ${voci.length} file · aggiornato ${aggiornato}\n` +
      `(ogni riga: nome | versione | righe | peso | sha | tipo)\n\n${righe.join("\n")}${coda}`;
    try {
      await navigator.clipboard.writeText(testo);
      setMsg(`✓ rapporto copiato (${voci.length} file): incollalo in chat per la verifica`);
    } catch {
      setMsg("Copia bloccata: apri la pagina a tutta pagina e riprova.");
    }
  };

  return (
    <div className="mx-auto w-full max-w-[56rem] px-6 pt-14 pb-24 sm:px-8">
      <header className="border-b border-[#EFE6D4]/15 pb-7">
        <p className="label text-[#B08A55]">Isola · registro file</p>
        <h1 className="mt-4 font-display text-[clamp(2.2rem,6.5vw,3.8rem)] leading-[0.92] font-black tracking-[-0.03em] text-[#EFE6D4]">
          Archivio dei file
          <span className="block font-normal italic text-[#B08A55]">nome, versione, download</span>
        </h1>
        <p className="mt-5 font-mono text-[0.78rem] text-[#EFE6D4]/55">
          {voci.length} file · versioni lette dai file · aggiornato{" "}
          {aggiornato.slice(0, 10).split("-").reverse().join("-")} · {aggiornamenti.length} aggiornamento
          {aggiornamenti.length === 1 ? "" : "i"} disponibili
        </p>

        {modificati.length > 0 && (
          <div className="mt-4 flex flex-wrap items-center gap-x-5 gap-y-3 border-l-2 border-[#C4562A] pl-4">
            <p className="max-w-[40rem] font-mono text-[0.82rem] leading-relaxed text-[#C4562A]">
              <strong className="font-semibold">DA SCARICARE:{" "}
              {modificati.length} file</strong> — sono quelli in cima con
              l'etichetta NUOVO. Gli altri {voci.length - modificati.length}{" "}
              sono già allineati: <strong className="font-semibold">non scaricarli</strong>.
              Dopo il download il distintivo sparisce.
            </p>
            <p className="font-mono text-[0.72rem] text-[#EFE6D4]/45">
              memoria server:{" "}
              {memoriaServer >= 0
                ? `${memoriaServer} file`
                : memoriaServer === -2
                  ? "raggiunto ma vuoto"
                  : memoriaServer === -3
                    ? "non raggiungibile"
                    : "…"}{" "}
              · browser: {Object.keys(scaricati).length} file
            </p>
            <button
              onClick={scaricaTutti}
              title="Scarica tutti i file con l'etichetta NUOVO, uno dopo l'altro"
              className="label shrink-0 border border-[#C4562A] px-3 py-2 text-[#C4562A] transition-colors duration-150 hover:bg-[#C4562A] hover:text-[#08171A]"
            >
              ↓ preleva tutti i file nuovi ({modificati.length})
            </button>
            <button
              onClick={() => {
                try {
                  const m = { ...scaricati };
                  for (const f of modificati) {
                    m[f.nome] = f.sha;
                    // anche sul server: al refresh non ricompaiono
                    fetch("/api/scaricati", {
                      method: "POST",
                      headers: { "Content-Type": "application/json" },
                      body: JSON.stringify({ nome: f.nome, sha: f.sha }),
                    }).catch(() => {});
                  }
                  localStorage.setItem("isola.scaricati", JSON.stringify(m));
                  setScaricati(m);
                  setMsg(
                    `✓ ${modificati.length} file segnati come già scaricati: non compariranno più finché non li modifico di nuovo`,
                  );
                } catch {
                  setMsg("localStorage non disponibile: i distintivi restano.");
                }
              }}
              title="Segna tutti questi file come già scaricati: l'etichetta NUOVO sparisce"
              className="label shrink-0 border border-[#EFE6D4]/30 px-3 py-2 text-[#EFE6D4]/70 transition-colors duration-150 hover:border-[#C4562A] hover:text-[#C4562A]"
            >
              ✓ ho già presi questi
            </button>
          </div>
        )}
      </header>

      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#EFE6D4]/12 py-4">
        <span className="label text-[#EFE6D4]/70">
          {daEliminare.length
            ? `${daEliminare.length} file segnati per l'eliminazione`
            : "nessun file segnato"}
        </span>
        <div className="flex flex-wrap gap-2">
          <button
            onClick={() => void analizza()}
            className="label border border-[#B08A55] px-4 py-2 text-[#B08A55] transition-colors duration-150 hover:bg-[#B08A55] hover:text-[#08171A]"
          >
            ◉ analizza elenco
          </button>
          {daEliminare.length > 0 && (
            <button
              onClick={() => void copiaComandi()}
              className="label border border-[#C4562A] px-4 py-2 text-[#C4562A] transition-colors duration-150 hover:bg-[#C4562A] hover:text-[#08171A]"
            >
              ✕ copia {daEliminare.length} {daEliminare.length === 1 ? "comando" : "comandi"}
            </button>
          )}
        </div>
      </div>

      {daEliminare.length > 0 && (
        <ul className="flex flex-wrap gap-2 pt-3">
          {daEliminare.map((n) => (
            <li
              key={n}
              className="flex items-center gap-2 border border-[#C4562A]/60 px-2.5 py-1 font-mono text-[0.74rem] text-[#C4562A]"
            >
              {n}
              <button
                onClick={() => segna(n)}
                aria-label={`Annulla ${n}`}
                className="text-[0.9rem] leading-none transition-opacity duration-150 hover:opacity-60"
              >
                ×
              </button>
            </li>
          ))}
        </ul>
      )}

      <Carica />

      <section className="pt-8">
        <ul className="border-t border-[#EFE6D4]/15">
          {modificati.length > 0 && (
            <li className="flex flex-wrap items-center gap-x-3 gap-y-1 border-b border-[#EFE6D4]/10 bg-[#C4562A]/[0.12] px-3 py-3">
              <span className="label text-[#C4562A]">
                ↓ da scaricare — {modificati.length} file
              </span>
              <span className="font-mono text-[0.74rem] text-[#EFE6D4]/60">
                hanno l'etichetta NUOVO · gli altri sotto sono già a posto
              </span>
            </li>
          )}
          {ordinato.map((f, i) => {
            const agg = f.tipo === "aggiornamento";
            const ok = scaricabile(f);
            return (
              <li
                key={f.nome}
                className="group flex flex-wrap items-center gap-3 border-b border-[#EFE6D4]/10 py-3 transition-colors duration-150 hover:bg-[#EFE6D4]/[0.04] sm:flex-nowrap sm:gap-4"
                title={`${f.data} · sha256 ${f.sha.slice(0, 16)}…`}
              >
                <span className="num w-7 shrink-0 font-mono text-[0.72rem] text-[#EFE6D4]/35">
                  {String(i + 1).padStart(2, "0")}
                </span>

                {/* su schermi stretti il nome va a capo sulla prima riga
                    (basis-full) e i pulsanti scendono sotto: mai un nome
                    di file ridotto a 30px. Da sm in su, riga singola. */}
                <span className="min-w-0 grow shrink basis-[calc(100%_-_2.5rem)] truncate font-mono text-[0.86rem] text-[#EFE6D4] sm:basis-auto">
                  {nomeFile(f)}
                </span>

                {(agg || nuovo(f)) && (
                  <span className="label shrink-0 border border-[#C4562A] px-1.5 py-0.5 text-[#C4562A]">
                    nuovo
                  </span>
                )}

                <span
                  className={`num shrink-0 font-mono text-[0.8rem] ${
                    f.versione ? (agg ? "text-[#C4562A]" : "text-[#B08A55]") : "text-[#EFE6D4]/30"
                  }`}
                >
                  {f.versione ? `v ${f.versione}` : "—"}
                </span>

                <span className="num hidden w-16 shrink-0 text-right font-mono text-[0.74rem] text-[#EFE6D4]/40 sm:inline">
                  {fmt(f.byte)}
                </span>

                <span className="flex shrink-0 items-center gap-1.5">
                  <a
                    /* "Apri in un'altra scheda" non passa da onClick:
                       l'href deve essere giusto DA SOLO. Senza la rota
                       (preview statica) si punta al data-URL nel bundle,
                       che esiste sempre — mai piu' "Not found". */
                    href={
                      !ok
                        ? undefined
                        : rotta === true
                          ? `/api/download?nome=${encodeURIComponent(f.nome)}`
                          : contenuti[f.nome]
                    }
                    target={inIframe ? "_blank" : undefined}
                    rel={inIframe ? "noopener" : undefined}
                    download={ok ? nomeFile(f) : undefined}
                    onClick={(e) => {
                      if (!ok) {
                        e.preventDefault();
                        return;
                      }
                      setMsg(null);
                      segnaScaricato(f);
                      // rota server assente (preview aperta con vite in
                      // locale): niente server, si scarica dal bundle
                      // rota assente (o sonda ancora in corso): niente
                      // navigazione su /api/download, si scarica dal
                      // bundle. Così non si finisce su una 404.
                      if (rotta !== true) {
                        e.preventDefault();
                        // l'esito va SEMPRE scritto: se il salvataggio
                        // non parte, il messaggio dice perche' e come
                        void scarica(f).then((esito) =>
                          setMsg(messaggioEsito(esito, nomeFile(f))),
                        );
                        return;
                      }
                      if (inIframe) {
                        setMsg(
                          `«${nomeFile(f)}»: si apre una scheda nuova e il download parte da solo. Se il browser lo blocca, usa «copia» qui accanto.`,
                        );
                      }
                    }}
                    aria-disabled={!ok}
                    title={ok ? "scarica il file" : "contenuto non disponibile"}
                    className={`label inline-block border px-3 py-2 transition-colors duration-150 sm:px-4 ${
                      ok
                        ? "border-[#B08A55]/70 text-[#B08A55] hover:bg-[#B08A55] hover:text-[#08171A]"
                        : "cursor-not-allowed border-[#EFE6D4]/20 text-[#EFE6D4]/25"
                    }`}
                  >
                    {ok ? "↓ Preleva" : "non disponibile"}
                  </a>
                  {ok && (
                    <button
                      onClick={() => void copiaFile(f)}
                      title="Copia il contenuto negli appunti: incollalo in un editor e salva il file"
                      className="label hidden border border-[#EFE6D4]/25 px-2.5 py-2 text-[#EFE6D4]/60 transition-colors duration-150 hover:border-[#B08A55] hover:text-[#B08A55] sm:inline"
                    >
                      {copiato === f.nome ? "✓" : "copia"}
                    </button>
                  )}
                  <button
                    onClick={() => segna(f.nome)}
                    title={
                      daEliminare.includes(f.nome)
                        ? "Toglie dalla coda di eliminazione"
                        : "Segna per l'eliminazione: il comando va confermato in chat"
                    }
                    className={`label border px-2.5 py-2 transition-colors duration-150 ${
                      daEliminare.includes(f.nome)
                        ? "border-[#C4562A] bg-[#C4562A] text-[#08171A]"
                        : "border-[#EFE6D4]/25 text-[#EFE6D4]/60 hover:border-[#C4562A] hover:text-[#C4562A]"
                    }`}
                  >
                    ✕
                  </button>
                </span>
              </li>
            );
          })}
          {modificati.length < voci.length && (
            <li className="border-t border-[#EFE6D4]/15 px-3 py-3 text-center font-mono text-[0.76rem] text-[#EFE6D4]/45">
              — {voci.length - modificati.length} file già allineati: nessun
              download —
            </li>
          )}
        </ul>

        {(inIframe || msg) && (
          <div className="mt-5 border-l-2 border-[#B08A55] pl-4">
            {inIframe && (
              <div className="mt-4 border border-[#B08A55]/60 bg-[#B08A55]/10 px-4 py-3">
                <p className="max-w-[48rem] text-[0.86rem] leading-relaxed text-[#EFE6D4]/85">
                  Sei dentro un riquadro: alcuni browser bloccano qui i download, senza dire nulla. Due vie:
                  apri la pagina a tutta pagina e «Preleva» funziona, oppure usa <span className="font-mono">copia</span> e
                  incolli il contenuto in un editor (nome del file indicato sulla riga).
                </p>
                <button
                  onClick={apriPiena}
                  className="label mt-3 border border-[#B08A55] px-4 py-2 text-[#B08A55] transition-colors duration-150 hover:bg-[#B08A55] hover:text-[#08171A]"
                >
                  ↗ apri a tutta pagina
                </button>
              </div>
            )}
            {msg && (
              <p className={`${inIframe ? "mt-3" : ""} font-mono text-[0.78rem] leading-relaxed text-[#C4562A]`}>
                {msg}
              </p>
            )}
          </div>
        )}

        <p className="mt-6 max-w-[46rem] text-[0.86rem] leading-relaxed text-[#EFE6D4]/45">
          I contenuti sono dentro la pagina: il download funziona anche se i file non vengono serviti accanto
          all'HTML. Tasto destro sul tasto → «Salva collegamento con nome» se il clic non risponde. Le versioni
          sono lette dal testo di ciascun file. Nessun testo dei file viene mostrato a schermo.
        </p>
      </section>
    </div>
  );
}
