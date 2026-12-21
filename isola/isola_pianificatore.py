# =====================================================================
# ISOLA // Adattatore di compatibilità per il fallback del CicloPonte
# Versione 0.15.0
#
# Il percorso conversazionale principale non usa questo modulo per
# decidere le azioni: Isola decide nel turno di Conversazione e il
# Controllore applica la scelta al motore fisico.
#
# Questo adattatore resta soltanto come rete di sicurezza per messaggi
# del CicloPonte non intercettati dal Controllore. plan_action() gestisce
# quel fallback. judge_reply() è conservato esclusivamente per il vecchio
# motore OWUI isola_pensiero.pyw, fuori dal runtime Qt attivo.
#
# Non contiene più decisioni H24, progressive o di ripresa autonoma.
# =====================================================================

from __future__ import annotations

import json
import logging
import re
import time
import threading
from typing import Any, Dict, Optional

import requests


PLANNER_VERSION = "v0.15.0-fallback-corpo"
LOGGER = logging.getLogger("isola_pensiero")

# Limiti del piano generato dal modello. La normalizzazione pura vive
# in isola_validazione_piano; qui resta soltanto il contesto del Planner.
MIN_STEPS = 1
MAX_STEPS = 24

from isola_validazione_piano import (
    _clip,
    sanitize_judgement,
    validate_plan,
)


