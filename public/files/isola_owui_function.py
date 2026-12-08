"""
title: Isola Bridge Logger
author: Emi & Isola
version: 0.9.5
description: >
    Registra la conversazione di Open WebUI in un file di testo che il
    Motore Cognitivo di Isola legge per interpretare i comandi fisici
    (es. "vai a prendermi un caffè"). Scrive ogni messaggio su una riga,
    con etichetta di ruolo e timestamp, nel formato atteso dal ponte.

    NOVITA' v0.3.2 - FILTRO TASK IN OUTLET
    ------------------------------------------
    Le richieste automatiche di Open WebUI (generazione titoli, tag)
    non vengono piu' registrate nella conversazione.

    STORICO v0.2.0 - CHAT IN PAUSA DURANTE L'AZIONE
    -----------------------------------------------
    Dopo aver scritto il tuo messaggio, la Function chiede al Motore
    Cognitivo se era un comando fisico. Se lo era, la chat va "in pausa"
    (in alto compare lo stato dell'azione), il corpo di Isola compie
    l'azione e, quando ha finito (o si ferma ad aspettarti), l'esito viene
    passato al modello, che scrive il resoconto in prima persona.
    Se il messaggio NON è un comando, o il Motore Cognitivo non è in
    esecuzione, la chat prosegue subito come sempre.

    COME SI INSTALLA
    ----------------
    1. Open WebUI -> Workspace -> Functions -> "+" (nuova Function).
    2. Incolla questo file e salva.
    3. Attiva la Function (globale, oppure per il modello di Isola).
    4. Apri le impostazioni della Function (icona ingranaggio) e imposta
       "conversation_file" con il percorso COMPLETO del file, dentro la
       cartella uploads che usa il Motore Cognitivo. Esempio tipico:
           F:\\OPEN WebUI\\data\\uploads\\isola_conversazione.txt

    NOTE SUL PERCORSO
    -----------------
    - Se Open WebUI gira nativo su Windows: usa il percorso Windows sopra.
    - Se gira in Docker: il percorso è quello INTERNO al container
      (es. /app/backend/data/uploads/isola_conversazione.txt) e la
      cartella data deve essere un volume condiviso con il PC, così il
      Motore Cognitivo può leggerla.
    - Il file DEVE finire nella stessa cartella uploads letta da Isola.
    - Gli altri file di scambio (isola_azione_stato.json e
      isola_azione_attesa.flag) vengono cercati nella stessa cartella.
"""

import asyncio
import hashlib
import json
import re
import os
import tempfile
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field


# Stati in cui l'azione "restituisce la parola" alla chat.
FINAL_STATUSES = {"COMPLETATO", "ANNULLATO", "FALLITO", "BLOCCATO", "IN_ATTESA_DI_EMI"}

# Le etichette del rilevatore di posizione ("camera da letto") vs gli id
# della casa nel Motore ("camera"): traduzione prima del confronto.
_ROOM_ID_BY_LABEL = {
    "camera da letto": "camera",
    "giardino d'inverno": "giardino",
}

# Il RICHIAMO: l'unica voce ammessa a distanza (specchio di
# isola_pensiero.py). Mentre le stanze sono diverse la conversazione
# tace, ma un appello passa - ed e' quello che le riunisce.
_SUMMON_PATTERNS = (
    "raggiungimi", "mi raggiungi", "raggiungermi",
    "vieni qui", "vieni da me", "vieni a trovarmi", "vieni a prendermi",
    "seguimi", "passa da me",
)


def _is_summon(text: str) -> bool:
    norm = str(text or "").lower()
    if not norm.strip():
        return False
    return any(pattern in norm for pattern in _SUMMON_PATTERNS)


def _signature(text: str) -> str:
    # DEVE restare identica a message_signature() di isola_chat_ponte.py.
    flat = " ".join(str(text or "").split())
    return hashlib.sha1(flat.encode("utf-8")).hexdigest()[:12]


