"""
diagnostica_cronologia.py — Verifica in SOLO LETTURA della cronologia
version: 0.1.0

Controlla il file di conversazione senza modificarlo e senza MAI
stampare il testo delle conversazioni. Produce solo un rapporto
tecnico: dimensioni, codifica, formato, conteggi, numeri di riga
delle anomalie, compatibilita' con isola_chat_ponte.py.

USO:
    python diagnostica_cronologia.py [percorso]

percorso di default:
    F:\\OPEN WebUI\\data\\uploads\\isola_conversazione.txt

GARANZIE:
  - il file viene aperto SOLO in lettura (read_bytes)
  - nessuna scrittura, nessun rename, nessuna cancellazione
  - sullo standard output compaiono SOLO conteggi, numeri di riga
    e categorie di anomalia: MAI una porzione di conversazione

FASE 2 del progetto Isola CustomTkinter.
Vedere ANALISI_riutilizzo_cervello.txt v1.4.0, sez. 14 (fase 2).
"""

from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path

# Il bytecode non deve inquinare la cartella del progetto.
sys.dont_write_bytecode = True

DEFAULT_PATH = Path(r"F:\OPEN WebUI\data\uploads\isola_conversazione.txt")

# Massimo numero di numeri di riga elencati per categoria (i conteggi
# restano completi: si tronca solo l'elenco, per non allungare il log).
MAX_ELENCO = 20


# ---------------------------------------------------------------------------
# Regex: caricate dal modulo originale isola_chat_ponte.py, cosi' la verifica
# usa ESATTAMENTE le stesse regole che usera' il ponte. Se il modulo non e'
# disponibile, si cade su una copia dichiarata come tale.
# ---------------------------------------------------------------------------
def carica_ponte():
    """Ritorna (modulo, origine). Origine = 'modulo' o 'copia locale'."""
    qui = Path(__file__).resolve().parent
    if str(qui) not in sys.path:
        sys.path.insert(0, str(qui))
    try:
        import isola_chat_ponte as ponte  # noqa: PLC0415
        return ponte, "modulo originale isola_chat_ponte.py"
    except Exception as errore:  # noqa: BLE001
        return None, f"non disponibile ({type(errore).__name__})"


COPIA_LOCALE = {
    "_TIMESTAMP": re.compile(
        r"^\s*\[?\d{1,4}[-/.:]\d{1,2}[-/.:]\d{1,4}"
        r"(?:[ T]\d{1,2}:\d{2}(?::\d{2})?)?\]?\s*"
    ),
    "_TIME_ONLY": re.compile(r"^\s*\[?\d{1,2}:\d{2}(?::\d{2})?\]?\s*"),
    "_ROLE_HEADER": re.compile(
        r"^[\s>*_#`\-]*"
        r"([A-Za-zàèéìòù]+)"
        r"[\s*_`]*[:\-–—>]\s*(.*)$",
        re.IGNORECASE,
    ),
    "DEFAULT_EMI_LABELS": {"utente", "user", "tu", "emi", "you", "human"},
    "DEFAULT_ISOLA_LABELS": {"isola", "assistente", "assistant", "ai", "bot"},
    "IGNORE_LABELS": {"system", "sistema"},
}


def regole():
    ponte, origine = carica_ponte()
    if ponte is not None:
        return {
            "_TIMESTAMP": ponte._TIMESTAMP,
            "_TIME_ONLY": ponte._TIME_ONLY,
            "_ROLE_HEADER": ponte._ROLE_HEADER,
            "DEFAULT_EMI_LABELS": ponte.DEFAULT_EMI_LABELS,
            "DEFAULT_ISOLA_LABELS": ponte.DEFAULT_ISOLA_LABELS,
            "IGNORE_LABELS": ponte.IGNORE_LABELS,
        }, origine
    return COPIA_LOCALE, origine


def ruolo_per_label(label: str, regole_: dict) -> str:
    basso = (label or "").casefold()
    if basso in regole_["DEFAULT_EMI_LABELS"]:
        return "emi"
    if basso in regole_["DEFAULT_ISOLA_LABELS"]:
        return "isola"
    if basso in regole_["IGNORE_LABELS"]:
        return "system"
    return "unknown"


