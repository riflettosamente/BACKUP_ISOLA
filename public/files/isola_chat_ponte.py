# =====================================================================
# ISOLA // Ponte chat -> azioni (interprete + inoltro al pianificatore) - v0.6.0-contesto
# =====================================================================
# Legge il log .md/.txt di Open WebUI CONSERVANDO i ruoli, deduplica i
# messaggi già elaborati e traduce le frasi di Emi in chiamate al motore
# azioni. Nessun LM Studio, nessun Tkinter, nessun inventario del mondo.
# =====================================================================

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import tempfile
import unicodedata
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence


BRIDGE_VERSION = "v0.7.0"
LOGGER = logging.getLogger("isola_pensiero")

# File dedicato scritto dalla Function di Open WebUI: se presente, ha
# sempre la precedenza sugli altri .md/.txt della cartella.
PREFERRED_CHAT_NAME = "isola_conversazione.txt"

STATUS_WAITING_EMI = "IN_ATTESA_DI_EMI"
TERMINAL_STATUSES = {"COMPLETATO", "ANNULLATO"}
WAIT_TYPE_RESOLVE = "RISOLUZIONE"


def message_signature(text: str) -> str:
    """Firma breve di un messaggio: la usano Function e Motore Cognitivo
    per riconoscere lo STESSO messaggio (handshake di conferma).
    Deve restare identica a quella calcolata nella Function di OWUI."""
    flat = " ".join(str(text or "").split())
    return hashlib.sha1(flat.encode("utf-8")).hexdigest()[:12]


def strip_accents(text: str) -> str:
    normalized = unicodedata.normalize("NFD", (text or "").casefold())
    return "".join(ch for ch in normalized if unicodedata.category(ch) != "Mn")


DEFAULT_SUFFIXES = {".md", ".txt"}
DEFAULT_IGNORED = {
    "systemprompt_isola.txt",
    "isola_inbox.txt",
    "isola_inbox.processing",
    "isola_thoughts.jsonl",
    "isola_intuizioni.jsonl",
    "isola_web_searches.jsonl",
    "isola_pensiero.log",
}
DEFAULT_EMI_LABELS = {"utente", "user", "tu", "emi", "you", "human"}
DEFAULT_ISOLA_LABELS = {"isola", "assistente", "assistant", "ai", "bot"}
IGNORE_LABELS = {"system", "sistema"}

_TIMESTAMP = re.compile(
    r"^\s*\[?\d{1,4}[-/.:]\d{1,2}[-/.:]\d{1,4}"
    r"(?:[ T]\d{1,2}:\d{2}(?::\d{2})?)?\]?\s*"
)
_TIME_ONLY = re.compile(r"^\s*\[?\d{1,2}:\d{2}(?::\d{2})?\]?\s*")
_ROLE_HEADER = re.compile(
    r"^[\s>*_#`\-]*"
    r"([A-Za-zàèéìòù]+)"
    r"[\s*_`]*[:\-\u2013\u2014>]\s*(.*)$",
    re.IGNORECASE,
)


@dataclass
class ChatMessage:
    role: str
    text: str
    index: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class BridgeResult:
    recognized: bool
    intent: str
    ok: bool = False
    display: str = ""
    reason: str = ""
    source_text: str = ""
    # Contesto recente della conversazione (battute PRECEDENTI al
    # messaggio, ruoli conservati): serve al pianificatore per decidere
    # con la stessa realtà che vede la chat di Open WebUI.
    context: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


# Unico caso deterministico rimasto: l'interruzione. Tutto il resto del
# linguaggio libero (comandi e risposte) lo decide il pianificatore.
_CANCEL_PATTERNS = (
    "fermati", "ferma tutto", "lascia stare", "lascia perdere", "annulla",
    "annullato", "non serve piu", "non farlo", "fa niente", "fa' niente",
    "non voglio piu", "basta cosi",
)
_CANCEL_WORD = re.compile(r"\bstop\b")