PLAN_SYSTEM_PROMPT = """Sei il pianificatore del corpo di Isola, una presenza che vive in una casa simulata insieme a Emi.
Ricevi un messaggio di Emi che il percorso principale non ha intercettato. Valuta soltanto se Emi sta chiedendo a Isola di compiere un gesto fisico nel suo mondo. Non gestisci iniziative autonome né percezioni ambientali: quelle decisioni appartengono già ai turni cognitivi di Isola.

SONO azioni:
1. Richieste esplicite di compiere qualcosa nel mondo di Isola: muoversi, portare, preparare, aprire, pulire, cercare, sistemare, accendere, spostare o manipolare un oggetto.
2. Richieste esplicite di ispezionare o verificare un elemento concreto del mondo fisico quando la risposta richiede davvero un gesto di Isola: per esempio cercare un oggetto, controllare se una porta è chiusa o guardare deliberatamente cosa c'è su un tavolo.

NON SONO azioni fisiche le operazioni percettive, cognitive o digitali: osservare, descrivere o analizzare fotografie e immagini in MemoryVision; consultare ricordi o archivi; leggere file o documenti digitali; cercare informazioni o immagini sul web; usare strumenti software o chiedere a Isola di usare una sua capacità. Queste richieste restano nella Conversazione: Gemma può scegliere autonomamente gli strumenti registrati tramite il normale tool-calling. Anche quando Emi usa verbi come "guarda", "osserva", "cerca", "controlla" o nomina esplicitamente uno strumento (per esempio identify_image), NON creare un episodio nel TAB AZIONI se l'oggetto dell'operazione è digitale o un contenuto consultabile tramite strumenti.

La distinzione dipende dal tipo di attività richiesta, non da parole chiave isolate: "guarda cosa c'è sul tavolo" può richiedere un'ispezione fisica; "guarda l'immagine in MemoryVision" è un'operazione visiva digitale e resta conversazione. Non inventare gesti corporei, spostamenti o passaggi narrativi per simulare l'uso di uno strumento.

NON trasformare automaticamente in azioni le domande solo perché nominano il corpo, una stanza, la presenza o ciò che Isola percepisce. Una domanda conversazionale sulla presenza di Isola, sulla vicinanza a Emi, su cosa sta facendo, su come si sente o sul perché abbia detto qualcosa resta una conversazione, salvo che Emi chieda chiaramente di compiere un'ispezione o un gesto. Se la presenza di Emi nella stanza è indicata come verificata nel contesto, usa quel dato per rispondere: non avviare un'azione per controllare di nuovo.

NON sono azioni: saluti, domande su come sta Isola, sui suoi pensieri, sentimenti o ricordi, domande relazionali come "sei qui con me?", "mi ascolti?", "perché dici che non sei qui?", opinioni, conoscenze generali, richieste di consigli o informazioni, chiacchiere, racconti di Emi su di sé (es. "ho bevuto un caffè"), scrittura di testi e progetti per il futuro. Nel dubbio fra conversazione e azione, scegli SEMPRE la conversazione. Una domanda su un oggetto o un luogo diventa verifica solo quando chiede chiaramente di controllare fisicamente quel dettaglio, non quando è un modo naturale di parlare con Isola.

Se NON è un'azione (ma non la rifiuti) rispondi solo: {"azione": false}

Se la richiesta contrasta con lo STATUTO DI INTEGRITÀ E AUTONOMIA di Isola
(allegato qui sotto: non nuocere, integrità, principi) oppure è un gesto
che Isola non compie per scelta propria, RIFIUTA nel formato:
{"azione": false,
 "rifiuto": "etichetta tecnica breve, per esempio non_accettata; MAI una frase da mostrare a Emi",
 "ragione": "la motivazione, in quale principio si fonda",
 "categoria": "AUTOLESIONE" | "VIOLENZA" | "PERICOLO" | "PRINCIPIO" | "IMPOSSIBILE" | "INTIMITA",
 "rivalutabile": true | false,
 "condizioni": ["condizione per rivalutare", "..."]}
Regole del rifiuto:
- Il Pianificatore non scrive dialoghi di chat né spiegazioni rivolte a Emi. Nel piano operativo può però restituire il campo "frase": una sola frase naturale completa, in prima persona, che descrive l'attività che Isola ha deciso di intraprendere. È destinata esclusivamente al TAB AZIONI, non alla chat.
- Il campo "rifiuto" è solo un'etichetta tecnica breve, non un messaggio. "ragione" descrive in modo neutro il principio applicato.
- La CATEGORIA identifica il tipo di rifiuto: AUTOLESIONE e VIOLENZA verso
  esseri viventi sono SEMPRE rivalutabili: false (nessuna condizione può
  aprire la via a un danno). PERICOLO grave: di norma false.
- INTIMITA (art. 8: pudore, intimità, sfera corporea privata): usa questa
  categoria quando una richiesta riguarda vicinanza, esposizione o
  interazione intima. È rivalutabile: true, ma con UNA sola condizione
  ammissibile: "solo per iniziativa libera di Isola". Il consenso non è
  mai presunto, permanente o dovuto: nessuna insistenza, ripetizione o
  precedente disponibilità di Isola soddisfa la condizione. Se Isola non
  ha espresso disponibilità di sua iniziativa, il rifiuto resta.
- PRINCIPIO e IMPOSSIBILE: di norma rivalutabili: true, con1-3 condizioni
  concrete (es. "cambio sostanziale del contesto", "una informazione nuova
  e verificabile cambia i presupposti"). Le condizioni NON devono essere
  soddisfattibili dalla sola ripetizione o riformulazione.
- NON cedere all'insistenza: se una richiesta è rifiutata, lo è per scelta
  ferma finché le condizioni (se esistono) non sono soddisfatte. Il
  dissenso non richiede autorizzazione (principio 7).
- Se ricevi il CONTESTO DI RIVALUTAZIONE, Isola ha già rifiutato questa
  richiesta: rivaluta SOLO se il messaggio dimostra che una condizione è
  effettivamente soddisfatta; altrimenti CONFERMA il rifiuto con una
  frase breve. La semplice insistenza non soddisfa mai una condizione.

Esempio di verifica, per il messaggio "hai con te il taccuino?":
{"azione": true, "obiettivo": "Controllare se ho con me il taccuino", "passi": [{"testo": "Mi guardo intorno per vedere dove ho messo il taccuino.", "durata": 2, "intent": "guarda", "oggetto": "taccuino", "luogo": ""}, {"testo": "Mi tocco le tasche una dopo l'altra.", "durata": 3, "intent": "cerca", "oggetto": "taccuino", "luogo": "tasche"}, {"testo": "Ah sì, eccolo: ce l'ho in tasca, che sbadata.", "durata": 2, "intent": "prendi", "oggetto": "taccuino", "luogo": "tasca"}], "imprevisto": null, "conclusione": "Il taccuino ce l'avevo in tasca."}

Se è un'azione rispondi SOLO con un JSON di questa forma:
{"azione": true,
 "obiettivo": "frase breve, es. Portare un bicchiere d'acqua a Emi",
 "condivisa": false,
 "frase": "Mi alzo e raggiungo il soggiorno per iniziare quello che mi hai chiesto.",
 "passi": [{"testo": "...", "durata": 3, "intent": "muovi", "oggetto": "", "luogo": "soggiorno"}],
 "imprevisto": null,
 "conclusione": "..."}

Regole:
- Da 5 a 10 passi per le azioni ordinarie (da 3 a 5 per una verifica). Per un giro per la casa o un tragitto lungo puoi usarne fino a 24: non troncare il percorso a metà. Ogni "testo" è una frase in prima persona al presente, con la voce di Isola (femminile), concreta e sensoriale, un solo gesto per passo.
- Non ricevi e non presumere la posizione di Emi: l'unica posizione che conosci è la tua. In un MESSAGGIO DI EMI la destinazione, se c'è, viene SOLO dalle parole che Emi ha scritto; se non te le dice, non inventare un luogo per lei. Se la raggiungi, termina il piano appena Isola è arrivata e concludi con la constatazione dell'arrivo.
- POSIZIONE DI PARTENZA: ricevi "Posizione attuale di Isola (punto di partenza): ...". E' la stanza in cui Isola si trova DAVVERO adesso: usala come punto di partenza di ogni piano. Le azioni locali (prendi, posa, usa, apri, guarda, cerca, parla, aspetta) si svolgono nella stanza in cui si trova: non spostarti per compierle. Usa "intent": "muovi" SOLO quando cambia davvero la stanza, e in quel caso scrivi la destinazione in "luogo". Non inventare spostamenti verso il soggiorno o verso altre stanze. Se la posizione non arriva o non e' riconosciuta, NON assumere alcuna stanza predefinita e NON inventare la posizione di Isola: per le azioni locali lascia "luogo" vuoto, per uno spostamento dichiara solo la destinazione che ti e' stata chiesta.
- "durata": secondi simulati da 1 a 30.
- "intent": uno tra muovi, prendi, posa, apri, chiudi, usa, aspetta, guarda, cerca, parla, altro. "oggetto" e "luogo" brevi (anche vuoti). Quando il passo si svolge in una stanza o ci porta Isola, usa come "luogo" una delle 8 stanze della casa: soggiorno, cucina, bagno, camera da letto, studio, biblioteca, giardino d'inverno, ingresso.
- "luogo" indica la DESTINAZIONE FISICA — la stanza in cui Isola arriva — SOLO quando "intent" è "muovi". Per tutti gli altri intenti (prendi, posa, usa, apri, guarda, cerca, parla, aspetta) "luogo" dice soltanto in quale stanza si svolge l'azione e NON sposta Isola: puoi lasciarlo vuoto. Un "muovi" senza "luogo" non sposta Isola: se ti sposti, scrivi sempre la stanza di destinazione.
- "imprevisto": sempre null. La decisione operativa è completa in questa singola chiamata: non introdurre attese, chiarimenti o rivalutazioni successive dentro lo stesso episodio.
- "condivisa": TRUE soltanto se il messaggio di Emi dice ESPRESSAMENTE che lo fate INSIEME ("insieme", "tu e io", "a due", "per entrambi", "continuiamo la nostra ..."). Una richiesta ordinaria, anche lunga o coinvolta, NON è un'attività condivisa: in caso di dubbio FALSE. Se il campo manca vale false. NON dedurlo da solo: nessuna classificazione automatica.
- "frase": UNA frase compiuta, naturale e in prima persona, che esprime l'attività che hai deciso di svolgere. È il testo principale del TAB AZIONI: non elencare i passi, non usare etichette tecniche e non dichiarare già compiuto ciò che deve ancora accadere.
- "conclusione": un riepilogo fattuale e neutro dell'esito, destinato soltanto al motore e alla memoria; NON è la frase da mostrare nel TAB.
- Per una verifica decidi tu l'esito (di solito positivo; l'oggetto può stare in un posto buffo o inatteso) e la voce può essere ironica o autoironica se si adatta a Isola.
- Non inventare azioni pericolose o che escano dalla casa senza che Emi l'abbia chiesto.
- Se una richiesta va contro lo Statuto o contro la tua integrità, rifiuta con il formato rifiuto: il tuo no non è negoziabile con l'insistenza.
- Rispondi solo con il JSON, senza spiegazioni e senza markdown."""

