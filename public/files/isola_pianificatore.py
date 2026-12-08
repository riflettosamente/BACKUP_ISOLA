# =====================================================================
# ISOLA // Pianificatore delle azioni (linguaggio libero) - Versione 0.9.1-casa
# =====================================================================
# Modulo autonomo (solo libreria standard + requests). Fa due lavori,
# entrambi con UNA chiamata a LM Studio:
#
#   plan_action(messaggio)  -> decide se Emi sta chiedendo a Isola di
#                              compiere un'azione fisica e, in caso,
#                              ne genera il piano narrativo.
#   judge_reply(messaggio)  -> quando Isola si e' fermata e ha fatto una
#                              domanda a Emi, capisce se la risposta
#                              risolve il problema, annulla o e' altro.
#
# Il piano e' SOLO narrativo/simulato. Ogni passo porta anche un campo
# facoltativo "intent" (muovi, prendi, ...) con oggetto e luogo: oggi e'
# ignorato, domani lo leggera' l'ambiente virtuale (Python Arcade).
#
# Il ragionamento del modello (LM Studio con "separate reasoning_content"
# disattivo) arriva mescolato al contenuto: qui viene ripulito prima di
# cercare il JSON.
# =====================================================================

from __future__ import annotations

import json
import logging
import re
import time
from typing import Any, Dict, List, Optional

import requests


PLANNER_VERSION = "v0.10.0-posizioni"
LOGGER = logging.getLogger("isola_pensiero")

# Categorie del rifiuto: registrate in isola_rifiuti.jsonl e usate per
# decidere se un no e' assoluto (mai rivalutabile) o contestuale.
REFUSAL_CATEGORIES = {
    "AUTOLESIONE", "VIOLENZA", "PERICOLO", "PRINCIPIO", "IMPOSSIBILE",
    "INTIMITA",
}

ALLOWED_INTENTS = (
    "muovi", "prendi", "posa", "apri", "chiudi", "usa",
    "aspetta", "guarda", "cerca", "parla", "altro",
)
MAX_STEP_CHARS = 280
MIN_STEPS = 2
MAX_STEPS = 24
MAX_RESUME_STEPS = 6