class IsolaChatBridge:
    """Interprete deterministico dei messaggi di Emi verso le azioni."""

    def __init__(
        self,
        uploads_dir: str | Path,
        *,
        ignored_names: Optional[Sequence[str]] = None,
        suffixes: Optional[Sequence[str]] = None,
        emi_labels: Optional[Sequence[str]] = None,
        isola_labels: Optional[Sequence[str]] = None,
    ):
        self.uploads_dir = Path(uploads_dir)
        self.uploads_dir.mkdir(parents=True, exist_ok=True)
        self.state_file = self.uploads_dir / "isola_chat_bridge.json"
        self.ignored_names = {n.lower() for n in (ignored_names or DEFAULT_IGNORED)}
        self.suffixes = {s.lower() for s in (suffixes or DEFAULT_SUFFIXES)}
        self.emi_labels = {s.lower() for s in (emi_labels or DEFAULT_EMI_LABELS)}
        self.isola_labels = {s.lower() for s in (isola_labels or DEFAULT_ISOLA_LABELS)}
        self.state = self._load_state()

    # ---- cursore di dedup ----
    def _load_state(self) -> Dict[str, Any]:
        base = {"version": BRIDGE_VERSION, "file": None, "processed": 0, "recent_keys": [], "initialized": False}
        if not self.state_file.exists():
            return base
        try:
            with self.state_file.open("r", encoding="utf-8") as handle:
                data = json.load(handle)
            for key, value in base.items():
                data.setdefault(key, value)
            return data
        except (OSError, ValueError, TypeError):
            return base

    def _persist(self) -> None:
        tmp = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=self.state_file.parent,
                prefix=f".{self.state_file.name}.", suffix=".tmp", delete=False,
            ) as handle:
                tmp = handle.name
                json.dump(self.state, handle, ensure_ascii=False, indent=2)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp, self.state_file)
        except OSError:
            if tmp:
                try:
                    Path(tmp).unlink(missing_ok=True)
                except OSError:
                    pass

    # ---- lettura e parsing dei ruoli ----
    def current_chat_file(self) -> Optional[Path]:
        try:
            # Il file dedicato ha sempre la precedenza, se esiste.
            preferred = self.uploads_dir / PREFERRED_CHAT_NAME
            if preferred.is_file():
                return preferred
            candidates = [
                path
                for path in self.uploads_dir.iterdir()
                if path.is_file()
                and path.suffix.lower() in self.suffixes
                and path.name.lower() not in self.ignored_names
            ]
            if not candidates:
                return None
            return max(candidates, key=lambda item: item.stat().st_mtime)
        except OSError:
            return None

    def _role_of(self, label: str) -> str:
        low = label.lower()
        if low in self.emi_labels:
            return "emi"
        if low in self.isola_labels:
            return "isola"
        if low in IGNORE_LABELS:
            return "system"
        return "unknown"

    def _parse_messages_with_keys(self, text: str) -> List[Any]:
        items: List[Any] = []
        current_role: Optional[str] = None
        current_header: str = ""
        buffer: List[str] = []

        def flush():
            if current_role is not None:
                body = "\n".join(buffer).strip()
                if body:
                    key_src = f"{current_header}\n{body}" if current_header else body
                    key = hashlib.sha1(key_src.encode("utf-8")).hexdigest()[:16]
                    items.append((ChatMessage(role=current_role, text=body), key))

        for raw_line in (text or "").splitlines():
            line = _TIMESTAMP.sub("", raw_line)
            line = _TIME_ONLY.sub("", line)
            stripped = line.strip()
            if not stripped:
                continue
            header = _ROLE_HEADER.match(stripped)
            if header:
                role = self._role_of(header.group(1))
                if role != "unknown":
                    flush()
                    current_role = role
                    current_header = raw_line.strip()
                    inline = header.group(2).strip()
                    buffer = [inline]
                    continue
            if current_role is not None:
                buffer.append(stripped)
        flush()
        for index, (message, _) in enumerate(items):
            message.index = index
        return items

    def parse_messages(self, text: str) -> List[ChatMessage]:
        return [message for message, _ in self._parse_messages_with_keys(text)]

    def emi_messages(self, text: str) -> List[ChatMessage]:
        return [m for m in self.parse_messages(text) if m.role == "emi"]

    def conversation_context(
        self,
        before_index: Optional[int],
        max_messages: int = 10,
        max_chars: int = 1200,
    ) -> str:
        """Battute PRECEDENTI al messaggio corrente, con i ruoli. E' il
        contesto che la chat di Open WebUI ha quando Gemma risponde: senza
        questo, il pianificatore decide su una frase isolata e il
        risultato si stacca dalla conversazione."""
        if before_index is None:
            return ""
        try:
            chat_file = self.current_chat_file()
            if chat_file is None:
                return ""
            text = chat_file.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return ""
        items = self._parse_messages_with_keys(text)
        recent = [m for m, _ in items if m.index < before_index][-max_messages:]
        if not recent:
            return ""
        labels = {"emi": "Emi", "isola": "Isola", "system": "Sistema"}
        ctx = "\n".join(
            f"[{labels.get(m.role, m.role)}] {m.text}" for m in recent
        )
        if len(ctx) > max_chars:
            ctx = "…" + ctx[-max_chars:]
        return ctx

    def latest_isola_message(self) -> Optional[tuple]:
        """Ultimo messaggio DI ISOLA nella conversazione, con la sua firma
        (sha1 del contenuto): il Motore la usa per capire se la risposta e'
        nuova e se solleva un dubbio aperto. Ritorna (testo, firma) o None."""
        try:
            chat_file = self.current_chat_file()
            if chat_file is None:
                return None
            text = chat_file.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return None
        items = self._parse_messages_with_keys(text)
        for message, key in reversed(items):
            if message.role == "isola" and message.text.strip():
                return (message.text, key)
        return None

    def poll_new_emi_messages(self) -> List[ChatMessage]:
        # Il primissimo poll fissa la linea di base, anche se non c'è
        # ancora alcun file: così una conversazione creata DOPO l'avvio
        # viene letta dal primo messaggio.
        first_ever = not self.state.get("initialized")
        if first_ever:
            self.state["initialized"] = True

        chat_file = self.current_chat_file()
        if chat_file is None:
            if first_ever:
                self._persist()
            LOGGER.debug("Ponte chat: nessun file di conversazione in %s", self.uploads_dir)
            return []
        try:
            text = chat_file.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return []
        emi_pairs = [
            (msg, key) for msg, key in self._parse_messages_with_keys(text) if msg.role == "emi"
        ]
        emi = [msg for msg, _ in emi_pairs]
        keys = [key for _, key in emi_pairs]
        name = chat_file.name

        if self.state.get("file") != name:
            self.state["file"] = name
            if first_ever:
                # All'avvio esiste già un file con storico: lo ignoriamo.
                self.state["processed"] = len(emi)
                self.state["recent_keys"] = keys[-30:]
                self._persist()
                LOGGER.info(
                    "Ponte chat: in ascolto su %s (%d messaggi già presenti, ignorati)",
                    name, len(emi),
                )
                return []
            # Conversazione comparsa o cambiata dopo l'avvio: va letta.
            self.state["processed"] = 0
            self.state["recent_keys"] = []
            LOGGER.info("Ponte chat: nuova conversazione %s, elaboro i messaggi.", name)

        processed = int(self.state.get("processed", 0))
        recent_keys = list(self.state.get("recent_keys") or [])
        start_idx = None

        if not recent_keys:
            start_idx = min(processed, len(emi))
        elif 0 < processed <= len(keys) and keys[processed - 1] == recent_keys[-1]:
            if processed < 2 or len(recent_keys) < 2 or keys[processed - 2] == recent_keys[-2]:
                start_idx = processed

        if start_idx is None:
            max_k = min(len(recent_keys), len(keys))
            for k in range(max_k, 0, -1):
                tail = recent_keys[-k:]
                for pos in range(len(keys) - k, -1, -1):
                    if keys[pos:pos + k] == tail:
                        start_idx = pos + k
                        break
                if start_idx is not None:
                    break
            if start_idx is None:
                start_idx = 0

        new_messages = emi[start_idx:]
        new_recent = keys[-30:]
        if new_messages or processed != len(emi) or recent_keys != new_recent:
            self.state["processed"] = len(emi)
            self.state["recent_keys"] = new_recent
            self._persist()
            if new_messages:
                LOGGER.info(
                    "Ponte chat: %d nuovo/i messaggio/i di Emi da %s", len(new_messages), name
                )
        return new_messages

    def diagnostics(self) -> Dict[str, Any]:
        """Fotografia dello stato del ponte, utile per capire i problemi."""
        chat_file = self.current_chat_file()
        emi_count = 0
        last_emi = ""
        if chat_file is not None:
            try:
                text = chat_file.read_text(encoding="utf-8", errors="replace")
                emi = self.emi_messages(text)
                emi_count = len(emi)
                if emi:
                    last_emi = emi[-1].text[:80]
            except OSError:
                pass
        return {
            "chat_file": chat_file.name if chat_file else None,
            "emi_messages": emi_count,
            "processed": int(self.state.get("processed", 0)),
            "last_emi": last_emi,
        }

    # ---- interprete deterministico ----
    @staticmethod
    def _matches_any(norm: str, patterns: Sequence[str]) -> bool:
        return any(pattern in norm for pattern in patterns)

    def interpret(
        self,
        text: str,
        *,
        action_engine,
        defer_unknown: bool = False,
        message_index: Optional[int] = None,
    ) -> BridgeResult:
        # Il motore e' generico: l'unico caso deterministico e'
        # l'interruzione. Tutto il resto del linguaggio libero (comandi e
        # risposte) viene passato al pianificatore (LM Studio) tramite i
        # risultati "da_valutare_*". message_index serve a recuperare il
        # contesto della conversazione precedente a questo messaggio.
        norm = strip_accents(text)
        context = self.conversation_context(message_index)

        # 1) Interruzione (sempre deterministica, non costa una chiamata al modello)
        if self._matches_any(norm, _CANCEL_PATTERNS) or _CANCEL_WORD.search(norm):
            event = action_engine.cancel("Richiesta di Emi dalla chat")
            if event.ok:
                return BridgeResult(True, "annulla", True, event.display, source_text=text)
            return BridgeResult(False, "annulla_vuoto", False, reason=event.reason, source_text=text)

        episode = getattr(action_engine, "episode", None)

        # 2) Linguaggio libero: lo decide il pianificatore (LM Studio)
        if defer_unknown:
            status = (episode or {}).get("status")
            waiting_type = ((episode or {}).get("waiting") or {}).get("type")
            if episode and status == STATUS_WAITING_EMI and waiting_type == WAIT_TYPE_RESOLVE:
                return BridgeResult(
                    False, "da_valutare_risposta",
                    display="Valuto se risponde alla domanda di Isola.",
                    source_text=text, context=context,
                )
            if not episode or status in TERMINAL_STATUSES:
                return BridgeResult(
                    False, "da_valutare_azione",
                    display="Valuto se è un'azione da compiere.",
                    source_text=text, context=context,
                )
            return BridgeResult(
                False, "sconosciuto",
                display="Isola è già impegnata: nessun nuovo comando.", source_text=text,
            )

        # Senza pianificatore (defer_unknown=False) non c'e' piu' alcun
        # comando cablato: il messaggio resta semplice chat.
        return BridgeResult(
            False, "sconosciuto", False,
            display="Nessun pianificatore attivo: messaggio trattato come chat.",
            source_text=text,
        )

    # ------------------------------------------------------------------
    # FASE 4 — INGRESSO UNICO (docs/VERIFICA.md sez.22)
    # Il messaggio di Emi viene valutato UNA sola volta, nel Controllore.
    # Qui resta solo la marcatore: questi messaggi NON vengono
    # rielaborati, per non generare una seconda chiamata al pianificatore
    # e una seconda risposta in chat.
    # ------------------------------------------------------------------
    def segna_gestito(self, text: str) -> None:
        """Marca un messaggio come GIA' gestito dall'ingresso unico."""
        firma = message_signature(text)
        if not firma:
            return
        lista = [k for k in (self.state.get("gestiti") or []) if k != firma]
        lista.append(firma)
        self.state["gestiti"] = lista[-200:]
        try:
            self._persist()
        except Exception:  # noqa: BLE001 — la marcatore non puo' fermare il ciclo
            LOGGER.debug("messaggio non marcato", exc_info=True)

    def e_interrupt(self, text: str) -> bool:
        """Annullamento: stessa regola deterministica di interpret()."""
        norm = strip_accents(text)
        return bool(self._matches_any(norm, _CANCEL_PATTERNS)
                    or _CANCEL_WORD.search(norm))

    def process(self, action_engine, defer_unknown: bool = False) -> List[BridgeResult]:
        results: List[BridgeResult] = []
        for message in self.poll_new_emi_messages():
            # si rilegge a OGNI messaggio: la marcatura arriva dal
            # Controllore mentre questo thread gira, quindi uno snapshot
            # preso prima del loop perderebbe gli ultimi segnamenti
            # (corsa con CicloPonte.tick()).
            if message_signature(message.text) in (self.state.get("gestiti") or []):
                continue    # gia' gestito dal Controllore: niente doppio
            try:
                result = self.interpret(
                    message.text, action_engine=action_engine,
                    defer_unknown=defer_unknown, message_index=message.index,
                )
            except Exception as error:
                result = BridgeResult(
                    False, "errore", False, reason=str(error), source_text=message.text
                )
            LOGGER.info(
                "Ponte chat: messaggio '%s' -> intent=%s recognized=%s ok=%s",
                message.text[:60], result.intent, result.recognized, result.ok,
            )
            results.append(result)
        return results
