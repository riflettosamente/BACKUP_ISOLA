# =====================================================================
# ISOLA // Pianificatore delle azioni (linguaggio libero) - Versione 0.12.0-condivisa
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
#
# 0.11.4 — RIPRESA DI UN'ATTIVITA' AUTONOMA SOSPESA
#   (docs/VERIFICA.md, H24 Fase 2, passo 1)
#   valuta_ripresa() -> {"esito": "riprendi"|"abbandona", "motivo": ...}
#   Dice se un'attività autonoma sospesa per la conversazione va ripresa
#   da dove si era fermata oppure abbandonata. UNA chiamata, lo stesso
#   _ask_json, lo stesso _request_lock e la stessa coda a priorita' di
#   sempre: nessun nuovo motore cognitivo, nessun nuovo sistema
#   decisionale, nessun nuovo archivio.
#   L'esito lo gestisce il Controllore: "riprendi" riparte dai passi
#   conservati, "abbandona" chiama cancel() -> resoconto ANNULLATO.
#   Ritorna None quando la decisione non e' utilizzabile: il chiamante
#   assume "riprendi", perche' un errore non deve mai distruggere un
#   lavoro realmente in corso.
#   NON sostituisce ne' judge_reply ne' plan_next_phase: restano per i
#   loro scopi originali.
#
# 0.12.0 — ATTIVITA' CONDIVISA (docs/VERIFICA.md, sez. 2.1)
#   Campo OPZIONALE "condivisa" nell'output di plan_action(): {"azione":
#   true, "obiettivo": "...", "condivisa": false, "passi": [...]}.
#   true SOLO se il messaggio di Emi dichiara esplicitamente che lo fanno
#   INSIEME ("insieme", "tu e io", "a due", "per entrambi", "continuiamo
#   la nostra ..."). Da una richiesta ordinaria -> false. DEFAULT false
#   se il campo manca: nessuna classificazione automatica, quindi un
#   piano vecchio o un modello che non lo produce resta comunque valido.
#   Il campo serve al motore azioni per far sopravvivere l'attivita'
#   alla fine dell'episodio: qui il Pianificatore si limita a esprimerlo.
# =====================================================================

from __future__ import annotations

import json
import logging
import re
import time
import threading
from typing import Any, Dict, List, Optional

import requests


PLANNER_VERSION = "v0.11.1-progressivo"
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
Ricevi UN INGRESSO di tre tipi: (a) un MESSAGGIO DI Emi; (b) una PERCEZIONE AMBIENTALE, per esempio un rumore percepito in casa; (c) un'INIZIATIVA AUTONOMA di Isola, cioè una richiesta interna che Isola fa a se stessa quando Emi non ha chiesto niente. NON presupporre che ogni ingresso sia una richiesta di Emi: nei casi (b) e (c) non lo è (vedi "ORIGINE DEL MESSAGGIO" qui sotto). In tutti e tre i casi decidi UNA cosa: l'ingresso chiede o suggerisce a Isola di COMPIERE un gesto fisico nel suo mondo?

SONO azioni:
1. Richieste esplicite di compiere qualcosa nel mondo di Isola: muoversi, portare, preparare, aprire, pulire, cercare, sistemare, accendere, spostare o manipolare un oggetto.
2. Richieste esplicite di ispezionare o verificare un elemento concreto del mondo fisico quando la risposta richiede davvero un gesto di Isola: per esempio cercare un oggetto, controllare se una porta è chiusa o guardare deliberatamente cosa c'è su un tavolo.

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
- Il Pianificatore NON scrive dialoghi, battute, spiegazioni rivolte a Emi o testi in prima persona. Restituisce soltanto la decisione strutturata e la motivazione tecnica: sarà Isola, nel motore conversazionale, a formulare ogni eventuale risposta.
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
 "passi": [{"testo": "...", "durata": 3, "intent": "muovi", "oggetto": "", "luogo": "cucina"}],
 "imprevisto": null,
 "conclusione": "..."}

