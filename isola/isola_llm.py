"""
isola_llm.py — Gestore unico delle richieste a LM Studio (Gemma4-12B)
version: 0.1.3

0.1.3 — DIAGNOSTICA TEMPORANEA (docs/VERIFICA.md, 19-12-2026)
  Aggiunta SOLO osservazione della risposta grezza in _post_json():
  una riga JSONL (ts, finish_reason, chiavi di choices[0] e di message,
  content/reasoning_content/tool_calls troncati, tool_calls in
  choices[0] e alla radice, usage, contatori della richiesta) scritta
  dopo `dati = response.json()` e prima di ogni parsing.
  Attiva SOLO con ISOLA_RAW_LLM=1 (spenta di default). File separato
  in <uploads>/diagnostica/isola_llm_raw.jsonl, cappello a 400 righe /
  2 MB, rotazione a 2 archivi, campi testuali troncati a 2000 car:
  nessuna conversazione completa su disco. Nessuna lettura del file,
  nessun cambi di payload, parser, prompt, strumenti o priorita': il
  comportamento del worker resta identico, a flag spento anche del
  tutto. Gli errori di scrittura sono assorbiti. Rimozione: cancellare
  il blocco "DIAGNOSTICA TEMPORANEA" e la chiamata in _post_json().
  Nessun intervento sullo streaming (non serve al percorso dei tool).

UN solo worker: ogni richiesta a LM Studio passa da qui e viene
eseguita in sequenza. La concorrenza e' impossibile per costruzione
(vincolo 4 dell'architettura 1.3.0, sez. 9.1).

PRIORITA' — numero minore = servito prima:
    0  chat
    1  pianificatore
    2  pensiero
    3  interprete semantico

La chat ha priorita' assoluta: quando ne arriva una, le richieste
cognitive gia' in coda o in corso vengono annullate. Il contrario non
succede mai: una richiest cognitiva non annulla mai una chat.

RILASCIO RISORSE: tutte le chiamate HTTP usano il contesto `with`,
quindi la connessione viene chiusa sempre — anche in caso di errore
o di interruzione a meta' stream.

CONTRATTO DI RITORNO identico a
IsolaCognitiveEngine._stream_chat_completion, cosi' l'override in
isola_cognizione.py sara' un sostituto puro:

    {"finish_reason": str|None,
     "message": {"content": str, "reasoning_content": str}}

oppure None se la richiesta e' stata annullata o e' fallita.

FASE 1 del progetto Isola CustomTkinter.
Vedere ANALISI_riutilizzo_cervello.txt v1.3.0, sez. 14 (fase 1).
"""

from __future__ import annotations

import json
import logging
import os
import queue
import threading
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Optional

import requests

LOGGER = logging.getLogger("isola.llm")

# ------------------------------------------------------------------
# Priorita'. Numero minore = servito prima.
# ------------------------------------------------------------------
PRIORITA_CHAT = 0
PRIORITA_PIANIFICATORE = 1
PRIORITA_PENSIERO = 2
PRIORITA_INTERPRETE = 3

_ETICHETTE = {
    PRIORITA_CHAT: "chat",
    PRIORITA_PIANIFICATORE: "pianificatore",
    PRIORITA_PENSIERO: "pensiero",
    PRIORITA_INTERPRETE: "interprete",
}

# Tipo di richiesta: solo "chat" genera testo.
_TIPO_CHAT = "chat"
_TIPO_MODELS = "models"

# =====================================================================
# DIAGNOSTICA TEMPORANEA (docs/VERIFICA.md, 19-12-2026)
# Scopo: catturare la risposta GREZZA di LM Studio prima del parsing, per
# distinguere le tre cause di "risposta vuota" (modello muto / tool_calls
# fuori dalla posizione letta / testo solo in reasoning_content).
#
#  - accesa SOLO da variabile d'ambiente ISOLA_RAW_LLM=1: spenta di
#    default, nessuna riga viene scritta e nessun percorso cambia;
#  - file SEPARATO (isola_llm_raw.jsonl) in una cartella "diagnostica",
#    mai negli archivi .jsonl del motore;
#  - NON scrive conversazioni: solo contatori, chiavi e campi troncati;
#  - cappello di dimensione + rotazione a _RAW_ARCHIVI copie;
#  - completamente INERTE: non tocca `dati`, ne' il payload, ne' il
#    parser, ne' i prompt, ne' gli strumenti; non viene mai riletta;
#  - qualunque errore e' assorbito: una giornata non puo' fermare un turno.
# Per rimuoverla: cancellare questo blocco e la chiamata in _post_json().
# =====================================================================
_ENV_RAW = "ISOLA_RAW_LLM"
_ENV_RAW_PERCORSO = "ISOLA_RAW_LLM_PATH"
_RAW_NOME = "isola_llm_raw.jsonl"
_RAW_CARATTERI = 2000            # ogni campo testuale memorizzato
_RAW_BYTE = 2_000_000            # dimensione massima del file attivo
_RAW_RIGHE = 400                 # righe prima della rotazione
_RAW_ARCHIVI = 2                 # copie archiviate: .1 e .2
_raw_lock = threading.Lock()
_raw_righe = 0


