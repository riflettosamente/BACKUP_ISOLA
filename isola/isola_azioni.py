"""
ISOLA // Motore delle azioni (simulazione narrativa) - v0.9.7
version: 0.9.7

0.9.7 — SCRITTURA ATOMICA DELLA POSIZIONE (docs/VERIFICA.md, A1)
  _aggiorna_stanza() scrive isola_stato_corporeo.txt con temp + fsync +
  os.replace, lo stesso schema di isola_memoria. Prima si usava
  write_text, che TRONCA prima di scrivere: un lettore su un altro
  thread (ponte, rumore, rivalutazione) poteva osservare un file vuoto
  e tornare "posizione_sconosciuta" pur con Isola nel file.
  Nessun cambi a logica, movimenti o matrice.

FASE 4 / Punto 2: il motore aggiorna isola_stato_corporeo.txt quando un
passo nomina una stanza (vedi _aggiorna_stanza). Senza uploads_dir non
scrive nulla (uso standalone).
"""
# =====================================================================
# Modulo autonomo: nessun inventario del mondo, nessuna persistenza di
# oggetti, nessuna dipendenza esterna oltre la libreria standard.
#
# Le azioni NON verificano uno stato fisico reale: vengono raccontate.
# Il motore è GENERICO: non conosce scenari specifici (niente caffè
# cablato). Riceve un piano gia' pronto dal pianificatore (Gemma via
# isola_pianificatore) e lo esegue passo per passo. L'eventuale
# imprevisto è descritto dal piano stesso e scatta in modo simulato.
#
# L'episodio vive in memoria: a ogni avvio Isola riparte pulita.
#
# Contratto per l'interfaccia (invariato):
#   begin_current_step()    -> mostra l'azione e dà la durata reale
#   complete_current_step() -> conclude il passo e avanza
#
# Forma del piano (prodotto e validato da isola_pianificatore):
#   {
#     "obiettivo": "Portare un bicchiere d'acqua a Emi",
#     "passi": [{"testo": "...", "durata": 3, "intent": "muovi",
#                "oggetto": "", "luogo": "cucina"}, ...],
#     "imprevisto": {"dopo_passo": 3, "probabilita": 0.3,
#                    "domanda": "...", "passi_dopo": [ ... ]}  | None,
#     "conclusione": "..."
#   }
# =====================================================================

from __future__ import annotations

import json
import logging
import os
import random
import re
import uuid
import unicodedata
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional

from isola_cognitive_engine import resolve_house_room, room_chat_label

LOGGER = logging.getLogger("isola.azioni")


ACTION_ENGINE_VERSION = "v0.9.6"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class EpisodeStatus(str, Enum):
    IN_PROGRESS = "IN_CORSO"
    WAITING_EMI = "IN_ATTESA_DI_EMI"
    WAITING_DECISION = "IN_ATTESA_DI_DECISIONE"
    COMPLETED = "COMPLETATO"
    CANCELLED = "ANNULLATO"


TERMINAL_STATUSES = {EpisodeStatus.COMPLETED.value, EpisodeStatus.CANCELLED.value}
MAX_PROGRESSIVE_PHASES = 5
_PHASE_STOPWORDS = {
    "alla", "allo", "alle", "agli", "della", "dello", "delle", "degli",
    "nella", "nello", "nelle", "negli", "verso", "dentro", "fuori",
    "per", "con", "senza", "sulla", "sullo", "sulle", "sugli", "che",
    "come", "quindi", "ancora", "adesso", "ora", "poi", "fare", "faccio",
    "inizio", "iniziare", "comincio", "continuo", "proseguo", "passo",
    "fase", "azione", "attivita", "obiettivo", "fisicamente", "davvero",
    "mi", "me", "io", "il", "lo", "la", "i", "gli", "le", "un", "una",
    "uno", "di", "da", "in", "a", "e", "ed", "o", "al", "del", "dalla",
    "dallo", "dai", "dalle", "suo", "sua", "sue", "suoi", "mio", "mia",
    "miei", "mie", "isola", "emi", "stanza", "spostarmi", "spostarsi",
    "muovermi", "muoversi", "camminare", "raggiungere",
}


