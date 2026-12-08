"""
isola_cognizione.py — Motore cognitivo di Isola CustomTkinter
version: 0.3.1

CERVELLO AUTONOMO (FASE 4-D1):

    IsolaCognitiveEngine vive in isola_cognitive_engine.py, estratto
    meccanicamente da isola_pensiero.pyw (righe 651-2599, meno12 metodi
    morti: i7 sovrascritti qui sotto e i5 canali OWUI/inutilizzati).
    Questo modulo NON carica, NON importa e NON eredita piu' dal file
    vecchio. Resta una sottoclasse: i metodi necessari sono sovrascritti,
    le ~1400 righe non vengono riscritte.

    Nessuna modifica a isola_pensiero.pyw ne' a isola_owui_function.py:
    il primo resta intatto come riferimento e come archetipo per i test
    di parita', il secondo e' dismesso.

SOVRASCRIZIONI (roadmap sez. 3 e 31.2 + decisione O1-A):

    A1  is_locked_by_webui()          -> flag interno "chat attiva"
    A2  user_is_in_chat()             -> motivo interno, "" se libero
    A3  consume_inbox_signal()        -> threading.Event interno
    B1  _stream_chat_completion()     -> isola_llm.pensiero()
    B2  interpret_thought_semantically() -> isola_llm.interprete()
    C1  __init__()                   -> base_dir + stato nostro
    C2  load_dna()                   -> TUTTI i .txt di prompts/,
                                         NESSUN filtro di prefisso
                                         (decisione O1, soluzione A)
    +   check_connection()            -> isola_llm.check_connection()
                                         (decisione 1: nessuna
                                         chiamata a LM Studio fuori
                                         dal gestore unico)

    Il motivo per cui B1 e B2 sono sovrascritti interamente e' che
    entrambi costruiscono il payload DENTRO il metodo: non c'è un
    seam piu' piccolo da intercettare. Tutto il RESTO del cervello
    (pensieri, tracce, focus, temi, JSONL, emozioni, anti-duplicato)
    resta il codice originale, ereditato.

INTEGRAZIONE (vincolo 6):
    isola_llm.py       TUTTE le richieste a Gemma
    isola_memoria.py   accesso alla memoria
    isola_conversazione.py  carica_prompt_da() -> usato da load_dna()

RISERVATEZZA PROMPT 06:
    load_dna() carica TUTTI i .txt di prompts/, quindi anche
    06_owui_prompt_punteggi.txt. Questo modulo ne legge il CONTENUTO
    solo a runtime, per costruire il system prompt: il contenuto NON
    viene mai stampato, loggato ne' riportato in nessuna diagnostica.
    I test usano cartelle di prompt SINTETICHE, mai quella reale.

FASE 4 del progetto Isola CustomTkinter.
Vedere ANALISI_riutilizzo_cervello.txt v1.8.0, sez. 14 e 31.2.
"""

from __future__ import annotations

# (FASE 4-D1: gli import per il SourceFileLoader non servono piu')
import logging
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable, Optional

from isola_cognitive_engine import (
    EMOTION_RULES,
    INTUITION_RULES,
    fix_mojibake,
)
from isola_conversazione import carica_prompt_da
from isola_llm import IsolaLLM
from isola_memoria import DEFAULT_UPLOADS, Memoria

LOGGER = logging.getLogger("isola.cognizione")

QUI = Path(__file__).resolve().parent
# Dove vive il cervello ORA. Il file vecchio (isola_pensiero.pyw) non
# viene piu' caricato: resta solo come riferimento per i test di parita'.
NOME_MOTORE = "isola_cognitive_engine.py"

# Fase di fallback di load_dna(), identica al motore originale.
DNA_FILE_SINGOLO = "systemprompt_Isola.txt"
DNA_FRASE_DEFAULT = "Sei Isola, un'entita di pensiero autonoma e profonda."

# --- PENSIERO AUTONOMO (dopo la fine di OWUI) ---
# Isola puo' pensare solo quando Emi non e' attivo. Due condizioni,
# entrambe valutate sulla STESSA soglia (decisione Emi):
#   1) la chat e' ferma da almeno SOGLIA secondi, OPPURE
#   2) la finestra di CustomTkinter non e' in primo piano.
# Simulano il caso reale: Emi ha lasciato il computer acceso, la
# finestra di Isola aperta, e se n'e' andato (o sta facendo gli affari
# suoi).
SOGLIA_PENSIERO_S = 90.0


