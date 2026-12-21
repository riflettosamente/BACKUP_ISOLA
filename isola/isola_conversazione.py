"""
isola_conversazione.py — Motore conversazionale di Isola CustomTkinter
version: 0.6.2

0.6.2 — DISTINZIONE TRA NARRAZIONE ED ESECUZIONE FISICA
  Quando avvia_azione_fisica è registrato, il system prompt esplicita
  che una richiesta fisica accettata deve passare dal tool: la narrazione
  non sostituisce la decisione operativa e non può anticiparne l'esito.

0.6.1 — CONTESTO OPERATIVO PIÙ AMPIO NEI TURNI INTERNI
  I turni solo_isola possono ricevere fino a 6000 caratteri di
  contesto_decisione, così non vengono troncate le istruzioni e i fatti
  di iniziativa H24, percezione e rivalutazione progressiva. I turni
  rivolti a Emi mantengono il limite precedente di 1600 caratteri.

0.6.0 — TURNI INTERNI SENZA SCRITTURA IN CRONOLOGIA
  rispondi(..., salva_risposta=False) permette al Controllore di
  avviare un turno cognitivo interno senza salvare la risposta generata
  come battuta di Isola né rigenerare la proiezione. Il parametro
  strumenti_consentiti limita quel turno al solo tool previsto. I default
  restano invariati: la chat normale continua a salvare e usare tutti i tool.

0.5.1 — SEPARAZIONE: archivio azioni FUORI dalla cronologia (16-12-2026)
  storia() esclude origine="azione" PRIMA di applicare max_storia.
  Le battute di Emi e Isola si recuperano come prima.
  INVARIAIT: isola.db intatto (nessuna migrazione, nessuna cancellazione),
  registro_azioni() e il suo contesto nel system prompt,
  contesto_assenza (passo 5), TAB Azioni, motore azioni, sospensione/
  ripresa H24, Pensieri, passo 6.
  Nota: revoca la scelta R-D1 ("niente filtri su origine=azione") che
  avevo proposto e voi avevate approvato al passo 5.

0.5.0 — CONTESTO DELL'ASSENZA (H24 Fase 2, passo 5)
  - rispondi() e system_prompt() accettano il parametro facoltativo
    contesto_assenza, un BLOCCO DI CONTESTO costruito dal Controllore.
    Default "": senza contesto il turno e' IDENTICO a prima.
  - Il blocco entra nel system prompt accanto al registro delle azioni e
    dice al modello che e' informazione interna, che puoi raccontarne
    qualcosa SE e quando vuoi, e che non deve citare ID, stati tecnici,
    numeri di passo, log o rapporti ne' inventare.
  - NON si tocca storia() e NON si filtra origine="azione" dalla
    cronologia generale (decisione R-D1): il contesto e' un invio
    aggiuntivo, non una cronologia parallela.

0.4.9 — REGISTRO AZIONI: CONTESTO, NON CHAT (docs/VERIFICA.md)
  Aggiunta una regola esplicita nel blocco del registro: e' contesto
  operativo interno, non e' un messaggio di Isola e non va mai
  riprodotto o citato in chat. Il registro continua a servire alla
  regola anti-illusionismo (nessuna azione dichiarata senza episodio
  COMPLETATO). Prompt esterni in prompts/ NON toccati.

Gestisce il turno di chat: prompt DNA + storia da SQLite + chiamata a
Gemma + salvataggio del turno in SQLite.

DIPENDENZE (architettura v1.6.0, fase 0 del grafo):
    isola_llm.py      TUTTE le richieste a Gemma. Nessuna chiamata
                      diretta a LM Studio da qui.
    isola_memoria.py  fonte autorevole della cronologia (SQLite).

CARICAMENTO DEI PROMPT — soluzione B (decisione O1):
    loader INDIPENDENTE, senza filtri di prefisso ne' di nome.
    Carica TUTTI i file .txt di prompts/ (oggi 6, domani N).
    Non usa DNA_PROMPT_PREFIXES: quel filtro resta nel motore
    cognitivo originale (file vietato) e verra' aggirato in fase 4
    con l'override di load_dna().
    I prompt originali di systemprompt/ NON vengono letti, copiati
    ne' modificati: prompts/ e' gia' stato preparato a mano.

PROIEZIONE DELLA CRONOLOGIA — DISATTIVATA DI DEFAULT (O3):
    isola_conversazione.txt e' ancora scritto da OWUI Function.
    Questo modulo NON lo tocca finche' la proiezione non viene
    attivata esplicitamente con attiva_proiezione(), da chiamare
    SOLO dopo una migrazione controllata.
    Nessuna scrittura automatica del .txt.

PERCORSI
    prompts   F:\\OPEN WebUI\\data\\uploads\\prompts
    database  F:\\OPEN WebUI\\data\\uploads\\memoria\\isola.db

FASE 3 del progetto Isola CustomTkinter.
Vedere ANALISI_riutilizzo_cervello.txt v1.6.0, sez. 14 (fase 3).
"""

