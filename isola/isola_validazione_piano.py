"""Validazione pura dei dati prodotti dal modello per le azioni di Isola.

Questo modulo non chiama LM Studio, non legge/scrive file e non modifica
lo stato del Controllore o del motore azioni. Riceve strutture Python e
restituisce copie normalizzate oppure None quando non sono utilizzabili.
"""
from __future__ import annotations

from typing import Any, Dict, Optional


REFUSAL_CATEGORIES = {
    "AUTOLESIONE", "VIOLENZA", "PERICOLO", "PRINCIPIO", "IMPOSSIBILE",
    "INTIMITA",
}
ALLOWED_INTENTS = (
    "muovi", "prendi", "posa", "apri", "chiudi", "usa",
    "aspetta", "guarda", "cerca", "parla", "altro",
)
MAX_STEP_CHARS = 280
MAX_RESUME_STEPS = 6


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


def validate_plan(
    raw: Optional[Dict[str, Any]], *,
    min_steps: int = 1,
    max_steps: int = 24,
) -> Optional[Dict[str, Any]]:
    """Normalizza un esito del modello senza effetti collaterali.

    Restituisce un esito conversazionale/rifiuto, un piano eseguibile
    strutturalmente oppure None se il contenuto non è utilizzabile.
    """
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

    raw_steps = raw.get("passi") or []
    steps = [
        step for step in (sanitize_step(item) for item in raw_steps)
        if step
    ]
    steps = steps[:max_steps]
    if len(steps) < min_steps:
        return None

    plan: Dict[str, Any] = {
        "azione": True,
        "obiettivo": _clip(raw.get("obiettivo"), 160) or "Compiere l'azione",
        "obiettivo_fase": _clip(raw.get("obiettivo_fase"), 160),
        "condivisa": bool(raw.get("condivisa", False)),
        "frase": _clip(raw.get("frase"), 400),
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
                step for step in (
                    sanitize_step(item)
                    for item in (obstacle.get("passi_dopo") or [])
                ) if step
            ][:MAX_RESUME_STEPS]
            plan["imprevisto"] = {
                "dopo_passo": after,
                "probabilita": _number(
                    obstacle.get("probabilita"), 0.3, 0.1, 0.6
                ),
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
    """Normalizza la scelta di ripresa senza prendere decisioni al posto del modello."""
    if not isinstance(raw, dict):
        return None
    outcome = _clip(raw.get("esito"), 20).lower()
    if outcome not in ("riprendi", "abbandona"):
        return None
    return {"esito": outcome, "motivo": _clip(raw.get("motivo"), 300)}
