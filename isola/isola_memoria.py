"""
isola_memoria.py — Memoria persistente di Isola CustomTkinter
version: 0.2.5

0.2.4 — RICERCA PER ARGOMENTO (H24 recupero ricordi)
  messaggi() accetta anche q: filtro di lettura "instr(lower(testo),
  lower(?)) > 0" aggiunto alla WHERE esistente. Nessun jolly (no LIKE),
  nessuno schema toccato, nessuna migrazione, nessuna cancellazione:
  i record origine="azione" restano selezionabili come gli altri.
  Comportamento senza q IDENTICO a prima.

0.2.3 — SEPARAZIONE: archivio azioni FUORI dalla proiezione (16-12-2026)
  rigenera_proiezione() esclude origine="azione" dal file DERIVATO
  isola_conversazione_ctk.txt, prima del tetto di righe.
  SQLite viene sempre letto per intero (totale_sqlite invariato): nessuna
  cancellazione, nessuna migrazione, nessuna modifica di schema.
  INVARIAIT: tutti i record delle azioni restano in isola.db,
  registro_azioni() e contesto_assenza() continuano a leggerli, TAB Azioni
  e motore azioni invariati.

0.2.2 — LETTURA FILTRATA PER DATA (H24 Fase 2, passo 5)
  messaggi() accetta il parametro facoltativo da_ts: aggiunge la clausola
  "ts > ?" alla WHERE esistente. SOLO LETTURA.
  - nessuna modifica allo schema, nessun dato toccato o cancellato;
  - senza da_ts il comportamento e' IDENTICO a prima (i chiamanti
    esistenti non cambiano: il parametro e' in coda e con default "");
  - il confronto stringa su ts e' corretto perche' il formato e'
    "%Y-%m-%d %H:%M:%S" (ordinabile lessicograficamente) ed e' lo
    stesso usato sia da _registra_turno sia da _salva_resoconto.
  Non confondere con time.monotonic(): il Controllore passa qui
  l'OROLOGIO DI PARETE, non il contatore di monotonia.

SQLite e' la FONTE AUTOREVOLLE della cronologia.
isola_conversazione.txt e' una PROIEZIONE DERIVATA, rigenerabile.

PRINCIPI (decisioni architetturali v1.3.0 / v1.4.0 / v1.5.0)
  1. Nessun mtime per decidere se la proiezione e' aggiornata:
     si usa una REVISIONE incrementale registrata in SQLite, piu' un
     digest per rilevare modifiche venute da fuori.
  2. Scrittura della proiezione ATOMICA (temp + fsync + os.replace).
  3. Formato testuale IDENTICO a quello di isola_owui_function.py,
     perche' isola_chat_ponte.py deve continuare a leggerlo.
     Fine riga CRLF ESPlicitA (il file reale e' CRLF).
  4. Importazione IDEMPOTENTE: la stessa cronologia non entra due
     volte; una crescita per append viene importata solo in coda.
  5. Prima di sovrascrivere si VERIFICA che l'import sia gia' fatto:
     altrimenti si rifiuta, per non distruggere la fonte.
  6. Gli archivi JSONL esistenti non vengono mai troncati, cancellati
     o spostati: qui vengono solo LETTI per verifica (sha256).
  7. webui.db non viene aperto, mai.
  8. DUE LIVELLI DISTINTI (decisione confermata dall'utente):
       SQLite    -> archivio PERMANENTE, cronologia intera, senza limiti
       TXT       -> memoria TEMPORANEA, ultime MAX_RIGHE_PROIEZIONE
                    righe (400), perche' e' la finestra che consumano
                    leggi_conversazione() e check_awakening()
     Il tetto si applica SOLO alla generazione della proiezione e NON
     tronca, cancella o riduce MAI i dati presenti in SQLite.

PERCORSI
  uploads : F:\\OPEN WebUI\\data\\uploads
  database: F:\\OPEN WebUI\\data\\uploads\\memoria\\isola.db
  proiez.: F:\\OPEN WebUI\\data\\uploads\\isola_conversazione.txt

FASE 2 del progetto Isola CustomTkinter.
Vedere ANALISI_riutilizzo_cervello.txt v1.4.0, sez. 14 (fase 2).
"""

