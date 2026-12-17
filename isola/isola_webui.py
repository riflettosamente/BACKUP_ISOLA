"""
isola_webui.py — lettore in SOLA LETTURA delle chat precedenti di OWUI
version: 0.1.1

0.1.1 — RICERCA PER ARGOMENTO (H24 recupero ricordi)
  ricordi_webui() accetta query: cerca nel testo, nelle risposte e
  nel titolo della chat (instr, senza jolly). SOLO LETTURA:
  nessuno schema toccato, nessuna migrazione, webui.db invariato.
  L'intestazione di chat riporta titolo e, se manca, l'id.

Perche' esiste
    Prima della migrazione, le conversazioni con Emi vivevano in
    F:\\OPEN WebUI\\data\\webui.db (Open WebUI). La nuova app non le ha
    importate (scelta di Emi: nessun import), quindi restano li.
    Questo modulo le rende interrogabili AL MOMENTO DELLA RICHIESTA,
    senza copiarle: la funzione e' la stessa di 'ricordi' (isola.db),
    ma punta alla cronologia precedente.

VINCOLI (rispettati per costruzione)
    1. webui.db e' un file PROIBITO: qui viene aperto SOLO in lettura.
       - URI  file:...?mode=ro   -> SQLite rifiuta qualsiasi scrittura
       - PRAGMA query_only = ON  -> doppia difesa
       - se il file manca: ERRORE, mai creazione (mode=ro non crea)
    2. Nessuna scrittura, nessuna modifica, nessun dump: solo SELECT.
    3. Ogni errore diventa una STRINGA: il turno di chat non muore.

SCHEMA (verificato con ispeziona_webui.py sul DB reale, 0 contenuti letti)
    chat_message (888 righe): role, content, output, created_at, chat_id
    chat         ( 14 righe): id, title, summary, archived
    La colonna col testo dipende dal ruolo (content per l'utente,
    output per l'assistente): si usa COALESCE e si legge cio' che c'e'.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

# Default coerente con DEFAULT_BASE_DIR dello shell (F:\OPEN WebUI).
DATABASE_DEFAULT = Path(r"F:\OPEN WebUI\data\webui.db")

MAX_CARATTERI = 4000
RUOLI = {"user": "Emi", "assistant": "Isola", "system": "System"}


def _ts(bruto: Any) -> str:
    """created_at -> 'AAAA-MM-GG HH:MM:SS' (formato di isola.db).

    Accetta ISO con 'T', ISO con spazio, epoch in secondi. Qualsiasi
    cosa non sia riconoscibile passa invariata: nessuna eccezione.
    """
    if bruto is None:
        return ""
    testo = str(bruto).strip()
    if not testo:
        return ""
    if testo.isdigit() and len(testo) in (10, 13):
        try:
            valore = int(testo) / (1000 if len(testo) == 13 else 1)
            return datetime.fromtimestamp(valore).strftime("%Y-%m-%d %H:%M:%S")
        except (OSError, OverflowError, ValueError):
            return testo
    return testo.replace("T", " ").split(".")[0][:19]


def _giorno_iso(data: str) -> str:
    """GG-MM-AAAA oppure AAAA-MM-GG -> AAAA-MM-GG ('')."""
    testo = str(data or "").strip()
    if not testo:
        return ""
    parti = testo.split("-")
    if len(parti) != 3:
        return ""
    if len(parti[0]) == 4:
        return testo
    if len(parti[2]) == 4:
        return f"{parti[2]}-{parti[1]}-{parti[0]}"
    return ""


def _testo(riga: sqlite3.Row) -> str:
    """Il messaggio e' in content (utente) o output (assistente)."""
    for chiave in ("content", "output"):
        valore = riga[chiave] if chiave in riga.keys() else None
        if valore and str(valore).strip():
            return str(valore).strip()
    return ""


def apri(percorso: Path | str) -> sqlite3.Connection:
    """Connessione in SOLA LETTURA. Solleva se il file non esiste."""
    path = Path(percorso)
    con = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA query_only = ON")   # doppia difesa
    return con


def esiste(percorso: Path | str) -> bool:
    return Path(percorso).is_file()