from __future__ import annotations

import json
import logging
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Optional

from isola_llm import IsolaLLM, PRIORITA_CHAT
from isola_memoria import DEFAULT_UPLOADS, Memoria

# Massimo numero di chiamate a strumenti dentro un singolo turno.
# Serve a impedire un loop infinito se il modello continua a chiamare
# strumenti invece di rispondere.
MAX_GIRI_STRUMENTI = 4

LOGGER = logging.getLogger("isola.conversazione")

# --- AUDIT DEGLI STRUMENTI (isola_tool_audit.jsonl) ---
# Chiavi mai registrate: contenuti, credenziali, immagini grezze.
_AUDIT_SENSIBILI = ("key", "token", "password", "secret", "authorization",
                    "base64", "content", "prompt", "system")
_AUDIT_LUNGO = 120       # massimo caratteri per un argomento testuale
_AUDIT_FILE = "isola_tool_audit.jsonl"


def _argomenti_sicuri(argomenti: Any) -> dict:
    """Argomenti della chiamata, senza dati sensibili e senza corpi lunghi.

    Servono per DIPINGERE l'esecuzione (quale strumento, con che parametri),
    non per conservare il contenuto: i valori lunghi vengono troncati e le
    chiavi sensibili omesse.
    """
    if not isinstance(argomenti, dict):
        return {}
    fuori: dict[str, Any] = {}
    for chiave, valore in argomenti.items():
        nome = str(chiave)
        if any(t in nome.casefold() for t in _AUDIT_SENSIBILI):
            fuori[nome] = "<omesso>"
            continue
        if isinstance(valore, (int, float, bool)) or valore is None:
            fuori[nome] = valore
        elif isinstance(valore, str):
            fuori[nome] = (valore if len(valore) <= _AUDIT_LUNGO
                           else valore[:_AUDIT_LUNGO] + "…")
        elif isinstance(valore, (list, tuple)):
            fuori[nome] = f"[{len(valore)} elementi]"
        elif isinstance(valore, dict):
            chiavi = ", ".join(str(k) for k in list(valore)[:6])
            fuori[nome] = "{" + chiavi + ("…}" if len(valore) > 6 else "}")
        else:
            fuori[nome] = type(valore).__name__
    return fuori

# ------------------------------------------------------------------
# Prompts
# ------------------------------------------------------------------
DEFAULT_PROMPTS_DIR = DEFAULT_UPLOADS / "prompts"

# Stesso separatore del filter di OWUI (separator_template vuoto):
# il system prompt risulta identico a quello che OWUI iniettava.
SEPARATORE_PROMPT = "\n\n---\n\n"

# ------------------------------------------------------------------
# Parametri di campionamento. Specchio di
# 01_owui_prompt_identita_e_voce.txt ("Parametri di Calcolo"):
#   Temperature 0.80 (equilibrio) / 0.1 (precisione assoluta)
#   Top-K 40 · Top-P 0.92 · Min-P 0.08
# Qui si usa 0.80: e' il valore di chat, non quello dell'interprete.
# ------------------------------------------------------------------
TEMPERATURA_CHAT = 0.80
TOP_K = 40
TOP_P = 0.92
MIN_P = 0.08
MAX_TOKENS = 1024

# Quante battute precedenti tornano al modello.
DEFAULT_STORIA = 20


def _ruolo_per_llm(ruolo: str) -> str:
    """Memoria -> ruolo OpenAI-compatible."""
    if ruolo == "emi":
        return "user"
    if ruolo == "isola":
        return "assistant"
    if ruolo == "system":
        return "system"
    return "user"


