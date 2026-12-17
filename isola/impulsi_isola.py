"""
impulsi_isola.py — i desideri di Isola verso la SUA chat
version: 0.3.0

Ascolta i pensieri che il Motore Cognitivo ha registrato in
isola_thoughts.jsonl, riconosce quelli di categoria DESIDERIO, ne
estrae una frase e la PUBBLICA nella chat di Isola CustomTkinter.

v0.2.0 — FASE DESIDERI, adattamento alla nuova app
  PRIMA (v0.1.0)  : BASE_DIR hardcoded + POST su http://localhost:8080
                    (chat di Open WebUI, abbandonata)
  ORA             : percorsi e pubblicazione arrivano DALL'ESTERNO.
                    Questo modulo sa SOLO riconoscere e deduplicare:
                    non sa dove si scrive, riceve la funzione.

REGOLE INVARATE (il cuore, non si toccano)
  - nessuna connessione a LM Studio, nessun coordinamento col motore
  - riconoscimento: category == "DESIDERIO" oppure una delle
    ESPRESSIONI_DESIDERIO (solo quelle)
  - deduplicazione per id del pensiero, in isola_desideri.jsonl
  - se non c'e' una frase da estrarre, non si pubblica
  - un pensiero che NON e' desiderio non viene marcato: se mai il
    vocabolario cresce, viene rivalutato
  - AL PRIMO AVVIO si segna tutto senza pubblicare: la cronologia
    storica non viene riversata in chat

USO
  dallo shell (normale)      : Impulsi(...).passaggio() ogni tick
  standalone (prova)         : python impulsi_isola.py --una-volta
"""

from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path
from typing import Callable, Optional

# ------------------------------------------------------------------
# CONFIGURAZIONE standalone (usata SOLO senza shell)
# ------------------------------------------------------------------
BASE_DIR = Path(r"F:\OPEN WebUI")
THOUGHTS_FILE = BASE_DIR / "data" / "uploads" / "isola_thoughts.jsonl"
STATE_FILE = BASE_DIR / "data" / "uploads" / "isola_desideri.jsonl"
POLL_SECONDS = 60

# Espressioni che affiancano la category "DESIDERIO" del motore.
# Sono parole che il Motore Cognitivo NON conosce (isola_pensiero.pyw
# non e' modificabile): qui servono a cogliere i desideri concreti che
# la categoria non etichetta. Da mantenere corta: si allarga solo
# osservando i pensieri reali di Isola.
ESPRESSIONI_DESIDERIO = (
    "ho voglia",
    "mi piacerebbe",
    "avrei voglia",
    "sento il bisogno di",
)


# Fine frase: . ! ? … seguiti da eventuali CHIUSURE di markup (*, __)
# e poi da spazi (o fine testo).
#
# Perche' e' necessario: Isola chiude l'itálico con "*", quindi
# "...totale.* È strano" ha un punto seguito da ASTERISCO e non da
# spazio. Con il vecchio pattern (?<=[.!?…])\s+ non veniva riconosciuto
# come fine frase e l'INTERO pensiero finiva in chat come una frase sola
# (misurato sui pensieri reali: 363 caratteri pubblicati d'un fiato).
_FINE_FRASE = re.compile(r"[.!?…](?:\*{1,3}|__)?(?=\s|$)")

# Massimo di sicurezza per un impulso: un desiderio si dice, non si
# racconta. Se la frase supera il limite si taglia su una parola intera.
LIMITE_FRASE = 300


def _spezza_paragrafo(paragrafo: str) -> list[str]:
    pezzi: list[str] = []
    inizio = 0
    for match in _FINE_FRASE.finditer(paragrafo):
        fine = match.end()
        if fine > inizio:
            pezzo = paragrafo[inizio:fine].strip()
            if pezzo:
                pezzi.append(pezzo)
            inizio = fine
    resto = paragrafo[inizio:].strip()
    if resto:
        pezzi.append(resto)
    return pezzi or [paragrafo]