from __future__ import annotations

import functools
import hashlib
import json
import os
import re
import sqlite3
import sys
import threading
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable, Optional

# ------------------------------------------------------------------
# Percorsi e costanti
# ------------------------------------------------------------------
DEFAULT_UPLOADS = Path(r"F:\OPEN WebUI\data\uploads")
NOME_DB = Path("memoria") / "isola.db"
NOME_PROIEZIONE = "isola_conversazione.txt"

# Specchio di isola_chat_ponte.py: servono per leggere la cronologia.
# La scrittura usa solo LABEL_PROIEZIONE.
EMI_LABELS = {"utente", "user", "tu", "emi", "you", "human"}
ISOLA_LABELS = {"isola", "assistente", "assistant", "ai", "bot"}
IGNORE_LABELS = {"system", "sistema"}

LABEL_PROIEZIONE = {"emi": "Utente", "isola": "Isola", "system": "Sistema"}

_TIMESTAMP = re.compile(
    r"^\s*\[?\d{1,4}[-/.:]\d{1,2}[-/.:]\d{1,4}"
    r"(?:[ T]\d{1,2}:\d{2}(?::\d{2})?)?\]?\s*"
)
_TIME_ONLY = re.compile(r"^\s*\[?\d{1,2}:\d{2}(?::\d{2})?\]?\s*")
_ROLE_HEADER = re.compile(
    r"^[\s>*_#`\-]*"
    r"([A-Za-zàèéìòù]+)"
    r"[\s*_`]*[:\-–—>]\s*(.*)$",
    re.IGNORECASE,
)

# Archivi esistenti: si LEGGONO soltanto (verifica sha256).
ARCHIVI_JSONL = (
    "isola_thoughts.jsonl",
    "isola_intuizioni.jsonl",
    "isola_web_searches.jsonl",
    "isola_actions.jsonl",
    "isola_rifiuti.jsonl",
    "isola_posizione_log.jsonl",
    "isola_chat_bridge.json",
)

# webui.db: dichiarato solo per ESCLUDERLO. Non viene aperto.
DATABASE_OWUI_VIETATO = "webui.db"

# ------------------------------------------------------------------
# TETTO DELLA PROIEZIONE (decisione architetturale confermata)
#
#   SQLite  -> archivio PERMANENTE, cronologia completa, nessun limite
#   TXT     -> memoria TEMPORANEA: ultime 400 righe
#
# Il limite si applica SOLO quando si genera la proiezione. Non viene
# MAI applicato a SQLite: nessun troncamento, nessuna cancellazione
# dei dati gia' presenti.
#
# Perche' 400: e' il tetto della Function (valve max_lines) e
# leggi_conversazione() lo consuma come finestra temporanea. Tenere
# lo stesso valore significa non cambiare il comportamento percepito.
# ------------------------------------------------------------------
MAX_RIGHE_PROIEZIONE = 400


# ------------------------------------------------------------------
# Funzioni di formato (pure, testabili senza database)
# ------------------------------------------------------------------
def ruolo_della_label(label: str) -> str:
    basso = (label or "").casefold()
    if basso in EMI_LABELS:
        return "emi"
    if basso in ISOLA_LABELS:
        return "isola"
    if basso in IGNORE_LABELS:
        return "system"
    return "unknown"


def formatta_riga(ts: str, label: str, testo: str) -> str:
    """Riga esattamente come la scrive isola_owui_function._append."""
    return f"[{ts}] {label}: {testo}"


