"""
isola_strumento_memoria_visiva.py — diario visivo di ISOLA
version: 0.1.0

FASE 4-C: migrato da owui_tool_memoria_visiva.py (v1.2.0).
Funzioni e schemi INVARIATI (3 strumenti). Nessuna dipendenza OWUI:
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

    def _encode_image(self, image_path: Path) -> str:
        with open(image_path, "rb") as img_file:
            return base64.b64encode(img_file.read()).decode("utf-8")

    def _analyze_image_in_background(self, image_path: Path) -> str:
        """Invia l'immagine direttamente all'API di LM Studio in background."""
        b64_img = self._encode_image(image_path)

        ext = image_path.suffix.lower().replace(".", "")
        mime = "jpeg" if ext in ["jpg", "jpeg"] else ext

        payload = {
            "model": self.valves.VISION_MODEL,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": "Analizza questa immagine e trasformala in un ricordo vivido per la mia memoria interiore. Non limitarti a elencare gli oggetti: descrivi l'atmosfera emotiva, i colori dominanti e la luce. Cerca di catturare il 'cuore' dell'immagine — quel piccolo dettaglio che la rende unica e speciale.",
                        },
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:image/{mime};base64,{b64_img}"},
                        },
                    ],
                }
            ],
            "max_tokens": 700,
            "temperature": 0.1,
            "stream": False,
        }

        response = requests.post(
            self.valves.LMSTUDIO_API_URL, json=payload, timeout=180
        )

        if response.status_code == 200:
            data = response.json()
            return data["choices"][0]["message"]["content"].strip()
        else:
            raise Exception(
                f"Errore API LM Studio ({response.status_code}): {response.text}"
            )

    def save_visual_note(
        self, image_name: str, title: str = "", description: str = "", emotion: str = ""
    ) -> str:
        """
        OBBLIGATORIO: Salva una nota strutturata con titolo, descrizione ed emozione nel file .txt corrispondente.
        :param image_name: Il nome del file immagine associato (es. ricordo.jpg).
        :param title: Un titolo breve che cattura l'essenza del ricordo (opzionale).
        :param description: Il testo completo della descrizione.
        :param emotion: L'emozione predominante o il "mood" di Isola (opzionale).
        """
        try:
            folder_path = Path(self.valves.VISUAL_DIR).resolve()
            folder_path.mkdir(parents=True, exist_ok=True)

            # Sicurezza: impedisce path traversal
            img_path = (folder_path / image_name).resolve()
            if not str(img_path).startswith(str(folder_path)):
                return "Errore di sicurezza: percorso non consentito."

            txt_path = img_path.with_suffix(".txt")

            content = ""
            if title:
                content += f"TITOLO: {title}\n"
            content += f"DESCRIZIONE: {description}\n"
            if emotion:
                content += f"EMOZIONE: {emotion}"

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

            valid_extensions = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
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
                    description = txt_path.read_text(encoding="utf-8")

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
