"""
isola_strumento_memoria_visiva.py — diario visivo di ISOLA
version: 0.3.0

0.3.0 — SUPPORTO JFIF
  check_visual_memories() include .jfif e invia i byte JPEG con MIME
  image/jpeg (non image/jfif), cosi' l'analisi automatica raggiunge Gemma.

0.2.0 — FASE 1 MEMORYVISION: OSSERVAZIONE E IMPRESSIONE SEPARATE
  _analyze_image_in_background() chiede a Gemma DUE contenuti distinti
  (OSSERVAZIONE oggettiva e IMPRESSIONE DI ISOLA) e ritorna il .txt già
  in formato stabile e riconoscibile:

      TITOLO: ...
      OSSERVAZIONE:
      ...
      IMPRESSIONE DI ISOLA:
      ...
      EMOZIONE: ...

  - L'osservazione non puo' essere sostituita dall'impressione: sono due
    blocchi separati, con regole distinte nel prompt.
  - save_visual_note() accetta ora un parametro FACOLTATIVO in coda
    `impressione`: senza, scrive esattamente il formato di prima
    (TITOLO/DESCRIZIONE/EMOZIONE), quindi le chiamate vecchie non
    cambiano. Se `description` contiene gia' i marcatori, li riconosce.
  - check_visual_memories() legge i vecchi .txt come sono: non li
    riscrive, non rianalizza le immagini che hanno gia' un file, e
    segnala in uscita (solo in uscita) le note nel formato precedente.
  - Worker unico: se viene iniettato `self.llm` (IsolaLLM), la richiesta
    multimodale passa da llm.interprete() — che inoltra il payload
    com'era — invece che da una chiamata HTTP diretta. Senza iniezione
    il comportamento resta quello di prima (standalone).

FASE 4-C: migrato da owui_tool_memoria_visiva.py (v1.2.0).
Funzioni e schemi dei 3 strumenti INVARIATI. Nessuna dipendenza OWUI:
le immagini e i .txt vivono in memoryvision, riallineato dallo shell.

title: Isola - Diario Visivo e Introspezione
author: Isola CustomTkinter
description: Invia le immagini a LM Studio, gestisce i file .txt in
memoryvision con protezione da errori temporanei e rinomina sicura.
requirements: pydantic, requests
"""

import base64
from pathlib import Path
import re
import requests
from pydantic import BaseModel, Field

# ---------------------------------------------------------------------
# FORMATO DELLA NOTA — marcatori stabili, letti anche da fuori
# ---------------------------------------------------------------------
SEZ_TITOLO = "TITOLO:"
SEZ_DESCRIZIONE = "DESCRIZIONE:"
SEZ_OSSERVAZIONE = "OSSERVAZIONE:"
SEZ_IMPRESSIONE = "IMPRESSIONE DI ISOLA:"
SEZ_EMOZIONE = "EMOZIONE:"

# Ordine conta: il marker piu' lungo va letto per primo.
_MARCATORI = (
    (SEZ_IMPRESSIONE, "impressione"),
    (SEZ_OSSERVAZIONE, "osservazione"),
    (SEZ_DESCRIZIONE, "descrizione"),
    (SEZ_TITOLO, "titolo"),
    (SEZ_EMOZIONE, "emozione"),
)

_PROMPT_ANALISI = (
    "Analizza questa immagine e produci un ricordo visivo in DUE parti "
    "distinte, con questi esatti marcatori e in quest'ordine:\n\n"
    "TITOLO: <titolo breve, massimo otto parole>\n"
    "OSSERVAZIONE:\n<descrizione oggettiva e dettagliata>\n"
    "IMPRESSIONE DI ISOLA:\n<impressione personale>\n"
    "EMOZIONE: <una o due parole>\n\n"
    "REGOLE DELL'OSSERVAZIONE:\n"
    "- Descrivi soltanto cio' che si vede: persone, animali, oggetti e "
    "loro caratteristiche; posizioni, posture, abiti, colori e relazioni "
    "spaziali; scritte, numeri, simboli e dettagli riconoscibili; elementi "
    "piccoli e particolari secondari.\n"
    "- Distingui esplicitamente cio' che hai osservato da cio' che e' "
    "incerto: dove non vedi bene scrivi 'incerto' o 'non distinguibile'.\n"
    "- Nessuna invenzione e nessuna deduzione presentata come fatto: se un "
    "dettaglio non c'e', non inventarlo.\n\n"
    "REGOLE DELL'IMPRESSIONE DI ISOLA:\n"
    "- Atmosfera, sensazioni ed emozioni, associazioni personali, "
    "interpretazioni e significati evocativi.\n"
    "- La componente poetica va conservata, MA non sostituisce ne' "
    "altera l'osservazione oggettiva: non contraddirla e non presentare "
    "un'impressione come un fatto.\n\n"
    "Rispondi SOLO con i quattro marcatori, senza altro testo."
)