# ------------------------------------------------------------------
# FASE 4-D1 — IL CERVELLO E' NOSTRO
# isola_pensiero.pyw NON viene piu' caricato, importato ne' ereditato.
# IsolaCognitiveEngine vive in isola_cognitive_engine.py: estratto
# meccanicamente dal file vecchio (righe 651-2599, meno12 metodi morti:
# i7 sovrascritti qui sotto e i5 canali/inutilizzati).
# Il file vecchio resta intatto, come riferimento e come archetipo per
# i test di parita' (vedi tools/test_pannelli.py, sezione 7l).
# ------------------------------------------------------------------
from isola_cognitive_engine import IsolaCognitiveEngine


class Cognizione(IsolaCognitiveEngine):
    """Sottoclasse del Motore Cognitivo: stesso codice, nuovi canali."""

    # O1: la cartella e' prompts/, ma il FILTRO per prefisso viene
    # abbandonato dentro load_dna() (override C2).
    DNA_PROMPT_FOLDER = "prompts"
    DNA_PROMPT_PREFIXES: tuple = ()   # nessuna esclusione

    def __init__(
        self,
        base_dir: Optional[str] = None,
        llm: Optional[IsolaLLM] = None,
        memoria: Optional[Memoria] = None,
        prompts_dir: Optional[Path | str] = None,
    ) -> None:
        # --- C1: base_dir. Se non dato, vale il default del motore.
        if base_dir is None:
            super().__init__()
        else:
            super().__init__(base_dir=str(base_dir))

        # --- dipendenze: nessuna chiamata a LM Studio qui fuori
        self.llm = llm if llm is not None else IsolaLLM()
        self.memoria = memoria

        # prompts/ e' derivato da uploads, salvo esplicitazione
        self.prompts_dir = (
            Path(prompts_dir) if prompts_dir else self.uploads_dir / "prompts"
        )

        # --- A1/A2: stato della chat interna (sostituisce lock OWUI
        #     e il rilevamento del titolo della finestra del browser)
        self._chat_attiva = False
        self._motivo_chat = ""
        # --- A3: campanello interno (sostituisce isola_inbox.txt)
        self._segnale_inbox = threading.Event()

        # --- PENSIERO AUTONOMO: due orologi, nessuno stato di OWUI ---
        # all'avvio la chat "e' appena finita": i pensieri aspettano la
        # soglia, come da regola (dopo 90 secondi).
        self._ultimo_attivita = time.monotonic()
        # None = nessuna finestra ha mai pubblicato (motore headless,
        # test): in quel caso la condizione 2 e' IGNORATA, non blocca.
        self._finestra_in_primo_piano: Optional[bool] = None
        self._focus_perso_da: Optional[float] = None

    # ------------------------------------------------------------------
    # API per la UI (fase 5): qui si imposta lo stato, non OWUI
    # ------------------------------------------------------------------
    @property
    def chat_attiva(self) -> bool:
        return self._chat_attiva

    def segnala_attivita(self, motivo: str = "chat interna") -> None:
        """L'utente sta conversando: i pensieri devono tacere."""
        self._chat_attiva = True
        self._motivo_chat = motivo or "chat interna"
        self._ultimo_attivita = time.monotonic()
        self._segnale_inbox.set()

    def segnala_riposo(self) -> None:
        """La conversazione e' finita: il flusso di pensiero riprende."""
        self._chat_attiva = False
        self._motivo_chat = ""

    # ------------------------------------------------------------------
    # PENSIERO AUTONOMO — quando Isola puo' pensare da sola
    #
    # OWUI non c'e' piu': il vecchio lock veniva dal browser. Ora Emi
    # non e' attivo se    #   1) la chat e' ferma da SOGLIA_PENSIERO_S secondi, OPPURE
    #   2) la finestra non e' in primo piano per altrettanto.
    # Le due condizioni sono OR: basta che una valga. La soglia si
    # applica a ENTRAMBE: un attimo di sfarfallio non fa partire i
    # pensieri.
    # ------------------------------------------------------------------
    def pubblica_stato_finestra(self, in_primo_piano: bool) -> None:
        """Chiama la FINESTRA, non il motore: di Tkinter si intende lei.

        Il motore non importa tkinter (opzione B). Finche' nessuno
        pubblica, la condizione 2 resta ignota e non blocca nulla.
        """
        ora = time.monotonic()
        if in_primo_piano:
            self._finestra_in_primo_piano = True
            self._focus_perso_da = None
            return
        if self._finestra_in_primo_piano is not False:
            self._focus_perso_da = ora      # primo istante SENZA focus
        self._finestra_in_primo_piano = False

    def _ferma_da(self) -> float:
        """Secondi dall'ultimo messaggio (o dall'avvio)."""
        return time.monotonic() - self._ultimo_attivita

    def _senza_focus_da(self) -> Optional[float]:
        """Secondi da quando la finestra ha perso il primo piano.

        None = non lo sappiamo (nessuna finestra, o e' in primo piano).
        """
        if self._finestra_in_primo_piano is not False:
            return None
        if self._focus_perso_da is None:
            return None
        return time.monotonic() - self._focus_perso_da

    def is_locked_by_webui(self) -> bool:
        """Sostituisce la lettura di isola_attiva.lock (scritto da OWUI).

        Copre TUTTI i 19 call site del motore con una sola riga,
        incluso il gate di generazione del pensiero.

        True = i pensieri DEVONO tacere. Diventa False (Isola puo'
        pensare) quando Emi non e' attivo: chat ferma oltre la soglia
        OPPURE finestra fuori dal primo piano per altrettanto.
        """
        if self._chat_attiva:
            return True
        if self._ferma_da() >= SOGLIA_PENSIERO_S:
            return False
        senza_focus = self._senza_focus_da()
        if senza_focus is not None and senza_focus >= SOGLIA_PENSIERO_S:
            return False
        return True

    def motivo_blocco(self) -> str:
        """Per la status label: perche' i pensieri tacciono ("" = liberi)."""
        if self._chat_attiva:
            return self._motivo_chat or "chat in corso"
        if not self.is_locked_by_webui():
            return ""
        return f"Emi attivo da {self._ferma_da():.0f}s"

    def user_is_in_chat(self) -> str:
        """Sostituisce il rilevamento del titolo finestra via ctypes."""
        return self._motivo_chat if self._chat_attiva else ""

    def consume_inbox_signal(self) -> bool:
        """Sostituisce la lettura di isola_inbox.txt (campanello OWUI)."""
        if self._segnale_inbox.is_set():
            self._segnale_inbox.clear()
            return True
        return False

    # ------------------------------------------------------------------
    # check_connection — decisione 1: passa dal gestore unico
    # ------------------------------------------------------------------
    def check_connection(self) -> bool:
        """GET /models tramite isola_llm. Contratto invariato:
        ritorna bool e aggiorna self.model_loaded (come l'originale)."""
        esito = self.llm.check_connection()
        self.model_loaded = bool(esito.get("modello_presente"))
        return bool(esito.get("ok"))

    # ------------------------------------------------------------------
    # B1 — streaming: il payload lo costruisce il chiamante
    #      (generate_thought_via_lm_studio), quindi qui non c'e'
    #      nulla da duplicare: passa tutto al gestore unico.
    # ------------------------------------------------------------------
    def _stream_chat_completion(
        self, payload: dict, cancel_check: Optional[Callable[[], bool]] = None
    ):
        """Sostituisce la chiamata streaming diretta a LM Studio.

        Contratto IDENTICO all'originale:
          {"finish_reason": str|None,
           "message": {"content": str, "reasoning_content": str}}
          oppure None se annullata o fallita.
        """
        return self.llm.pensiero(payload, cancel_check=cancel_check)

    # ------------------------------------------------------------------
    # B2 — interprete semantico: qui il payload e' costruito DENTRO
    #      il metodo, quindi l'override replica il testo. Tutto il
    #      PARSING invece e' quello originale, ereditato dalla classe:
    #      _extract_json_object, _nearest_known_*, _coerce_message_content.
    # ------------------------------------------------------------------
    def interpret_thought_semantically(
        self,
        text: str,
        cancel_check: Optional[Callable[[], bool]] = None,
        trace_context: Optional[dict] = None,
    ) -> Optional[dict]:
        if not text.strip():
            return None
        if (cancel_check and cancel_check()) or self.is_locked_by_webui():
            return None

        # specchio di IsolaCognitiveEngine.interpret_thought_semantically
        # (isola_pensiero.pyw, righe 2092-2131). Il motore non viene
        # toccato: la sua versione resta nel file, non viene chiamata.
        emozioni = ", ".join(name for name, _c, _k in EMOTION_RULES)
        spinte = ", ".join(name for name, _k in INTUITION_RULES)
        system_prompt = (
            "Sei l'interprete del pensiero di Isola. Ti do un suo pensiero e tu "
            "lo COMPRENDI per senso, non cercando parole chiave. Rispondi solo "
            "con un JSON di questa forma:\n"
            '{"tonalita": "come la chiameresti tu, anche nuova",\n'
            ' "tonalita_vicina": "la piu vicina tra le note",\n'
            ' "spinta": "la spinta che lo ha generato, anche nuova",\n'
            ' "spinta_vicina": "la piu vicina tra le note",\n'
            ' "tema": "di cosa parla, breve e concreto",\n'
            ' "corpo": "si" | "no",\n'
            ' "corpo_parola": "la parola o espressione del corpo che il '
            'pensiero richiama (parte, azione biologica o sensazione); '
            'stringa vuota se no"}\n'
            f"Tonalita note: {emozioni}.\n"
            f"Spinte note: {spinte}.\n"
            "Esempi di tema: l'aroma del caffe, una foglia rossa sul ramo, la "
            "lettura di un libro."
        )
        if trace_context:
            system_prompt += (
                "\nInoltre ti mostro una traccia aperta di Isola su cui questo "
                "pensiero stava lavorando. Giudica il LAVORO fatto, non la "
                "qualita' del pensiero, e aggiungi al JSON:\n"
                ' "traccia_esito": "avvicinato" | "chiuso" | "margine" | "nessuno",\n'
                ' "traccia_nota": "se avvicinato o chiuso, una frase su cosa '
                'ha capito; altrimenti stringa vuota"}\n'
                "Significati: avvicinato = il pensiero ha portato piu' vicino "
                "alla risposta; chiuso = la domanda ha trovato risposta o e' "
                "stata dichiarata irrisolvibile; margine = ha sfiorato il "
                "tema senza muoverlo; nessuno = non l'ha toccata."
            )
        system_prompt += "\nSolo JSON, senza spiegazioni, senza markdown."
        user_content = f"Pensiero di Isola:\n{text[:800]}"
        if trace_context:
            user_content += (
                "\n\nTraccia aperta su cui stai lavorando:\n"
                + str(trace_context.get("text") or "")[:400]
            )

        payload = {
            "model": self.model_name,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ],
            "temperature": 0.2,
            "max_tokens": 500 if trace_context else 400,
            "stream": False,
        }

        # UNA sola chiamata, tramite il gestore unico (priorita'
        # interprete: la piu' bassa, viene servito dopo chat,
        # pianificatore e pensiero).
        esito = self.llm.interprete(payload, cancel_check=cancel_check)
        if not esito:
            LOGGER.info("Interprete semantico non disponibile")
            return None

        # --- da qui in poi TUTTO il codice e' quello del motore ---
        content = self._coerce_message_content(
            (esito.get("message") or {}).get("content")
        )
        raw = self._extract_json_object(fix_mojibake(content))
        if not raw:
            # DIAGNOSI: si vede se il modello ha risposto in prosa o se
            # il JSON e' stato troncato dal budget di token.
            LOGGER.info(
                "Interprete semantico: nessun JSON nella risposta | "
                "risposta: %s",
                " ".join(str(content or "").split())[:240],
            )
            return None

        tonalita_free = str(raw.get("tonalita") or "").strip()[:40]
        spinta_free = str(raw.get("spinta") or "").strip()[:40]
        tema = str(raw.get("tema") or "").strip()[:80]
        canon_emotion = (
            self._nearest_known_emotion(str(raw.get("tonalita_vicina") or ""))
            or self._nearest_known_emotion(tonalita_free)
        )
        canon_category = (
            self._nearest_known_category(str(raw.get("spinta_vicina") or ""))
            or self._nearest_known_category(spinta_free)
        )
        result = {
            "emotion": canon_emotion,          # puo' essere None -> fallback
            "category": canon_category,        # puo' essere None -> fallback
            "emotion_free": tonalita_free,
            "category_free": spinta_free,
            "theme": tema,
        }
        if trace_context:
            esito_traccia = str(raw.get("traccia_esito") or "").strip().lower()
            result["traccia_esito"] = (
                esito_traccia
                if esito_traccia in ("avvicinato", "chiuso", "margine", "nessuno")
                else "nessuno"
            )
            result["traccia_nota"] = str(raw.get("traccia_nota") or "").strip()[:200]
            result["traccia_id"] = trace_context.get("id")
        return result

    # ------------------------------------------------------------------
    # C2 — DNA di Isola: TUTTI i .txt, nessun filtro (decisione O1-A)
    # ------------------------------------------------------------------
    def load_dna(self) -> str:
        """Carica l'identita' da prompts/ leggendo TUTTI i .txt.

        A differenza del motore originale NON usa DNA_PROMPT_PREFIXES:
        nessun file viene escluso in base a prefisso o nome. Il
        caricatore e' lo stesso di isola_conversazione
        (carica_prompt_da), cosi' chat e motore cognitivo leggono lo
        STESSO insieme di prompt.

        Fallback identici al motore originale: se prompts/ non da'
        nulla, prova il file singolo e infine la frase di default.
        """
        esito = carica_prompt_da(self.prompts_dir)
        if esito["testo"]:
            return esito["testo"]

        if esito["errore"]:
            LOGGER.warning("DNA da prompts/: %s", esito["errore"])

        # compatibilita': il file singolo di sempre
        try:
            if self.dna_file.exists():
                dna = self.dna_file.read_text(encoding="utf-8").strip()
                if dna:
                    LOGGER.info("DNA dal file singolo %s", self.dna_file.name)
                    return dna
        except OSError:
            LOGGER.exception("Impossibile leggere il DNA di Isola")

        LOGGER.warning("DNA assente: uso la frase di default")
        return DNA_FRASE_DEFAULT

    # ------------------------------------------------------------------
    # Diagnostica (nessun testo di prompt, nessun testo di chat)
    # ------------------------------------------------------------------
    def verifica_dna(self) -> dict:
        """Quanti .txt carica il DNA. NON ne mostra il contenuto."""
        esito = carica_prompt_da(self.prompts_dir)
        return {
            "cartella": str(self.prompts_dir),
            "esiste": self.prompts_dir.exists(),
            "n_file": len(esito["file"]),
            "caratteri": len(esito["testo"]),
            "errore": esito["errore"],
            # i nomi sono noti (non sono il contenuto): servono a
            # verificare che la copia in prompts/ sia completa
            "file": list(esito["file"]),
        }

    def stato(self) -> dict:
        dna = self.verifica_dna()
        return {
            "base_dir": str(self.base_dir),
            "uploads_dir": str(self.uploads_dir),
            "prompts": dna,
            "chat_attiva": self._chat_attiva,
            "modello": self.model_name,
            # l'URL REALMENTE usato e' quello del gestore, non quello
            # del motore (che dopo gli override non viene piu' usato)
            "url_llm": self.llm.url,
            "llm_gestito": type(self.llm).__name__,
            "pensieri_in_file": self.thoughts_file.name,
        }