def parse_riga(riga: str) -> Optional[dict]:
    """Riga -> {ts, label, ruolo, testo}. None se la riga non e' un header.

    Stessa sequenza del ponte: prima _TIMESTAMP, poi _TIME_ONLY.
    """
    if not riga or not riga.strip():
        return None
    spazzato = _TIME_ONLY.sub("", _TIMESTAMP.sub("", riga)).strip()
    if not spazzato:
        return None
    match = _ROLE_HEADER.match(spazzato)
    if not match:
        return None
    label = match.group(1)
    ruolo = ruolo_della_label(label)
    if ruolo == "unknown":
        return None
    testo = (match.group(2) or "").strip()
    if not testo:
        return None

    # Il timestamp e' nella riga originale, tra parentesi.
    ts_match = _TIMESTAMP.match(riga)
    ts = ""
    if ts_match:
        ts = ts_match.group(0).strip().lstrip("[").rstrip("]").strip()
    if not ts:
        # timestamp assente: si ricostruisce vuoto e l'import lo segnala
        ts = ""
    return {"ts": ts, "label": label, "ruolo": ruolo, "testo": testo}


def sha256_di(contenuto: bytes) -> str:
    return hashlib.sha256(contenuto).hexdigest()


def _giorno_iso(data: str) -> str:
    """GG-MM-AAAA oppure AAAA-MM-GG -> AAAA-MM-GG (prefisso LIKE su ts).

    ts e' scritto in formato ISO (AAAA-MM-GG HH:MM:SS): basta il giorno.
    Stringa non riconosciuta -> "" (nessun filtro, nessun errore): la
    richiesta del modello degrada invece di fallire.
    """
    testo = str(data or "").strip()
    if not testo:
        return ""
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", testo)
    if m:
        return testo
    m = re.match(r"^(\d{2})-(\d{2})-(\d{4})$", testo)
    if m:
        return f"{m.group(3)}-{m.group(2)}-{m.group(1)}"
    return ""


def _ora() -> str:
    return datetime.now().isoformat(timespec="seconds")


# ------------------------------------------------------------------
# Modulo
# ------------------------------------------------------------------

def protetto(funzione):
    """Serializza l'accesso alla connessione SQLite.

    sqlite3 VIETA di usare una connessione creata in un thread da un
    thread diverso (ProgrammingError). La fase 5 ha aggiunto thread
    (invio chat, generazione pensieri, ponte): qui si rende la
    connessione utilizzabile da piu' thread e la si protegge con un
    lock RIENTRANTE, perche' alcuni metodi ne chiamano altri
    (aggiungi -> _incrementa_revisione).

    Il lock copre L'INTERO metodo, non la singola execute: le
    sequenze leggi->modifica->scrivi devono essere atomiche.
    """

    @functools.wraps(funzione)
    def _involtura(self, *args, **kwargs):
        with self._db_lock:
            return funzione(self, *args, **kwargs)

    return _involtura