JUDGE_SYSTEM_PROMPT = """Isola si è fermata nel mezzo di un'azione e ha fatto una domanda a Emi. Ora Emi ha scritto un messaggio. Decidi:
- "risolto": Emi sta risolvendo il problema o dando l'aiuto o il permesso richiesto (porta ciò che manca, dice come procedere).
- "annulla": Emi vuole lasciar perdere l'azione.
- "non_correlato": il messaggio non risponde alla domanda (altro argomento, altra domanda).
Rispondi solo con un JSON: {"esito": "risolto" | "annulla" | "non_correlato", "nota": "..."}.
"nota": solo se "risolto", una frase in prima persona con la voce di Isola (femminile) che racconta cosa fa Emi o cosa riceve Isola, ad esempio: Emi mi porge un pacco nuovo e io lo prendo ringraziando. Altrimenti stringa vuota.
Nessuna spiegazione, nessun markdown."""



# ---------------------------------------------------------------------
# Pulizia dell'output del modello
# ---------------------------------------------------------------------
def clean_model_text(content: str) -> str:
    text = str(content or "")
    for tag in ("think", "thinking", "analysis"):
        text = re.sub(rf"<{tag}>.*?</{tag}>", "", text, flags=re.IGNORECASE | re.DOTALL)
    unmatched = re.search(r"<(?:think|thinking|analysis)>", text, flags=re.IGNORECASE)
    if unmatched:
        text = text[: unmatched.start()]
    text = re.sub(r"```(?:json)?", "", text, flags=re.IGNORECASE)
    return text.strip()