def frasi(testo: str):
    paragrafi = [p.strip() for p in re.split(r"\n\s*\n", testo or "") if p.strip()]
    for paragrafo in paragrafi or [str(testo or "").strip()]:
        if not paragrafo:
            continue
        yield from _spezza_paragrafo(paragrafo)


def _contieni(frase: str, limite: int = LIMITE_FRASE) -> str:
    """Taglia su una parola intera, senza spezzare il markdown."""
    if len(frase) <= limite:
        return frase
    taglio = frase[:limite]
    spazio = taglio.rfind(" ")
    if spazio > limite // 2:
        taglio = taglio[:spazio]
    return taglio.rstrip() + " …"


def trova_espressione(testo: str) -> str:
    """L'espressione del vocabolario presente nel testo, o ''."""
    basso = (testo or "").casefold()
    for espressione in ESPRESSIONI_DESIDERIO:
        if espressione in basso:
            return espressione
    return ""


def frase_desiderio(pensiero: str, categoria: str) -> tuple[str, str]:
    """(frase da pubblicare, motivo). Motivo vuoto = non e' un desiderio.

    - espressione trovata -> la frase che la contiene (la piu' pertinente)
    - solo category       -> la prima frase del pensiero
    - niente da estrarre  -> ('', motivo)
    """
    espressione = trova_espressione(pensiero)
    if espressione:
        for frase in frasi(pensiero):
            if espressione in frase.casefold():
                return _contieni(frase), f"espressione «{espressione}»"
        # L'espressione c'e' ma non in una frase netta: si ripiega sulla prima.
        return _contieni(next(iter(frasi(pensiero)), "")), \
            f"espressione «{espressione}»"

    if categoria == "DESIDERIO":
        # L'ULTIMA frase, non la prima. Misurato sui 21 pensieri DESIDERIO
        # reali: la PRIMA contiene un desiderio in 1 caso su 21 (spesso e'
        # proprio "*Mmm...*" o una sensazione), l'ULTIMA in 7 su21 — il
        # desiderio chiude il pensiero. Nessuna parola aggiunta al
        # riconoscimento: cambia SOLO quale frase si pubblica.
        elenco = list(frasi(pensiero))
        return _contieni(elenco[-1] if elenco else ""), "category DESIDERIO"

    return "", ""


def leggi_pensieri(percorso: Path) -> list[dict]:
    try:
        righe = Path(percorso).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    records = []
    for riga in righe.splitlines():
        riga = riga.strip()
        if not riga:
            continue
        try:
            records.append(json.loads(riga))
        except ValueError:
            continue
    return records


def _leggi_jsonl(path: Path) -> list[dict]:
    out = []
    try:
        testo = Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return out
    for riga in testo.splitlines():
        riga = riga.strip()
        if riga:
            try:
                out.append(json.loads(riga))
            except ValueError:
                continue
    return out