def carica_prompt_da(cartella: Path | str) -> dict:
    """Legge TUTTI i .txt di `cartella`. NESSUN filtro di prefisso
    o di nome (decisione O1).

    E' l'unica definizione di "tutti i file .txt" del progetto:
    la usano sia isola_conversazione (chat) sia isola_cognizione
    (DNA del motore, load_dna), cosi' i due motori caricano lo
    STESSO insieme di prompt senza duplicare la logica.

    Ritorna {"testo", "file", "errore"}.
    """
    cartella = Path(cartella)
    esito: dict[str, Any] = {"testo": "", "file": [], "errore": ""}

    if not cartella.exists() or not cartella.is_dir():
        esito["errore"] = f"cartella assente: {cartella}"
        return esito

    # TUTTI i .txt, ordinati per nome. Nessun filtro per prefisso.
    file = sorted(
        (p for p in cartella.iterdir()
         if p.is_file() and p.suffix.lower() == ".txt"),
        key=lambda p: p.name.lower(),
    )
    if not file:
        esito["errore"] = f"nessun file .txt in {cartella}"
        return esito

    pezzi: list[str] = []
    for percorso in file:
        try:
            testo = percorso.read_text(encoding="utf-8").strip()
        except UnicodeDecodeError:
            # stesso fallback del filter di OWUI
            testo = percorso.read_text(
                encoding="cp1252", errors="replace"
            ).strip()
        except OSError as errore:
            LOGGER.warning("Prompt illeggibile %s: %s", percorso.name, errore)
            continue
        if not testo:
            continue
        if not pezzi:
            pezzi.append(testo)
        else:
            pezzi.append(SEPARATORE_PROMPT + testo)
        esito["file"].append(percorso.name)

    if not pezzi:
        esito["errore"] = f"tutti i .txt di {cartella} sono vuoti"
        return esito

    esito["testo"] = "".join(pezzi)
    return esito