def ricordi_webui(
    percorso: Path | str,
    limite: int = 50,
    data: str = "",
    query: str = "",
) -> str:
    """Le conversazioni PRECEDENTI (OWUI), stessa forma di 'ricordi'.

    Nessuna eccezione: file manca / schema diverso / query fallita ->
    stringa chiara. Il turno continua.
    """
    try:
        conta = int(limite)
    except (TypeError, ValueError):
        conta = 50
    conta = max(1, min(conta, 100))

    if not esiste(percorso):
        return (
            "webui.db non trovato: non ho accesso alle conversazioni "
            "precedenti di OWUI. Usa 'ricordi' per la memoria corrente."
        )

    try:
        con = apri(percorso)
    except sqlite3.Error as e:
        return f"webui.db non leggibile (sola lettura): {e}"

    try:
        sql = (
            "SELECT m.role, m.content, m.output, m.created_at, m.chat_id,"
            "       c.title"
            " FROM chat_message AS m"
            " LEFT JOIN chat AS c ON c.id = m.chat_id"
        )
        param: list[Any] = []
        condizioni: list[str] = []
        giorno = _giorno_iso(data)
        if giorno:
            condizioni.append("substr(m.created_at, 1, 10) = ?")
            param.append(giorno)
        # RICERCA PER ARGOMENTO (H24 recupero ricordi). SOLO LETTURA:
        # la query non tocca lo schema e non migra nulla. instr() e non
        # LIKE, cosi' i caratteri jolly dell'utente non alterano la
        # ricerca. Copre testo, risposta e titolo della chat.
        termine = str(query or "").strip()
        if termine:
            condizioni.append(
                "(instr(lower(m.content), lower(?)) > 0"
                " OR instr(lower(coalesce(m.output, '')), lower(?)) > 0"
                " OR instr(lower(coalesce(c.title, '')), lower(?)) > 0)"
            )
            param.extend([termine, termine, termine])
        if condizioni:
            sql += " WHERE " + " AND ".join(condizioni)
        sql += " ORDER BY m.created_at DESC LIMIT ?"
        param.append(conta)
        righe = con.execute(sql, param).fetchall()
    except sqlite3.Error as e:
        return f"Interrogazione fallita: {e}"
    finally:
        con.close()

    if not righe:
        if data:
            return (
                f"Nessuna conversazione precedente per {data}. "
                "Prova senza data, oppure usa 'ricordi' per il presente."
            )
        return (
            "Nessuna conversazione precedente trovata in webui.db: usa "
            "'ricordi' per la memoria corrente."
        )

    # le piu' recenti prima: si rileggono in ordine cronologico
    righe = list(reversed(righe))
    uscite: list[str] = []
    ultima_chat: Optional[str] = None
    for riga in righe:
        chat_id = str(riga["chat_id"] or "")
        if chat_id != ultima_chat:
            titolo = str(riga["title"] or "").strip() or "senza titolo"
            # titolo + identificativo: se il titolo manca, resta l'id
            suffisso = f" [{chat_id[:8]}]" if not str(riga["title"] or "").strip() else ""
            uscite.append(f"--- chat: {titolo}{suffisso} ---")
            ultima_chat = chat_id
        testo = _testo(riga)
        if not testo:
            continue
        ruolo = RUOLI.get(str(riga["role"] or ""), str(riga["role"] or "?"))
        uscite.append(f"[{_ts(riga['created_at'])}] {ruolo}: {testo}")

    if not uscite:
        return "Conversazioni trovate ma nessun testo leggibile."
    return "\n".join(uscite)[:MAX_CARATTERI]


def statistiche_webui(percorso: Path | str) -> dict[str, Any]:
    """Solo conteggi: per il controllo di avvio. Nessun contenuto."""
    out: dict[str, Any] = {"esiste": esiste(percorso), "messaggi": 0,
                           "chat": 0, "errore": ""}
    if not out["esiste"]:
        out["errore"] = "file assente"
        return out
    try:
        con = apri(percorso)
    except sqlite3.Error as e:
        out["errore"] = str(e)
        return out
    try:
        out["messaggi"] = con.execute(
            "SELECT COUNT(*) FROM chat_message").fetchone()[0]
        out["chat"] = con.execute("SELECT COUNT(*) FROM chat").fetchone()[0]
    except sqlite3.Error as e:
        out["errore"] = str(e)
    finally:
        con.close()
    return out
