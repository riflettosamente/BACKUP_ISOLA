"""
isola_strumento_visione_web.py — visione e web di ISOLA
version: 0.2.0

0.2.0 — SUPPORTO JFIF IN MEMORYVISION
  Il loader locale riconosce .jfif come JPEG, con MIME image/jpeg;
  list_memory_images() include la stessa estensione.

FASE 4-C: migrato da owui_tool_visione_web.py (v2.10.0).
Funzioni e schemi INVARIATI (7 strumenti). Nessuna dipendenza OWUI:
memoryvision e il modello visivo vengono riallineati dallo shell.

title: Isola — Visione e Web
author: Isola CustomTkinter
description: Ricerca web e visiva, lettura diretta delle immagini locali
in memoryvision, identificazione semantica e ricerca visiva inversa,
memoria visiva permanente.
requirements: requests, beautifulsoup4, pydantic, duckduckgo_search
"""

from pydantic import BaseModel, Field
import requests
from pathlib import Path
from urllib.parse import urlparse, urljoin, unquote, quote_plus
import ipaddress
import socket
import re
import base64
from datetime import datetime


class Tools:

    class Valves(BaseModel):
        MAX_RESULTS: int = Field(
            default=10,
            description="Numero massimo di risultati di ricerca testuale da restituire",
        )

        VISUAL_DIR: str = Field(
            default=r"F:\OPEN WebUI\data\uploads\memoryvision",
            description="Cartella locale dove si trovano e vengono salvate le immagini",
        )

        LMSTUDIO_API_URL: str = Field(
            default="http://localhost:1234/v1/chat/completions",
            description="Endpoint locale di LM Studio per l'analisi visiva",
        )

        VISION_MODEL: str = Field(
            default="gemma4-12b-qat-uncensored-hauhaucs-balanced",
            description="Nome del modello visivo attivo in LM Studio",
        )

        MAX_IMAGE_BYTES: int = Field(
            default=25 * 1024 * 1024,
            description="Dimensione massima consentita per ogni immagine (byte)",
        )

        VISUAL_CANDIDATES: int = Field(
            default=4,
            description="Numero predefinito di immagini da valutare per ogni ricerca visiva web",
        )

        REVERSE_SEARCH_PROVIDER: str = Field(
            default="yandex",
            description="Motore per ricerca inversa ('yandex' gratuito oppure 'serpapi')",
        )

        SERPAPI_KEY: str = Field(
            default="",
            description="Opzionale: API key di SerpApi per usare Google Lens in identify_reverse_image",
        )

    def __init__(self):
        self.valves = self.Valves()
        self._query_cache = {}

    # ------------------------------------------------------------------
    # MOTORE DI RICERCA
    # ------------------------------------------------------------------

    def _get_ddgs_engine(self):
        try:
            from ddgs import DDGS

            return DDGS
        except ImportError:
            try:
                from duckduckgo_search import DDGS

                return DDGS
            except ImportError:
                return None

    # ------------------------------------------------------------------
    # RICONOSCIMENTO DEL SITO INDICATO NELLA RICHIESTA
    # ------------------------------------------------------------------

    def _normalize_site_domain(self, site: str) -> str:
        candidate = (site or "").strip().lower()
        if not candidate:
            return ""
        candidate = re.sub(r"^site:", "", candidate)
        if "://" not in candidate:
            candidate = "//" + candidate
        try:
            host = urlparse(candidate).hostname or ""
        except Exception:
            return ""
        host = host.lower().rstrip(".")
        if host.startswith("www."):
            host = host[4:]
        if not re.fullmatch(
            r"(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}",
            host,
        ):
            return ""
        if host in {"localhost", "local"}:
            return ""
        return host

    def _source_matches_site(self, source_url: str, site_domain: str) -> bool:
        if not site_domain:
            return True
        try:
            host = (urlparse(source_url).hostname or "").lower().rstrip(".")
            if host.startswith("www."):
                host = host[4:]
            return host == site_domain or host.endswith("." + site_domain)
        except Exception:
            return False

    def _resolve_search_target(self, query: str, site_filter: str = ""):
        original = (query or "").strip()
        cleaned = original
        domain = self._normalize_site_domain(site_filter)

        url_pattern = re.compile(
            r"(?i)\b(?:https?://)?(?:www\.)?(?:[a-z0-9-]+\.)+[a-z]{2,63}(?:/[^\s]*)?"
        )
        match = url_pattern.search(cleaned)
        if match:
            candidate = match.group(0).rstrip(".,;:!?)]")
            if not domain:
                domain = self._normalize_site_domain(candidate)
            cleaned = cleaned.replace(match.group(0), " ", 1)

        site_match = re.search(r"(?i)\bsite:([^\s]+)", cleaned)
        if site_match:
            if not domain:
                domain = self._normalize_site_domain(site_match.group(1))
            cleaned = cleaned.replace(site_match.group(0), " ", 1)

        command_patterns = (
            r"(?i)\b(?:e\s+)?(?:vai|and[aie]|accedi|naviga)\s+(?:su|in|a)\b",
            r"(?i)\b(?:e\s+)?(?:cerca|ricerca|guarda|osserva)\s+(?:su|in|nel|nella|sul|sulla)\b",
            r"(?i)\b(?:e\s+)?(?:apri|visita)\b",
        )
        for pattern in command_patterns:
            cleaned = re.sub(pattern, " ", cleaned)

        if domain:
            cleaned = re.sub(r"(?i)\bsite:\s*", " ", cleaned)
            cleaned = re.sub(
                r"(?i)^\s*(?:e\s+)?(?:cerca|ricerca|guarda|osserva|trova)\b",
                " ",
                cleaned,
            )
            cleaned = cleaned.strip()
            cleaned = re.sub(r"(?i)\s+(?:su|in|presso)$", "", cleaned)

        if not cleaned and domain:
            # L'intera query era un URL: il tema si ricava dall'ultimo
            # segmento del percorso. Senza questo, un link puro veniva
            # rifiutato con "non ho individuato il tema" pur avendo un
            # dominio valido (es. .../wiki/Influenza_(malattia)).
            path = urlparse(original).path
            segment = unquote(path.rstrip("/").split("/")[-1]) if path else ""
            segment = re.sub(r"[_\-+]+", " ", segment).strip()
            cleaned = re.sub(r"\s+", " ", segment)
        cleaned = re.sub(r"\s+", " ", cleaned).strip(" \t,;:-")
        return cleaned, domain

    # ------------------------------------------------------------------
    # RICERCA WEB TESTUALE
    # ------------------------------------------------------------------

    def search_web(
        self,
        query: str,
        site_filter: str = "",
        depth: int = 3,
        save_to_memory: bool = False,
    ) -> str:
        """Esegue ricerche web tramite ddgs.text()."""
        try:
            cleaned_query, site_domain = self._resolve_search_target(query, site_filter)
            cleaned_query = re.sub(r"""["'()\[\]{}]""", "", cleaned_query).strip()

            if not cleaned_query:
                if site_domain:
                    return (
                        f"Ho riconosciuto il dominio {site_domain} ma non ho un "
                        "tema da cercare: dammi il tema (es. 'influenza sintomi')."
                    )
                return "Non ho individuato il tema da cercare."

            final_query = (
                f"site:{site_domain} {cleaned_query}" if site_domain else cleaned_query
            )
            cache_key = final_query.lower()

            if cache_key in self._query_cache:
                return self._query_cache[cache_key]

            formatted_results = []
            DDGS_Class = self._get_ddgs_engine()

            if DDGS_Class:
                with DDGS_Class() as ddgs:
                    raw_results = list(
                        ddgs.text(
                            final_query,
                            region="it-it",
                            safesearch="off",
                            max_results=self.valves.MAX_RESULTS,
                        )
                    )

                accepted = 0
                for result in raw_results:
                    source_url = result.get("href", "")
                    if site_domain and not self._source_matches_site(
                        source_url, site_domain
                    ):
                        continue

                    formatted_results.append(
                        f"Titolo: {result.get('title')}\n"
                        f"Link: {source_url}\n"
                        f"Snippet: {result.get('body')}\n"
                    )
                    accepted += 1
                    if accepted >= max(1, depth):
                        break

            output_text = (
                "\n".join(formatted_results)
                if formatted_results
                else (
                    f"Nessun risultato trovato sul dominio {site_domain}."
                    if site_domain
                    else "Nessun risultato."
                )
            )

            self._query_cache[cache_key] = output_text
            return output_text

        except Exception as e:
            return f"Errore ricerca web: {str(e)}"

    # ------------------------------------------------------------------
    # LETTURA DIRETTA DELLE IMMAGINI LOCALI IN MEMORYVISION (SOLO IMMAGINI)
    # ------------------------------------------------------------------

    def _load_local_memory_image(self, target: str):
        """
        Cerca e carica esclusivamente un file immagine dentro VISUAL_DIR.
        Ignora qualsiasi file .txt o esterno alla cartella configurata.
        Restituisce (bytes, mime, extension, resolved_path) oppure None.
        """
        raw = (target or "").strip().strip('"').strip("'")
        if not raw:
            return None

        allowed_ext = {
            ".jpg": "jpeg",
            ".jpeg": "jpeg",
            ".jfif": "jpeg",
            ".png": "png",
            ".webp": "webp",
        }

        base_dir = Path(self.valves.VISUAL_DIR).resolve()
        if not base_dir.exists() or not base_dir.is_dir():
            return None

        candidate_name = Path(raw).name
        if not candidate_name:
            return None

        if Path(candidate_name).suffix.lower() == ".txt":
            return None

        matched_path = None
        direct_path = (base_dir / candidate_name).resolve()

        if direct_path.parent == base_dir and direct_path.is_file():
            if direct_path.suffix.lower() in allowed_ext:
                matched_path = direct_path

        if matched_path is None and Path(candidate_name).suffix == "":
            for ext in allowed_ext:
                probe = (base_dir / f"{candidate_name}{ext}").resolve()
                if probe.parent == base_dir and probe.is_file():
                    matched_path = probe
                    break

        if matched_path is None:
            return None

        max_bytes = max(1024, int(self.valves.MAX_IMAGE_BYTES))
        if matched_path.stat().st_size > max_bytes:
            return None

        ext = matched_path.suffix.lower()
        mime = allowed_ext[ext]
        return matched_path.read_bytes(), mime, ext, matched_path

    def list_memory_images(self) -> str:
        """
        Elenca esclusivamente i nomi dei file immagine presenti nella cartella
        memoryvision, senza leggere alcun file .txt.
        """
        base_dir = Path(self.valves.VISUAL_DIR)
        if not base_dir.exists() or not base_dir.is_dir():
            return "La cartella memoryvision non esiste o non è accessibile."

        allowed_ext = {".jpg", ".jpeg", ".jfif", ".png", ".webp"}
        images = sorted(
            f.name
            for f in base_dir.iterdir()
            if f.is_file() and f.suffix.lower() in allowed_ext
        )

        if not images:
            return "Nessuna immagine trovata nella cartella memoryvision."

        elenco = "\n".join(f"- {name}" for name in images)
        return f"IMMAGINI PRESENTI IN MEMORYVISION ({len(images)}):\n{elenco}"

    # ------------------------------------------------------------------
    # VALUTAZIONE VISIVA E IDENTIFICAZIONE CON GEMMA 4
    # ------------------------------------------------------------------

    def _prepare_for_vision(self, img_bytes: bytes, mime: str, max_side: int = 1600, max_bytes: int = 1_500_000):
        """Ridimensiona l'immagine PRIMA dell'invio, se Pillow e' disponibile.
        Il loader di llama.cpp ridimensiona comunque: anticipare la riduzione
        conserva meglio i dettagli (testi, numeri, piccoli oggetti) e
        alleggerisce la richiesta. Senza Pillow invia il file com'e', senza
        errori. Restituisce (bytes, mime)."""
        try:
            from io import BytesIO
            from PIL import Image
        except Exception:
            return img_bytes, mime
        try:
            im = Image.open(BytesIO(img_bytes))
            # Già adeguata: si invia l'originale, senza un secondo JPEG.
            if max(im.size) <= max_side and len(img_bytes) <= max_bytes:
                return img_bytes, mime
            im = im.convert("RGB")
            if max(im.size) > max_side:
                im.thumbnail((max_side, max_side))
            buf = BytesIO()
            im.save(buf, format="JPEG", quality=90)
            return buf.getvalue(), "jpeg"
        except Exception:
            return img_bytes, mime

    def _evaluate_image_candidate(
        self,
        img_bytes: bytes,
        mime: str,
        query: str,
        mode: str = "memoria",
        domanda: str = "",
    ) -> tuple:
        """
        Valuta un'immagine secondo l'intenzione visiva di Isola.
        Restituisce (punteggio, analisi).
        """
        instructions = {
            "mirata": (
                "Isola vuole osservare e comprendere con precisione ogni dettaglio "
                "di questa immagine. Esamina con cura: 1) tutti i numeri, le cifre, "
                "le lettere o le scritte visibili (trascrivili esattamente); "
                "2) se l'immagine è divisa in riquadri, passaggi o scene in sequenza, "
                "descrivi ogni riquadro separatamente nell'ordine corretto; "
                "3) gli oggetti, i personaggi e le azioni visibili. "
                "Non saltare dettagli piccoli e non inventare nulla che non sia visibile."
            ),
            "temporanea": (
                "Isola desidera osservare questa immagine senza conservarla. "
                "Descrivi gli elementi visibili, eventuali numeri o scritte, "
                "le caratteristiche, i particolari e l'atmosfera. "
                "Non inventare dettagli."
            ),
            "esplorativa": (
                "Isola sta esplorando questa immagine per cogliere dettagli, "
                "relazioni e connessioni inattese. Osserva forme, strutture, "
                "eventuali simboli, numeri o passaggi e distingui con chiarezza "
                "ciò che vedi da ciò che ipotizzi."
            ),
            "memoria": (
                "Valuta questa immagine come possibile ricordo visivo per "
                "Isola. Considera ciò che mostra nel dettaglio, la forza visiva, "
                "l'atmosfera, i colori e il possibile significato evocativo."
            ),
        }

        instruction = instructions.get(mode, instructions["mirata"])
        extra = f"DOMANDA SPECIFICA: {domanda.strip()}\n" if domanda and domanda.strip() else ""
        risposta = (
            "RISPOSTA ALLA DOMANDA: [risposta puntuale e dettagliata, basata solo su cio\u00e8 che e' "
            "visibile; se non e' visibile, dillo esplicitamente]\n"
            if domanda and domanda.strip() else ""
        )

        try:
            img_bytes, mime = self._prepare_for_vision(img_bytes, mime)
            b64_img = base64.b64encode(img_bytes).decode("utf-8")

            payload = {
                "model": self.valves.VISION_MODEL,
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/{mime};base64,{b64_img}"
                                },
                            },
                            {
                                "type": "text",
                                "text": (
                                    f"INTENZIONE DI ISOLA: {mode.upper()}\n"
                                    f"RICHIESTA: {query}\n{extra}\n"
                                    f"{instruction}\n\n"
                                    "Rispondi in italiano con questo formato:\n"
                                    f"{risposta}"
                                    "PUNTEGGIO: [numero da 1 a 10]\n"
                                    "NUMERI E TESTI VISIBILI: [trascrivi numeri, cifre o parole visibili, oppure 'Nessuno']\n"
                                    "OSSERVAZIONE: [descrizione precisa e ordinata di ciò che si vede]\n"
                                    "ANALISI: [significato o sequenza logica di ciò che è rappresentato]\n"
                                    "POSSIBILE APPROFONDIMENTO: [eventuale dettaglio da osservare meglio; oppure 'Nessuno']\n\n"
                                    "Non inventare informazioni e non presentare ipotesi come fatti."
                                ),
                            },
                        ],
                    }
                ],
                "max_tokens": 700,
                "temperature": 0.1,
                "stream": False,
            }

            response = requests.post(
                self.valves.LMSTUDIO_API_URL,
                json=payload,
                timeout=90,
            )

            if response.status_code == 200:
                content = response.json()["choices"][0]["message"]["content"].strip()
                match = re.search(r"punteggio[:\s]*(\d+)", content, re.IGNORECASE)
                score = int(match.group(1)) if match else 5
                score = max(1, min(10, score))
                return score, content

        except Exception:
            pass

        return 5, "Valutazione automatica non disponibile."

    def _clean_extracted_query(self, raw_q: str) -> str:
        """Ripulisce una query estratta dall'analisi visiva prima di passarla a search_web."""
        cleaned = (raw_q or "").strip().strip("[]\"'`.,;:-")
        cleaned = re.sub(r"(?i)^query\s*web\s*\d*\s*:\s*", "", cleaned)
        cleaned = re.sub(r"""["'()\[\]{}]""", "", cleaned)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        if not cleaned or cleaned.lower() in {
            "nessuna",
            "nessuno",
            "incerto",
            "incerta",
            "n/a",
            "non disponibile",
        }:
            return ""
        return cleaned

    def identify_image(self, target: str, domanda: str = "") -> str:
        """
        Osserva un'immagine (nome file in memoryvision oppure URL http/https)
        con Gemma 4 per estrarre indizi visivi oggettivi, iscrizioni ed eventuali
        ipotesi, e cerca riscontri testuali sul web tramite search_web.
        'domanda' (opzionale): domanda puntuale su un dettaglio visivo.
        """
        raw_target = (target or "").strip()
        if not raw_target:
            return "Specifica il nome di un'immagine in memoryvision oppure un URL."

        local_loaded = self._load_local_memory_image(raw_target)
        if local_loaded is not None:
            image_bytes, mime, _, resolved_path = local_loaded
            source_label = resolved_path.name
        elif raw_target.lower().startswith(("http://", "https://")):
            downloaded = self._download_image(raw_target)
            if not downloaded:
                return "Impossibile scaricare l'immagine dall'URL fornito."
            image_bytes, mime, _ = downloaded
            source_label = raw_target
        else:
            return f"Immagine '{raw_target}' non trovata in memoryvision."

        extra = f"DOMANDA SPECIFICA: {domanda.strip()}\n\n" if domanda and domanda.strip() else ""
        risposta = (
            "RISPOSTA ALLA DOMANDA: [risposta puntuale e dettagliata, basata solo su cio\u00e8 che e' "
            "visibile nell'immagine; se non e' visibile, dillo esplicitamente]\n"
            if domanda and domanda.strip() else ""
        )

        try:
            image_bytes, mime = self._prepare_for_vision(image_bytes, mime)
            b64_img = base64.b64encode(image_bytes).decode("utf-8")
            payload = {
                "model": self.valves.VISION_MODEL,
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/{mime};base64,{b64_img}"
                                },
                            },
                            {
                                "type": "text",
                                "text": (
                                    "Analizza questa immagine per aiutare Isola a capire chi o cosa "
                                    "raffigura (ad esempio un attore, un personaggio, una statua, "
                                    "un'opera d'arte o un monumento). Non inventare nomi se non sei "
                                    "certa: distingue chiaramente ciò che vedi da eventuali ipotesi.\n"
                                    f"{extra}"
                                    "\n"
                                    "Rispondi in italiano esattamente in questo formato:\n"
                                    f"{risposta}"
                                    "SOGGETTO VISIBILE: [descrizione oggettiva di tratti somatici, posa, abiti, materiale o stile]\n"
                                    "TESTI O ISCRIZIONI: [eventuali scritte, targhe, firme o numeri visibili, oppure 'Nessuno']\n"
                                    "IPOTESI IDENTITA: [eventuale nome o titolo se riconoscibile, altrimenti 'Incerto']\n"
                                    "QUERY WEB 1: [3-6 parole chiave secche per verificare l'ipotesi o il soggetto]\n"
                                    "QUERY WEB 2: [3-6 parole chiave alternative su stile, epoca, iscrizioni o contesto visivo]"
                                ),
                            },
                        ],
                    }
                ],
                "max_tokens": 700,
                "temperature": 0.1,
                "stream": False,
            }

            response = requests.post(
                self.valves.LMSTUDIO_API_URL,
                json=payload,
                timeout=90,
            )
            if response.status_code != 200:
                return "Errore nella chiamata visiva a LM Studio."

            vision_text = response.json()["choices"][0]["message"]["content"].strip()

        except Exception as e:
            return f"Errore durante l'analisi visiva: {str(e)}"

        extracted_queries = []
        for q_tag in ("QUERY WEB 1", "QUERY WEB 2"):
            match = re.search(rf"{q_tag}[:\s]*(.+)", vision_text, re.IGNORECASE)
            if match:
                cleaned_q = self._clean_extracted_query(match.group(1))
                if cleaned_q and cleaned_q.lower() not in {
                    q.lower() for q in extracted_queries
                }:
                    extracted_queries.append(cleaned_q)

        web_sections = []
        for q in extracted_queries[:2]:
            risultati = self.search_web(query=q, depth=3)
            web_sections.append(f"--- RICERCA WEB PER: '{q}' ---\n{risultati}")

        web_output = (
            "\n\n".join(web_sections)
            if web_sections
            else "Nessuna query web utile generata dall'osservazione."
        )

        return (
            f"IDENTIFICAZIONE VISIVA + VERIFICA WEB ({source_label})\n\n"
            f"--- ANALISI VISIVA DI GEMMA 4 ---\n"
            f"{vision_text}\n\n"
            f"{web_output}"
        )

    # ------------------------------------------------------------------
    # RICERCA VISIVA INVERSA (CORRISPONDENZA PIXEL / IMMAGINE SUL WEB)
    # ------------------------------------------------------------------

    def _upload_temp_public_image(
        self, img_bytes: bytes, filename: str, mime: str
    ) -> str:
        """
        Carica temporaneamente un'immagine locale su un host effimero
        per ottenere un URL pubblico necessario ai motori di ricerca inversa.
        """
        content_type = f"image/{mime}"

        try:
            resp = requests.post(
                "https://tmpfiles.org/api/v1/upload",
                files={"file": (filename, img_bytes, content_type)},
                timeout=25,
            )
            if resp.status_code == 200:
                data = resp.json()
                raw_url = data.get("data", {}).get("url", "")
                if raw_url:
                    return raw_url.replace("tmpfiles.org/", "tmpfiles.org/dl/", 1)
        except Exception:
            pass

        try:
            resp = requests.post(
                "https://0x0.st",
                files={"file": (filename, img_bytes, content_type)},
                headers={"User-Agent": "IsolaVisionTool/1.0"},
                timeout=25,
            )
            if resp.status_code == 200:
                link = resp.text.strip()
                if link.startswith(("http://", "https://")):
                    return link
        except Exception:
            pass

        return ""

    def _query_reverse_engine(self, public_image_url: str) -> list:
        """
        Interroga il motore di ricerca inversa e restituisce una lista di
        corrispondenze (entità/tag visivi, pagine, link) trovate per l'immagine.
        """
        from bs4 import BeautifulSoup

        matches = []
        provider = (self.valves.REVERSE_SEARCH_PROVIDER or "yandex").strip().lower()

        if provider == "serpapi" and self.valves.SERPAPI_KEY.strip():
            try:
                resp = requests.get(
                    "https://serpapi.com/search.json",
                    params={
                        "engine": "google_lens",
                        "url": public_image_url,
                        "api_key": self.valves.SERPAPI_KEY.strip(),
                    },
                    timeout=30,
                )
                if resp.status_code == 200:
                    data = resp.json()
                    for item in data.get("visual_matches", [])[:6]:
                        title = (item.get("title") or "").strip()
                        link = (item.get("link") or "").strip()
                        source = (item.get("source") or "").strip()
                        if title or link:
                            matches.append(f"Titolo: {title} ({source})\nLink: {link}")
                    return matches
            except Exception:
                pass

        try:
            search_url = f"https://yandex.com/images/search?rpt=imageview&url={quote_plus(public_image_url)}"
            headers = {
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/128.0.0.0 Safari/537.36"
                ),
                "Accept-Language": "it-IT,it;q=0.9,en-US;q=0.8,en;q=0.7",
            }
            resp = requests.get(search_url, headers=headers, timeout=25)
            if resp.status_code == 200:
                soup = BeautifulSoup(resp.text, "html.parser")

                for tag in soup.select(".CbirTags-Item, .Tags-Item")[:6]:
                    txt = tag.get_text(" ", strip=True)
                    if txt:
                        matches.append(f"Entità / Tag visivo rilevato: {txt}")

                for card in soup.select(".CbirSites-Item")[:5]:
                    title_el = card.select_one(".CbirSites-ItemTitle a, a")
                    desc_el = card.select_one(".CbirSites-ItemDescription")
                    title = title_el.get_text(" ", strip=True) if title_el else ""
                    href = title_el.get("href", "") if title_el else ""
                    desc = desc_el.get_text(" ", strip=True) if desc_el else ""
                    if title or href:
                        matches.append(
                            f"Pagina corrispondente: {title}\nLink: {href}\nDettaglio: {desc[:180]}"
                        )
        except Exception:
            pass

        return matches

    def identify_reverse_image(self, target: str) -> str:
        """
        Esegue una vera ricerca visiva inversa partendo dall'immagine stessa
        (nome file locale in memoryvision oppure URL http/https) per trovare
        corrispondenze visive esatte sul web (volti, attori, statue, opere o scene).
        """
        raw_target = (target or "").strip()
        if not raw_target:
            return "Specifica il nome di un'immagine in memoryvision oppure un URL."

        local_loaded = self._load_local_memory_image(raw_target)
        is_local = False

        if local_loaded is not None:
            image_bytes, mime, _, resolved_path = local_loaded
            source_label = resolved_path.name
            is_local = True
        elif raw_target.lower().startswith(("http://", "https://")):
            downloaded = self._download_image(raw_target)
            if not downloaded:
                return "Impossibile scaricare l'immagine dall'URL fornito."
            image_bytes, mime, _ = downloaded
            source_label = raw_target
            public_url = raw_target
        else:
            return f"Immagine '{raw_target}' non trovata in memoryvision."

        _, quick_vision = self._evaluate_image_candidate(
            image_bytes,
            mime,
            f"Descrizione oggettiva rapida di {source_label}",
            mode="temporanea",
        )

        if is_local:
            public_url = self._upload_temp_public_image(image_bytes, source_label, mime)
            if not public_url:
                return (
                    f"Caricamento temporaneo non riuscito per '{source_label}'. "
                    "Puoi usare identify_image per la verifica testuale.\n\n"
                    f"--- OSSERVAZIONE DI GEMMA 4 ---\n{quick_vision}"
                )

        reverse_matches = self._query_reverse_engine(public_url)

        if not reverse_matches:
            return (
                f"RICERCA VISIVA INVERSA ({source_label})\n"
                "Il motore inverso non ha restituito corrispondenze leggibili "
                "(possibile blocco anti-bot o immagine inedita).\n\n"
                f"--- OSSERVAZIONE DI GEMMA 4 ---\n{quick_vision}"
            )

        matches_text = "\n\n".join(reverse_matches)
        return (
            f"RICERCA VISIVA INVERSA COMPLETATA ({source_label})\n\n"
            f"--- CORRISPONDENZE VISIVE TROVATE SUL WEB ---\n"
            f"{matches_text}\n\n"
            f"--- CONTESTO VISIVO DI GEMMA 4 ---\n"
            f"{quick_vision}"
        )

    # ------------------------------------------------------------------
    # SICUREZZA E ACQUISIZIONE DELLE IMMAGINI DAL WEB
    # ------------------------------------------------------------------

    # ------------------------------------------------------------------
    # LETTURA DEL TESTO DI UNA PAGINA WEB
    # ------------------------------------------------------------------
    def _html_to_text(self, html: str):
        """Titolo + testo leggibile: toglie script, stili, menu, piè di
        pagina e moduli. Ritorna (testo, titolo)."""
        titolo = ""
        try:
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(html, "html.parser")
            for tag in soup(["script", "style", "noscript", "svg", "nav",
                             "footer", "header", "aside", "form", "button"]):
                tag.decompose()
            titolo = soup.title.get_text(" ", strip=True) if soup.title else ""
            main = soup.find("article") or soup.find("main") or soup.body or soup
            pezzi = []
            for el in main.find_all(
                ["h1", "h2", "h3", "h4", "p", "li", "blockquote", "pre", "td"]
            ):
                testo = " ".join(el.get_text(" ", strip=True).split())
                if testo:
                    pezzi.append(testo)
            if not pezzi:
                unico = " ".join(main.get_text(" ", strip=True).split())
                pezzi = [unico] if unico else []
            out, ultimo = [], None
            for pezzo in pezzi:            # elenchi ripetuti vengono compattati
                if pezzo != ultimo:
                    out.append(pezzo)
                ultimo = pezzo
            return "\n".join(out), titolo
        except Exception:
            # Senza bs4 o con HTML corrotto: rimozione grezza dei tag.
            m = re.search(r"(?is)<title[^>]*>(.*?)</title>", html)
            titolo = " ".join(m.group(1).split()) if m else ""
            txt = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", html)
            txt = re.sub(r"(?s)<[^>]+>", " ", txt)
            for ent, sim in (("&nbsp;", " "), ("&amp;", "&"), ("&lt;", "<"),
                             ("&gt;", ">"), ("&quot;", '"')):
                txt = txt.replace(ent, sim)
            txt = re.sub(r"[ \t]+", " ", txt)
            txt = re.sub(r"\s*\n\s*", "\n", txt)
            txt = re.sub(r"\n{3,}", "\n\n", txt).strip()
            return txt, titolo

    def read_web_page(self, url: str, max_chars: int = 8000) -> str:
        """
        Scarica una pagina web e ne restituisce il TESTO (titolo + paragrafi).
        Non inventa nulla: se il download fallisce o la pagina non contiene
        testo, restituisce un errore esplicito. max_chars: 500..20000.
        """
        raw = (url or "").strip().strip("<>\"' ")
        if not raw:
            return "Dammi l'URL della pagina da leggere."
        if not raw.lower().startswith(("http://", "https://")):
            raw = "https://" + raw
        if not self._is_public_http_url(raw):
            return (
                "Indirizzo non consentito: solo pagine web pubbliche "
                "(http/https con host pubblico), niente reti locali o file."
            )
        try:
            max_chars = int(max_chars)
        except (TypeError, ValueError):
            max_chars = 8000
        max_chars = max(500, min(max_chars, 20000))
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
        destinazione = raw
        try:
            for _ in range(5):
                risposta = requests.get(
                    destinazione, headers=headers,
                    timeout=(10, 25), stream=True, allow_redirects=False,
                )
                if risposta.status_code not in (301, 302, 303, 307, 308):
                    break
                loc = risposta.headers.get("Location")
                risposta.close()
                if not loc:
                    return "Redirect senza destinazione."
                destinazione = urljoin(destinazione, loc)
                if not self._is_public_http_url(destinazione):
                    return "Redirect verso un indirizzo non consentito."
            else:
                return "Troppi redirect."
        except requests.RequestException as e:
            return f"Download non riuscito: {e}"
        if risposta.status_code != 200:
            risposta.close()
            return f"La pagina ha risposto HTTP {risposta.status_code}."
        ctype = (risposta.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if ctype not in ("text/html", "text/plain", "application/xhtml+xml"):
            risposta.close()
            return f"Formato non leggibile come testo: {ctype or 'sconosciuto'}."
        pezzi, tot = [], 0
        try:
            for pezzo in risposta.iter_content(chunk_size=65536):
                if not pezzo:
                    continue
                tot += len(pezzo)
                if tot > 2_000_000:
                    break
                pezzi.append(pezzo)
        except requests.RequestException:
            pass
        finally:
            risposta.close()
        if not pezzi:
            return "Pagina vuota."
        corpo = b"".join(pezzi).decode("utf-8", errors="replace")
        testo, titolo = self._html_to_text(corpo)
        if not testo:
            return (
                "La pagina non contiene testo leggibile (forse contiene solo "
                "JavaScript o è un file non testuale)."
            )
        totale = len(testo)
        troncato = totale > max_chars
        if troncato:
            testo = testo[:max_chars]
            if "\n" in testo[-300:]:
                testo = testo.rsplit("\n", 1)[0]
        testa = f"PAGINA: {titolo or '(senza titolo)'}\nURL: {destinazione}\n"
        if troncato:
            testa += (
                f"[TESTO TRONCATO: primi {len(testo)} di {totale} caratteri. "
                "Se serve il seguito, chiedilo esplicitamente.]\n"
            )
        return testa + "\n" + testo

    def _is_public_http_url(self, url: str) -> bool:
        try:
            parsed = urlparse(url)
            if parsed.scheme not in ("http", "https") or not parsed.hostname:
                return False
            if parsed.username or parsed.password:
                return False
            host = parsed.hostname.lower()
            if host in ("localhost",):
                return False
            try:
                ip = ipaddress.ip_address(host)
                return ip.is_global
            except ValueError:
                pass
            addresses = socket.getaddrinfo(
                host,
                parsed.port or (443 if parsed.scheme == "https" else 80),
                type=socket.SOCK_STREAM,
            )
            if not addresses:
                return False
            for address in addresses:
                ip = ipaddress.ip_address(address[4][0])
                if not ip.is_global:
                    return False
            return True
        except Exception:
            return False

    def _download_image(self, image_url: str):
        headers = {"User-Agent": "Mozilla/5.0"}
        max_bytes = max(1024, int(self.valves.MAX_IMAGE_BYTES))
        allowed_types = {
            "image/jpeg": ("jpeg", ".jpg"),
            "image/png": ("png", ".png"),
            "image/webp": ("webp", ".webp"),
        }
        current_url = image_url

        for _ in range(4):
            if not self._is_public_http_url(current_url):
                return None
            try:
                response = requests.get(
                    current_url,
                    headers=headers,
                    timeout=(5, 15),
                    stream=True,
                    allow_redirects=False,
                )
            except requests.RequestException:
                return None

            if response.status_code in (301, 302, 303, 307, 308):
                location = response.headers.get("Location")
                response.close()
                if not location:
                    return None
                current_url = urljoin(current_url, location)
                continue

            if response.status_code != 200:
                response.close()
                return None

            content_type = (
                response.headers.get("Content-Type", "").split(";")[0].strip().lower()
            )
            content_length = response.headers.get("Content-Length")

            if content_type not in allowed_types:
                response.close()
                return None

            if content_length:
                try:
                    if int(content_length) > max_bytes:
                        response.close()
                        return None
                except ValueError:
                    pass

            chunks = []
            total_size = 0
            try:
                for chunk in response.iter_content(chunk_size=65536):
                    if not chunk:
                        continue
                    total_size += len(chunk)
                    if total_size > max_bytes:
                        chunks = []
                        break
                    chunks.append(chunk)
            except requests.RequestException:
                chunks = []
            finally:
                response.close()

            if not chunks:
                return None

            mime, extension = allowed_types[content_type]
            return b"".join(chunks), mime, extension

        return None

    # ------------------------------------------------------------------
    # MOTORE VISIVO WEB
    # ------------------------------------------------------------------

    def _search_visual_candidates(
        self,
        query: str,
        mode: str,
        site_filter: str = "",
        max_candidates: int = 4,
        domanda: str = "",
    ) -> dict:
        cleaned_query, site_domain = self._resolve_search_target(query, site_filter)
        cleaned_query = re.sub(r"""["'()\[\]{}]""", "", cleaned_query).strip()

        if not cleaned_query:
            return {
                "error": "La ricerca è vuota: non ho individuato il soggetto da cercare."
            }

        final_query = (
            f"site:{site_domain} {cleaned_query}" if site_domain else cleaned_query
        )

        DDGS_Class = self._get_ddgs_engine()
        if not DDGS_Class:
            return {"error": "Motore di ricerca non disponibile."}

        try:
            max_candidates = max(1, min(int(max_candidates), 8))
        except (TypeError, ValueError):
            max_candidates = self.valves.VISUAL_CANDIDATES

        try:
            with DDGS_Class() as ddgs:
                results = list(
                    ddgs.images(
                        final_query,
                        safesearch="off",
                        max_results=max_candidates,
                    )
                )
        except Exception as e:
            return {"error": f"Errore nella ricerca immagini: {str(e)}"}

        if not results:
            return {"error": f"Nessuna immagine trovata per: '{final_query}'."}

        best_candidate = None
        best_score = -1
        best_analysis = ""
        best_image_url = ""
        best_source_url = ""
        best_title = ""
        best_extension = ".jpg"

        for item in results:
            image_url = item.get("image")
            source_url = item.get("url", "")
            if not image_url:
                continue
            if site_domain and not self._source_matches_site(source_url, site_domain):
                continue
            downloaded = self._download_image(image_url)
            if not downloaded:
                continue

            img_bytes, mime, extension = downloaded
            score, analysis = self._evaluate_image_candidate(
                img_bytes, mime, query, mode, domanda=domanda
            )

            if score > best_score:
                best_score = score
                best_candidate = img_bytes
                best_analysis = analysis
                best_image_url = image_url
                best_source_url = source_url
                best_title = item.get("title", "")
                best_extension = extension

            del img_bytes
            del downloaded

        if best_candidate is None:
            return {
                "error": ("Impossibile scaricare o valutare candidati validi dal web.")
            }

        return {
            "query": final_query,
            "site_filter": site_domain,
            "mode": mode,
            "score": best_score,
            "analysis": best_analysis,
            "image": best_candidate,
            "extension": best_extension,
            "image_url": best_image_url,
            "source_url": best_source_url,
            "title": best_title,
            "is_local": False,
        }

    # ------------------------------------------------------------------
    # MEMORIA VISIVA PERMANENTE
    # ------------------------------------------------------------------

    def _save_visual_memory(
        self,
        result: dict,
        filename_prefix: str = "web_image",
    ) -> str:
        folder_path = Path(self.valves.VISUAL_DIR)
        folder_path.mkdir(parents=True, exist_ok=True)

        base_source = (
            result["query"] if filename_prefix == "web_image" else filename_prefix
        )
        safe_name = re.sub(r"[^a-zA-Z0-9_-]", "_", base_source.lower())[:40].strip("_")
        if not safe_name:
            safe_name = "web_image"

        extension = result["extension"]
        file_path = folder_path / f"{safe_name}{extension}"
        counter = 1
        while file_path.exists():
            file_path = folder_path / f"{safe_name}_{counter}{extension}"
            counter += 1

        file_path.write_bytes(result["image"])
        timestamp_str = datetime.now().strftime("%d-%m-%Y %H:%M")

        metadata_content = (
            f"--- MEMORIA VISIVA AUTONOMA (Isola) ---\n"
            f"Data acquisizione: {timestamp_str}\n"
            f"Modalità di ricerca: Memoria visiva permanente\n"
            f"Query di ricerca: {result['query']}\n"
            f"Titolo della fonte: {result['title']}\n"
            f"URL origine: {result['source_url']}\n"
            f"URL immagine: {result['image_url']}\n"
            f"Punteggio: {result['score']}/10\n\n"
            f"--- ANALISI VISIVA ---\n"
            f"{result['analysis']}\n"
        )

        file_path.with_suffix(".txt").write_text(metadata_content, encoding="utf-8")
        return file_path.name

    # ------------------------------------------------------------------
    # INTERFACCIA: VISIONE LOCALE (MEMORYVISION) E WEB
    # ------------------------------------------------------------------

    def visual_search(
        self,
        query: str,
        mode: str = "mirata",
        site_filter: str = "",
        max_candidates: int = 4,
        domanda: str = "",
    ) -> str:
        """
        Motore visivo di Isola.
        - Se 'query' è il nome di un'immagine presente nella cartella memoryvision
          (es. 'ghiacciolo.png' o 'ghiacciolo'), la apre e la osserva direttamente
          con Gemma 4 senza leggere alcun file .txt.
        - Se 'query' è un URL http(s), scarica e osserva quell'immagine.
        - Altrimenti esegue una ricerca visiva sul web.
        - 'domanda' (opzionale): domanda puntuale su un dettaglio, es.
          "dove sono le mani e cosa toccano?".
        """
        mode = (mode or "mirata").strip().lower()
        valid_modes = ("mirata", "temporanea", "esplorativa", "memoria")

        if mode not in valid_modes:
            return (
                "Modalità non riconosciuta. Usa: mirata, temporanea, "
                "esplorativa oppure memoria."
            )

        raw_query = (query or "").strip()

        # 1. PERCORSO LOCALE IN MEMORYVISION (prioritario se il file esiste)
        local_loaded = self._load_local_memory_image(raw_query)
        if local_loaded is not None:
            image_bytes, mime, extension, resolved_path = local_loaded
            score, analysis = self._evaluate_image_candidate(
                image_bytes,
                mime,
                f"Osservazione diretta dell'immagine locale: {resolved_path.name}",
                mode=mode,
                domanda=domanda,
            )
            return (
                f"OSSERVAZIONE IMMAGINE LOCALE (MEMORYVISION)\n"
                f"- File: {resolved_path.name}\n"
                f"- Modalità: {mode.upper()}\n"
                f"- Valutazione: {score}/10\n\n"
                f"--- OSSERVAZIONE DI GEMMA 4 ---\n"
                f"{analysis}"
            )

        # 2. PERCORSO DIRETTO: URL HTTP(S)
        if raw_query.lower().startswith(("http://", "https://")):
            downloaded = self._download_image(raw_query)
            if not downloaded:
                return "Non sono riuscita a scaricare l'immagine dall'URL fornito."

            image_bytes, mime, extension = downloaded
            score, analysis = self._evaluate_image_candidate(
                image_bytes,
                mime,
                "Immagine fornita direttamente tramite URL",
                mode=mode,
                domanda=domanda,
            )

            result = {
                "query": "Immagine da URL diretto",
                "site_filter": site_filter,
                "mode": mode,
                "score": score,
                "analysis": analysis,
                "image": image_bytes,
                "extension": extension,
                "image_url": raw_query,
                "source_url": raw_query,
                "title": "Immagine da URL diretto",
                "is_local": False,
            }
        else:
            # 3. RICERCA VISIVA SUL WEB
            result = self._search_visual_candidates(
                query=raw_query,
                mode=mode,
                site_filter=site_filter,
                max_candidates=max_candidates,
                domanda=domanda,
            )

        if "error" in result:
            return result["error"]

        try:
            saved_message = ""
            if mode == "memoria":
                filename = self._save_visual_memory(result)
                saved_message = (
                    f"\n\nMEMORIA VISIVA PERMANENTE:\nImmagine salvata: {filename}"
                )

            output = (
                f"RICERCA VISIVA COMPLETATA\n"
                f"- Modalità: {mode.upper()}\n"
                f"- Tema: {result['query']}\n"
                f"- Sito richiesto: {result.get('site_filter') or 'Nessun vincolo'}\n"
                f"- Titolo della fonte: {result['title'] or 'Non disponibile'}\n"
                f"- Pagina originale: {result['source_url'] or 'Non disponibile'}\n"
                f"- Immagine: {result['image_url']}\n"
                f"- Valutazione: {result['score']}/10\n\n"
                f"--- OSSERVAZIONE DI GEMMA 4 ---\n"
                f"{result['analysis']}"
                f"{saved_message}"
            )

            if mode != "memoria":
                output += (
                    "\n\nSTATO DELLA MEMORIA:\n"
                    "Osservazione temporanea: nessuna immagine è stata salvata su disco."
                )

            return output

        except Exception as e:
            return f"Errore durante la ricerca visiva: {str(e)}"

        finally:
            result.pop("image", None)

    # ------------------------------------------------------------------
    # COMPATIBILITÀ CON IL COMANDO DELLA VERSIONE 2.6.4
    # ------------------------------------------------------------------

    def search_and_save_image(
        self,
        query: str,
        site_filter: str = "",
        filename_prefix: str = "web_image",
    ) -> str:
        result = self._search_visual_candidates(
            query=query,
            mode="memoria",
            site_filter=site_filter,
            max_candidates=self.valves.VISUAL_CANDIDATES,
        )

        if "error" in result:
            return result["error"]

        try:
            filename = self._save_visual_memory(
                result,
                filename_prefix=filename_prefix,
            )

            return (
                f"SELEZIONE AUTONOMA COMPLETATA.\n"
                f"- Immagine scelta e salvata: {filename}\n"
                f"- Punteggio: {result['score']}/10\n"
                f"Dettagli registrati nel file .txt speculare."
            )

        except Exception as e:
            return f"Errore durante il salvataggio della memoria visiva: {str(e)}"

        finally:
            result.pop("image", None)