class Memoria:
    """Cronologia in SQLite + proiezione .txt compatibile col ponte."""

    def __init__(
        self,
        uploads_dir: Path | str = DEFAULT_UPLOADS,
        nome_db: Path | str = NOME_DB,
        nome_proiezione: str = NOME_PROIEZIONE,
        max_righe_proiezione: int = MAX_RIGHE_PROIEZIONE,
    ) -> None:
        self.uploads = Path(uploads_dir)
        self.db_path = self.uploads / Path(nome_db)
        self.proiezione_path = self.uploads / nome_proiezione
        # 0 = nessun limite. Invariato dall'esterno: serve solo ai test.
        self.max_righe_proiezione = int(max_righe_proiezione)
        self._conn: Optional[sqlite3.Connection] = None
        # Lock RIENTRANTE: la connessione e' condivisa fra thread
        # diversi (invio chat, pensiero, ponte). RLock perche'
        # alcuni metodi ne chiamano altri.
        self._db_lock = threading.RLock()

    # ---------------- lifecycle ----------------
    def apri(self) -> "Memoria":
        if self._conn is not None:
            return self
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        # timeout per il caso in cui due thread contendano sullo stesso DB
        self._conn = sqlite3.connect(
            str(self.db_path), timeout=15.0, check_same_thread=False
        )
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA busy_timeout=15000")
        self._crea_schema()
        return self

    def chiudi(self) -> None:
        if self._conn is not None:
            try:
                self._conn.commit()
            finally:
                self._conn.close()
                self._conn = None

    def __enter__(self) -> "Memoria":
        return self.apri()

    def __exit__(self, *exc: Any) -> None:
        self.chiudi()

    @property
    def conn(self) -> sqlite3.Connection:
        if self._conn is None:
            raise RuntimeError("Memoria non aperta: chiamare apri() prima")
        return self._conn

    @protetto
    def _crea_schema(self) -> None:
        c = self.conn
        c.executescript(
            """
            CREATE TABLE IF NOT EXISTS messaggi (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                origine     TEXT    NOT NULL,
                riga        INTEGER,
                ts          TEXT    NOT NULL,
                label       TEXT    NOT NULL,
                ruolo       TEXT    NOT NULL,
                testo       TEXT    NOT NULL,
                inserito_il TEXT    NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_messaggi_ruolo ON messaggi(ruolo, id);
            CREATE INDEX IF NOT EXISTS idx_messaggi_origine ON messaggi(origine, riga);

            CREATE TABLE IF NOT EXISTS stato (
                chiave TEXT PRIMARY KEY,
                valore TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS importazione (
                origine             TEXT PRIMARY KEY,
                digest              TEXT    NOT NULL,
                righe_importate     INTEGER NOT NULL,
                messaggi_importati  INTEGER NOT NULL,
                eseguito_il         TEXT    NOT NULL
            );
            """
        )
        # Valori di partenza, solo se assenti (non si sovrascrive mai).
        c.execute(
            "INSERT OR IGNORE INTO stato(chiave, valore) VALUES('revisione', '0')"
        )
        c.execute(
            "INSERT OR IGNORE INTO stato(chiave, valore)"
            " VALUES('proiezione_revisione', '-1')"
        )
        c.execute(
            "INSERT OR IGNORE INTO stato(chiave, valore)"
            " VALUES('proiezione_digest', '')"
        )
        c.commit()

    # ---------------- stato e revisioni ----------------
    @protetto
    def stato(self) -> dict[str, str]:
        righe = self.conn.execute("SELECT chiave, valore FROM stato").fetchall()
        return {r["chiave"]: r["valore"] for r in righe}

    def revisione(self) -> int:
        return int(self.stato().get("revisione", "0"))

    @protetto
    def _incrementa_revisione(self) -> int:
        nuova = self.revisione() + 1
        self.conn.execute(
            "INSERT OR REPLACE INTO stato(chiave, valore) VALUES('revisione', ?)",
            (str(nuova),),
        )
        self.conn.commit()
        return nuova

    @protetto
    def _nota_proiezione(self, digest: str, righe: int) -> None:
        rev = self.revisione()
        cur = self.conn.cursor()
        cur.execute(
            "INSERT OR REPLACE INTO stato(chiave, valore)"
            " VALUES('proiezione_revisione', ?)",
            (str(rev),),
        )
        cur.execute(
            "INSERT OR REPLACE INTO stato(chiave, valore)"
            " VALUES('proiezione_digest', ?)",
            (digest,),
        )
        cur.execute(
            "INSERT OR REPLACE INTO stato(chiave, valore)"
            " VALUES('proiezione_righe', ?)",
            (str(righe),),
        )
        self.conn.commit()

    # ---------------- lettura ----------------
    @protetto
    def messaggi(
        self,
        origine: Optional[str] = None,
        limite: Optional[int] = None,
        data: str = "",
        recenti: bool = False,
        da_ts: str = "",
        q: str = "",
    ) -> list[dict]:
        """Legge i messaggi dalla FONTE (isola.db).

        :param origine: filtro su origine ("chat", "proiezione", "azione"...).
        :param q: ricerca per argomento/parola chiave nel testo (case
                  insensitive, senza jolly). I record origine="azione"
                  restano selezionabili come gli altri: non si perde nulla.
        :param data: "GG-MM-AAAA" oppure "AAAA-MM-GG" -> solo quel giorno.
        :param recenti: True -> ultime N (le piu' recenti), riportate poi
                        in ordine cronologico. False -> prime N, come
                        sempre: comportamento PRECEDENTE INVARIATO.

        Senza recenti, LIMIT prende le piu' vecchie: per un ricordo
        serve l'ordine inverso.
        """
        sql = "SELECT origine, riga, ts, label, ruolo, testo FROM messaggi"
        param: list[Any] = []
        clausole: list[str] = []
        if origine:
            clausole.append("origine = ?")
            param.append(origine)
        giorno = _giorno_iso(data)
        if giorno:
            clausole.append("ts LIKE ?")
            param.append(f"{giorno}%")
        # H24 Fase 2, passo 5: filtro temporale in LETTURA. Il valore
        # deve essere un timestamp nel formato di questo campo
        # ("%Y-%m-%d %H:%M:%S"): il confronto stringa e' ordinabile.
        if da_ts:
            clausole.append("ts > ?")
            param.append(str(da_ts))
        # RICERCA PER ARGOMENTO (H24 recupero ricordi). SOLO LETTURA,
        # nessuna migrazione: instr() e non LIKE, cosi' i caratteri
        # jolly dell'utente (% e _) non alterano la ricerca.
        if q:
            clausole.append("instr(lower(testo), lower(?)) > 0")
            param.append(str(q))
        if clausole:
            sql += " WHERE " + " AND ".join(clausole)
        sql += " ORDER BY id DESC" if recenti else " ORDER BY id"
        if limite:
            sql += " LIMIT ?"
            param.append(int(limite))
        righe = [dict(r) for r in self.conn.execute(sql, param).fetchall()]
        if recenti:
            righe.reverse()          # torna in ordine cronologico
        return righe

    @protetto
    def conteggi(self) -> dict[str, int]:
        righe = self.conn.execute(
            "SELECT ruolo, COUNT(*) AS n FROM messaggi GROUP BY ruolo"
        ).fetchall()
        out = {"emi": 0, "isola": 0, "system": 0}
        for r in righe:
            out[r["ruolo"]] = r["n"]
        out["totale"] = sum(out.values())
        return out

    # ---------------- scrittura ----------------
    @protetto
    def aggiungi(
        self,
        ts: str,
        label: str,
        testo: str,
        origine: str = "chat",
        riga: Optional[int] = None,
    ) -> bool:
        """Inserisce un messaggio. Ritorna False se era gia' presente.

        PRIMA di scrivere: verifica che il file di destinazione sia
        il nostro e che i dati esistenti siano preservati (append,
        mai troncamento).
        """
        testo = (testo or "").strip()
        if not testo or not (label or "").strip():
            return False

        # difesa: non scriviamo mai in un percorso che non e' il nostro
        if self.db_path.name != NOME_DB.name:
            raise RuntimeError(f"Percorso database inatteso: {self.db_path}")

        # unico vincolo di idempotenza per l'inserimento manuale
        esiste = self.conn.execute(
            "SELECT 1 FROM messaggi WHERE origine = ? AND riga IS ?"
            " AND ts = ? AND label = ? AND testo = ?",
            (origine, riga, ts, label, testo),
        ).fetchone()
        if esiste:
            return False

        with self.conn:
            self.conn.execute(
                "INSERT INTO messaggi(origine, riga, ts, label, ruolo, testo,"
                " inserito_il) VALUES(?,?,?,?,?,?,?)",
                (origine, riga, ts, label, ruolo_della_label(label), testo, _ora()),
            )
        self._incrementa_revisione()
        return True

    @protetto
    def aggiungi_batch(self, record: Iterable[dict]) -> int:
        """Inserisce in blocco. Ritorna il numero di righe nuove."""
        nuovi = 0
        with self.conn:
            for r in record:
                testo = str(r.get("testo") or "").strip()
                if not testo:
                    continue
                esiste = self.conn.execute(
                    "SELECT 1 FROM messaggi WHERE origine = ? AND riga IS ?"
                    " AND ts = ? AND label = ? AND testo = ?",
                    (r.get("origine"), r.get("riga"), r.get("ts"),
                     r.get("label"), testo),
                ).fetchone()
                if esiste:
                    continue
                self.conn.execute(
                    "INSERT INTO messaggi(origine, riga, ts, label, ruolo, testo,"
                    " inserito_il) VALUES(?,?,?,?,?,?,?)",
                    (r.get("origine"), r.get("riga"), r.get("ts"), r.get("label"),
                     ruolo_della_label(str(r.get("label") or "")), testo, _ora()),
                )
                nuovi += 1
        if nuovi:
            self._incrementa_revisione()
        return nuovi

    # ---------------- proiezione ----------------
    def proiezione_aggiornata(self) -> tuple[bool, str]:
        """Verifica SENZA mtime: revisione + digest.

        (True, motivo) se la proiezione riflette lo stato di SQLite.
        """
        st = self.stato()
        rev_cronologia = self.revisione()
        rev_proiez = int(st.get("proiezione_revisione", "-1"))
        if rev_proiez != rev_cronologia:
            return False, (
                f"revisione cronologia {rev_cronologia} > "
                f"revisione proiezione {rev_proiez}"
            )
        try:
            attuale = sha256_di(self.proiezione_path.read_bytes())
        except OSError:
            return False, "proiezione assente o illeggibile"
        attesa = st.get("proiezione_digest", "")
        if not attesa:
            return False, "digest della proiezione non registrato"
        if attuale != attesa:
            return False, "proiezione modificata all'esterno"
        return True, "aggiornata"

    def rigenera_proiezione(self) -> dict[str, Any]:
        """Riscrive isola_conversazione.txt da SQLite. Scrittura atomica.

        RIFIUTA se la cronologia non e' stata importata: in quel caso
        il file e' ancora l'unica copia e sovrascriverlo lo distruggerebbe.
        """
        out: dict[str, Any] = {"eseguito": False, "motivo": "", "righe": 0}

        # --- verifica e preserva ---
        # Il file puo' essere l'unica copia della FONTE (OWUI): in quel
        # caso non si tocca finche' non e' stata importata. MA se il suo
        # digest coincide con l'ultima proiezione che abbiamo scritto
        # NOI, e' nostro e va aggiornato. Senza questo controllo la
        # proiezione si bloccava alla prima riga: la prima riscrittura
        # passava (file vuoto), la seconda veniva rifiutata e tutti i
        # messaggi successivi sparivano dal .txt.
        if self.proiezione_path.exists():
            dimensione = self.proiezione_path.stat().st_size
            if dimensione > 0 and not self.ha_importato():
                try:
                    digest_letto = sha256_di(self.proiezione_path.read_bytes())
                except OSError:
                    digest_letto = ""
                digest_nostro = str(self.stato().get("proiezione_digest") or "")
                if not digest_nostro or digest_letto != digest_nostro:
                    out["motivo"] = (
                        "RIFIUTATO: la cronologia non e' stata importata in "
                        "SQLite. Sovrascrivere il file distruggerebbe l'unica "
                        "copia della fonte."
                    )
                    return out

        # SQLite e' letto per INTERO: il conteggio qui e' la prova che
        # il limite non tocca l'archivio permanente.
        archivio = self.messaggi()
        totale_sqlite = len(archivio)

        # SEPARAZIONE archivio azioni / cronologia conversazionale
        # (decisione di Emi, 16-12-2026): la proiezione e' la CRONOLOGIA
        # CONVERSAZIONALE, non l'archivio. I resoconti (origine="azione")
        # non ci entrano: li leggono il tool leggi_conversazione e
        # isola_chat_ponte, e non devono essere battute di Isola.
        # Il filtro agisce SOLO su questo file DERIVATO: SQLite viene
        # letto per intero (totale_sqlite invariato) e non viene toccato,
        # migrato ne' cancellato.
        # 0.2.5 — la decisione AFK non entra nella proiezione: non e'
        # una battuta (stesso filtro di storia()).
        cronologia = [r for r in archivio
                      if str(r.get("origine") or "") != "azione"
                      and str(r.get("origine") or "") != "decisione_afk"]

        # TETTO applicato SOLO qui, alla proiezione. Prendiamo la CODA
        # (le piu' recenti), non la testa: la memoria temporanea deve
        # contenere le battute piu' vicine, esattamente come faceva
        # _truncate della Function (che teneva le ultime N righe).
        limite = self.max_righe_proiezione
        if limite > 0:
            selezione = cronologia[-limite:]
        else:
            selezione = cronologia

        righe = [formatta_riga(r["ts"], r["label"], r["testo"]) for r in selezione]
        # Fine riga CRLF ESPlicitA: la diagnostica ha confermato che
        # isola_conversazione.txt originale e' CRLF (la Function scrive
        # in modo testuale su Windows). Cosi' la proiezione resta
        # byte-identica all'originale e non dipende dal sistema.
        terminatore = "\r\n"
        contenuto = terminatore.join(righe) + (terminatore if righe else "")
        digest = sha256_di(contenuto.encode("utf-8"))

        # --- scrittura atomica nella stessa cartella ---
        cartella = self.proiezione_path.parent
        cartella.mkdir(parents=True, exist_ok=True)
        tmp = cartella / f".{self.proiezione_path.name}.tmp"
        try:
            # newline="" disabilita la traduzione: i \r\n scritti nel
            # contenuto restano invariati su qualunque sistema.
            with open(tmp, "w", encoding="utf-8", newline="") as handle:
                handle.write(contenuto)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp, self.proiezione_path)
        except OSError as errore:
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass
            out["motivo"] = f"scrittura fallita: {errore}"
            return out

        self._nota_proiezione(digest, len(righe))
        out.update({
            "eseguito": True,
            "righe": len(righe),
            "digest": digest,
            # perche' si veda che SQLite e' intatto nonostante il tetto
            "totale_sqlite": totale_sqlite,
            "troncato": totale_sqlite > len(righe),
        })
        return out

    # ---------------- importazione ----------------
    @protetto
    def ha_importato(self) -> bool:
        return bool(
            self.conn.execute("SELECT 1 FROM importazione LIMIT 1").fetchone()
        )

    @protetto
    def importa_conversazione(
        self, percorso: Optional[Path] = None
    ) -> dict[str, Any]:
        """Importa la cronologia esistente. IDEMPOTENTE.

        - stesso file, stesso contenuto      -> nessuna azione
        - file cresciuto per append          -> importa solo la coda
        - file modificato in altro modo      -> ANOMALIA, non tocca nulla
        """
        percorso = Path(percorso) if percorso else self.proiezione_path
        out: dict[str, Any] = {
            "eseguito": False, "motivo": "", "nuovi": 0, "totali": 0
        }

        # difesa: mai toccare il database OWUI
        if percorso.name == DATABASE_OWUI_VIETATO:
            out["motivo"] = "RIFIUTATO: webui.db non viene mai aperto"
            return out

        if not percorso.exists():
            out["motivo"] = "file assente"
            return out

        raw = percorso.read_bytes()          # SOLO LETTURA
        digest = sha256_di(raw)
        origine = percorso.name
        testo = raw.decode("utf-8", errors="replace")

        righe_parse: list[dict] = []
        for indice, riga in enumerate(testo.splitlines(), start=1):
            voce = parse_riga(riga)
            if voce:
                voce.update({"origine": origine, "riga": indice})
                righe_parse.append(voce)

        audit = self.conn.execute(
            "SELECT * FROM importazione WHERE origine = ?", (origine,)
        ).fetchone()

        if audit:
            if audit["digest"] == digest:
                out["motivo"] = "gia importato: digest identico, nessuna azione"
                out["totali"] = audit["messaggi_importati"]
                return out

            # il file e' cambiato: ammesso SOLO se e' un append pulito
            gia = self.messaggi(origine=origine)
            if len(righe_parse) < len(gia):
                out["motivo"] = (
                    f"ANOMALIA: il file ha {len(righe_parse)} messaggi ma "
                    f"{len(gia)} erano gia' importati. Azione richiesta."
                )
                return out
            prefisso = righe_parse[: len(gia)]
            uguali = all(
                (p["ts"], p["label"], p["testo"]) == (g["ts"], g["label"], g["testo"])
                for p, g in zip(prefisso, gia)
            )
            if not uguali:
                out["motivo"] = (
                    "ANOMALIA: il contenuto gia' importato e' cambiato. "
                    "Azione richiesta."
                )
                return out
            da_importare = righe_parse[len(gia):]
            out["motivo"] = f"append rilevato: {len(da_importare)} nuovi messaggi"
        else:
            da_importare = righe_parse
            out["motivo"] = "prima importazione"

        if not da_importare and audit:
            out["totali"] = audit["messaggi_importati"]
            return out

        nuovi = self.aggiungi_batch(da_importare)

        if not audit:
            with self.conn:
                self.conn.execute(
                    "INSERT INTO importazione(origine, digest, righe_importate,"
                    " messaggi_importati, eseguito_il) VALUES(?,?,?,?,?)",
                    (origine, digest, len(testo.splitlines()),
                     self.conteggi()["totale"], _ora()),
                )
        else:
            with self.conn:
                self.conn.execute(
                    "UPDATE importazione SET digest = ?, righe_importate = ?,"
                    " messaggi_importati = ? WHERE origine = ?",
                    (digest, len(testo.splitlines()),
                     self.conteggi()["totale"], origine),
                )

        out.update({"eseguito": True, "nuovi": nuovi,
                    "totali": self.conteggi()["totale"]})
        return out

    # ---------------- verifica archivi (sola lettura) ----------------
    def verifica_archivi(self) -> list[dict[str, Any]]:
        """sha256 e dimensione degli archivi esistenti. MAI scrittura."""
        out = []
        for nome in ARCHIVI_JSONL:
            percorso = self.uploads / nome
            voce: dict[str, Any] = {"nome": nome, "esiste": percorso.exists()}
            if percorso.exists():
                raw = percorso.read_bytes()     # SOLO LETTURA
                voce["byte"] = len(raw)
                voce["sha256"] = sha256_di(raw)
            out.append(voce)
        return out

    # PULIZIA CODICE — LOTTO 5 (16-12-2026):
    # rimosso verifica_webui_db_non_toccato(): 0 chiamate nel repository e
    # restituiva solo un dizionario statico. La PROTEZIONE REALE di
    # webui.db non toccata: resta in isola_webui.py (mode=ro + PRAGMA
    # query_only = ON) e la costante DATABASE_OWUI_VIETATO resta qui.

    # ---------------- diagnostica di stato ----------------
    def rapporto(self) -> dict[str, Any]:
        aggiornata, motivo = self.proiezione_aggiornata()
        return {
            "database": str(self.db_path),
            "proiezione": str(self.proiezione_path),
            "revisione": self.revisione(),
            "messaggi": self.conteggi(),
            "importato": self.ha_importato(),
            "proiezione_aggiornata": aggiornata,
            "proiezione_motivo": motivo,
            "stato": self.stato(),
        }