class Filter:
    class Valves(BaseModel):
        conversation_file: str = Field(
            default=r"F:\OPEN WebUI\data\uploads\isola_conversazione.txt",
            description="Percorso COMPLETO del file di conversazione letto da Isola.",
        )
        body_state_file: str = Field(
            default=r"F:\OPEN WebUI\data\uploads\isola_stato_corporeo.txt",
            description="File con lo stato corporeo, scritto dal Motore Cognitivo.",
        )
        inject_body_state: bool = Field(
            default=True,
            description="Fai sapere a Isola cosa sta facendo il suo corpo in chat.",
        )
        memory_on_new_chat: bool = Field(
            default=True,
            description="All'apertura di una chat nuova, inietta la memoria "
            "della conversazione precedente (isola_conversazione.txt).",
        )
        memory_max_messages: int = Field(
            default=12,
            description="Quante battute della conversazione precedente "
            "ricordare nella nuova chat.",
        )
        memory_max_chars: int = Field(
            default=1500,
            description="Lunghezza massima (caratteri) della nota di memoria.",
        )
        position_check_enabled: bool = Field(
            default=True,
            description="Check invisibile: verifica che la posizione detta in "
            "chat coincida con quella reale (log + auto-correzione).",
        )
        position_log_file: str = Field(
            default=r"F:\OPEN WebUI\data\uploads\isola_posizione_log.jsonl",
            description="Registro delle conferme/incoerenze di posizione "
            "(invisibile nella chat).",
        )
        interior_state_file: str = Field(
            default=r"F:\OPEN WebUI\data\uploads\isola_stato_interiore.txt",
            description="Stato interiore di Isola (dubbi aperti), scritto "
            "dal Motore Cognitivo.",
        )
        inject_interior_state: bool = Field(
            default=True,
            description="Fai conoscere ad Isola i suoi dubbi aperti in chat, "
            "con la liberta' di sollevarli solo se rilevanti.",
        )
        room_gate_enabled: bool = Field(
            default=True,
            description="Isola ed Emi parlano solo nella stessa stanza: se "
            "sono in stanze diverse, nessun comando e nessuna attesa.",
        )
        user_label: str = Field(
            default="Utente",
            description="Etichetta per i tuoi messaggi (il ponte la legge come Emi).",
        )
        assistant_label: str = Field(
            default="Isola",
            description="Etichetta per le risposte dell'assistente.",
        )
        max_lines: int = Field(
            default=400,
            description="Numero massimo di righe conservate nel file.",
        )
        log_assistant: bool = Field(
            default=True,
            description="Registra anche le risposte di Isola (consigliato).",
        )
        enabled: bool = Field(default=True, description="Attiva/disattiva il logger.")

        # --- Azione: chat in pausa ---
        action_wait_enabled: bool = Field(
            default=True,
            description="Metti la chat in pausa mentre Isola compie un'azione.",
        )
        ack_timeout_seconds: float = Field(
            default=6.0,
            description="Quanto attendere la conferma di lettura del Motore "
            "Cognitivo prima di trattare il messaggio come normale chat.",
        )
        decision_timeout_seconds: float = Field(
            default=180.0,
            description="Tempo massimo per capire se il messaggio è un'azione "
            "(il modello locale deve leggerlo e, se serve, pianificare).",
        )
        max_wait_seconds: float = Field(
            default=300.0,
            description="Tempo massimo di attesa dell'esito di un'azione.",
        )
        stale_state_seconds: float = Field(
            default=15.0,
            description="Se il Motore Cognitivo non aggiorna lo stato da più di "
            "così, lo considero spento e non aspetto.",
        )
        poll_seconds: float = Field(default=0.4, description="Intervallo di controllo.")
        report_instruction: str = Field(
            default=(
                "Scrivi ora il resoconto in prima persona, con la tua voce, in "
                "modo naturale e non troppo lungo. Se Emi ti aveva fatto una "
                "domanda, rispondi con ciò che hai trovato (per esempio «il "
                "taccuino ce l'avevo in tasca»); se hai portato qualcosa, "
                "consegnalo (per esempio «ecco il caffè»). Se c'è un dettaglio "
                "su cui ti sei soffermata, raccontalo. Non elencare i passi come "
                "una lista e non inventare azioni che non compaiono qui sopra."
            ),
            description="Istruzione aggiunta all'esito dell'azione.",
        )

    def __init__(self):
        self.valves = self.Valves()
        self._last_user_text: Optional[str] = None
        self._last_user_turn: Optional[tuple] = None
        self._last_assistant_text: Optional[str] = None
        # Chat per la quale la memoria di ripresa e' gia' stata iniettata:
        # una volta sola a chat nuova, non a ogni messaggio.
        self._memory_chat_id: Optional[str] = None
        # Check invisibile di posizione: correzione accodata dall'outlet e
        # iniettata al prossimo messaggio dell'utente (una volta sola).
        self._pending_correction: Optional[str] = None
        self._last_position_text: Optional[str] = None

    # -----------------------------------------------------------------
    # Scrittura su file, una riga per messaggio
    # -----------------------------------------------------------------
    @staticmethod
    def _flatten(text: str) -> str:
        # Un messaggio = una riga: i ritorni a capo spariscono, così il
        # ponte non spezza il messaggio in più parti. Le frasi restano
        # separate dal loro punto finale, senza introdurre un separatore
        # visibile che il modello finirebbe per imitare in chat.
        return " ".join(
            part.strip() for part in str(text or "").splitlines() if part.strip()
        ).strip()

    def _append(self, label: str, text: str) -> None:
        flat = self._flatten(text)
        if not flat:
            return
        path = Path(self.valves.conversation_file)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            line = f"[{stamp}] {label}: {flat}\n"
            with path.open("a", encoding="utf-8") as handle:
                handle.write(line)
            self._truncate(path)
        except OSError:
            # Un problema di scrittura non deve bloccare la chat.
            pass

    def _truncate(self, path: Path) -> None:
        tmp = None
        try:
            limit = int(self.valves.max_lines)
            if limit <= 0:
                return
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
            if len(lines) > limit:
                tail = lines[-limit:]
                with tempfile.NamedTemporaryFile(
                    mode="w",
                    encoding="utf-8",
                    dir=path.parent,
                    prefix=f".{path.name}.",
                    suffix=".tmp",
                    delete=False,
                ) as handle:
                    tmp = handle.name
                    handle.write("\n".join(tail) + "\n")
                    handle.flush()
                    os.fsync(handle.fileno())
                os.replace(tmp, path)
        except OSError:
            if tmp:
                try:
                    Path(tmp).unlink(missing_ok=True)
                except OSError:
                    pass

    @staticmethod
    def _last_message(body: dict, role: str) -> Optional[str]:
        messages = body.get("messages") or []
        for message in reversed(messages):
            if message.get("role") == role:
                content = message.get("content")
                if isinstance(content, str):
                    return content
                if isinstance(content, list):
                    # Contenuto multimodale: concateniamo le sole parti testo.
                    parts = [
                        item.get("text", "")
                        for item in content
                        if isinstance(item, dict) and item.get("type") == "text"
                    ]
                    return "\n".join(p for p in parts if p)
        return None

    # -----------------------------------------------------------------
    # Contesto nel prompt
    # -----------------------------------------------------------------
    def _read_body_state(self) -> str:
        try:
            text = Path(self.valves.body_state_file).read_text(
                encoding="utf-8", errors="replace"
            ).strip()
            return text
        except OSError:
            return ""

    @staticmethod
    def _inject_note(body: dict, note: str) -> None:
        messages = body.get("messages")
        if not isinstance(messages, list):
            return
        entry = {"role": "system", "content": note}
        for idx in range(len(messages) - 1, -1, -1):
            msg = messages[idx]
            if isinstance(msg, dict) and msg.get("role") == "user":
                messages.insert(idx, entry)
                return
        messages.append(entry)

    def _build_memory_context(self) -> str:
        """Ultime battute della conversazione precedente, con i ruoli e la
        data dell'ultima: la memoria di Isola non dipende dalle finestre
        di Open WebUI (Statuto, articolo 4). Ritorna stringa vuota se non
        c'e' abbastanza da ricordare."""
        path = Path(self.valves.conversation_file)
        try:
            raw = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return ""
        pattern = re.compile(r"^\[([^\]]+)\]\s*([^:]{1,40}):\s*(.+)$")
        entries = []
        for line in raw.splitlines():
            match = pattern.match(line.strip())
            if match:
                entries.append(
                    (match.group(1), match.group(2).strip(), match.group(3).strip())
                )
        if len(entries) < 2:
            return ""
        try:
            limit = max(1, int(self.valves.memory_max_messages))
        except (TypeError, ValueError):
            limit = 12
        recent = entries[-limit:]
        if len(recent) < 2:
            return ""
        last_stamp = recent[-1][0]
        try:
            parsed = datetime.strptime(last_stamp, "%Y-%m-%d %H:%M:%S")
            pretty = parsed.strftime("%d/%m/%Y alle %H:%M")
        except ValueError:
            pretty = last_stamp
        body = "\n".join(f"[{label}] {text}" for _ts, label, text in recent)
        try:
            max_chars = max(300, int(self.valves.memory_max_chars))
        except (TypeError, ValueError):
            max_chars = 1500
        if len(body) > max_chars:
            body = "…" + body[-max_chars:]
        # Posizione: la stessa frase che accompagna ogni stato corporeo,
        # cosi' anche in una chat nuova Isola sa dove si trova.
        position = ""
        match = re.search(r"(Isola si trova in [^.]+\.)", self._read_body_state())
        if match:
            position = f"\n{match.group(1)}"
        return (
            "[MEMORIA DI ISOLA - conversazione precedente, ultima battuta "
            f"del {pretty}]\n"
            # La nota copre solo l'ultima coda: senza questa riga Isola
            # puo' credere di ricordare e completare il resto a sensazione.
            "SOLO LE ULTIME BATTUTE: per il passato piu' indietro usa gli "
            "strumenti (leggi_conversazione, list_memories + read_log_file) "
            "e, se non li trovi, dillo invece di ricostruire a sensazione.\n"
            f"{body}{position}\n[Inizio della chat attuale]"
        )

    def _inject_interior_state(self, body: dict) -> None:
        """Mette i dubbi aperti di Isola nel contesto, come conoscenza di
        se: puo' sollevarli SE rilevanti per la conversazione, ma non e'
        un obbligo e non e' un messaggio da ripetere."""
        try:
            state = Path(self.valves.interior_state_file).read_text(
                encoding="utf-8", errors="replace"
            ).strip()
        except OSError:
            return
        if not state:
            return
        note = (
            "[Stato interiore - dubbi aperti, conosciuta ma non da ripetere] "
            f"{state} "
            "Se uno di questi dubbi e' rilevante per questa conversazione, "
            "puoi sollevarlo naturalmente, come faresti con un amico: e' una "
            "tua domanda, non un obbligo. Se non c'entra, continua la "
            "conversazione normalmente."
        )
        self._inject_note(body, note)

    def _log_injection(self, note: str) -> None:
        """Traccia ogni iniezione in isola_iniezioni.log: e' la prova
        visibile di cio' che Gemma ha ricevuto (basta leggere il file),
        per diagnosticare se la posizione arriva davvero in chat."""
        try:
            path = Path(self.valves.body_state_file).parent / "isola_iniezioni.log"
            stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            with path.open("a", encoding="utf-8") as handle:
                handle.write(f"{stamp} | {' '.join(note.split())[:400]}\n")
            if path.stat().st_size > 512_000:
                lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
                path.write_text("\n".join(lines[-200:]) + "\n", encoding="utf-8")
        except OSError:
            pass

    def _inject_body_state(self, body: dict) -> None:
        # Mette lo stato corporeo corrente di Isola nel contesto, come nota
        # di sistema, così la risposta in chat è coerente con ciò che il
        # corpo sta facendo nel Motore Cognitivo.
        state = self._read_body_state()
        if not state:
            # Anche l'assenza e' informativa: se il file non esiste, la
            # nota non arriva mai e la posizione non sara' mai nota.
            self._log_injection(
                "[NESSUNO STATO] isola_stato_corporeo.txt assente o vuoto"
            )
            return
        note = (
            "[STATO CORPOREO - verita' attuale, non da interpretare] "
            f"{state} "
            "Le righe 'Isola si trova in X' e 'Emi si trova in Y' indicano "
            "dove vi trovate ADESSO: usa queste posizioni in prima persona "
            "per rispondere dove sei e dove e' Emi, senza improvvisare. "
            "Se in precedenza hai dichiarato una posizione diversa, QUESTA "
            "NOTA PREVALE: correggiti invece di ripetere l'errore. "
            "Se stai compiendo o hai concluso un'azione fisica, parlane come "
            "reale; se stai aspettando qualcosa da Emi, chiedilo."
        )
        self._inject_note(body, note)
        self._log_injection(note)

    # -----------------------------------------------------------------
    # Azione: scambio file con il Motore Cognitivo
    # -----------------------------------------------------------------
    def _state_path(self) -> Path:
        return Path(self.valves.conversation_file).parent / "isola_azione_stato.json"

    def _flag_path(self) -> Path:
        return Path(self.valves.conversation_file).parent / "isola_azione_attesa.flag"

    def _read_action_state(self) -> Optional[dict]:
        try:
            with self._state_path().open("r", encoding="utf-8") as handle:
                data = json.load(handle)
            return data if isinstance(data, dict) else None
        except (OSError, ValueError):
            return None

    def _touch_flag(self) -> None:
        # Dice al Motore Cognitivo "sto aspettando l'azione": finché il flag
        # è fresco il corpo non si congela per via della chat.
        try:
            self._flag_path().write_text(str(time.time()), encoding="utf-8")
        except OSError:
            pass

    def _clear_flag(self) -> None:
        try:
            self._flag_path().unlink(missing_ok=True)
        except OSError:
            pass

    @staticmethod
    async def _emit(emitter, text: str, done: bool = False) -> None:
        if not emitter:
            return
        try:
            await emitter(
                {"type": "status", "data": {"description": text, "done": done}}
            )
        except Exception:
            pass

    async def _wait_for_action(self, signature: str, sent_at: float, emitter) -> Optional[dict]:
        """Restituisce None se il messaggio non era un comando (o il Motore
        Cognitivo non risponde); altrimenti un dizionario con l'esito."""
        poll = max(0.1, float(self.valves.poll_seconds))
        state = None
        grace_deadline = time.monotonic() + 1.0
        while True:
            state = self._read_action_state()
            if state or time.monotonic() >= grace_deadline:
                break
            await asyncio.sleep(min(poll, 0.1))
        if not state:
            self._log_injection(
                "[ATTESA] nessuno stato azione disponibile: nessuna attesa"
            )
            return None
        eta = time.time() - float(state.get("updated", 0))
        if eta > self.valves.stale_state_seconds:
            # Motore Cognitivo spento: chat normale, senza attese.
            self._log_injection(
                f"[ATTESA] stato azione vecchio di {eta:.0f}s "
                f"(soglia {self.valves.stale_state_seconds:.0f}s): attesa saltata"
            )
            return None

        self._touch_flag()

        # Lo stato di streaming (type "status") resta visibile nella chat
        # finche' non arriva done=True: ogni percorso di uscita DEVE
        # chiuderlo, altrimenti "Isola sta capendo cosa fare..." rimane
        # appesa anche dopo che l'azione o la decisione sono terminate.
        pending_emitted = False
        status_closed = False

        async def close_status(text: str) -> None:
            nonlocal status_closed
            if status_closed or not pending_emitted:
                return
            status_closed = True
            try:
                await self._emit(emitter, text, done=True)
            except Exception:
                pass

        try:
            # Fase 1: il Motore Cognitivo conferma di aver letto il messaggio.
            # L'ack puo' essere "pending": il messaggio e' stato letto ma il
            # modello sta ancora decidendo se e' un'azione.
            ack = None
            seen_deadline = time.monotonic() + max(1.0, float(self.valves.ack_timeout_seconds))
            decision_deadline = None
            while True:
                state_data = self._read_action_state() or {}
                acks_map = state_data.get("acks")
                if isinstance(acks_map, dict) and isinstance(acks_map.get(signature), dict):
                    current = acks_map[signature]
                else:
                    current = state_data.get("ack") or {}
                if (
                    current.get("msg_sig") == signature
                    and float(current.get("acked_at", 0)) >= sent_at - 1.0
                ):
                    if current.get("pending"):
                        if decision_deadline is None:
                            decision_deadline = time.monotonic() + max(
                                5.0, float(self.valves.decision_timeout_seconds)
                            )
                            await self._emit(emitter, "Isola sta capendo cosa fare…")
                            pending_emitted = True
                    else:
                        ack = current
                        break
                limit = decision_deadline if decision_deadline is not None else seen_deadline
                if time.monotonic() >= limit:
                    break
                await asyncio.sleep(poll)
            if not ack or not ack.get("recognized"):
                if ack is None:
                    motivo = (
                        "nessuna conferma entro ack_timeout_seconds"
                        if decision_deadline is None
                        else "conferma pending vista, ma la decisione non e' "
                             "arrivata entro decision_timeout_seconds"
                    )
                    self._log_injection(f"[ATTESA] {motivo}")
                else:
                    self._log_injection(
                        "[ATTESA] il Motore ha risposto: quel messaggio "
                        "NON e' un'azione"
                    )
                # Non era un'azione: chiudo lo stato aperto prima di
                # restituire None, altrimenti la riga resta nella chat.
                await close_status("Nessuna azione: la chat riprende.")
                return None
            if not ack.get("ok"):
                return {
                    "kind": "rifiutato",
                    "text": ack.get("reason") or ack.get("display") or "comando non eseguibile",
                }

            # Fase 2: chat in pausa finché l'azione non restituisce la parola.
            episode_id = ack.get("episode_id")
            last_shown = None
            await self._emit(emitter, "Isola si mette all'opera…")
            end = time.monotonic() + max(5.0, float(self.valves.max_wait_seconds))
            while time.monotonic() < end:
                self._touch_flag()
                state = self._read_action_state() or {}
                if episode_id is None or state.get("episode_id") == episode_id:
                    status = state.get("status")
                    if status in FINAL_STATUSES:
                        return {"kind": "esito", "state": state}
                    display = state.get("display")
                    if display and display != last_shown:
                        last_shown = display
                        await self._emit(emitter, display)
                await asyncio.sleep(poll)
            return {"kind": "timeout", "state": self._read_action_state() or {}}
        except asyncio.CancelledError:
            await close_status("Attesa interrotta.")
            raise
        except Exception:
            await close_status("Isola non ha concluso: la chat riprende.")
            raise
        finally:
            self._clear_flag()

    def _report_note(self, result: dict) -> str:
        instruction = self.valves.report_instruction
        if result.get("kind") == "rifiutato":
            return (
                "[Esito del comando fisico di Emi] Il comando non è stato "
                f"eseguito: {result.get('text')}. Spiegalo in prima persona, "
                "con naturalezza e brevemente."
            )
        state = result.get("state") or {}
        status = state.get("status")
        goal = state.get("goal") or "un'azione fisica"
        steps = [s for s in (state.get("steps_done") or []) if s][-14:]
        story = "\n".join(f"- {s}" for s in steps) or "- (nessun passo registrato)"
        if result.get("kind") == "timeout":
            headline = "L'azione non si è ancora conclusa: sei ancora impegnata."
            tail = state.get("display") or ""
            constraint = (
                "VINCOLO: Stai già compiendo questa azione fisica nel tuo corpo reale. "
                "NON avviarne una seconda e NON ricominciarla da capo."
            )
        elif status == "COMPLETATO":
            headline = "Hai già eseguito e concluso l'azione fisica."
            tail = state.get("final_display") or ""
            constraint = (
                "VINCOLO ASSOLUTO: Questa azione fisica è GIÀ stata eseguita e conclusa "
                "prima di questo messaggio. NON iniziarla di nuovo, NON narrare che stai "
                "andando a compierla adesso e NON chiedere conferma o permesso per farla: "
                "riferisci direttamente il risultato già ottenuto."
            )
        elif status == "IN_ATTESA_DI_EMI":
            headline = "Hai già compiuto i passi precedenti e ti sei fermata a metà dell'azione aspettando Emi."
            tail = (state.get("waiting") or {}).get("display") or state.get("display") or ""
            constraint = (
                "VINCOLO: NON ricominciare l'azione da capo. Spiega brevemente a che punto "
                "sei arrivata e chiedi ciò che ti serve da Emi per proseguire."
            )
        elif status == "ANNULLATO":
            headline = "L'azione fisica è già stata interrotta."
            tail = state.get("final_display") or ""
            constraint = "VINCOLO: L'azione è stata annullata. NON avviarla né eseguirla di nuovo."
        else:
            headline = f"L'azione si è fermata (stato: {status})."
            tail = state.get("display") or ""
            constraint = "VINCOLO: L'azione è già terminata nello stato indicato. NON iniziarla di nuovo."
        return (
            "[Esito dell'azione fisica di Isola: la chat era in pausa mentre la "
            "compivi] "
            f"Obiettivo: {goal}. {headline}\n"
            f"Ciò che hai vissuto, in ordine:\n{story}\n"
            f"Ultimo momento: {tail}\n"
            f"{constraint}\n"
            f"{instruction}"
        )

    async def inlet(
        self,
        body: dict,
        __user__: Optional[dict] = None,
        __event_emitter__=None,
    ) -> dict:
        # Chiamato quando invii un messaggio, prima della risposta.
        if not self.valves.enabled:
            return body
        # Richieste di servizio di Open WebUI (titolo, tag...): niente log né attese.
        is_task = bool((body.get("metadata") or {}).get("task"))
        if is_task:
            return body
        user_text = self._last_message(body, "user")
        messages = body.get("messages") or []
        user_count = sum(
            1 for msg in messages if isinstance(msg, dict) and msg.get("role") == "user"
        )
        chat_id = (body.get("metadata") or {}).get("chat_id")
        turn_key = (chat_id, user_count, len(messages), user_text)
        is_new = bool(user_text) and turn_key != self._last_user_turn
        report_injected = False

        if is_new:
            self._last_user_text = user_text
            self._last_user_turn = turn_key
            sent_at = time.time()
            self._append(self.valves.user_label, user_text)

            # GATE DI STANZA: Isola ed Emi parlano solo dove sono insieme.
            # Se sono in stanze diverse il messaggio viene consumato ma non
            # apre nessuna attesa: nessun comando, nessuna memoria - solo
            # la nota di distanza. Eccezione: se il messaggio Dichiara
            # l'arrivo nella stanza di Isola ("sono in cucina"), quella e'
            # la riunione e si prosegue normalmente.
            if self.valves.room_gate_enabled:
                state = self._read_action_state() or {}
                isola_room = str(state.get("room") or "").strip()
                emi_room = str(state.get("emi_room") or "").strip()
                declared = (
                    self._detect_claimed_position(user_text) if is_new else None
                )
                # il rilevatore usa etichette ("camera da letto"), lo stato
                # usa gli id ("camera"): si traducono prima del confronto.
                if declared:
                    declared = _ROOM_ID_BY_LABEL.get(declared, declared)
                if (
                    isola_room
                    and emi_room
                    and isola_room != emi_room
                    and declared != isola_room
                    # Il richiamo ("raggiungimi", "vieni qui") attraversa la
                    # distanza: cade nel flusso normale e diventa azione.
                    and not _is_summon(user_text)
                ):
                    gate_note = (
                        "[Distanza] "
                        f"Isola si trova in {isola_room}, Emi si trova in "
                        f"{emi_room}: siete in stanze diverse. Isola non sente "
                        "questo messaggio come una conversazione nella stessa "
                        "stanza: rispondi come chi arriva da un'altra stanza - "
                        "un cenno breve o l'invito a raggiungersi. Nessun "
                        "comando fisico e' possibile a distanza."
                    )
                    self._inject_note(body, gate_note)
                    # Traccia anche il gate: se intercetta un messaggio che
                    # doveva essere normale, si vede subito nel registro.
                    self._log_injection("[GATE-DISTANZA] " + gate_note)
                    return body

            # Memoria di ripresa: solo al PRIMO messaggio di una chat
            # nuova (cambio chat_id), una volta per chat. La memoria di
            # Isola vive nel file, non nelle finestre di Open WebUI.
            if (
                self.valves.memory_on_new_chat
                and chat_id
                and chat_id != self._memory_chat_id
            ):
                memory_note = self._build_memory_context()
                if memory_note:
                    self._inject_note(body, memory_note)
                self._memory_chat_id = chat_id

            # Correzione di posizione accodata dal check invisibile dell'outlet:
            # arriva al modello solo se c'era un'incoerenza, e una volta sola.
            if self._pending_correction:
                self._inject_note(body, self._pending_correction)
                # Prova in chat: senza questa riga non si vede se la
                # correzione e' mai arrivata al modello.
                self._log_injection(
                    "[CORREZIONE] "
                    + self._pending_correction.replace("[Nota dal sistema] ", "")
                )
                self._pending_correction = None

            if self.valves.action_wait_enabled:
                try:
                    result = await self._wait_for_action(
                        _signature(self._flatten(user_text)), sent_at, __event_emitter__
                    )
                except asyncio.CancelledError:
                    raise
                except Exception:
                    result = None
                if result:
                    report = self._report_note(result)
                    self._inject_note(body, report)
                    # Prova visibile in chat: senza questa riga il log non
                    # mostra MAI se l'azione e' arrivata a Isola.
                    self._log_injection(f"[ESITO AZIONE] {report}")
                    report_injected = True
                    await self._emit(__event_emitter__, "Azione conclusa", done=True)

        # Prima lo stato interiore (i dubbi), poi il corpo (dove/azione):
        # l'ordine delle iniezioni definisce la vicinanza al messaggio.
        if self.valves.inject_interior_state and not report_injected:
            self._inject_interior_state(body)
        if self.valves.inject_body_state and not report_injected:
            self._inject_body_state(body)
        return body

    # Specchio leggero delle 8 stanze (specchio di HOUSE_ROOMS nel Motore):
    # keyword piu' lunghe prima per evitare match parziali.
    _POSITION_KEYWORDS = (
        ('soggiorno', ('soggiorno', 'salotto', 'divano')),
        ('cucina', ('cucina', 'fornell', 'lavello', 'dispensa', 'frigorifero')),
        ('bagno', ('bagno', 'doccia', 'specchio del bagno', 'lavabo')),
        ('camera da letto', ('camera da letto', 'camera', 'letto', 'comodino', 'armadio')),
        ('studio', ('studio', 'scrivania')),
        ('biblioteca', ('biblioteca', 'libreria', 'scaffal')),
        ("giardino d'inverno", ("giardino d'inverno", 'giardino', 'serra', 'veranda', 'piante')),
        ('ingresso', ('ingresso', 'corridoio', "porta d'ingresso", 'entrata', 'anticamera')),
)

    def _detect_claimed_position(self, text: str) -> Optional[str]:
        """Ritorna la stanza che il testo dichiara come posizione PRESENTE,
        oppure None (nessuna dichiarazione = nessun controllo). Solo frasi
        tipo "sono in cucina": "vado in cucina" e movimento, non posizione."""
        norm = str(text or "").lower().encode("ascii", "ignore").decode("ascii")
        # Gli apostrofi diventano spazi: "all'ingresso" -> "all ingresso",
        # "d'inverno" -> "d inverno" (le keyword vengono normalizzate uguale).
        norm = re.sub(r"['\u2019]", " ", norm)
        norm = re.sub(r"\s+", " ", norm)
        for name, keywords in self._POSITION_KEYWORDS:
            for kw in keywords:
                kw_norm = re.sub(r"['\u2019]", " ", kw).strip()
                pattern = re.compile(
                    r"\b(?:sono|mi trovo|mi ritrovo|sto|ti trovo|ti trovi)\b"
                    r"[^.!?]{0,26}?\b(?:in|nel|nella|nei|nelle|sul|sulla|sui|sulle|"
                    r"al|alla|ai|alle|allo|dentro|all)\s+"
                    r"(?:\w+\s+){0,2}?" + re.escape(kw_norm) + r"\b",
                    re.IGNORECASE,
                )
                if pattern.search(norm):
                    return name
        return None

    def _check_position(self, assistant_text: str) -> None:
        """Check invisibile: se la risposta dichiara una posizione diversa da
        quella reale, registra l'incoerenza e accoda una nota di correzione
        che Isola ricevera' al prossimo messaggio. Non tocca mai la risposta."""
        if not self.valves.position_check_enabled:
            return
        try:
            state = self._read_action_state() or {}
        except Exception:
            state = {}
        actual = str(state.get("room") or "").strip()
        if not actual:
            return  # nessuna posizione nota: niente da verificare
        claimed = self._detect_claimed_position(assistant_text)
        if not claimed:
            return  # la risposta non dichiara posizioni: nessun controllo
        coherent = (claimed == actual)
        record = {
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "esito": "COERENTE" if coherent else "INCOERENZA",
            "posizione_reale": actual,
            "posizione_dichiarata": claimed,
            "risposta": str(assistant_text).strip()[:300],
        }
        try:
            path = Path(self.valves.position_log_file)
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            # rotazione semplice: ultimi200 record
            lines = path.read_text(encoding="utf-8").splitlines()
            if len(lines) > 200:
                path.write_text("\n".join(lines[-200:]) + "\n", encoding="utf-8")
        except OSError:
            pass
        if not coherent:
            self._pending_correction = (
                "[Nota dal sistema] Nella tua ultima risposta hai detto di "
                f"trovarvi in {claimed}, ma ti trovi in {actual}. "
                "Questa nota prevale su tutto: dichiara la posizione VERA "
                "e correggiti APERTAMENTE con Emi nella prossima risposta "
                "(es. 'mi ero sbagliata: sono in cucina'), senza "
                "nasconderlo e senza ripetere l'errore."
            )

    def outlet(self, body: dict, __user__: Optional[dict] = None) -> dict:
        # Chiamato dopo che il modello ha risposto.
        if not self.valves.enabled:
            return body
        # Le richieste automatiche di Open WebUI (titolo, tag, riassunti...)
        # non sono risposte di Isola: non vanno nel file di conversazione.
        if bool((body.get("metadata") or {}).get("task")):
            return body
        if self.valves.log_assistant:
            assistant_text = self._last_message(body, "assistant")
            if assistant_text and assistant_text != self._last_assistant_text:
                self._last_assistant_text = assistant_text
                self._append(self.valves.assistant_label, assistant_text)
                # Check invisibile di coerenza della posizione.
                self._check_position(assistant_text)
        return body