Regole:
- Da 5 a 10 passi per le azioni ordinarie (da 3 a 5 per una verifica). Per un giro per la casa o un tragitto lungo puoi usarne fino a 24: non troncare il percorso a metà. Ogni "testo" è una frase in prima persona al presente, con la voce di Isola (femminile), concreta e sensoriale, un solo gesto per passo.
- Non ricevi e non presumere la posizione di Emi: l'unica posizione che conosci è la tua. In un MESSAGGIO DI EMI la destinazione, se c'è, viene SOLO dalle parole che Emi ha scritto; se non te le dice, non inventare un luogo per lei. Se la raggiungi, termina il piano appena Isola è arrivata e concludi con la constatazione dell'arrivo.
- POSIZIONE DI PARTENZA: ricevi "Posizione attuale di Isola (punto di partenza): ...". E' la stanza in cui Isola si trova DAVVERO adesso: usala come punto di partenza di ogni piano. Le azioni locali (prendi, posa, usa, apri, guarda, cerca, parla, aspetta) si svolgono nella stanza in cui si trova: non spostarti per compierle. Usa "intent": "muovi" SOLO quando cambia davvero la stanza, e in quel caso scrivi la destinazione in "luogo". Non inventare spostamenti verso il soggiorno o verso altre stanze. Se la posizione non arriva o non e' riconosciuta, NON assumere alcuna stanza predefinita e NON inventare la posizione di Isola: per le azioni locali lascia "luogo" vuoto, per uno spostamento dichiara solo la destinazione che ti e' stata chiesta.
- ORIGINE DEL MESSAGGIO: ricevi due tipi di ingresso, riconoscibili dall'etichetta. (a) "Messaggio di Emi: ..." è una RICHIESTA di Emi. (b) "Percezione ambientale (...) — NON è un messaggio di Emi: ..." è un RUMORE percepito: NON è una richiesta di nessuno. In caso (b) decidi TU in autonomia: puoi pianificare di raggiungere la provenienza del rumore (la stanza è indicata nello stimolo), oppure rispondere {"azione": false} e non agire affatto. Non attribuire al rumore una volontà di Emi, non fingere che te l'abbia chiesto, non usare il rumore come pretesto per un'azione che non c'entra.
- Nel caso (b) la destinazione è la stanza da cui arriva il rumore, NON la posizione di Emi: Isola va a guardare, non sa già che Emi è lì. Anche in questo caso: azioni dentro la casa, nessun pericolo, nessuna uscita.
- (c) INIZIATIVA AUTONOMA: l'ingresso arriva con l'etichetta "INIZIATIVA AUTONOMA DI ISOLA — NON è una richiesta di Emi" e porta l'ora, la fascia della giornata e la posizione attuale di Isola. Nessuno ha chiesto nulla: è Isola che ha voglia di fare qualcosa. Decidi TU, in totale libertà: puoi scegliere UNA attività semplice e breve che le va adesso (ordinare, preparare qualcosa, mettersi al computer, leggere, annaffiare, rimettere a posto), oppure rispondere {"azione": false} se non le va nulla — va benissimo così, non è un obbligo muoversi. L'attività deve restare dentro la casa, senza pericoli, senza uscire e senza disturbare Emi (Emi non è presente nella stanza, a meno che la posizione non lo dica). Non inventare bisogni fisiologici né emergenze: è tempo libero, non un compito.
- "durata": secondi simulati da 1 a 30.
- "intent": uno tra muovi, prendi, posa, apri, chiudi, usa, aspetta, guarda, cerca, parla, altro. "oggetto" e "luogo" brevi (anche vuoti). Quando il passo si svolge in una stanza o ci porta Isola, usa come "luogo" una delle 8 stanze della casa: soggiorno, cucina, bagno, camera da letto, studio, biblioteca, giardino d'inverno, ingresso.
- "luogo" indica la DESTINAZIONE FISICA — la stanza in cui Isola arriva — SOLO quando "intent" è "muovi". Per tutti gli altri intenti (prendi, posa, usa, apri, guarda, cerca, parla, aspetta) "luogo" dice soltanto in quale stanza si svolge l'azione e NON sposta Isola: puoi lasciarlo vuoto. Un "muovi" senza "luogo" non sposta Isola: se ti sposti, scrivi sempre la stanza di destinazione.
- "imprevisto": usalo solo se è naturale per questa azione (manca qualcosa, qualcosa è chiuso o rotto...). Forma: {"dopo_passo": 3, "probabilita": 0.3, "domanda": "...", "passi_dopo": [ ...da 2 a 5 passi come sopra... ]}. "dopo_passo" è il numero del passo dopo cui emerge il problema. "domanda" descrive in modo neutro e sintetico quale informazione manca: NON formulare una frase rivolta a Emi. "passi_dopo" sostituiscono i passi successivi a "dopo_passo" una volta che Emi ha risolto il problema. Altrimenti "imprevisto": null.
- "condivisa": TRUE soltanto se il messaggio di Emi dice ESPRESSAMENTE che lo fate INSIEME ("insieme", "tu e io", "a due", "per entrambi", "continuiamo la nostra ..."). Una richiesta ordinaria, anche lunga o coinvolta, NON è un'attività condivisa: in caso di dubbio FALSE. Se il campo manca vale false. NON dedurlo da solo: nessuna classificazione automatica.
- "conclusione": un riepilogo fattuale e neutro dell'esito, destinato soltanto al motore e alla memoria; NON scrivere una battuta, un dialogo o una frase in prima persona da mostrare a Emi.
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