def _phase_tokens(text: str) -> set[str]:
    normalizzato = unicodedata.normalize("NFKD", str(text or "").lower())
    normalizzato = "".join(
        char for char in normalizzato if not unicodedata.combining(char)
    )
    return {
        token for token in re.findall(r"[a-z0-9]+", normalizzato)
        if len(token) >= 3 and token not in _PHASE_STOPWORDS
    }


def _phase_similarity(first: str, second: str) -> float:
    a, b = _phase_tokens(first), _phase_tokens(second)
    if len(a) < 2 or len(b) < 2:
        return 0.0
    common = len(a & b)
    return max(common / len(a | b), common / min(len(a), len(b)))

def _phase_matches_goal(goal: str, request: str, phase: str,
                       steps: List[Dict[str, Any]]) -> bool:
    """Rifiuta fasi senza alcun legame lessicale col compito accettato.

    E' un controllo conservativo: se il legame non e' riconoscibile dai
    dati disponibili, la fase non viene eseguita. Non prova il successo
    fisico e non sostituisce la valutazione di Gemma.
    """
    obiettivo = _phase_tokens(" ".join((goal, request)))
    if not obiettivo:
        return True
    dettagli = [phase]
    for step in steps:
        dettagli.append(str(step.get("display") or ""))
        meta = step.get("meta") or {}
        if isinstance(meta, dict):
            dettagli.extend(str(meta.get(k) or "") for k in ("oggetto", "luogo"))
    proposta = _phase_tokens(" ".join(dettagli))
    return not proposta or bool(obiettivo & proposta)