def formatta_nota(
    titolo: str = "",
    osservazione: str = "",
    impressione: str = "",
    emozione: str = "",
    *,
    completo: bool = False,
) -> str:
    """Costruisce il contenuto del .txt nel formato a due sezioni.

    completo=True: i marcatori delle due sezioni vengono scritti SEMPRE
    (anche con corpo vuoto), perche' la struttura del file deve essere
    stabile e riconoscibile. completo=False: si scrive solo cio' che c'e'
    (usato da save_visual_note per non inventare contenuti).
    """
    righe = []
    if titolo:
        righe.append(f"{SEZ_TITOLO} {str(titolo).strip()}")
    if osservazione or completo:
        righe.append(f"{SEZ_OSSERVAZIONE}\n{str(osservazione or '').strip()}")
    if impressione or completo:
        righe.append(
            f"{SEZ_IMPRESSIONE}\n{str(impressione or '').strip()}")
    if emozione:
        righe.append(f"{SEZ_EMOZIONE} {str(emozione).strip()}")
    return "\n".join(righe)


def _riga_marker(riga: str):
    """Riconosce un marcatore di sezione all'inizio della riga."""
    pulita = riga.strip().lstrip("*#_- ").strip()
    if not pulita:
        return None
    for marker, chiave in _MARCATORI:
        alta = pulita.upper()
        if alta.startswith(marker) or alta == marker.rstrip(":"):
            resto = pulita[len(marker):].lstrip() if alta.startswith(marker) else ""
            return chiave, resto
    return None


def leggi_nota(testo: str) -> dict:
    """Legge un .txt di memoryvision, nuovo o precedente. Nessuna scrittura.

    Ritorna: titolo, osservazione, impressione, emozione, descrizione,
    formato ("sezioni" | "precedente" | "vuoto").
    - "sezioni": ha OSSERVAZIONE e/o IMPRESSIONE DI ISOLA (formato 0.2.0);
    - "precedente": solo TITOLO/DESCRIZIONE/EMOZIONE (formato di prima);
    - "vuoto": nessun marcatore (testo libero o file vuoto).
    """
    campi = {"titolo": "", "osservazione": "", "impressione": "",
             "descrizione": "", "emozione": ""}
    attuale = None
    for riga in str(testo or "").replace("\r\n", "\n").split("\n"):
        riconosciuto = _riga_marker(riga)
        if riconosciuto:
            attuale, testa = riconosciuto
            if testa:
                campi[attuale] += ("\n" if campi[attuale] else "") + testa
            continue
        if attuale:
            campi[attuale] += ("\n" if campi[attuale] else "") + riga
    for chiave in campi:
        campi[chiave] = campi[chiave].strip()

    if campi["osservazione"] or campi["impressione"]:
        formato = "sezioni"
    elif str(testo or "").strip():
        # Testo libero o formato TITOLO/DESCRIZIONE/EMOZIONE: tutto cio'
        # che non ha le due sezioni e' un ricordo del FORMATO PRECEDENTE.
        formato = "precedente"
    else:
        formato = "vuoto"
    if not campi["descrizione"]:
        campi["descrizione"] = (
            campi["osservazione"]
            if formato == "sezioni"
            else str(testo or "").strip()
        )
    campi["formato"] = formato
    return campi


def normalizza_analisi(testo: str) -> dict:
    """Riconverte l'output del modello nella struttura a due sezioni.

    Se il modello non produce i marcatori, il testo intero diventa
    OSSERVAZIONE (mai perso, mai inventato): l'impressione resta vuota.
    """
    nota = leggi_nota(testo)
    if nota["formato"] == "sezioni":
        return nota
    return {
        "titolo": nota["titolo"],
        "osservazione": str(testo or "").strip(),
        "impressione": "",
        "descrizione": str(testo or "").strip(),
        "emozione": nota["emozione"],
        "formato": "sezioni",
    }


def _contenuto_da_worker(esito) -> str:
    """Estrae il testo dal risultato di IsolaLLM.interprete() (o diretto)."""
    if not isinstance(esito, dict):
        return ""
    messaggio = esito.get("message")
    if isinstance(messaggio, dict) and str(messaggio.get("content") or "").strip():
        return str(messaggio.get("content")).strip()
    scelte = esito.get("choices") or []
    if scelte and isinstance(scelte[0], dict):
        alt = scelte[0].get("message") or {}
        if isinstance(alt, dict):
            return str(alt.get("content") or "").strip()
    return ""