RIPRESA_SYSTEM_PROMPT = """Isola stava svolgendo un'attività autonoma quando Emi è tornato a scrivere. L'attività è stata sospesa: da allora nessun passo è stato eseguito, e i passi già completati sono conservati.
Ora Emi ha finito di scrivere e Isola deve decidere se riprendere l'attività da dove si era fermata.
Rispondi SOLO con un JSON: {"esito": "riprendi" | "abbandona", "motivo": "..."}.
- "riprendi" se l'attività ha ancora senso nella situazione attuale.
- "abbandona" solo se non ha più senso, o se la situazione è cambiata a tal punto che portarla a termine sarebbe sbagliato o fuorviante.
- Non stabilisci tu se l'attività è stata completata: lo sa il motore. Qui decidi SOLO se vale la pena riprenderla.
- "motivo" è una riga in italiano per Isola: NON è una battuta per Emi, non scrivere dialoghi e non rivolgerti a nessuno.
- Non menzionare ID, numeri di passo, JSON o termini tecnici.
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
FASCIE_GIORNATA = (
    (5, 9, "prima mattina"),
    (9, 13, "mattina"),
    (13, 17, "pomeriggio"),
    (17, 21, "sera"),
    (21, 24, "notte"),
    (0, 5, "notte fonda"),
)


def fascia_giornata(ora: int) -> str:
    """Fascia della giornata dall'ora locale (es. 'pomeriggio (13-17)')."""
    try:
        h = int(ora) % 24
    except (TypeError, ValueError):
        return "orario sconosciuto"
    for inizio, fine, nome in FASCIE_GIORNATA:
        if inizio <= h < fine:
            return f"{nome} ({inizio:02d}-{fine:02d})"
    return "notte fonda (00-05)"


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