# ---------------------------------------------------------------------------
# Analisi
# ---------------------------------------------------------------------------
def analizza(percorso: Path, regole_: dict) -> dict:
    """Legge il file e produce un rapporto. Nessuna scrittura."""
    esito: dict = {
        "percorso": str(percorso),
        "esiste": percorso.exists(),
    }
    if not percorso.exists():
        return esito

    # SOLO LETTURA
    raw = percorso.read_bytes()
    esito["byte"] = len(raw)
    esito["sha256"] = hashlib.sha256(raw).hexdigest()

    # --- codifica ---
    bom = raw.startswith(b"\xef\xbb\xbf")
    esito["bom"] = bom
    corpo = raw[3:] if bom else raw
    non_ascii = sum(1 for b in corpo if b >= 0x80)
    esito["byte_non_ascii"] = non_ascii
    try:
        corpo.decode("utf-8")
        esito["codifica"] = "UTF-8 valido"
    except UnicodeDecodeError:
        esito["codifica"] = "NON UTF-8 valido"

    # --- fine riga ---
    n_lf = corpo.count(b"\n")
    n_crlf = corpo.count(b"\r\n")
    n_cr = corpo.count(b"\r") - n_crlf
    if n_crlf and n_lf == n_crlf and not n_cr:
        esito["fina_riga"] = "CRLF"
    elif n_lf and not n_crlf and not n_cr:
        esito["fina_riga"] = "LF"
    elif not n_lf and not n_crlf and not n_cr:
        esito["fina_riga"] = "nessun a capo"
    else:
        esito["fina_riga"] = f"MISTO (LF={n_lf - n_crlf}, CRLF={n_crlf}, CR={n_cr})"

    # --- parsing riga per riga (mai il testo) ---
    testo = corpo.decode("utf-8", errors="replace")
    righe = testo.splitlines()
    esito["righe_totali"] = len(righe)
    esito["riga_finale_con_acapo"] = corpo.endswith(b"\n")

    ts, ro = regole_["_TIMESTAMP"], regole_["_TIME_ONLY"]
    rh = regole_["_ROLE_HEADER"]

    conteggi_ruolo = {"emi": 0, "isola": 0, "system": 0}
    conteggi_label: dict[str, int] = {}
    anomalie: dict[str, list[int]] = {
        "vuota": [],
        "solo_timestamp": [],
        "header_sconosciuto_perso": [],
        "header_sconosciuto_continuazione": [],
        "orfana": [],
        "proseguimento": [],
    }
    ruolo_corrente = None
    header_validi = 0

    for indice, riga in enumerate(righe, start=1):
        if not riga.strip():
            anomalie["vuota"].append(indice)
            continue

        # stessa sequenza del ponte: prima _TIMESTAMP, poi _TIME_ONLY
        spazzato = ro.sub("", ts.sub("", riga)).strip()

        if not spazzato:
            # restava solo il timestamp
            if ruolo_corrente is None:
                anomalie["solo_timestamp"].append(indice)
            else:
                anomalie["proseguimento"].append(indice)
            continue

        match = rh.match(spazzato)
        if match:
            label = match.group(1)
            ruolo = ruolo_per_label(label, regole_)
            if ruolo != "unknown":
                header_validi += 1
                ruolo_corrente = ruolo
                conteggi_ruolo[ruolo] += 1
                conteggi_label[label] = conteggi_label.get(label, 0) + 1
                inline = (match.group(2) or "").strip()
                if not inline:
                    anomalie["solo_timestamp"].append(indice)
                continue
            # header con label sconosciuta: il ponte fa "flush" e poi
            # cade nel ramo proseguimento.
            #   - con un messaggio aperto -> la riga viene ASSORBITA
            #   - senza messaggio aperto  -> la riga viene PERSA
            if ruolo_corrente is None:
                anomalie["header_sconosciuto_perso"].append(indice)
            else:
                anomalie["header_sconosciuto_continuazione"].append(indice)
            continue

        # nessun header: proseguimento oppure riga orfana
        if ruolo_corrente is None:
            anomalie["orfana"].append(indice)
        else:
            anomalie["proseguimento"].append(indice)

    esito["header_validi"] = header_validi
    esito["conteggi_ruolo"] = conteggi_ruolo
    esito["conteggi_label"] = dict(sorted(conteggi_label.items()))
    esito["anomalie"] = anomalie

    # --- compatibilita' con il ponte ---
    righe_non_vuote = sum(1 for r in righe if r.strip())
    messaggi = conteggi_ruolo["emi"] + conteggi_ruolo["isola"]
    esito["righe_non_vuote"] = righe_non_vuote
    esito["messaggi_riconosciuti"] = messaggi
    # Compatibile = il ponte recupera tutti i contenuti.
    # Le righe assorbite come proseguimento NON sono un problema:
    # il ponte le tiene. Perso = contenuto che sparisce.
    esito["compatibile"] = (
        anomalie["header_sconosciuto_perso"] == []
        and anomalie["orfana"] == []
        and messaggi > 0
    )
    esito["contenuto_perso"] = (
        len(anomalie["header_sconosciuto_perso"]) + len(anomalie["orfana"])
    )
    return esito