class Conversazione:
    """Turno di chat. Nessuna scrittura automatica del .txt."""

    def __init__(
        self,
        uploads_dir: Path | str = DEFAULT_UPLOADS,
        prompts_dir: Optional[Path | str] = None,
        llm: Optional[IsolaLLM] = None,
        memoria: Optional[Memoria] = None,
        max_storia: int = DEFAULT_STORIA,
        proiezione_attiva: bool = False,
    ) -> None:
        self.uploads = Path(uploads_dir)
        self.prompts_dir = Path(prompts_dir) if prompts_dir else (
            self.uploads / "prompts"
        )
        # Dipendenze: se non date, vengono create (comodo per i test
        # e per la shell, che puo' comunque passarle esplicite).
        self.llm = llm if llm is not None else IsolaLLM()
        self.memoria = memoria if memoria is not None else Memoria(
            uploads_dir=self.uploads
        )
        self.max_storia = int(max_storia)

        # O3: disattivata di default. OWUI Function scrive ancora il file.
        self._proiezione_attiva = bool(proiezione_attiva)

        # Registro degli strumenti esposti al modello. VUOTO di default:
        # finche' nessuno registra uno strumento, il payload non contiene
        # "tools" e il turno resta identico a prima (nessuna regressione).
        self.strumenti: dict[str, dict] = {}

        # Il Controllore collega qui una vista verificabile del motore
        # azioni. La chat non deve dedurre l'esecuzione dal solo dialogo.
        self.fonte_azioni: Optional[Callable[[], str]] = None

        self._prompt_cache: Optional[dict] = None

    # ---------------- lifecycle ----------------
    def apri(self) -> "Conversazione":
        self.memoria.apri()
        return self

    def chiudi(self) -> None:
        self.memoria.chiudi()

    def __enter__(self) -> "Conversazione":
        return self.apri()

    def __exit__(self, *exc: Any) -> None:
        self.chiudi()

    # ------------------------------------------------------------------
    # Loader dei prompt — SOLUZIONE B: nessun filtro
    # ------------------------------------------------------------------
    def carica_prompt(self, forza: bool = False) -> dict:
        """Legge TUTTI i .txt di prompts/. Nessun prefisso, nessun nome.

        Delegato a carica_prompt_da(): e' lo stesso caricatore che
        usa isola_cognizione.load_dna(), cosi' chat e motore
        cognitivo caricano lo STESSO insieme di prompt.
        """
        if self._prompt_cache is None or forza:
            self._prompt_cache = carica_prompt_da(self.prompts_dir)
        return self._prompt_cache

    def system_prompt(self, contesto_assenza: str = "") -> str:
        """System prompt + posizione di Isola + presenza locale verificata.

        La posizione di Emi resta nascosta quando le stanze sono diverse
        o una delle due e' ignota. Se il gate conferma la stessa stanza,
        Gemma riceve il fatto operativo che Emi e Isola sono insieme:
        non e' una deduzione dalla cronologia, ma un dato verificato
        dal file di stato in questo turno.

        isola_stato_corporeo.txt e' il file di verita': senza dati
        verificabili non si inventa alcuna posizione.
        """
        base = str(self.carica_prompt().get("testo") or "")
        # La disponibilità del tool non basta: il modello deve distinguere
        # esplicitamente la scelta di agire dalla semplice narrazione.
        # La decisione resta di Isola; il tool è il ponte verso il corpo.
        if "avvia_azione_fisica" in self.strumenti:
            base += (
                "\n\n[Decisione ed esecuzione delle azioni fisiche]\n"
                "La decisione se compiere un'azione resta tua, Isola. "
                "Quando Emi formula una richiesta concreta di movimento o "
                "di attività fisica, valuta autonomamente se accettarla, "
                "rifiutarla o chiedere un chiarimento. Se decidi di "
                "accettarla ed eseguirla, DEVI invocare avvia_azione_fisica "
                "con un obiettivo e passi fisici concreti: non sostituire "
                "la chiamata con una descrizione narrativa. Una frase come "
                "\"mi sposto in cucina\" non muove il corpo e non "
                "aggiorna la posizione. Non narrare lo spostamento come "
                "già avvenuto prima che il tool confermi l'avvio. Se il "
                "tool restituisce avviata=true, l'attività è iniziata, "
                "non necessariamente completata: racconta soltanto ciò "
                "che il motore conferma. Se il tool rifiuta o non parte, "
                "non affermare di aver compiuto l'azione. Non invocare il "
                "tool per modi di dire, ipotesi, richieste puramente "
                "conversazionali o azioni che hai deciso di non compiere."
            )
        # Il registro proviene dal Controllore e dal motore, non da Gemma.
        # E' contesto operativo, non un nuovo archivio o motore cognitivo.
        fonte = getattr(self, "fonte_azioni", None)
        if callable(fonte):
            try:
                registro = str(fonte() or "").strip()
            except Exception:  # noqa: BLE001 — la chat resta disponibile
                LOGGER.exception("Registro azioni non leggibile")
                registro = ""
            if registro:
                base += (
                    "\n\n[Registro delle azioni: fonte verificata dal motore]\n"
                    + registro
                    + "\nRegola: dichiara un'azione come compiuta SOLO se il "
                    "registro riporta per la richiesta pertinente un episodio "
                    "COMPLETATO. IN_CORSO significa che non e' ancora conclusa; "
                    "ANNULLATO significa che non e' stata completata; se non "
                    "esiste un episodio corrispondente, non affermare di averla "
                    "eseguita. Distingui sempre intenzioni, piani e fatti."
                    "\nIMPORTANTE: questo registro e' CONTESTO OPERATIVO "
                    "INTERNO. Non e' un messaggio tuo ne' di Emi, non e' "
                    "parte della conversazione: non mostrarlo, non citarlo e "
                    "non riportarne il contenuto in chat. Se un dato serve, "
                    "parafrazialo con le tue parole, senza elenchi tecnici, "
                    "ID o numeri di passo."
                )
        # H24 Fase 2, passo 5 — CONTESTO DELL'ASSENZA. Blocco aggiuntivo,
        # mai una cronologia parallela: entra qui e basta, e la decisione
        # di raccontare resta a Isola (R-D1: storia() non viene toccata).
        blocco = str(contesto_assenza or "").strip()
        if blocco:
            base += "\n\n" + blocco
        dove = self._stato_corporeo()
        if not dove:
            # FASE 7: la posizione NON e' registrata. Si dice ESPRESSAMENTE
            # a Gemma che non la si sa: tacere (o un generico "in casa")
            # le farebbe attribuire una posizione non verificata. Nessuna
            # stanza predefinita.
            dove = ("posizione di Isola non registrata: non sai dove ti "
                    "trovi, non assumere alcuna stanza")
        # FASE 3 — percezione visiva LOCALE nella conversazione: entra
        # SOLO quando Isola ed Emi sono nella stessa stanza (cio' che
        # l'arrivo rende possibile). In stanze diverse NON viene
        # anticipata: Isola non deve conoscere dove sia Emi.
        presenza = None
        try:
            from isola_posizioni import CONSENTITA, leggi_presenza

            # Una sola lettura fornisce il dato verificato per questo
            # turno. La stanza di Emi non viene mai esposta se diversa.
            presenza = leggi_presenza(self.uploads)
            vista = (
                "Percezione visiva: Emi e' in questa stanza."
                if presenza.stato == CONSENTITA else ""
            )
        except Exception:  # noqa: BLE001 — la chat resta disponibile
            vista = ""

        contesto_presenza = ""
        if presenza is not None and presenza.stato == CONSENTITA:
            stanza = str(presenza.isola or "questa stanza").strip()
            contesto_presenza = (
                "\n\n[Presenza verificata dal sistema in questo turno]\n"
                f"Emi e Isola sono nella stessa stanza: {stanza}. "
                "La presenza fisica di Emi qui e' verificata dal sistema. "
                "Considera questo dato come lo stato attuale, prioritario "
                "rispetto a eventuali frasi precedenti della cronologia. "
                "Non affermare che Emi e Isola siano in stanze diverse "
                "finche' questo dato resta valido."
            )

        if vista:
            return (
                f"{base}\n\n[Dove sei]: {dove}"
                f"{contesto_presenza}\n\n[Percezione]: {vista}"
            )
        return f"{base}\n\n[Dove sei]: {dove}{contesto_presenza}"

    def _stato_corporeo(self) -> str:
        """La posizione DI ISOLA e il SUO stato, dal file di verita'.

        FASE 2 — principio epistemico: a Gemma NON arriva la posizione
        di Emi. Il sistema la conosce (la usa il gate di presenza), ma
        Isola deve averla acquisita per percezione/esperienza/memoria:
        quello e' compito della FASE 3. Finche' allora resta fuori.

        File assente o senza la frase di Isola -> "": non si inventa.
        """
        try:
            testo = (self.uploads / "isola_stato_corporeo.txt").read_text(
                encoding="utf-8", errors="replace")
        except OSError:
            return ""
        isola = re.search(r"Isola si trova in ([^.]+)\.", testo)
        if not isola:
            return ""
        etichetta = isola.group(1).strip()
        # FASE 7b: validazione contro le 8 stanze reali. Import LOCALE
        # per evitare il ciclo con isola_cognitive_engine (che importa
        # da questo modulo a livello di modulo). Se la validazione non
        # e' possibile si preferisce lo stato ignoto a un nome non
        # verificato: il chiamante lo sostituisce con
        # "posizione di Isola non registrata".
        try:
            from isola_cognitive_engine import HOUSE_ROOM_NAMES
            valide = {v.strip().lower() for v in HOUSE_ROOM_NAMES.values()}
        except Exception:  # noqa: BLE001
            valide = None
        if valide is None or etichetta.lower() not in valide:
            return ""
        parti = [f"Isola si trova in {etichetta}."]
        # il SUO stato fisico, se registrato — mai quello di Emi
        stato = re.search(r"(Non sta compiendo[^.]*\.)", testo)
        if stato:
            parti.append(stato.group(1).strip())
        return " ".join(parti)

    # ------------------------------------------------------------------
    # STRUMENTI — il ciclo di function calling
    # ------------------------------------------------------------------
    def registra_strumento(
        self,
        nome: str,
        descrizione: str,
        parametri: dict,
        handler: Callable[..., Any],
    ) -> None:
        """Espone uno strumento al modello.

        parametri: le "properties" dello schema JSON (il tipo e' sempre
                   object, lo costruiamo noi).
        handler:   callable(**argomenti) -> str. Puo' essere anche
                   async: viene eseguito con asyncio.run.
        """
        self.strumenti[nome] = {
            "schema": {
                "type": "function",
                "function": {
                    "name": nome,
                    "description": descrizione,
                    "parameters": {
                        "type": "object",
                        "properties": parametri or {},
                    },
                },
            },
            "handler": handler,
        }

    def _elenco_strumenti(self) -> Optional[list]:
        """Il campo "tools" del payload, o None se non ce ne sono."""
        if not self.strumenti:
            return None
        return [s["schema"] for s in self.strumenti.values()]

    def esegui_strumento(self, nome: str, argomenti: dict) -> str:
        """Chiama uno strumento e ritorna SEMPRE una stringa.

        Il protocollo tool-calling vuole che il risultato sia testo:
        un errore diventa una stringa di errore, mai un'eccezione,
        cosi' il turno continua invece di morire.

        AUDIT: qui si registra ogni esecuzione EFFETTIVA in
        isola_tool_audit.jsonl (data, strumento, argomenti senza dati
        sensibili, esito, durata). Si registrano anche gli strumenti
        non registrati (esito MISSING), distinti dalle esecuzioni
        fallite (ERROR): il registro documenta cio' che e' stato
        davvero eseguito, non cio' che Isola ha dichiarato.
        Il comportamento di ritorno NON cambia.
        """
        inizio = time.perf_counter()
        voce = self.strumenti.get(nome)
        if voce is None:
            # strumento inesistente o non disponibile: DISTINTO da un
            #'esecuzione fallita (non e' mai partito)
            self._registra_audit(nome, argomenti, "MISSING",
                                 "strumento non registrato", inizio)
            return json.dumps({"errore": f"strumento sconosciuto: {nome}"})
        try:
            handler = voce["handler"]
            risultato = handler(**(argomenti or {}))
            if hasattr(risultato, "__await__"):
                # handler async: il turno e' sincrono, lo eseguiamo qui
                import asyncio

                risultato = asyncio.run(risultato)
            if not isinstance(risultato, str):
                risultato = json.dumps(risultato, ensure_ascii=False)
            self._registra_audit(nome, argomenti, "SUCCESS", "", inizio)
            return risultato
        except Exception as errore:  # noqa: BLE001 — mai far morire il turno
            LOGGER.exception("Strumento %s fallito", nome)
            self._registra_audit(nome, argomenti, "ERROR",
                                 f"{type(errore).__name__}: {errore}", inizio)
            return json.dumps({"errore": f"{type(errore).__name__}: {errore}"})

    def _registra_audit(self, nome: str, argomenti: Any, esito: str,
                        dettaglio: str, inizio: float) -> None:
        """Riga in isola_tool_audit.jsonl. Mai bloccante.

        esito: SUCCESS (eseguito) | ERROR (eseguito e fallito) |
               MISSING (strumento non registrato: non e' mai partito)
        ms: durata dell'esecuzione, in millisecondi.
        """
        try:
            riga = {
                "ts": datetime.now().isoformat(timespec="seconds"),
                "strumento": str(nome or ""),
                "argomenti": _argomenti_sicuri(argomenti),
                "esito": str(esito),
                "ms": int((time.perf_counter() - inizio) * 1000),
                "dettaglio": str(dettaglio or "")[:200],
            }
            percorso = Path(self.uploads) / _AUDIT_FILE
            percorso.parent.mkdir(parents=True, exist_ok=True)
            with open(percorso, "a", encoding="utf-8") as handle:
                handle.write(json.dumps(riga, ensure_ascii=False) + "\n")
        except Exception:  # noqa: BLE001 — l'audit non interrompe il turno
            LOGGER.debug("audit strumenti non scritto", exc_info=True)

    # ------------------------------------------------------------------
    # Storia da SQLite (fonte autorevole)
    # ------------------------------------------------------------------
    def storia(self, limite: Optional[int] = None) -> list[dict]:
        """Ultime battute in formato OpenAI-compatible."""
        n = self.max_storia if limite is None else int(limite)
        record = self.memoria.messaggi()
        # SEPARAZIONE archivio azioni / cronologia conversazionale
        # (decisione di Emi, 16-12-2026): i resoconti (origine="azione")
        # NON sono battute. Escono PRIMA di max_storia, altrimenti
        # occuperebbero il posto di vere battute e Gemma le rileggerebbe
        # come parole sue. Restano INTEGRI in isola.db e arrivano a lui
        # solo tramite registro_azioni() (system prompt) e
        # contesto_assenza() (passo 5).
        # 0.5.2 — le decisioni AFK ("decisione_afk") non sono battute:
        # restano FUORI dalla cronologia ordinaria della chat.
        record = [r for r in record
                  if str(r.get("origine") or "") != "azione"
                  and str(r.get("origine") or "") != "decisione_afk"]
        if n > 0:
            record = record[-n:]
        return [
            {"role": _ruolo_per_llm(r["ruolo"]), "content": r["testo"]}
            for r in record
            if r["ruolo"] in ("emi", "isola")
        ]

    # ------------------------------------------------------------------
    # Turno di chat
    # ------------------------------------------------------------------
    def rispondi(
        self,
        testo_utente: str,
        cancel_check: Optional[Callable[[], bool]] = None,
        data: Optional[str] = None,
        origine: str = "chat",
        contesto_decisione: str = "",
        solo_isola: bool = False,
        contesto_assenza: str = "",
        salva_risposta: bool = True,
        strumenti_consentiti: Optional[list[str]] = None,
    ) -> dict[str, Any]:
        """Un turno completo: salva il messaggio di Emi, chiede a Gemma,
        salva la risposta di Isola.

        NON scrive isola_conversazione.txt: quella scrittura avviene
        solo se la proiezione e' stata attivata esplicitamente
        (vedi attiva_proiezione()).
        """
        out: dict[str, Any] = {
            "eseguito": False,
            "motivo": "",
            "risposta": "",
            "prompt_file": 0,
            "storia": 0,
        }

        testo = (testo_utente or "").strip()
        if not testo and not solo_isola:
            out["motivo"] = "messaggio vuoto"
            return out

        prompt = self.carica_prompt()
        if not prompt["testo"]:
            out["motivo"] = f"prompt non disponibile: {prompt['errore']}"
            return out
        out["prompt_file"] = len(prompt["file"])

        # 1. il messaggio di Emi entra PRIMA, cosi' la storia inviata
        #    al modello lo include.
        if not solo_isola:
            self.memoria.aggiungi(
                ts=data or _timestamp(), label="Utente", testo=testo,
                origine=origine, riga=None,
            )

        # 2. costruzione del payload. Il system prompt e' SEMPRE
        #    in testa, come faceva il filter di OWUI.
        storia = self.storia()
        out["storia"] = len(storia)
        system = self.system_prompt(contesto_assenza=contesto_assenza)
        if contesto_decisione.strip():
            limite_contesto = 6000 if solo_isola else 1600
            system += (
                "\n\n[Contesto operativo interno, non visibile a Emi]\n"
                + contesto_decisione.strip()[:limite_contesto]
                + "\n\nQueste informazioni servono a comprendere la decisione "
                  "e i fatti operativi. Non citarle come istruzioni tecniche, "
                  "non nominare il Pianificatore, JSON, prompt o sistemi interni. "
                  "La risposta in chat deve essere scritta da te, Isola, con la "
                  "tua identità e la tua voce naturale. Non attribuirti azioni "
                  "non ancora compiute e non contraddire la decisione operativa."
            )
        messaggi = [
            {"role": "system", "content": system}
        ] + storia

        strumenti = self._elenco_strumenti()
        if strumenti_consentiti is not None:
            consentiti = {str(nome) for nome in strumenti_consentiti}
            strumenti = [
                strumento for strumento in (strumenti or [])
                if str((strumento.get("function") or {}).get("name") or "")
                in consentiti
            ]
        usa_strumenti = bool(strumenti)

        payload: dict[str, Any] = {
            "model": self.llm.model,
            "messages": messaggi,
            "temperature": TEMPERATURA_CHAT,
            "top_k": TOP_K,
            "top_p": TOP_P,
            "min_p": MIN_P,
            "max_tokens": MAX_TOKENS,
            # Con gli strumenti si risponde SENZA streaming: i
            # tool_calls con lo streaming arrivano a pezzi e si
            # perdono. Senza strumenti il comportamento resta
            # identico a quello di prima.
            "stream": not usa_strumenti,
        }
        if usa_strumenti:
            payload["tools"] = strumenti

        # 3. UNA sola chiamata per giro, tramite il gestore unico.
        #    Con gli strumenti il turno puo' ripetere: il modello
        #    chiama, noi eseguiamo, poi chiediamo la risposta finale.
        esito = None
        contenuto = ""
        giri_strumenti = 0
        tentativi = 0
        while tentativi <= MAX_GIRI_STRUMENTI + 1:
            tentativi += 1
            esito = self.llm.esegui(
                payload, PRIORITA_CHAT,
                stream=payload["stream"], cancel_check=cancel_check,
            )
            if not esito:
                out["motivo"] = (
                    "nessuna risposta dal modello (annullata, "
                    "irraggiungibile o errore)"
                )
                return out

            messaggio = esito.get("message") or {}
            richieste = messaggio.get("tool_calls") or []

            if not richieste:
                # risposta finale in testo
                contenuto = (messaggio.get("content") or "").strip()
                break

            # --- il modello ha chiamato uno strumento ---
            giri_strumenti += 1
            out["strumenti"] = out.get("strumenti", 0) + len(richieste)
            messaggi.append({
                "role": "assistant",
                "content": messaggio.get("content") or "",
                "tool_calls": richieste,
            })
            for richiesta in richieste:
                funzione = richiesta.get("function") or {}
                nome = funzione.get("name") or ""
                try:
                    argomenti = json.loads(funzione.get("arguments") or "{}")
                except (json.JSONDecodeError, TypeError):
                    argomenti = {}
                risultato = self.esegui_strumento(nome, argomenti)
                messaggi.append({
                    "role": "tool",
                    "tool_call_id": richiesta.get("id") or "",
                    "name": nome,
                    "content": risultato,
                })
            payload["messages"] = messaggi

            if giri_strumenti >= MAX_GIRI_STRUMENTI:
                # Troppe chiamate: si ritira il permesso. La prossima
                # risposta non potra' piu' chiamare strumenti e dovra'
                # essere testo.
                payload.pop("tools", None)
                payload["stream"] = True
                LOGGER.warning(
                    "Turno con %d giri di strumenti (%d chiamate totali): "
                    "limite raggiunto",
                    giri_strumenti, out.get("strumenti", 0),
                )

        else:
            out["motivo"] = "risposta vuota (turno non concluso)"
            return out

        if not contenuto:
            out["motivo"] = "risposta vuota"
            return out

        # 4. la risposta di Isola entra nello storico.
        if salva_risposta:
            self.memoria.aggiungi(
                ts=_timestamp(), label="Isola", testo=contenuto,
                origine=origine, riga=None,
            )

        out.update({
            "eseguito": True,
            "risposta": contenuto,
            "finish_reason": esito.get("finish_reason"),
        })

        # 5. proiezione: SOLO se attivata esplicitamente.
        if self._proiezione_attiva and salva_risposta:
            out["proiezione"] = self.memoria.rigenera_proiezione()

        return out

    # ------------------------------------------------------------------
    # Proiezione — disponibile, MAI attivata di default (O3)
    # ------------------------------------------------------------------
    @property
    def proiezione_attiva(self) -> bool:
        return self._proiezione_attiva

    def attiva_proiezione(self) -> None:
        """Da chiamare SOLO dopo la migrazione controllata.

        Finche' OWUI Function scrive ancora isola_conversazione.txt,
        attivare la proiezione significherebbe due scritture in
        conflitto (append della Function contro riscrittura nostra).
        """
        self._proiezione_attiva = True
        LOGGER.warning(
            "Proiezione ATTIVATA: questo modulo scrivera' %s",
            self.memoria.proiezione_path,
        )

    def disattiva_proiezione(self) -> None:
        self._proiezione_attiva = False

    def rigenera_proiezione(self) -> dict:
        """Riscrive il .txt. Rifiuta se la proiezione non e' attiva."""
        if not self._proiezione_attiva:
            return {
                "eseguito": False,
                "motivo": (
                    "proiezione NON attivata: isola_conversazione.txt "
                    "e' ancora scritto da OWUI Function. Chiamare "
                    "attiva_proiezione() dopo la migrazione controllata."
                ),
            }
        return self.memoria.rigenera_proiezione()

    # ------------------------------------------------------------------
    # Diagnostica (nessun testo di conversazione)
    # ------------------------------------------------------------------
    def verifica_prompt(self) -> dict:
        """Quanti .txt carica il loader. Serve per O2 (copiatura)."""
        prompt = self.carica_prompt(forza=True)
        return {
            "cartella": str(self.prompts_dir),
            "esiste": self.prompts_dir.exists(),
            "file": list(prompt["file"]),
            "n_file": len(prompt["file"]),
            "caratteri": len(prompt["testo"]),
            "errore": prompt["errore"],
        }

    def stato(self) -> dict:
        prompt = self.carica_prompt()
        return {
            "prompts": str(self.prompts_dir),
            "prompt_file": len(prompt["file"]),
            "prompt_caratteri": len(prompt["testo"]),
            "prompt_errore": prompt["errore"],
            "memoria": self.memoria.rapporto(),
            "proiezione_attiva": self._proiezione_attiva,
            "modello": self.llm.model,
            "url_llm": self.llm.url,
        }