def _scrivi_jsonl(path: Path, records: list[dict]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    testo = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(testo, encoding="utf-8")
    tmp.replace(path)


class Impulsi:
    """Riconosce i desideri e li pubblica. Nessuna dipendenza da OWUI.

    :param thoughts_file: isola_thoughts.jsonl (letto, mai scritto)
    :param state_file:    isola_desideri.jsonl (creato da noi, dedup)
    :param pubblica:      funzione che porta il testo nella chat.
                          Ritorna una stringa: "pubblicato" o un errore.
                          Ogni errore diventa stringa, mai eccezione.
    :param log:           riceve i messaggi di riga (default: niente)
    """

    def __init__(
        self,
        thoughts_file: Path | str,
        state_file: Path | str,
        pubblica: Callable[[str], str],
        log: Optional[Callable[[str], None]] = None,
    ) -> None:
        self.thoughts_file = Path(thoughts_file)
        self.state_file = Path(state_file)
        self.pubblica = pubblica
        self.log = log or (lambda _m: None)
        self._pubblicati: Optional[set[str]] = None
        self._visto: tuple[int, int] = (-1, -1)

    # ---------------- stato (dedup) ----------------
    def _carica_stato(self) -> Optional[set[str]]:
        if not self.state_file.exists():
            return None
        try:
            return {
                str(r.get("id"))
                for r in _leggi_jsonl(self.state_file)
                if r.get("id")
            }
        except OSError:
            return None

    def _salva_stato(self) -> None:
        if self._pubblicati is None:
            return
        _scrivi_jsonl(
            self.state_file,
            [{"id": i} for i in sorted(self._pubblicati)],
        )

    # ---------------- passaggio ----------------
    def passaggio(self) -> int:
        """Guarda i pensieri e pubblica i desideri nuovi.

        Ritorna quanti ne ha pubblicati. Legge il file SOLO se e'
        cambiato (dimensione+mtime): si puo' chiamare a ogni tick.
        """
        try:
            stat = self.thoughts_file.stat()
        except OSError:
            return 0
        attuale = (stat.st_size, int(stat.st_mtime))
        if attuale == self._visto:
            return 0                      # nessun pensiero nuovo: niente da fare
        self._visto = attuale

        records = leggi_pensieri(self.thoughts_file)

        if self._pubblicati is None:
            # PRIMO AVVIO: si segna tutto SENZA pubblicare, cosi' la
            # cronologia storica non viene riversata in chat.
            self._pubblicati = {str(r.get("id")) for r in records if r.get("id")}
            self._salva_stato()
            self.log(f"primo avvio: {len(self._pubblicati)} pensieri presenti, "
                     "nessuna pubblicazione")
            return 0

        n = 0
        nuovi = [r for r in records if str(r.get("id")) not in self._pubblicati]
        for record in nuovi:
            ident = str(record.get("id"))
            pensiero = str(record.get("thought") or "")
            categoria = str(record.get("category") or "")

            frase, motivo = frase_desiderio(pensiero, categoria)
            if not motivo:
                # Non e' un desiderio: NON si marca, cosi' se mai il
                # vocabolario cresce questo pensiero viene rivalutato.
                continue
            if not frase:
                self.log(f"{ident} — {motivo}, nessuna frase: saltato")
                self._pubblicati.add(ident)
                continue

            try:
                esito = str(self.pubblica(frase) or "")
            except Exception as errore:    # noqa: BLE001 — il turno non muore
                self.log(f"{ident} — pubblicazione fallita: {errore}")
                continue                  # non marcare: si riprovera'

            if esito and not esito.startswith("pubblicato"):
                # il publisher ha detto "gia' pubblicato" o un errore:
                # in entrambi i casi non ha senso riprovare all'infinito
                self.log(f"{ident} — {esito}")
                self._pubblicati.add(ident)
                self._salva_stato()
                continue

            self._pubblicati.add(ident)
            n += 1
            self.log(f"PUBBLICATO {ident} ({motivo}) :: {frase}")

        if n:
            self._salva_stato()
        return n


# ------------------------------------------------------------------
# Standalone (senza shell): publisher "secco", stampa e basta.
# ------------------------------------------------------------------
def _pubblica_secco(testo: str) -> str:
    print(f"[impulsi] PUBBLICHHEREI: {testo}", flush=True)
    return "pubblicato"


def main() -> int:
    impulsi = Impulsi(
        thoughts_file=THOUGHTS_FILE,
        state_file=STATE_FILE,
        pubblica=_pubblica_secco,
        log=lambda m: print(f"[impulsi] {m}", flush=True),
    )
    una_volta = "--una-volta" in sys.argv
    print(f"[impulsi] in ascolto su {THOUGHTS_FILE}", flush=True)
    while True:
        try:
            impulsi.passaggio()
        except Exception as errore:        # un errore non deve uccidere il ciclo
            print(f"[impulsi] errore: {errore}", flush=True)
        if una_volta:
            return 0
        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\n[impulsi] arrestato", flush=True)