def _raw_attiva() -> bool:
    """True solo con ISOLA_RAW_LLM=1 (o true/on/si)."""
    return os.environ.get(_ENV_RAW, "").strip().lower() in (
        "1", "true", "on", "si", "sì")


def _raw_taglio(valore: Any) -> Any:
    """Copia troncata: mai una conversazione intera su disco."""
    if valore is None or isinstance(valore, (int, float, bool)):
        return valore
    if not isinstance(valore, str):
        try:
            valore = json.dumps(valore, ensure_ascii=False, default=str)
        except Exception:  # noqa: BLE001
            valore = repr(valore)
    if len(valore) <= _RAW_CARATTERI:
        return valore
    return (valore[:_RAW_CARATTERI]
            + f"…[{len(valore) - _RAW_CARATTERI} car omessi]")


def _raw_struttura(valore: Any) -> Any:
    """Mantiene la struttura (tool_calls, usage) se entra nel cappello."""
    if valore is None:
        return None
    try:
        serializzato = json.dumps(valore, ensure_ascii=False, default=str)
    except Exception:  # noqa: BLE001
        return _raw_taglio(repr(valore))
    if len(serializzato) <= _RAW_CARATTERI:
        return valore
    return _raw_taglio(serializzato)


def _raw_percorso() -> Path:
    """Diagnostica accanto alle uploads del progetto, se noto."""
    esplicito = os.environ.get(_ENV_RAW_PERCORSO, "").strip()
    if esplicito:
        return Path(esplicito)
    try:
        # import pigro: attivo solo con la diagnostica accesa, nessuna
        # dipendenza nuova nel percorso normale del worker.
        from isola_memoria import DEFAULT_UPLOADS
        return Path(DEFAULT_UPLOADS) / "diagnostica" / _RAW_NOME
    except Exception:  # noqa: BLE001 — fallback: accanto a questo modulo
        return Path(__file__).resolve().parent / "diagnostica" / _RAW_NOME


def _raw_ruota(percorso: Path) -> None:
    for i in range(_RAW_ARCHIVI, 1, -1):
        precedente = percorso.with_name(f"{percorso.name}.{i - 1}")
        if precedente.exists():
            os.replace(precedente, percorso.with_name(f"{percorso.name}.{i}"))
    if percorso.exists():
        os.replace(percorso, percorso.with_name(f"{percorso.name}.1"))