# ---------------------------------------------------------------------------
# Rapporto (mai testo di conversazione)
# ---------------------------------------------------------------------------
def _lista(indici: list[int]) -> str:
    if not indici:
        return "nessuna"
    testo = ", ".join(str(i) for i in indici[:MAX_ELENCO])
    if len(indici) > MAX_ELENCO:
        testo += f", ... (+{len(indici) - MAX_ELENCO})"
    return testo


def stampa_rapporto(e: dict, origine_regole: str) -> None:
    barra = "=" * 62
    print(barra)
    print("DIAGNOSTICA CRONOLOGIA — sola lettura, nessun testo mostrato")
    print(barra)
    print(f"file                : {e.get('percorso')}")

    if not e.get("esiste"):
        print("esiste              : NO")
        print("ESITO               : FILE ASSENTE")
        print(barra)
        return

    print(f"esiste              : si")
    print(f"dimensione          : {e['byte']} byte")
    print(f"sha256              : {e['sha256']}")
    print(f"codifica            : {e['codifica']}"
          + ("  (BOM presente)" if e["bom"] else "  (nessun BOM)"))
    if e["byte_non_ascii"]:
        print(f"byte non-ASCII      : {e['byte_non_ascii']}")
    print(f"fine riga           : {e['fina_riga']}")
    print(f"righe totali        : {e['righe_totali']}")
    print(f"termina con a capo  : {'si' if e['riga_finale_con_acapo'] else 'no'}")

    print()
    print("--- FORMATO (regole di isola_chat_ponte.py) ---")
    print(f"regole caricate da  : {origine_regole}")
    print(f"header validi       : {e['header_validi']}")
    print(f"messaggi riconosciuti: {e['messaggi_riconosciuti']}"
          f"  (emi={e['conteggi_ruolo']['emi']},"
          f" isola={e['conteggi_ruolo']['isola']},"
          f" system={e['conteggi_ruolo']['system']})")
    label = ", ".join(f"{k}={v}" for k, v in e["conteggi_label"].items())
    print(f"label trovate       : {label or 'nessuna'}")

    print()
    print("--- ANOMALIE (solo numeri di riga) ---")
    for categoria in ("vuota", "solo_timestamp",
                      "header_sconosciuto_perso",
                      "header_sconosciuto_continuazione",
                      "orfana", "proseguimento"):
        indici = e["anomalie"][categoria]
        print(f"{categoria:<20}: {len(indici):>4}   righe: {_lista(indici)}")

    print()
    print("--- ESITO ---")
    if e["compatibile"]:
        print("COMPATIBILE con isola_chat_ponte.py")
        if e.get("contenuto_perso", 0) == 0 and (
            e["anomalie"]["header_sconosciuto_continuazione"]
            or e["anomalie"]["proseguimento"]
        ):
            print("  nota: alcune righe sono assorbite come proseguimento")
            print("        (il ponte le tiene, nessun contenuto perduto)")
    else:
        print("NON COMPATIBILE — contenuto che sparisce:")
        print(f"  righe perse: {e.get('contenuto_perso', 0)}")
        if e["messaggi_riconosciuti"] == 0:
            print("  nessun messaggio riconosciuto: formato non riconosciuto")
    print()
    print(f"sha256 del file     : {e['sha256']}")
    print("Il file NON e' stato modificato (sola lettura).")
    print(barra)


def main(argv: list[str]) -> int:
    percorso = Path(argv[1]) if len(argv) > 1 else DEFAULT_PATH
    regole_, origine = regole()
    esito = analizza(percorso, regole_)
    stampa_rapporto(esito, origine)
    if not esito.get("esiste"):
        return 2
    return 0 if esito.get("compatibile") else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