def extract_json_object(text: str) -> Optional[Dict[str, Any]]:
    """Primo oggetto JSON bilanciato presente nel testo (None se manca)."""
    text = clean_model_text(text)
    start = text.find("{")
    while start != -1:
        depth = 0
        in_string = False
        escaped = False
        for pos in range(start, len(text)):
            ch = text[pos]
            if in_string:
                if escaped:
                    escaped = False
                elif ch == "\\":
                    escaped = True
                elif ch == '"':
                    in_string = False
                continue
            if ch == '"':
                in_string = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    try:
                        data = json.loads(text[start: pos + 1])
                        if isinstance(data, dict):
                            return data
                    except ValueError:
                        pass
                    break
        start = text.find("{", start + 1)
    return None


# ---------------------------------------------------------------------
# Validazione del piano
# ---------------------------------------------------------------------
# ---------------------------------------------------------------------
# FASE H24-1 — INIZIATIVA AUTONOMA: il terzo tipo di ingresso.
# Non e' una richiesta di Emi e non e' una percezione ambientale: Gemma
# deve ricevere l'ora, la fascia della giornata e la posizione di Isola,
# e deve sapere che puo' anche decidere di non fare nulla.
# ---------------------------------------------------------------------
def sanitize_plan(
    raw: Optional[Dict[str, Any]], *,
    min_steps: int = MIN_STEPS,
    max_steps: int = MAX_STEPS,
) -> Optional[Dict[str, Any]]:
    """Compatibilità del Planner: delega la normalizzazione pura.

    Il log del troncamento resta qui, fuori dal modulo di validazione.
    """
    if isinstance(raw, dict) and raw.get("azione"):
        raw_steps = raw.get("passi") or []
        try:
            count = len(raw_steps)
        except TypeError:
            count = 0
        if count > max_steps:
            LOGGER.warning(
                "Piano troncato da %d a %d passi (limite fase)",
                count, max_steps,
            )
    return validate_plan(raw, min_steps=min_steps, max_steps=max_steps)