# ------------------------------------------------------------------
# CLI minima per il controllo rapido
# ------------------------------------------------------------------
def main(argv: list[str]) -> int:
    uploads = Path(argv[1]) if len(argv) > 1 else None
    base = str(uploads.parent) if uploads else None
    cog = Cognizione(base_dir=base) if base else Cognizione()
    st = cog.stato()
    print("=" * 60)
    print("ISOLA COGNIZIONE — stato (nessun testo mostrato)")
    print("=" * 60)
    print(f"cervello           : {NOME_MOTORE}  (nostro, FASE 4-D1)")
    print(f"base_dir           : {st['base_dir']}")
    print(f"uploads_dir        : {st['uploads_dir']}")
    print(f"DNA cartella       : {st['prompts']['cartella']}")
    print(f"DNA file .txt      : {st['prompts']['n_file']}")
    print(f"DNA caratteri      : {st['prompts']['caratteri']}")
    for nome in st["prompts"]["file"]:
        print(f"   - {nome}")
    if st["prompts"]["errore"]:
        print(f"DNA ERRORE         : {st['prompts']['errore']}")
    print(f"chat attiva        : {st['chat_attiva']}")
    print(f"gestore LLM        : {st['llm_gestito']}  -> {st['url_llm']}")
    print(f"modello (gestore)  : {st['modello']}")
    print("=" * 60)
    return 0 if st["prompts"]["n_file"] else 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