# ------------------------------------------------------------------
# CLI minima per il controllo rapido
# ------------------------------------------------------------------
def main(argv: list[str]) -> int:
    uploads = Path(argv[1]) if len(argv) > 1 else DEFAULT_UPLOADS
    with Memoria(uploads_dir=uploads) as mem:
        rapporto = mem.rapporto()
        print("=" * 60)
        print("ISOLA MEMORIA — stato (nessun dato di conversazione)")
        print("=" * 60)
        print(f"database            : {rapporto['database']}")
        print(f"proiezione          : {rapporto['proiezione']}")
        print(f"revisione           : {rapporto['revisione']}")
        print(f"messaggi totali     : {rapporto['messaggi']['totale']}"
              f"  (emi={rapporto['messaggi']['emi']},"
              f" isola={rapporto['messaggi']['isola']},"
              f" system={rapporto['messaggi']['system']})")
        print(f"importazione        : "
              f"{'eseguita' if rapporto['importato'] else 'NON eseguita'}")
        print(f"proiezione          : "
              f"{'AGGIORNATA' if rapporto['proiezione_aggiornata'] else 'DA RIGENERARE'}"
              f"  ({rapporto['proiezione_motivo']})")
        print()
        print("archivi esistenti (sola lettura):")
        for voce in mem.verifica_archivi():
            if voce["esiste"]:
                print(f"  [OK] {voce['nome']:<32} {voce['byte']:>9} B"
                      f"  {voce['sha256'][:16]}...")
            else:
                print(f"  [--] {voce['nome']:<32} assente")
        print()
        print(f"webui.db            : {DATABASE_OWUI_VIETATO} (mai aperto)")
        print("=" * 60)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