def _raw_registra(dati: Any, req: "Richiesta",
                  stato_http: Any = None) -> None:
    """Una riga JSONL con la risposta grezza, prima di ogni parsing.

    Mai sollevare: il chiamante e' gia' protetto, ma la funzione si
    protegge da sola per non dipendere dall'ordine dei call site.
    """
    global _raw_righe
    if not _raw_attiva():
        return
    try:
        radice = dati if isinstance(dati, dict) else {}
        scelte = radice.get("choices")
        scelte = scelte if isinstance(scelte, list) else []
        scelta = scelte[0] if scelte and isinstance(scelte[0], dict) else {}
        messaggio = scelta.get("message")
        messaggio = messaggio if isinstance(messaggio, dict) else {}
        delta = scelta.get("delta")
        delta = delta if isinstance(delta, dict) else {}
        sorgente = messaggio or delta
        payload = getattr(req, "payload", None)
        payload = payload if isinstance(payload, dict) else {}
        strumenti = payload.get("tools")
        strumenti = strumenti if isinstance(strumenti, list) else []
        messaggi = payload.get("messages")
        messaggi = messaggi if isinstance(messaggi, list) else []
        # NON vengono mai registrati: messages, prompt, chiavi API, corpo
        # completo della richiesta. Solo contatori e nomi degli strumenti.
        riga = {
            "ts": datetime.now().isoformat(timespec="milliseconds"),
            "thread": threading.current_thread().name,
            "priorita": getattr(req, "priorita", None),
            "stato_http": stato_http,
            "model_richiesto": payload.get("model"),
            "chiavi_risposta": sorted(radice)[:40],
            "n_choices": len(scelte),
            "finish_reason": scelta.get("finish_reason"),
            "chiavi_choice": sorted(scelta)[:40],
            "chiavi_message": sorted(sorgente)[:40],
            "message_presente": bool(messaggio),
            "delta_presente": bool(delta),
            "content": _raw_taglio(sorgente.get("content")),
            "reasoning_content": _raw_taglio(sorgente.get("reasoning_content")),
            "tool_calls_message": _raw_struttura(sorgente.get("tool_calls")),
            # posizione che il parser NON legge: se qui c'e' qualcosa e in
            # message no, la chiamata arriva ma viene perduta.
            "tool_calls_choice": _raw_struttura(scelta.get("tool_calls")),
            "tool_calls_radice": _raw_struttura(radice.get("tool_calls")),
            "ruolo": sorgente.get("role"),
            "usage": radice.get("usage"),
            "error": _raw_taglio(radice.get("error")),
            "stream_richiesto": payload.get("stream"),
            "n_messages": len(messaggi),
            "n_tools": len(strumenti),
            "tools": [str(((t or {}).get("function") or {}).get("name") or "")
                      for t in strumenti][:40],
        }
        percorso = _raw_percorso()
        with _raw_lock:
            percorso.parent.mkdir(parents=True, exist_ok=True)
            try:
                troppo_grande = (percorso.exists()
                                 and percorso.stat().st_size > _RAW_BYTE)
            except OSError:
                troppo_grande = False
            if _raw_righe >= _RAW_RIGHE or troppo_grande:
                _raw_ruota(percorso)
                _raw_righe = 0
            with open(percorso, "a", encoding="utf-8") as handle:
                handle.write(json.dumps(riga, ensure_ascii=False,
                                        default=str) + "\n")
            _raw_righe += 1
    except Exception:  # noqa: BLE001 — la diagnosi non ferma mai un turno
        LOGGER.debug("diagnostica raw non registrata", exc_info=True)


def fix_mojibake(testo: str) -> str:
    """Ripara stringhe UTF-8 interpretate erroneamente come Latin-1.

    Stessa funzione del Motore Cognitivo (isola_pensiero.pyw:183), che
    la usa per pensieri e interprete. Il problema nasce qui a monte:
    requests assegna ISO-8859-1 a qualunque Content-Type di tipo
    "text/*" senza charset (default RFC 2616), quindi l'SSE di LM
    Studio viene decodificato male e "è" diventa "Ã¨".

    Inoltre si applica DOPO la decodifica: copre anche il caso in cui
    il mojibake lo produca il modello stesso.
    """
    if not testo:
        return ""
    try:
        return testo.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return testo


class Richiesta:
    """Unita' di lavoro ordinabile.

    L'ordinamento e' su (priorita, seq): la priorita' decide, la seq
    garantisce stabilita' tra richieste uguali (FIFO allo stesso livello).
    Senza seq servirebbe __eq__/__hash__ coerenti con __lt__.
    """

    __slots__ = (
        "priorita", "seq", "payload", "stream", "tipo",
        "annulla_cognitivi", "cancel_check",
        "annulla", "completato", "risultato",
    )

    def __init__(
        self,
        priorita: int,
        seq: int,
        payload: Optional[dict],
        stream: bool,
        tipo: str,
        annulla_cognitivi: bool,
        cancel_check: Optional[Callable[[], bool]],
    ) -> None:
        self.priorita = priorita
        self.seq = seq
        self.payload = payload
        self.stream = stream
        self.tipo = tipo
        self.annulla_cognitivi = annulla_cognitivi
        self.cancel_check = cancel_check
        self.annulla = threading.Event()
        self.completato = threading.Event()
        self.risultato: Any = None

    def __lt__(self, altro: "Richiesta") -> bool:
        return (self.priorita, self.seq) < (altro.priorita, altro.seq)

    def __repr__(self) -> str:  # utile nei log di test
        return f"<Richiesta {_ETICHETTE.get(self.priorita, self.priorita)} #{self.seq}>"