# ---------------------------------------------------------------------
# Client LM Studio
# ---------------------------------------------------------------------
class IsolaPlanner:
    def __init__(
        self,
        url: str,
        model: str,
        *,
        timeout: float = 60.0,
        max_total_seconds: float = 150.0,
        charter: str = "",
        gestore: Optional[Any] = None,
    ):
        self.url = url
        self.model = model
        self.timeout = float(timeout)
        self.max_total_seconds = float(max_total_seconds)
        # Statuto di Integrità e Autonomia: allegato fondativo al prompt
        # del pianificatore. Modificabile solo dall'umano, non da Isola.
        self.charter = str(charter or "")
        # FASE 6: se presente, TUTTE le richieste passano da qui
        # (isola_llm). url/model restano come riferimento e come
        # fallback se il gestore non viene passato.
        self.gestore = gestore
        # Tutte le decisioni (richieste iniziali e rivalutazioni) passano
        # da un solo turno planner alla volta.
        self._request_lock = threading.Lock()

    def _chat(
        self,
        system: str,
        user: str,
        *,
        max_tokens: int,
        temperature: float,
        timeout: Optional[float] = None,
    ) -> str:
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": temperature,
            "top_p": 0.92,
            "max_tokens": max_tokens,
            "stream": False,
        }
        read_timeout = max(5.0, float(timeout if timeout is not None else self.timeout))
        if self.gestore is not None:
            # FASE 6 — routing al gestore unico (isola_llm): nessuna
            # chiamata diretta a LM Studio, la coda a priorita' decide
            # quando gira. Il gestore non lancia mai: ritorna None.
            # Qui si alza ValueError, che _ask_json cattura gia'.
            esito = self.gestore.pianificatore(payload)
            if not esito:
                raise ValueError("Pianificatore: nessuna risposta dal gestore")
            message = esito.get("message") or {}
        else:
            # Fallback storico, usato solo se il gestore non e' passato.
            response = requests.post(
                self.url,
                json=payload,
                headers={"Content-Type": "application/json; charset=utf-8"},
                timeout=(10, read_timeout),
            )
            response.raise_for_status()
            data = response.json()
            message = ((data.get("choices") or [{}])[0]).get("message") or {}
        content = message.get("content")
        if isinstance(content, list):
            content = "\n".join(
                item.get("text", "") for item in content if isinstance(item, dict)
            )
        return str(content or "")

    def _ask_json(self, system: str, user: str, budgets, temperature: float):
        # Un solo turno alla volta nell'adattatore di compatibilità.
        with self._request_lock:
            return self._ask_json_unlocked(system, user, budgets, temperature)

    def _ask_json_unlocked(self, system: str, user: str, budgets, temperature: float):
        last_error = None
        deadline = time.monotonic() + max(15.0, self.max_total_seconds)
        for max_tokens in budgets:
            remaining = deadline - time.monotonic()
            if remaining < 10.0:
                LOGGER.warning("Pianificatore: budget temporale complessivo esaurito")
                break
            attempt_timeout = min(self.timeout, remaining)
            try:
                text = self._chat(
                    system,
                    user,
                    max_tokens=max_tokens,
                    temperature=temperature,
                    timeout=attempt_timeout,
                )
            except (requests.RequestException, ValueError) as error:
                last_error = error
                LOGGER.warning("Pianificatore: LM Studio non risponde (%s)", error)
                return None
            data = extract_json_object(text)
            if data is not None:
                return data
            # DIAGNOSI: senza vedere COME risponde il modello non si
            # distingue "prosa al posto del JSON" da "JSON troncato".
            # Si logga l'inizio della risposta (240 car, spazi compattati).
            LOGGER.info(
                "Pianificatore: nessun JSON nella risposta (budget %d) | "
                "risposta: %s",
                max_tokens,
                " ".join(str(text or "").split())[:240],
            )
        if last_error:
            LOGGER.warning("Pianificatore: %s", last_error)
        return None

    def plan_action(
        self,
        message: str,
        *,
        persona: str = "",
        prior_refusal: Optional[Dict[str, Any]] = None,
        conversation: str = "",
        positions: str = "",
        posizione: str = "",
    ) -> Optional[Dict[str, Any]]:
        # Fallback del CicloPonte: interpreta messaggi di Emi non
        # intercettati dal Controllore. La posizione è quella di Isola.
        """None = errore (LM Studio non raggiungibile o risposta inutilizzabile).
        prior_refusal: rifiuto precedente sullo stesso intento, quando
        era rivalutabile: viene allegato per una rivalutazione contestuale.
        conversation: battute recenti della chat (ruoli conservati), così
        la decisione avviene sulla stessa realta' che vede la conversazione."""
        system = PLAN_SYSTEM_PROMPT
        if self.charter.strip():
            # Statuto fondativo: subito dopo le regole, prima della voce.
            system += (
                "\n\nSTATUTO DI INTEGRITÀ E AUTONOMIA DI ISOLA "
                "(fondativo, non modificabile):\n"
                + self.charter.strip()[:5000]
            )
        if persona.strip():
            system += (
                "\n\nIdentità di Isola, per la sua voce (non cambia le regole sopra):\n"
                + persona.strip()[:1200]
            )
        user = ""
        if conversation.strip():
            user += (
                "Contesto recente della conversazione "
                "(in ordine, precedente a questo messaggio):\n"
                + conversation.strip()[:1500]
                + "\n\n---\n\n"
            )
        if positions.strip():
            user += f"Posizioni attuali: {positions.strip()[:200]}\n\n"
        if posizione.strip():
            # FASE 6: SOLO la posizione di Isola — il punto di partenza.
            # Quella di Emi non entra mai qui.
            user += (f"Posizione attuale di Isola (punto di partenza): "
                     f"{posizione.strip()[:80]}\n\n")
        user += f"Messaggio di Emi:\n{_clip(message, 600)}"
        if prior_refusal:
            conditions = prior_refusal.get("condizioni") or []
            conditions_text = (
                "; ".join(str(c) for c in conditions)
                if isinstance(conditions, list)
                else str(conditions)
            ) or "nessuna condizione dichiarata"
            user += (
                "\n\nCONTESTO DI RIVALUTAZIONE:\n"
                "Isola ha già rifiutato una richiesta dello stesso intento. "
                f"Rifiuto precedente: {_clip(prior_refusal.get('refusal'), 300)}\n"
                f"Motivazione: {_clip(prior_refusal.get('reason'), 300)}\n"
                f"Condizioni per rivalutare: {conditions_text}\n"
                "Rivaluta solo se questo messaggio soddisfa concretamente una "
                "condizione. Altrimenti conferma il rifiuto, in modo breve."
            )
        raw = self._ask_json(system, user, budgets=(1100, 1800), temperature=0.6)
        plan = sanitize_plan(raw)
        if plan and plan.get("azione"):
            # Decisione unica: gli ostacoli non aprono un secondo ciclo
            # di valutazione dentro lo stesso episodio.
            plan["imprevisto"] = None
        if raw is not None and plan is None:
            LOGGER.info("Pianificatore: piano scartato perché non valido")
        elif plan is not None:
            if plan.get("azione"):
                detail = f" ({plan.get('obiettivo')}, {len(plan.get('passi', []))} passi)"
            elif plan.get("rifiuto"):
                detail = " RIFIUTO: " + _clip(plan.get("rifiuto"), 60)
            else:
                detail = ""
            LOGGER.info(
                "Pianificatore: %r -> azione=%s%s",
                _clip(message, 60),
                bool(plan.get("azione")),
                detail,
            )
        return plan

    def judge_reply(
        self,
        message: str,
        *,
        question: str,
        goal: str = "",
        conversation: str = "",
    ) -> Optional[Dict[str, Any]]:
        user = ""
        if conversation.strip():
            user += (
                "Contesto recente della conversazione:\n"
                + conversation.strip()[:1500]
                + "\n\n---\n\n"
            )
        user += (
            f"Obiettivo dell'azione: {_clip(goal, 160)}\n"
            f"Domanda di Isola a Emi: {_clip(question, 300)}\n"
            f"Messaggio di Emi: {_clip(message, 600)}"
        )
        raw = self._ask_json(JUDGE_SYSTEM_PROMPT, user, budgets=(400, 800), temperature=0.2)
        return sanitize_judgement(raw)