def sanitize_plan(
    raw: Optional[Dict[str, Any]], *,
    min_steps: int = MIN_STEPS,
    max_steps: int = MAX_STEPS,
) -> Optional[Dict[str, Any]]:
    """Restituisce {"azione": False} (con "rifiuto" se la richiesta e'
    stata respinta per principio), un piano valido, oppure None."""
    if not isinstance(raw, dict):
        return None
    if not raw.get("azione"):
        out: Dict[str, Any] = {"azione": False}
        refusal = _clip(raw.get("rifiuto"), 80)
        if refusal:
            out["rifiuto"] = "non_accettata"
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
    if len(steps) > max_steps:
        LOGGER.warning(
            "Piano troncato da %d a %d passi (limite fase)",
            len(steps), max_steps,
        )
        steps = steps[:max_steps]
    if len(steps) < min_steps:
        return None

    plan: Dict[str, Any] = {
        "azione": True,
        # FASE 3: default NEUTRO — un'azione autonoma non deve mai
        # contenere un riferimento a una richiesta di Emi, neppure quando
        # Gemma omette il campo. La distinzione fra i due casi sta nel
        # display di start_generated() (in base a `requester`).
        "obiettivo": _clip(raw.get("obiettivo"), 160) or "Compiere l'azione",
        "obiettivo_fase": _clip(raw.get("obiettivo_fase"), 160),
        # 0.12.0 — attivita' condivisa: SOLO un valore booleano esplicito.
        # Default False: un piano senza il campo (modello vecchio, campo
        # omesso, dubbio) NON viene mai promosso a condiviso. Nessuna
        # classificazione automatica (docs/VERIFICA.md sez. 2.1).
        "condivisa": bool(raw.get("condivisa", False)),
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


def sanitize_ripresa(raw: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Pulisce la risposta di valuta_ripresa(): None se non e' utilizzabile.

    Stesso schema di sanitize_judgement: due soli esiti ammessi, nessuna
    spiegazione, nessun markdown. "motivo" e' per Isola, non per la chat.
    """
    if not isinstance(raw, dict):
        return None
    outcome = _clip(raw.get("esito"), 20).lower()
    if outcome not in ("riprendi", "abbandona"):
        return None
    return {"esito": outcome, "motivo": _clip(raw.get("motivo"), 300)}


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
        # Il lock vive nel Pianificatore, quindi serializza anche richieste
        # provenienti da Controllore, rumori e iniziative autonome.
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
        origine: str = "Emi",
        posizione: str = "",
        fase_progressiva: bool = False,
    ) -> Optional[Dict[str, Any]]:
        # FASE 6: `posizione` e' la SOLO posizione di Isola (punto di
        # partenza). Non contiene e non deve contenere quella di Emi.
        # Tre modalita' esplicite di ingresso (docs/VERIFICA.md sez.18, 59):
        #   origine="Emi"        -> richiesta di Emi (default, testo di sempre)
        #   origine="iniziativa" -> FASE H24-1: iniziativa autonoma di Isola
        #   altro                -> percezione ambientale (rumore)
        # In nessun caso l'ingresso va confuso con una richiesta di Emi.
        """None = errore (LM Studio non raggiungibile o risposta inutilizzabile).
        prior_refusal: rifiuto precedente sullo stesso intento, quando
        era rivalutabile: viene allegato per una rivalutazione contestuale.
        conversation: battute recenti della chat (ruoli conservati), così
        la decisione avviene sulla stessa realta' che vede la conversazione."""
        system = PLAN_SYSTEM_PROMPT
        if fase_progressiva:
            system += """

MODALITÀ PROGRESSIVA — PRIMA FASE SOLTANTO:
Questa richiesta sarà svolta per fasi. Conserva l'obiettivo complessivo,
ma NON progettare tutta l'attività e NON anticipare gesti successivi.
Questa regola prevale sulla regola generale dei 5-10 passi descritta
sopra. Decidi esclusivamente la prima fase necessaria, composta da 1 a 3
passi concreti e consecutivi. Se occorre raggiungere un'altra stanza, questa
prima fase deve limitarsi al tragitto e all'arrivo: il compito nella
stanza sarà valutato soltanto dopo l'arrivo.
Usa lo stesso formato JSON dell'azione, aggiungendo "obiettivo_fase"
con una descrizione breve della sola fase. "obiettivo" resta l'obiettivo
complessivo. Imprevisto deve essere null: gli ostacoli saranno rivalutati
quando si presenteranno. Non inserire passi che appartengono a fasi future.
"""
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
        if origine == "Emi":
            user += f"Messaggio di Emi:\n{_clip(message, 600)}"
        elif origine == "iniziativa":
            # FASE H24-1 — iniziativa autonoma: NON una richiesta di Emi
            # e NON una percezione ambientale. Ora, fascia e posizione
            # (gia' sopra) sono il contesto; la scelta e' libera.
            adesso = time.localtime()
            user += (
                "INIZIATIVA AUTONOMA DI ISOLA — NON è una richiesta di Emi: "
                "nessuno ha chiesto niente, Emi non sa nemmeno che sta per "
                "fare qualcosa.\n"
                f"Adesso: {time.strftime('%H:%M', adesso)} — "
                f"{fascia_giornata(adesso.tm_hour)}.\n"
                "Decidi tu, in piena libertà, se va fatto qualcosa: una sola "
                "attività semplice e breve che va bene a quest'ora, oppure "
                'nessuna ("azione": false — è una risposta perfetta).\n'
                f"Spunto di Isola:\n{_clip(message, 600)}"
            )
        else:
            # FASE 3 — NON e' un messaggio di Emi: e' una PERCEZIONE (un
            # rumore). Senza questa distinzione il piano fingerebbe una
            # richiesta che Emi non ha mai fatto.
            user += (f"Percezione ambientale ({origine}) — NON e' un "
                     f"messaggio di Emi:\n{_clip(message, 600)}")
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
        plan = sanitize_plan(
            raw, min_steps=1 if fase_progressiva else MIN_STEPS,
            max_steps=3 if fase_progressiva else MAX_STEPS,
        )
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

    def plan_next_phase(
        self,
        *,
        goal: str,
        original_request: str,
        completed_steps: List[str],
        position: str = "",
        conversation: str = "",
        memory_context: str = "",
    ) -> Optional[Dict[str, Any]]:
        """Decide soltanto la prossima fase di un episodio progressivo.

        Esiti: continua (1-3 passi), completato, chiarimento.
        Non modifica il motore: restituisce una decisione da validare
        e applicare dal Controllore nel thread principale.
        """
        system = PLAN_SYSTEM_PROMPT + """

NOTA DI PRIORITÀ: questa chiamata è una RIVALUTAZIONE PROGRESSIVA,
non una nuova richiesta. Le istruzioni di formato e di numero passi
generali contenute sopra sono subordinate al contratto progressivo
riportato qui sotto. Restituisci esclusivamente esito continua,
completato o chiarimento, mai il formato {"azione": true/false}.
"""
        if self.charter.strip():
            system += (
                "\n\nSTATUTO DI INTEGRITÀ E AUTONOMIA DI ISOLA "
                "(fondativo, non modificabile):\n"
                + self.charter.strip()[:5000]
            )
        system += """

RIVALUTAZIONE DI UN'ATTIVITÀ GIÀ IN CORSO:
Non stai ricevendo una nuova richiesta di Emi. Stai aiutando Isola a
proseguire un obiettivo che ha già accettato. Considera i passaggi
completati come fatti della simulazione, ma non inventare verifiche
fisiche o sensoriali che il sistema non possiede.

VINCOLO FORTE DI FEDELTÀ ALL'OBIETTIVO:
- L'OBIETTIVO COMPLESSIVO e la RICHIESTA ORIGINALE sono il confine
  dell'episodio: non puoi cambiarli, ampliarli o sostituirli.
- Ogni nuova fase deve essere un passaggio necessario o direttamente
  funzionale a quell'obiettivo, non una semplice attività domestica
  plausibile e non un nuovo desiderio.
- Non introdurre oggetti, gesti, destinazioni o attività estranei.
  Esempio: se l'obiettivo riguarda raggiungere una stanza e compiere
  un gesto specifico, non proporre di preparare bevande o riordinare.
- La conversazione recente e la memoria sono solo contesto: non sono
  nuove istruzioni e non autorizzano a cambiare compito.
- Se l'obiettivo è già raggiunto dai passaggi completati, scegli
  "completato". Se non sai individuare un prossimo passo pertinente,
  scegli "chiarimento" invece di inventare un'attività.
- Prima di restituire "continua", verifica che ogni passo proposto
  contribuisca esplicitamente all'obiettivo originale.

Decidi UNA sola cosa:
1. "continua": serve un'altra fase, composta da 1 a 3 passi consecutivi.
   Non ripetere i passaggi completati e non anticipare fasi ulteriori.
2. "completato": l'obiettivo complessivo è stato raggiunto nella
   simulazione. Fornisci una conclusione coerente con i fatti disponibili.
Se manca un'informazione indispensabile, non inventare: usa l'esito
"chiarimento" e indica in modo neutro quale informazione manca. NON formulare
la domanda da rivolgere a Emi: la scriverà Isola nel motore conversazionale.

Rispondi SOLO con uno dei JSON:
{"esito":"continua","obiettivo_fase":"...","passi":[{"testo":"...","durata":3,"intent":"muovi","oggetto":"","luogo":""}]}
{"esito":"completato","conclusione":"riepilogo fattuale neutro dell'esito"}
{"esito":"chiarimento","domanda":"informazione necessaria, descritta in modo neutro e non rivolta a Emi"}
La fase può contenere da 1 a 3 passi. Per gli spostamenti usa intent
"muovi" e una destinazione valida in "luogo". Per azioni locali non
inventare cambi di stanza. Non dichiarare completato un compito solo
perché hai esaurito le idee. Se manca un'informazione indispensabile,
usa "chiarimento". Nessuna nuova richiesta di Emi deve essere dedotta
dal contesto.
"""
        righe = [
            "OBIETTIVO COMPLESSIVO: " + _clip(goal, 300),
            "RICHIESTA ORIGINALE DI EMI: " + _clip(original_request, 600),
            "POSIZIONE ATTUALE DI ISOLA: " + (_clip(position, 80) or "non disponibile"),
            "PASSAGGI GIÀ COMPLETATI NELLA SIMULAZIONE:",
        ]
        righe.extend(
            f"- {_clip(item, 280)}" for item in completed_steps[-30:]
        )
        if memory_context.strip():
            righe.extend([
                "CONTESTO DI MEMORIA DISPONIBILE (non confondere con prove fisiche):",
                memory_context.strip()[:1800],
            ])
        if conversation.strip():
            righe.extend([
                "CONVERSAZIONE RECENTE:",
                conversation.strip()[:1200],
            ])
        raw = self._ask_json(
            system, "\n".join(righe), budgets=(900, 1400), temperature=0.45
        )
        if not isinstance(raw, dict):
            return None
        esito = _clip(raw.get("esito"), 24).lower()
        if esito == "completato":
            conclusione = _clip(raw.get("conclusione"), 300)
            return ({"esito": "completato", "conclusione": conclusione}
                    if conclusione else None)
        if esito == "chiarimento":
            domanda = _clip(raw.get("domanda"), 300)
            return {"esito": "chiarimento", "domanda": domanda} if domanda else None
        if esito != "continua":
            return None
        passi = [
            step for step in (sanitize_step(item) for item in (raw.get("passi") or []))
            if step
        ][:3]
        if not passi:
            return None
        return {
            "esito": "continua",
            "obiettivo_fase": _clip(raw.get("obiettivo_fase"), 160)
                              or "Proseguire verso l'obiettivo",
            "passi": passi,
        }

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

    def valuta_ripresa(
        self,
        *,
        obiettivo: str,
        passi_fatti: List[str],
        passi_mancanti: List[str],
        conversazione: str = "",
    ) -> Optional[Dict[str, Any]]:
        """Riprendere o abbandonare un'attività autonoma sospesa (H24 F2).

        CHIAMA: Controllore, al riposo, dopo ATTESA_RIPRESA_S di silenzio.
        NON decide se l'attività e' stata completata: quello lo sa il motore.
        Qui decide SOLO se vale la pena riprenderla.

        Ritorna {"esito": "riprendi"|"abbandona", "motivo": str} oppure
        None quando la chiamata fallisce, il JSON non e' valido o la
        risposta non e' interpretabile. Il chiamante in quel caso assume
        "riprendi": un errore di valutazione non deve mai far perdere un
        lavoro realmente in corso.

        Un solo turno planner alla volta (stesso _request_lock di
        plan_action/judge_reply): se la chat arriva durante la chiamata,
        la priorita' 0 la annulla e qui torna None -> "riprendi".
        """
        user = ""
        if conversazione.strip():
            user += (
                "Contesto recente della conversazione:\n"
                + _clip(conversazione, 1200)
                + "\n\n---\n\n"
            )
        user += (
            "Attività sospesa — obiettivo: "
            + _clip(obiettivo, 200)
            + "\n"
            + f"Passi già completati ({len(passi_fatti)}): "
            + _clip("; ".join(str(p) for p in passi_fatti), 500)
            + "\n"
            + f"Passi ancora da eseguire ({len(passi_mancanti)}): "
            + _clip("; ".join(str(p) for p in passi_mancanti), 500)
            + "\n\nEmi ha finito di scrivere. Decidi se riprendere da dove "
            "si era fermata, oppure abbandonare."
        )
        try:
            raw = self._ask_json(
                RIPRESA_SYSTEM_PROMPT, user, budgets=(300, 600), temperature=0.2
            )
        except Exception:  # noqa: BLE001 — nessuna eccezione deve uscire da qui
            # Il chiamante ha un try/finally sul thread, ma un errore non
            # deve comunque mai trasformarsi in "nessuna decisione" senza
            # essere visto: si logga e si torna None -> "riprendi".
            LOGGER.exception("valuta_ripresa: chiamata fallita")
            return None
        return sanitize_ripresa(raw)