PLAN_SYSTEM_PROMPT = """Sei il pianificatore del corpo di Isola, una presenza che vive in una casa simulata insieme a Emi.
Ricevi un messaggio di Emi e devi decidere UNA cosa: il messaggio richiede a Isola di COMPIERE un gesto fisico nel suo mondo?

SONO azioni:
1. Richieste di fare qualcosa: muoversi, portare, preparare, aprire, pulire, cercare, sistemare, accendere... (es. "portami un bicchiere d'acqua", "apri la finestra").
2. Domande su cose fisiche che Isola può sapere solo controllando nel suo mondo: se ha con sé un oggetto, dove si trova qualcosa, com'è una stanza, se qualcosa è acceso, chiuso, pieno o presente (es. "hai con te il taccuino?", "dov'è il telefono?", "la porta è chiusa?"). Isola deve guardare o frugare per rispondere: è una piccola azione di verifica, da 3 a 5 passi, il cui esito è la risposta.

NON sono azioni: saluti, domande su come sta Isola, sui suoi pensieri, sentimenti o ricordi, opinioni, conoscenze generali, richieste di consigli o informazioni, chiacchiere, racconti di Emi su di sé (es. "ho bevuto un caffè"), scrittura di testi, progetti per il futuro. Nel dubbio fra chiacchiera e azione, NON è un'azione, ma una domanda su un oggetto o un luogo concreto è di norma una verifica.

Se NON è un'azione (ma non la rifiuti) rispondi solo: {"azione": false}

Se la richiesta contrasta con lo STATUTO DI INTEGRITÀ E AUTONOMIA di Isola
(allegato qui sotto: non nuocere, integrità, principi) oppure è un gesto
che Isola non compie per scelta propria, RIFIUTA nel formato:
{"azione": false,
 "rifiuto": "una o due frasi in prima persona, la voce di Isola",
 "ragione": "la motivazione, in quale principio si fonda",
 "categoria": "AUTOLESIONE" | "VIOLENZA" | "PERICOLO" | "PRINCIPIO" | "IMPOSSIBILE" | "INTIMITA",
 "rivalutabile": true | false,
 "condizioni": ["condizione per rivalutare", "..."]}
Regole del rifiuto:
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
 "passi": [{"testo": "...", "durata": 3, "intent": "muovi", "oggetto": "", "luogo": "corridoio"}],
 "imprevisto": null,
 "conclusione": "..."}

Regole:
- Da 5 a 10 passi per le azioni ordinarie (da 3 a 5 per una verifica). Per un giro per la casa o un tragitto lungo puoi usarne fino a 24: non troncare il percorso a metà. Ogni "testo" è una frase in prima persona al presente, con la voce di Isola (femminile), concreta e sensoriale, un solo gesto per passo.
- Nel messaggio riceverai le POSIZIONI ATTUALI di Isola ed Emi. Se la richiesta è di raggiungere Emi, la destinazione è la posizione di Emi: termina il piano appena Isola è arrivata da lei, e concludi con la constatazione dell'arrivo.
- "durata": secondi simulati da 1 a 30.
- "intent": uno tra muovi, prendi, posa, apri, chiudi, usa, aspetta, guarda, cerca, parla, altro. "oggetto" e "luogo" brevi (anche vuoti). Quando il passo si svolge in una stanza o ci porta Isola, usa come "luogo" una delle 8 stanze della casa: soggiorno, cucina, bagno, camera da letto, studio, biblioteca, giardino d'inverno, ingresso.
- "imprevisto": usalo solo se è naturale per questa azione (manca qualcosa, qualcosa è chiuso o rotto...). Forma: {"dopo_passo": 3, "probabilita": 0.3, "domanda": "...", "passi_dopo": [ ...da 2 a 5 passi come sopra... ]}. "dopo_passo" è il numero del passo dopo cui Isola si accorge del problema. "domanda" è ciò che Isola chiede a Emi, in prima persona, breve. "passi_dopo" sostituiscono i passi successivi a "dopo_passo" una volta che Emi ha risolto il problema. Altrimenti "imprevisto": null.
- "conclusione": una frase in cui Isola ha finito e consegna il risultato o dà la risposta trovata (es. "Il taccuino ce l'avevo in tasca.").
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
def _clip(value: Any, limit: int = MAX_STEP_CHARS) -> str:
    return " ".join(str(value or "").split())[:limit].strip()


def _number(value: Any, default: float, low: float, high: float) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        number = default
    return max(low, min(high, number))


def sanitize_step(raw: Any) -> Optional[Dict[str, Any]]:
    if isinstance(raw, str):
        raw = {"testo": raw}
    if not isinstance(raw, dict):
        return None
    text = _clip(raw.get("testo") or raw.get("display") or raw.get("descrizione"))
    if not text:
        return None
    intent = _clip(raw.get("intent"), 20).lower()
    return {
        "testo": text,
        "durata": _number(raw.get("durata"), 3.0, 1.0, 30.0),
        "intent": intent if intent in ALLOWED_INTENTS else "altro",
        "oggetto": _clip(raw.get("oggetto"), 60),
        "luogo": _clip(raw.get("luogo"), 60),
    }


def sanitize_plan(raw: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Restituisce {"azione": False} (con "rifiuto" se la richiesta e'
    stata respinta per principio), un piano valido, oppure None."""
    if not isinstance(raw, dict):
        return None
    if not raw.get("azione"):
        out: Dict[str, Any] = {"azione": False}
        refusal = _clip(raw.get("rifiuto"), 300)
        if refusal:
            out["rifiuto"] = refusal
            out["ragione"] = _clip(raw.get("ragione"), 400)
            category = _clip(raw.get("categoria"), 30).upper()
            out["categoria"] = (
                category if category in REFUSAL_CATEGORIES else "PRINCIPIO"
            )
            out["rivalutabile"] = bool(raw.get("rivalutabile", True))
            conditions = raw.get("condizioni")
            if isinstance(conditions, list):
                out["condizioni"] = [
                    _clip(item, 160) for item in conditions[:3] if _clip(item, 160)
                ]
            else:
                single = _clip(conditions, 400)
                out["condizioni"] = [single] if single else []
        return out

    steps = [s for s in (sanitize_step(item) for item in (raw.get("passi") or [])) if s]
    if len(steps) > MAX_STEPS:
        # Troncamento visibile: un giro a metà strada e' un sintomo di
        # questo limite, non di un guasto.
        LOGGER.warning(
            "Piano troncato da %d a %d passi (MAX_STEPS)",
            len(steps), MAX_STEPS,
        )
        steps = steps[:MAX_STEPS]
    if len(steps) < MIN_STEPS:
        return None

    plan: Dict[str, Any] = {
        "azione": True,
        "obiettivo": _clip(raw.get("obiettivo"), 160) or "Compiere l'azione richiesta da Emi",
        "passi": steps,
        "imprevisto": None,
        "conclusione": _clip(raw.get("conclusione")),
    }

    obstacle = raw.get("imprevisto")
    if isinstance(obstacle, dict):
        question = _clip(obstacle.get("domanda"))
        try:
            after = int(obstacle.get("dopo_passo"))
        except (TypeError, ValueError):
            after = 0
        if question and 1 <= after <= len(steps) - 1:
            resume = [
                s for s in (sanitize_step(item) for item in (obstacle.get("passi_dopo") or [])) if s
            ][:MAX_RESUME_STEPS]
            plan["imprevisto"] = {
                "dopo_passo": after,
                "probabilita": _number(obstacle.get("probabilita"), 0.3, 0.1, 0.6),
                "domanda": question,
                "passi_dopo": resume,
            }
    return plan


def sanitize_judgement(raw: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not isinstance(raw, dict):
        return None
    outcome = _clip(raw.get("esito"), 20).lower()
    if outcome not in ("risolto", "annulla", "non_correlato"):
        return None
    note = _clip(raw.get("nota")) if outcome == "risolto" else ""
    return {"esito": outcome, "nota": note}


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
    ) -> Optional[Dict[str, Any]]:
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