class IsolaLLM:
    """Gestore unico. Un solo thread worker, coda a priorita'."""

    def __init__(
        self,
        url: str = "http://localhost:1234/v1",
        model: str = "gemma4-12b-qat-uncensored-hauhaucs-balanced",
        timeout: float = 180.0,
        connect_timeout: float = 10.0,
    ) -> None:
        self.url = url.rstrip("/")
        self.model = model
        self.timeout = timeout
        self.connect_timeout = connect_timeout
        self.chat_url = f"{self.url}/chat/completions"
        self.models_url = f"{self.url}/models"

        self._coda: "queue.PriorityQueue[Richiesta]" = queue.PriorityQueue()
        self._mx = threading.Lock()
        self._seq = 0
        self._vivi: set[Richiesta] = set()
        self._stop = threading.Event()
        self._occupato = threading.Event()
        self._ultimi_modelli: list[str] = []

        self._worker = threading.Thread(
            target=self._lavoratore, daemon=True, name="isola-llm"
        )
        self._worker.start()

    # ------------------------------------------------------------------
    # API pubblica
    # ------------------------------------------------------------------
    @property
    def in_coda(self) -> int:
        return self._coda.qsize()

    @property
    def occupato(self) -> bool:
        """True se il worker sta eseguendo una richiesta."""
        return self._occupato.is_set()

    @property
    def modelli(self) -> list[str]:
        """Ultimo elenco ricevuto da GET /models."""
        return list(self._ultimi_modelli)

    def esegui(
        self,
        payload: dict,
        priorita: int,
        *,
        stream: bool = True,
        cancel_check: Optional[Callable[[], bool]] = None,
        annulla_cognitivi: Optional[bool] = None,
        attesa: Optional[float] = None,
    ) -> Any:
        """Accoda una richiesta e ne attende il risultato.

        annulla_cognitivi: se None, decide la priorita' — True solo per
        la chat. Le richieste di controllo (GET /models) non annullano
        nulla, perche' non sono generazioni.
        """
        if self._stop.is_set():
            return None
        if annulla_cognitivi is None:
            annulla_cognitivi = priorita == PRIORITA_CHAT

        with self._mx:
            self._seq += 1
            req = Richiesta(
                priorita=priorita,
                seq=self._seq,
                payload=payload,
                stream=stream,
                tipo=_TIPO_CHAT,
                annulla_cognitivi=annulla_cognitivi,
                cancel_check=cancel_check,
            )
            self._vivi.add(req)
            self._coda.put(req)
            if annulla_cognitivi:
                # Priorita' assoluta della chat: le cognitive in coda o
                # in corso vengono marcate. Il worker le salta, oppure
                # interrompe lo stream in corso.
                scattate = 0
                for altra in self._vivi:
                    if altra.priorita > PRIORITA_CHAT and not altra.annulla.is_set():
                        altra.annulla.set()
                        scattate += 1
                if scattate:
                    LOGGER.info(
                        "Chat in arrivo: annullate %d richieste cognitive", scattate
                    )

        # margine: il worker puo' richiedere tempo per chiudere lo stream
        limite = attesa if attesa is not None else (self.timeout + 60.0)
        if not req.completato.wait(timeout=limite):
            LOGGER.warning("Attesa scaduta per %s", req)
            return None
        return req.risultato

    def chat(
        self, payload: dict, cancel_check: Optional[Callable[[], bool]] = None
    ) -> Any:
        """Priorita' assoluta. Annulla le richieste cognitive."""
        return self.esegui(payload, PRIORITA_CHAT, stream=True, cancel_check=cancel_check)

    def pianificatore(self, payload: dict) -> Any:
        """Non-streaming, non annulla nulla."""
        return self.esegui(payload, PRIORITA_PIANIFICATORE, stream=False)

    def pensiero(
        self, payload: dict, cancel_check: Optional[Callable[[], bool]] = None
    ) -> Any:
        """Streaming. Non annulla: puo' essere annullato dalla chat."""
        return self.esegui(payload, PRIORITA_PENSIERO, stream=True, cancel_check=cancel_check)

    def interprete(
        self, payload: dict, cancel_check: Optional[Callable[[], bool]] = None
    ) -> Any:
        """Non-streaming, bassa priorita'. Puo' essere annullato."""
        return self.esegui(
            payload, PRIORITA_INTERPRETE, stream=False, cancel_check=cancel_check
        )

    def check_connection(self, attesa: float = 30.0) -> dict:
        """GET /models — verifica connessione e presenza del modello.

        Passa dal worker come tutte le altre chiamate, ma NON annulla
        le richieste cognitive: non e' una generazione.
        """
        req = self._models_request(attesa)
        if req is None:
            return {"ok": False, "modello_presente": False, "modelli": []}
        return req

    def stop(self, timeout: float = 5.0) -> None:
        """Ferma il worker e libera chi sta aspettando."""
        self._stop.set()
        with self._mx:
            for req in self._vivi:
                req.annulla.set()
                req.completato.set()
        self._worker.join(timeout=timeout)

    # ------------------------------------------------------------------
    # Interni
    # ------------------------------------------------------------------
    def _models_request(self, attesa: float) -> Optional[dict]:
        with self._mx:
            self._seq += 1
            req = Richiesta(
                priorita=PRIORITA_CHAT,
                seq=self._seq,
                payload=None,
                stream=False,
                tipo=_TIPO_MODELS,
                annulla_cognitivi=False,
                cancel_check=None,
            )
            self._vivi.add(req)
            self._coda.put(req)

        if not req.completato.wait(timeout=attesa):
            LOGGER.warning("GET /models in attesa oltre %.0fs", attesa)
            return {"ok": False, "modello_presente": False, "modelli": []}
        return req.risultato

    def _lavoratore(self) -> None:
        """UNICO thread che tocca LM Studio. Non deve mai morire."""
        while not self._stop.is_set():
            try:
                req = self._coda.get(timeout=0.2)
            except queue.Empty:
                continue

            self._occupato.set()
            try:
                if req.annulla.is_set():
                    # Annullata prima di partire: nessuna chiamata HTTP.
                    req.risultato = None
                else:
                    req.risultato = self._esegui(req)
            except Exception as errore:  # noqa: BLE001 — il worker resta vivo
                LOGGER.exception("Errore non gestito in %s", req)
                req.risultato = (
                    {"ok": False, "modello_presente": False, "modelli": []}
                    if req.tipo == _TIPO_MODELS
                    else None
                )
            finally:
                with self._mx:
                    self._vivi.discard(req)
                req.completato.set()
                self._coda.task_done()
                self._occupato.clear()

    def _esegui(self, req: Richiesta) -> Any:
        try:
            if req.tipo == _TIPO_MODELS:
                return self._get_models()
            if req.stream:
                return self._post_stream(req)
            return self._post_json(req)
        except requests.RequestException as errore:
            # Disconnessione, timeout, 5xx: nessuna eccezione sale.
            if req.tipo == _TIPO_MODELS:
                LOGGER.info("LM Studio non raggiungibile: %s", errore)
                return {"ok": False, "modello_presente": False, "modelli": []}
            LOGGER.info("Richiesta a LM Studio fallita: %s", errore)
            return None

    # ------------------------------------------------------------------
    # Transport HTTP — tutti con `with` per il rilascio delle risorse
    # ------------------------------------------------------------------
    def _headers(self) -> dict:
        return {"Content-Type": "application/json; charset=utf-8"}

    @staticmethod
    def _forza_utf8(response) -> None:
        """Impone UTF-8 alla risposta.

        Senza charset, requests usa ISO-8859-1 per i tipi "text/*":
        l'SSE di LM Studio verrebbe letto male e "è" diventerebbe
        "Ã¨". Va chiamato PRIMA di iter_lines(decode_unicode=True).
        """
        response.encoding = "utf-8"

    def _get_models(self) -> dict:
        with requests.get(self.models_url, timeout=3) as response:
            response.raise_for_status()
            dati = response.json().get("data", []) or []
        ids = [str(m.get("id", "")) for m in dati if isinstance(m, dict)]
        self._ultimi_modelli = ids
        presente = self.model in ids
        if not presente:
            LOGGER.warning("Modello %s assente. Disponibili: %s", self.model, ids)
        return {"ok": True, "modello_presente": presente, "modelli": ids}

    def _post_json(self, req: Richiesta) -> Any:
        with requests.post(
            self.chat_url,
            json=req.payload,
            headers=self._headers(),
            timeout=(self.connect_timeout, self.timeout),
            stream=False,
        ) as response:
            response.raise_for_status()
            dati = response.json()
            # DIAGNOSTICA TEMPORANEA (ISOLA_RAW_LLM=1): la risposta grezza,
            # prima di qualsiasi elaborazione. Spenta non fa nulla; se
            # fallisce, il turno continua comunque invariato.
            try:
                _raw_registra(dati, req, getattr(response, "status_code", None))
            except Exception:  # noqa: BLE001 — la diagnosi non tocca il turno
                LOGGER.debug("diagnostica raw ignorata", exc_info=True)

        scelta = (dati.get("choices") or [{}])[0]
        messaggio = scelta.get("message") or {}
        return {
            "finish_reason": scelta.get("finish_reason"),
            "message": {
                "content": fix_mojibake(
                    self._coerce(messaggio.get("content"))
                ),
                "reasoning_content": fix_mojibake(
                    self._coerce(messaggio.get("reasoning_content"))
                ),
                # Tool-calling: senza questo campo la richiesta con
                # tools tornerebbe sempre senza tool_calls e il ciclo
                # in isola_conversazione non potrebbe mai partire.
                # Aggiunta INFORMATA: non cambia il contratto per gli
                # altri consumatori, che leggono solo content e
                # reasoning_content.
                "tool_calls": messaggio.get("tool_calls") or None,
                "role": messaggio.get("role") or "assistant",
            },
        }

    def _post_stream(self, req: Richiesta) -> Any:
        parti_contenuto: list[str] = []
        parti_ragionamento: list[str] = []
        finish_reason = None
        annullata = False

        with requests.post(
            self.chat_url,
            json=req.payload,
            headers=self._headers(),
            timeout=(self.connect_timeout, self.timeout),
            stream=True,
        ) as response:
            response.raise_for_status()
            # PRIMA di iter_lines: altrimenti l'SSE viene decodificato
            # come Latin-1 e la punteggiatura italiana si corrompe.
            self._forza_utf8(response)

            for raw_line in response.iter_lines(decode_unicode=True):
                # Due cancellazioni distinte: quella della chat (annulla)
                # e quella del chiamante (cancel_check del motore).
                if req.annulla.is_set():
                    annullata = True
                    LOGGER.info("Stream annullato per priorita' chat (%s)", req)
                    break
                if req.cancel_check and req.cancel_check():
                    annullata = True
                    LOGGER.info("Stream chiuso per attivita' chat/lock")
                    break

                if not raw_line:
                    continue
                if isinstance(raw_line, bytes):
                    raw_line = raw_line.decode("utf-8", errors="replace")

                line = raw_line.strip()
                if line.startswith("data:"):
                    line = line[5:].strip()
                if not line:
                    continue
                if line == "[DONE]":
                    break

                try:
                    chunk = json.loads(line)
                except json.JSONDecodeError:
                    LOGGER.debug("Evento SSE ignorato: %s", line[:160])
                    continue

                if chunk.get("error"):
                    raise ValueError(f"Errore stream LM Studio: {chunk['error']}")

                scelte = chunk.get("choices") or []
                if not scelte:
                    continue
                scelta = scelte[0]
                if scelta.get("finish_reason") is not None:
                    finish_reason = scelta.get("finish_reason")

                delta = scelta.get("delta") or scelta.get("message") or {}
                contenuto = self._coerce(delta.get("content"))
                if contenuto:
                    parti_contenuto.append(contenuto)
                ragionamento = self._coerce(delta.get("reasoning_content"))
                if ragionamento:
                    parti_ragionamento.append(ragionamento)

        if annullata:
            return None

        return {
            "finish_reason": finish_reason,
            "message": {
                # difesa in profondita': se il mojibake arriva dal
                # modello e non dal trasporto, qui viene comunque
                # riparato. Stessa funzione del motore.
                "content": fix_mojibake("".join(parti_contenuto)),
                "reasoning_content": fix_mojibake(
                    "".join(parti_ragionamento)
                ),
            },
        }

    @staticmethod
    def _coerce(valore: Any) -> str:
        """Contenuto testuale: str, o lista di blocchi {"text": ...}."""
        if isinstance(valore, str):
            return valore
        if isinstance(valore, list):
            pezzi = [
                b.get("text", "")
                for b in valore
                if isinstance(b, dict) and b.get("type") == "text"
            ]
            return "".join(p for p in pezzi if p)
        return ""