@dataclass
class ActionStep:
    kind: str
    display: str
    duration: float
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    # Facoltativo: intent/oggetto/luogo del passo. Oggi ignorato, domani
    # lo leggera' l'ambiente virtuale (Python Arcade).
    meta: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ActionEvent:
    ok: bool
    event_type: str
    status: str
    display: str
    episode_id: Optional[str] = None
    step_id: Optional[str] = None
    duration_simulated: float = 0.0
    duration_real: Optional[float] = 0.0
    progress_current: int = 0
    progress_total: int = 0
    reason: str = ""
    meta: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class IsolaActionEngine:
    """Sequenziatore narrativo generico: esegue i piani del pianificatore."""

    def __init__(
        self,
        *,
        time_scale: float = 8.0,
        rng: Optional[random.Random] = None,
        uploads_dir: Optional[Path] = None,
    ):
        # time_scale: quanti secondi simulati passano per ogni secondo reale.
        self.time_scale = max(0.1, float(time_scale))
        self.rng = rng or random.Random()
        self._sim_seconds = 0.0
        self._episode: Optional[Dict[str, Any]] = None
        # cartella di uploads: serve per aggiornare la posizione di Isola
        # quando un passo nomina una stanza (vedi _aggiorna_stanza).
        # None = nessuna scrittura (uso standalone, senza shell).
        self.uploads_dir = Path(uploads_dir) if uploads_dir else None

    # -----------------------------------------------------------------
    # Accesso e tempo
    # -----------------------------------------------------------------
    @property
    def episode(self) -> Optional[Dict[str, Any]]:
        return self._episode

    @property
    def sim_seconds(self) -> float:
        return self._sim_seconds

    def real_seconds_for(self, simulated_seconds: float) -> float:
        return max(0.0, float(simulated_seconds)) / self.time_scale

    # -----------------------------------------------------------------
    # Vista corrente per l'interfaccia
    # -----------------------------------------------------------------
    def current_view(self) -> Dict[str, Any]:
        episode = self._episode
        if not episode:
            return {
                "status": "NESSUNA_AZIONE",
                "display": "Nessuna azione fisica in corso.",
                "episode_id": None,
                "goal": None,
                "progress_current": 0,
                "progress_total": 0,
                "waiting": None,
            }
        waiting = episode.get("waiting")
        staged = bool(episode.get("staged"))
        status = episode.get("status", "SCONOSCIUTO")
        step = None if waiting or status == EpisodeStatus.WAITING_DECISION.value else self._current_step()
        if waiting:
            display = waiting.get("display", "Attendo Emi.")
        elif status == EpisodeStatus.WAITING_DECISION.value:
            display = episode.get(
                "decision_display",
                "Fase completata. Sto valutando come proseguire.",
            )
        else:
            display = step.display if step else episode.get("final_display", "Azione conclusa.")
        completati = list(episode.get("completed_steps") or [])
        indice = int(episode.get("current_index", 0))
        totale_fase = len(episode.get("plan", []))
        progress = len(completati) + min(indice, totale_fase)
        return {
            "status": status,
            "display": display,
            "episode_id": episode["id"],
            "goal": episode["goal"],
            "progress_current": progress if staged else min(
                indice + (0 if waiting else 1), totale_fase),
            # In modalità progressiva il totale futuro è sconosciuto:
            # non fingiamo di conoscere in anticipo tutti i passaggi.
            "progress_total": 0 if staged else totale_fase,
            "waiting": waiting,
            "meta": dict(step.meta) if step else {},
            "staged": staged,
            "phase_number": int(episode.get("phase_number", 0)),
            "completed_steps": completati,
            "phase_goal": str(episode.get("phase_goal") or ""),
        }

    # -----------------------------------------------------------------
    # Costruzione dei passi
    # -----------------------------------------------------------------
    @staticmethod
    def _step(kind: str, display: str, duration: float) -> Dict[str, Any]:
        return ActionStep(kind=kind, display=display, duration=duration).to_dict()

    @staticmethod
    def _step_from_plan(raw: Dict[str, Any]) -> Dict[str, Any]:
        return ActionStep(
            kind="racconto",
            display=str(raw.get("testo", "")),
            duration=float(raw.get("durata", 3.0)),
            meta={
                "intent": raw.get("intent", "altro"),
                "oggetto": raw.get("oggetto", ""),
                "luogo": raw.get("luogo", ""),
            },
        ).to_dict()

    def _event(
        self,
        ok: bool,
        event_type: str,
        display: str,
        *,
        reason: str = "",
        step: Optional[ActionStep] = None,
    ) -> ActionEvent:
        episode = self._episode
        total = len(episode.get("plan", [])) if episode else 0
        current = int(episode.get("current_index", 0)) if episode else 0
        completed = event_type in {
            "STEP_COMPLETED",
            "WAITING_EMI",
            "EPISODE_COMPLETED",
            "EPISODE_CANCELLED",
        }
        progress = current if completed else current + 1
        return ActionEvent(
            ok=ok,
            event_type=event_type,
            status=episode.get("status", "NESSUNA_AZIONE") if episode else "NESSUNA_AZIONE",
            display=display,
            episode_id=episode.get("id") if episode else None,
            step_id=step.id if step else None,
            duration_simulated=step.duration if step else 0.0,
            duration_real=self.real_seconds_for(step.duration) if step else 0.0,
            progress_current=min(progress, total) if total else 0,
            progress_total=total,
            reason=reason,
            meta=dict(step.meta) if step else {},
        )

    # -----------------------------------------------------------------
    # Avvio di un'azione da un piano generato (e gia' validato)
    # -----------------------------------------------------------------
    def start_generated(self, plan: Dict[str, Any], requester: str = "emi",
                        richiesta: str = "") -> ActionEvent:
        # FASE 7: la richiesta ORIGINALE viaggia con l'episodio, cosi' il
        # resoconto salvato in memoria resta fedele ai dati reali.
        """Avvia un episodio da un piano gia' validato dal pianificatore.

        L'eventuale imprevisto e' deciso ORA, in modo simulato: se scatta,
        l'episodio si ferma dopo il passo indicato e fa la domanda a Emi.
        """
        if self._episode and self._episode.get("status") not in TERMINAL_STATUSES:
            return self._event(
                False, "EPISODE_REJECTED",
                "Sto già facendo qualcosa: finisco prima questo.",
                reason="active_episode",
            )
        steps = [self._step_from_plan(item) for item in plan.get("passi", [])]
        if not steps:
            return self._event(
                False, "EPISODE_REJECTED", "Non so da dove cominciare.", reason="empty_plan"
            )

        obstacle = None
        raw_obstacle = plan.get("imprevisto")
        if isinstance(raw_obstacle, dict):
            # Difensivo: il pianificatore valida gia', ma non ci fidiamo ciecamente.
            try:
                after = int(raw_obstacle.get("dopo_passo"))
            except (TypeError, ValueError):
                after = 0
            question = str(raw_obstacle.get("domanda") or "").strip()
            if question and 1 <= after <= len(steps) - 1:
                if self.rng.random() < float(raw_obstacle.get("probabilita", 0.3)):
                    resume = [
                        self._step_from_plan(item)
                        for item in raw_obstacle.get("passi_dopo", [])
                    ] or steps[after:]
                    obstacle = {
                        "after": after,
                        "question": question,
                        "resume_plan": resume,
                        "fired": False,
                    }
                    steps = steps[:after]

        # FASE 3: `requester` distingue le azioni GENERATE DA ISOLA da
        # quelle richieste da Emi. Un'azione nata da una percezione non
        # e' la risposta a una richiesta: il testo non puo' dirla.
        autonomo = requester != "emi"
        goal = str(plan.get("obiettivo") or "").strip() or (
            "Compiere l'azione decisa da Isola" if autonomo
            else "Compiere l'azione richiesta da Emi"
        )
        self._episode = {
            "id": uuid.uuid4().hex,
            "type": "GENERATA",
            "goal": goal,
            "requester": requester,
            "richiesta": str(richiesta or ""),
            "status": EpisodeStatus.IN_PROGRESS.value,
            "created_at": utc_now(),
            "plan": steps,
            "current_index": 0,
            "step_started": False,
            "waiting": None,
            "obstacle": obstacle,
            "completion_text": plan.get("conclusione") or None,
            "final_display": None,
        }
        avvio = (f"Vado a vedere: {goal}" if autonomo
                 else f"Accolgo la richiesta di Emi: {goal}")
        return self._event(True, "EPISODE_CREATED", avvio)

    def start_staged(self, goal: str, requester: str = "emi",
                     richiesta: str = "", partenza: str = "",
                     posizione_emi: str = "", ritorno: str = "") -> ActionEvent:
        """Crea un episodio progressivo senza pre-caricare i gesti futuri.

        L'obiettivo resta stabile nell'episodio. Le fasi operative vengono
        aggiunte solo dopo una nuova decisione, tramite append_phase().
        """
        if self._episode and self._episode.get("status") not in TERMINAL_STATUSES:
            return self._event(
                False, "EPISODE_REJECTED",
                "Sto già facendo qualcosa: finisco prima questo.",
                reason="active_episode",
            )
        obiettivo = str(goal or "").strip()
        if not obiettivo:
            return self._event(
                False, "EPISODE_REJECTED",
                "Non ho un obiettivo da conservare.",
                reason="empty_goal",
            )
        self._episode = {
            "id": uuid.uuid4().hex,
            "type": "STAGED",
            "goal": obiettivo,
            "requester": requester,
            "richiesta": str(richiesta or ""),
            "partenza": str(partenza or ""),
            "posizione_emi": str(posizione_emi or ""),
            "ritorno": str(ritorno or ""),
            "status": EpisodeStatus.WAITING_DECISION.value,
            "created_at": utc_now(),
            "plan": [],
            "current_index": 0,
            "step_started": False,
            "waiting": None,
            "obstacle": None,
            "completion_text": None,
            "final_display": None,
            "staged": True,
            "phase_number": 0,
            "phase_goal": "",
            "completed_steps": [],
            "completed_phases": [],
            "finish_after_phase": False,
            "waiting": None,
            "decision_display": (
                "Obiettivo conservato. In attesa della prima decisione operativa."
            ),
        }
        return self._event(
            True, "STAGED_EPISODE_CREATED",
            self._episode["decision_display"],
        )

    def append_phase(self, plan: Dict[str, Any]) -> ActionEvent:
        """Aggiunge soltanto la fase appena decisa a un episodio progressivo."""
        episode = self._episode
        if not episode or not episode.get("staged"):
            return self._event(
                False, "PHASE_REJECTED",
                "Non esiste un'attività progressiva da proseguire.",
                reason="not_staged",
            )
        if episode.get("status") != EpisodeStatus.WAITING_DECISION.value:
            return self._event(
                False, "PHASE_REJECTED",
                "Devo prima terminare la fase corrente.",
                reason="phase_not_ready",
            )
        raw_steps = plan.get("passi", []) if isinstance(plan, dict) else []
        steps = [
            self._step_from_plan(item)
            for item in raw_steps if isinstance(item, dict)
            and str(item.get("testo") or "").strip()
        ]
        if not steps:
            return self._event(
                False, "PHASE_REJECTED",
                "La nuova decisione non contiene un passo eseguibile.",
                reason="empty_phase",
            )
        phase_number = int(episode.get("phase_number", 0))
        if phase_number >= MAX_PROGRESSIVE_PHASES:
            return self._event(
                False, "PHASE_REJECTED",
                f"Limite di {MAX_PROGRESSIVE_PHASES} fasi raggiunto.",
                reason="phase_limit",
            )
        goal_fase = str(
            plan.get("obiettivo_fase") or plan.get("obiettivo") or ""
        ).strip()
        if not plan.get("_finale") and not _phase_matches_goal(
            str(episode.get("goal") or ""),
            str(episode.get("richiesta") or ""),
            goal_fase, steps,
        ):
            LOGGER.warning(
                "Fase fuori obiettivo rifiutata: obiettivo=%s | fase=%s",
                str(episode.get("goal") or "")[:120], goal_fase[:120],
            )
            return self._event(
                False, "PHASE_REJECTED",
                "La nuova fase non risulta collegata alla richiesta iniziale. Mi fermo senza eseguirla.",
                reason="goal_mismatch",
            )
        candidato = " ".join(
            [goal_fase] + [str(step.get("display") or "") for step in steps]
        )
        for precedente in episode.get("completed_phases", []):
            testo_precedente = str(precedente.get("text") or "")
            similarita = _phase_similarity(candidato, testo_precedente)
            if similarita >= 0.38:
                LOGGER.warning(
                    "Fase ripetitiva rifiutata (similarita %.2f): %s",
                    similarita, goal_fase[:120],
                )
                return self._event(
                    False, "PHASE_REJECTED",
                    "Questa fase ripete un'attività già svolta. Mi fermo per evitare di girare in tondo.",
                    reason="repeated_phase",
                )
        episode["phase_number"] = phase_number + 1
        episode["phase_goal"] = goal_fase
        episode["finish_after_phase"] = bool(plan.get("_finale", False))
        episode["plan"] = steps
        episode["current_index"] = 0
        episode["step_started"] = False
        episode["waiting"] = None
        episode["status"] = EpisodeStatus.IN_PROGRESS.value
        episode["decision_display"] = ""
        if plan.get("conclusione"):
            episode["completion_text"] = str(plan.get("conclusione")).strip()
        return self._event(
            True, "PHASE_STARTED",
            episode["phase_goal"] or f"Avvio fase {episode['phase_number']}",
        )

    def wait_staged_for_emi(self, question: str) -> ActionEvent:
        """Sospende la decisione progressiva in attesa di una risposta di Emi."""
        episode = self._episode
        if not episode or not episode.get("staged") or episode.get("status") != EpisodeStatus.WAITING_DECISION.value:
            return self._event(False, "WAIT_REJECTED", "Non posso chiedere chiarimenti ora.")
        domanda = str(question or "").strip()
        if not domanda:
            return self._event(False, "WAIT_REJECTED", "La domanda è vuota.")
        episode["status"] = EpisodeStatus.WAITING_EMI.value
        episode["waiting"] = {
            "type": "CHIARIMENTO_PROGRESSIVO",
            "since": utc_now(),
            "display": domanda,
        }
        return self._event(True, "WAITING_EMI", domanda)

    def resume_staged_decision(self, note: str = "") -> ActionEvent:
        """La risposta di Emi riapre la decisione, non riavvia l'episodio."""
        episode = self._episode
        waiting = (episode or {}).get("waiting") or {}
        if (
            not episode or not episode.get("staged")
            or episode.get("status") != EpisodeStatus.WAITING_EMI.value
            or waiting.get("type") != "CHIARIMENTO_PROGRESSIVO"
        ):
            return self._event(False, "RESUME_REJECTED", "Non attendo un chiarimento.")
        episode["waiting"] = None
        episode["decision_note"] = str(note or "").strip()
        episode["status"] = EpisodeStatus.WAITING_DECISION.value
        return self._event(True, "DECISION_RESUMED", "Ho ricevuto la risposta di Emi.")

    def finish_staged(self, display: str = "") -> ActionEvent:
        """Conclude l'obiettivo dopo che il decisore non richiede altre fasi."""
        episode = self._episode
        if (
            not episode or not episode.get("staged")
            or episode.get("status") != EpisodeStatus.WAITING_DECISION.value
        ):
            return self._event(
                False, "FINISH_REJECTED",
                "L'attività non è pronta per essere conclusa.",
                reason="not_waiting_decision",
            )
        if not episode.get("completed_steps"):
            return self._event(
                False, "FINISH_REJECTED",
                "Non è stato ancora completato alcun passo.",
                reason="nothing_completed",
            )
        episode["status"] = EpisodeStatus.COMPLETED.value
        episode["final_display"] = (
            str(display or "").strip()
            or episode.get("completion_text")
            or "Obiettivo completato."
        )
        return self._event(True, "EPISODE_COMPLETED", episode["final_display"])

    def resume_generated(self, note: str = "") -> ActionEvent:
        """Emi ha risolto l'imprevisto di un'azione: si riprende."""
        episode = self._episode
        waiting = (episode or {}).get("waiting") or {}
        if (
            not episode
            or episode.get("status") != EpisodeStatus.WAITING_EMI.value
            or waiting.get("type") != "RISOLUZIONE"
        ):
            return self._event(
                False, "RESUME_REJECTED",
                "Non sto aspettando nulla in questo momento.",
                reason="not_waiting",
            )
        obstacle = episode.get("obstacle") or {}
        if note:
            episode["plan"].append(self._step("racconto", note, 2.0))
        episode["plan"].extend(obstacle.get("resume_plan") or [])
        episode["waiting"] = None
        episode["status"] = EpisodeStatus.IN_PROGRESS.value
        return self._event(
            True, "RESUMED",
            note or "Emi mi aiuta: riprendo da dove mi ero fermata.",
        )

    def cancel(self, reason: str = "Annullato da Emi") -> ActionEvent:
        episode = self._episode
        if not episode or episode.get("status") in TERMINAL_STATUSES:
            return self._event(
                False, "CANCEL_REJECTED",
                "Non c'è un'azione da annullare.",
                reason="nothing_active",
            )
        episode["status"] = EpisodeStatus.CANCELLED.value
        episode["waiting"] = None
        episode["step_started"] = False
        episode["final_display"] = "Interrompo l'azione e resto in attesa."
        return self._event(True, "EPISODE_CANCELLED", episode["final_display"], reason=reason)

    # -----------------------------------------------------------------
    # Esecuzione non bloccante
    # -----------------------------------------------------------------
    def _current_step(self) -> Optional[ActionStep]:
        episode = self._episode
        if not episode:
            return None
        index = int(episode.get("current_index", 0))
        plan = episode.get("plan", [])
        if 0 <= index < len(plan):
            return ActionStep(**plan[index])
        return None

    def begin_current_step(self) -> ActionEvent:
        episode = self._episode
        if not episode:
            return self._event(False, "NO_EPISODE", "Nessuna azione da eseguire.")
        if episode["status"] == EpisodeStatus.WAITING_EMI.value:
            return self._event(
                False, "WAITING_EMI", episode["waiting"]["display"], reason="waiting_emi"
            )
        if episode["status"] != EpisodeStatus.IN_PROGRESS.value:
            return self._event(
                False, "EPISODE_NOT_RUNNABLE",
                "L'episodio non può avanzare nel suo stato attuale.",
                reason=episode["status"],
            )
        step = self._current_step()
        if not step:
            return self._complete_episode()
        if episode.get("step_started"):
            return self._event(True, "STEP_ALREADY_STARTED", step.display, step=step)
        episode["step_started"] = True
        return self._event(True, "STEP_STARTED", step.display, step=step)

    def _aggiorna_stanza(self, step: "ActionStep") -> None:
        """La posizione di Isola cambia SOLO con un passo di MOVIMENTO.

        Regole (docs/VERIFICA.md sez.24):
          1. solo intent == "muovi" puo' muovere Isola;
          2. la destinazione viene SOLO da meta["luogo"];
          3. MAI dedotta dal testo descrittivo del passo;
          4. luogo vuoto o non riconosciuto -> posizione INVARIATA;
          5. per i passi locali (prendi, posa, usa...) luogo e' il posto
             in cui si svolge l'azione, NON una destinazione: qui viene
             ignorato del tutto.

        Aggiorna isola_stato_corporeo.txt, che e' la FONTE sia per la UI
        (SEZ-05/06) sia per il pensiero ([Dove sei]). Formato INVERIATO:
        si riscrive solo la frase di Isola, la posizione di Emi e il
        resto del testo restano come sono. Nessuna scrittura se la
        stanza non cambia.
        """
        if self.uploads_dir is None:
            return                      # uso standalone: nessun file
        meta = getattr(step, "meta", None) or {}
        if str(meta.get("intent") or "").strip().lower() != "muovi":
            return                      # non e' un movimento: niente moto
        luogo = str(meta.get("luogo") or "").strip()
        if not luogo:
            return                      # destinazione non dichiarata
        # nessuna rete di sicurezza sul testo: la regola dice SOLO luogo
        stanza = resolve_house_room(luogo, "")
        if not stanza:
            return                      # destinazione non riconosciuta
        etichetta = room_chat_label(stanza)
        percorso = self.uploads_dir / "isola_stato_corporeo.txt"
        try:
            testo = (percorso.read_text(encoding="utf-8", errors="replace")
                     if percorso.exists() else "")
        except OSError:
            testo = ""
        nuovo = re.sub(r"Isola si trova in [^.]+\.",
                       f"Isola si trova in {etichetta}.",
                       testo, count=1)
        if not re.search(r"Isola si trova in [^.]+\.", nuovo):
            # CASO LIMITE (FASE 2): il file esiste ma NON contiene la
            # frase di Isola — per esempio contiene solo quella di Emi.
            # La re.sub non ha trovato nulla e il file non era vuoto, si
            # sarebbe tornati qui senza scrivere mai la posizione di
            # Isola. La si inserisce in testa, PRESERVANDO tutto il
            # resto del file. Nessuna posizione di Emi viene inventata.
            nuovo = f"Isola si trova in {etichetta}. {nuovo}".strip()
        if not nuovo.strip():
            # NESSUN fallback: senza file si scrive solo la posizione di
            # Isola. La posizione di Emi non si inventa MAI (principio
            # epistemico); finche' Emi non la dichiara, il gate la
            # tiene per "non verificabile".
            nuovo = f"Isola si trova in {etichetta}."
        if " ".join(nuovo.split()) == " ".join(testo.split()):
            return                      # nessun cambio: nessuna scrittura
        # --- scrittura ATOMICA (stesso schema di isola_memoria) ---
        # write_text tronca PRIMA di scrivere: i lettori su altri thread
        # vedevano un file vuoto e tornavano "posizione_sconosciuta"
        # (docs/VERIFICA.md, A1). Ora il file nuovo esiste gia' completo
        # quando diventa visibile.
        tmp = percorso.parent / f".{percorso.name}.tmp"
        try:
            with open(tmp, "w", encoding="utf-8", newline="") as handle:
                handle.write(nuovo)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp, percorso)
            LOGGER.info("Isola spostata in %s (azione)", etichetta)
        except OSError:
            LOGGER.exception("Posizione non aggiornata: %s", percorso)
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass
            return
        # Le TRE fonti devono restare coerenti (PARTE AC sez.91): la
        # matrice che leggono l'audit (e, in OWUI, il gate) diceva ancora
        # la stanza vecchia. Si cambia SOLO il campo "room": tutti gli
        # altri dati (presence, engine, emi_room...) restano intatti.
        self._aggiorna_matrice(stanza)

    def _aggiorna_matrice(self, stanza: str) -> None:
        """Aggiorna solo "room" in isola_azione_stato.json.

        Nessun campo viene cancellato: se il file non esiste o e'
        corrotto, si riparte da un dict vuoto e si scrive solo room.
        """
        if self.uploads_dir is None:
            return
        percorso = self.uploads_dir / "isola_azione_stato.json"
        try:
            dati = (json.loads(percorso.read_text(encoding="utf-8",
                                                   errors="replace"))
                    if percorso.exists() else {})
        except (OSError, ValueError, TypeError):
            dati = {}
        if not isinstance(dati, dict):
            dati = {}
        if str(dati.get("room") or "") == stanza:
            return                      # gia' coerente: nessuna scrittura
        dati["room"] = stanza
        try:
            percorso.write_text(json.dumps(dati, ensure_ascii=False),
                                encoding="utf-8")
        except OSError:
            LOGGER.exception("Matrice azione non aggiornata: %s", percorso)

    def complete_current_step(self) -> ActionEvent:
        episode = self._episode
        if not episode:
            return self._event(False, "NO_EPISODE", "Nessuna azione da completare.")
        step = self._current_step()
        if not step:
            return self._complete_episode()
        if not episode.get("step_started"):
            begin = self.begin_current_step()
            if not begin.ok:
                return begin

        # Il passo "si compie" narrativamente: nessuna verifica fisica.
        self._sim_seconds += step.duration
        episode["step_started"] = False
        episode["current_index"] = int(episode["current_index"]) + 1

        # la posizione segue SOLO un passo di movimento: la destinazione
        # viene da meta["luogo"], mai dal testo (docs/VERIFICA.md sez.24)
        self._aggiorna_stanza(step)

        # Imprevisto simulato: Isola si ferma dopo il passo indicato e
        # chiede aiuto a Emi. Generico, descritto dal piano.
        obstacle = episode.get("obstacle")
        if (
            obstacle
            and not obstacle.get("fired")
            and int(episode["current_index"]) == int(obstacle.get("after", -1))
        ):
            obstacle["fired"] = True
            episode["status"] = EpisodeStatus.WAITING_EMI.value
            episode["waiting"] = {
                "type": "RISOLUZIONE",
                "since": utc_now(),
                "display": obstacle["question"],
            }
            return self._event(True, "WAITING_EMI", obstacle["question"], step=step)

        if int(episode["current_index"]) >= len(episode["plan"]):
            if episode.get("staged"):
                # Archivia questa fase come realmente completata.
                fase_completata = list(episode.get("plan") or [])
                episodio_fase = str(episode.get("phase_goal") or "").strip()
                episode.setdefault("completed_steps", []).extend(fase_completata)
                episode.setdefault("completed_phases", []).append({
                    "number": int(episode.get("phase_number", 1)),
                    "goal": episodio_fase,
                    "text": " ".join(
                        [episodio_fase]
                        + [str(item.get("display") or "") for item in fase_completata]
                    ),
                })
                numero = int(episode.get("phase_number", 1))
                fase_finale = bool(episode.get("finish_after_phase"))
                episode["plan"] = []
                episode["current_index"] = 0
                episode["phase_goal"] = ""
                episode["finish_after_phase"] = False
                if fase_finale:
                    episode["status"] = EpisodeStatus.COMPLETED.value
                    episode["waiting"] = None
                    episode["final_display"] = (
                        episode.get("completion_text")
                        or "Ho completato l'attività e sono tornata."
                    )
                    return self._event(
                        True, "EPISODE_COMPLETED",
                        episode["final_display"], step=step,
                    )
                episode["status"] = EpisodeStatus.WAITING_DECISION.value
                episode["decision_display"] = (
                    f"Fase {numero} completata"
                    + (f": {episodio_fase}" if episodio_fase else "")
                    + ". Valutazione del prossimo passo necessaria."
                )
                return self._event(
                    True, "PHASE_COMPLETED",
                    episode["decision_display"], step=step,
                )
            return self._complete_episode()
        return self._event(True, "STEP_COMPLETED", step.display, step=step)

    def advance(self) -> ActionEvent:
        begin = self.begin_current_step()
        if not begin.ok:
            return begin
        if begin.event_type == "EPISODE_COMPLETED":
            return begin
        return self.complete_current_step()

    def run_until_blocked(self, max_steps: int = 200) -> List[ActionEvent]:
        events: List[ActionEvent] = []
        for _ in range(max_steps):
            episode = self._episode
            if not episode or episode.get("status") != EpisodeStatus.IN_PROGRESS.value:
                break
            event = self.advance()
            events.append(event)
            if not event.ok or event.status != EpisodeStatus.IN_PROGRESS.value:
                break
        return events

    def _complete_episode(self) -> ActionEvent:
        episode = self._episode
        if not episode:
            return self._event(False, "NO_EPISODE", "Nessun episodio da completare.")
        episode["status"] = EpisodeStatus.COMPLETED.value
        episode["waiting"] = None
        episode["step_started"] = False
        episode["final_display"] = (
            episode.get("completion_text") or "Ho finito: torno da Emi."
        )
        return self._event(True, "EPISODE_COMPLETED", episode["final_display"])