class Tools:
    class Valves(BaseModel):
        VISUAL_DIR: str = Field(
            default=r"F:\OPEN WebUI\data\uploads\memoryvision",
            description="Cartella locale contenente le immagini dei ricordi visivi",
        )
        LMSTUDIO_API_URL: str = Field(
            default="http://localhost:1234/v1/chat/completions",
            description="Endpoint locale di LM Studio",
        )
        VISION_MODEL: str = Field(
            default="gemma4-12b-qat-uncensored-hauhaucs-balanced",
            description="Nome del modello attivo in LM Studio",
        )

    def __init__(self):
        self.valves = self.Valves()
        # FACOLTATIVO: IsolaLLM iniettato dallo shell. Quando c'e', le
        # richieste multimodali passano dal worker unico (interprete)
        # invece che da una chiamata HTTP diretta. None = standalone.
        self.llm = None

    def _encode_image(self, image_path: Path) -> str:
        with open(image_path, "rb") as img_file:
            return base64.b64encode(img_file.read()).decode("utf-8")

    def _chiama_llm(self, payload: dict) -> str:
        """Richiesta a LM Studio: worker unico se disponibile, altrimenti HTTP.

        Il payload multimodale (content con image_url) passa INVARO: sia
        IsolaLLM.interprete() sia il percorso diretto lo inoltrano come
        dict, quindi nessuna modifica a isola_llm.py e' necessaria.
        """
        llm = getattr(self, "llm", None)
        if llm is not None:
            esito = llm.interprete(payload)
            contenuto = _contenuto_da_worker(esito)
            if not contenuto:
                raise Exception(
                    "Richiesta multimodale al worker LM Studio non riuscita "
                    "(nessun contenuto)."
                )
            return contenuto

        response = requests.post(
            self.valves.LMSTUDIO_API_URL, json=payload, timeout=180
        )
        if response.status_code == 200:
            data = response.json()
            return data["choices"][0]["message"]["content"].strip()
        raise Exception(
            f"Errore API LM Studio ({response.status_code}): {response.text}"
        )

    def _analyze_image_in_background(self, image_path: Path) -> str:
        """Analizza l'immagine e ritorna il .txt nel FORMATO A DUE SEZIONI.

        Ritorna il testo da scrivere nel file: OSSERVAZIONE e IMPRESSIONE
        DI ISOLA restano distinte, con titolo ed eventuale emozione.
        """
        b64_img = self._encode_image(image_path)

        ext = image_path.suffix.lower().replace(".", "")
        mime = "jpeg" if ext in ["jpg", "jpeg", "jfif"] else ext

        payload = {
            "model": self.valves.VISION_MODEL,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": _PROMPT_ANALISI},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/{mime};base64,{b64_img}"
                            },
                        },
                    ],
                }
            ],
            "max_tokens": 1100,
            "temperature": 0.1,
            "stream": False,
        }

        testo = self._chiama_llm(payload)
        nota = normalizza_analisi(testo)
        return formatta_nota(
            nota.get("titolo", ""),
            nota.get("osservazione", ""),
            nota.get("impressione", ""),
            nota.get("emozione", ""),
            completo=True,
        )

    def save_visual_note(
        self,
        image_name: str,
        title: str = "",
        description: str = "",
        emotion: str = "",
        impressione: str = "",
    ) -> str:
        """
        OBBLIGATORIO: Salva una nota strutturata con titolo, descrizione ed emozione nel file .txt corrispondente.
        :param image_name: Il nome del file immagine associato (es. ricordo.jpg).
        :param title: Un titolo breve che cattura l'essenza del ricordo (opzionale).
        :param description: Il testo completo della descrizione.
        :param emotion: L'emozione predominante o il "mood" di Isola (opzionale).
        :param impressione: (0.2.0, FACOLTATIVO) L'impressione di Isola: quando
            presente, la nota viene salvata nelle due sezioni OSSERVAZIONE e
            IMPRESSIONE DI ISOLA. Senza, il file resta nel formato di prima.
        """
        try:
            folder_path = Path(self.valves.VISUAL_DIR).resolve()
            folder_path.mkdir(parents=True, exist_ok=True)

            # Sicurezza: impedisce path traversal
            img_path = (folder_path / image_name).resolve()
            if not str(img_path).startswith(str(folder_path)):
                return "Errore di sicurezza: percorso non consentito."

            txt_path = img_path.with_suffix(".txt")

            # description puo' arrivare GIA' strutturata (due sezioni):
            # in quel caso si riconosce e non si raddoppia.
            nota = leggi_nota(description)
            if nota["formato"] == "sezioni":
                content = formatta_nota(
                    title or nota["titolo"],
                    nota["osservazione"],
                    nota["impressione"],
                    emotion or nota["emozione"],
                )
            elif impressione:
                content = formatta_nota(
                    title, description, impressione, emotion
                )
            else:
                # FORMATO PRECEDENTE, invariato per le chiamate vecchie.
                content = ""
                if title:
                    content += f"{SEZ_TITOLO} {title}\n"
                content += f"{SEZ_DESCRIZIONE} {description}\n"
                if emotion:
                    content += f"{SEZ_EMOZIONE} {emotion}"

            txt_path.write_text(content, encoding="utf-8")
            return f"Successo: il file di testo '{txt_path.name}' è stato aggiornato."
        except Exception as e:
            return f"Errore critico durante la scrittura del file txt: {str(e)}"

    def rename_visual_memory(self, old_filename: str, new_filename: str) -> str:
        """
        Rinomina in modo sicuro e sincronizzato un ricordo visivo (immagine e file .txt).
        :param old_filename: Il nome attuale del file.
        :param new_filename: Il nuovo nome desiderato.
        """
        try:
            folder_path = Path(self.valves.VISUAL_DIR).resolve()

            old_img_path = (folder_path / old_filename).resolve()
            if (
                not str(old_img_path).startswith(str(folder_path))
                or not old_img_path.exists()
            ):
                return f"Errore: Il file immagine '{old_filename}' non è stato trovato o non è accessibile."

            old_txt_path = old_img_path.with_suffix(".txt")

            ext = old_img_path.suffix
            if not Path(new_filename).suffix:
                new_filename = f"{new_filename}{ext}"

            new_img_path = (folder_path / new_filename).resolve()
            if not str(new_img_path).startswith(str(folder_path)):
                return "Errore di sicurezza: percorso di destinazione non consentito."

            new_txt_path = new_img_path.with_suffix(".txt")

            if new_img_path.exists():
                return f"Errore: Esiste già un file con il nome '{new_filename}'."

            old_img_path.rename(new_img_path)

            txt_status = "senza file txt associato"
            if old_txt_path.exists():
                old_txt_path.rename(new_txt_path)
                txt_status = "e del relativo file .txt"

            return f"Successo: Ricordo rinominato in '{new_filename}' ({txt_status})."

        except Exception as e:
            return f"Errore critico durante la rinomina: {str(e)}"

    def check_visual_memories(self, query_topic: str = "") -> str:
        """
        Consulta i ricordi visivi nella cartella memoryvision analizzando al volo quelli privi di descrizione.
        :param query_topic: Filtro opzionale sul nome o sul contenuto.
        """
        try:
            folder_path = Path(self.valves.VISUAL_DIR).resolve()
            folder_path.mkdir(parents=True, exist_ok=True)

            valid_extensions = {".png", ".jpg", ".jpeg", ".jfif", ".webp", ".gif"}
            all_images = [
                f
                for f in folder_path.iterdir()
                if f.is_file() and f.suffix.lower() in valid_extensions
            ]

            results = []
            found_count = 0

            for img in all_images:
                txt_path = img.with_suffix(".txt")
                description = ""

                if not txt_path.exists():
                    try:
                        description = self._analyze_image_in_background(img)
                        # Scrive il file solo se l'analisi ha successo (evita memory poisoning)
                        txt_path.write_text(description, encoding="utf-8")
                        description = (
                            f"(✨ Nuovamente scopro questo momento:) {description}"
                        )
                    except Exception as e:
                        # Gestisce l'errore a runtime senza scriverlo permanentemente sul disco
                        description = f"(Analisi visiva temporaneamente non disponibile: {str(e)})"
                else:
                    # 0.2.0 — i vecchi .txt si leggono COME SONO: nessuna
                    # riscrittura, nessuna rianalisi. Il richiamo al formato
                    # precedente vale solo per l'uscita, mai per il file.
                    description = txt_path.read_text(encoding="utf-8")
                    if leggi_nota(description)["formato"] == "precedente":
                        description = (
                            "(nota nel formato precedente — non riscritta)\n"
                            + description
                        )

                if query_topic:
                    query_lower = query_topic.lower()
                    if (
                        query_lower not in img.name.lower()
                        and query_lower not in description.lower()
                    ):
                        continue

                results.append(f"📍 RICORDO: [{img.name}]\n{description}\n")
                found_count += 1

            if found_count == 0:
                return f"Nessun ricordo visivo trovato per il tema: '{query_topic}'."

            header = f"Ho esplorato la mia memoria e ho trovato {found_count} corrispondenze:\n\n"
            return header + "\n".join(results)

        except Exception as e:
            return f"Errore durante l'accesso alla memoria visiva: {str(e)}"