def _timestamp() -> str:
    from datetime import datetime

    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# ------------------------------------------------------------------
# CLI minima per il controllo rapido (nessun testo di conversazione)
# ------------------------------------------------------------------
def main(argv: list[str]) -> int:
    uploads = Path(argv[1]) if len(argv) > 1 else DEFAULT_UPLOADS
    with Conversazione(uploads_dir=uploads) as conv:
        st = conv.stato()
        ver = conv.verifica_prompt()
        print("=" * 60)
        print("ISOLA CONVERSAZIONE — stato (nessun testo mostrato)")
        print("=" * 60)
        print(f"prompts dir        : {st['prompts']}")
        print(f"file .txt caricati : {st['prompt_file']}")
        print(f"caratteri prompt   : {st['prompt_caratteri']}")
        for nome in ver["file"]:
            print(f"   - {nome}")
        if st["prompt_errore"]:
            print(f"ERRORE             : {st['prompt_errore']}")
        print(f"modello            : {st['modello']}")
        print(f"llm                : {st['url_llm']}")
        print(f"messaggi in SQLite : {st['memoria']['messaggi']['totale']}")
        print(f"proiezione ATTIVA  : {st['proiezione_attiva']}")
        print("=" * 60)
    return 0 if st["prompt_file"] else 2


if __name__ == "__main__":
    import sys

    raise SystemExit(main(sys.argv))
