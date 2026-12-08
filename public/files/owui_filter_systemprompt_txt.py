"""
title: Isola System Prompt da Cartella TXT
author: riflettosamente
version: 0.5.0
description: Inietta i .txt della cartella systemprompt come system prompt,
    OGNI VOLTA che manca (non solo alla chat nuova), con il motivo di ogni
    salto scritto in isola_systemprompt.log.
"""

from pathlib import Path
from datetime import datetime
from pydantic import BaseModel, Field


class Filter:
    class Valves(BaseModel):
        enabled: bool = Field(
            default=True,
            description="Attiva o disattiva il caricamento dei file .txt",
        )
        folder_path: str = Field(
            default=r"F:\OPEN WebUI\data\uploads\systemprompt",
            description="Cartella contenente i file .txt del system prompt",
        )
        separator_template: str = Field(
            default="\n\n---\n### Modulo: {filename}\n---\n\n",
            description="Separatore leggibile tra un file .txt e l'altro (supporta {filename})",
        )
        skip_on_images: bool = Field(
            default=True,
            description=(
                "Salta l'iniezione in una richiesta che contiene immagini "
                "(risparmia VRAM). La richiesta successiva, senza immagini, "
                "inietta lo stesso: il salto NON vale per l'intera chat."
            ),
        )

    def __init__(self):
        self.valves = self.Valves()

    # ------------------------------------------------------------------
    # LOG: una riga per richiesta, con il motivo. Senza questo non si
    # capisce mai PERCHE' i prompt non entrano.
    # ------------------------------------------------------------------
    def _log(self, motivo: str, dettaglio: str = "") -> None:
        try:
            path = Path(self.valves.folder_path).parent / "isola_systemprompt.log"
            stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            with path.open("a", encoding="utf-8") as handle:
                handle.write(f"{stamp} | {motivo} | {dettaglio}\n")
            if path.stat().st_size > 512_000:
                righe = path.read_text(encoding="utf-8", errors="replace").splitlines()
                path.write_text("\n".join(righe[-400:]) + "\n", encoding="utf-8")
        except Exception:
            pass  # il log non deve mai bloccare la chat

    @staticmethod
    def _has_images(messages: list) -> bool:
        for msg in messages:
            content = msg.get("content")
            if isinstance(content, list):
                for item in content:
                    if isinstance(item, dict) and item.get("type") == "image_url":
                        return True
        return False

    def _format_separator(self, filename: str) -> str:
        template = self.valves.separator_template
        if not template:
            return "\n\n---\n\n"
        try:
            return template.format(filename=filename)
        except (KeyError, ValueError):
            return f"\n\n---\n### {filename}\n---\n\n"

    def _load_txt_prompt(self):
        """Ritorna (testo, n_file, motivo_errore)."""
        folder = Path(self.valves.folder_path)
        if not folder.exists() or not folder.is_dir():
            return "", 0, f"cartella assente: {folder}"

        files = sorted(
            (p for p in folder.iterdir() if p.is_file() and p.suffix.lower() == ".txt"),
            key=lambda p: p.name.lower(),
        )
        if not files:
            return "", 0, f"nessun file .txt in {folder}"

        combined = []
        for file_path in files:
            try:
                text = file_path.read_text(encoding="utf-8").strip()
            except UnicodeDecodeError:
                text = file_path.read_text(encoding="cp1252", errors="replace").strip()
            if not text:
                continue
            if not combined:
                combined.append(text)
            else:
                combined.append(self._format_separator(file_path.name) + text)

        if not combined:
            return "", 0, f"tutti i .txt di {folder} sono vuoti"
        return "".join(combined), len(combined), ""

    def inlet(self, body: dict, __user__: dict | None = None) -> dict:
        if not self.valves.enabled:
            self._log("SALTO", "valve enabled=False")
            return body

        messages = body.get("messages", [])
        if self.valves.skip_on_images and self._has_images(messages):
            self._log(
                "SALTO",
                "richiesta con immagini (verra' iniettata alla successiva)",
            )
            return body

        prompt_text, n_file, errore = self._load_txt_prompt()
        if not prompt_text:
            self._log("SALTO", errore)
            return body

        chat_id = str((body.get("metadata") or {}).get("chat_id") or "")[:8]
        dettaglio = f"chat={chat_id or '?'} | {n_file} file, {len(prompt_text)} caratteri"

        # Inietta SEMPRE quando manca: non dipende da come OWUI salva la
        # storia. Prima il gate era "solo alla chat nuova" e se quella prima
        # richiesta saltava (immagini, cartella assente), i prompt non
        # entravano MAI in quella conversazione.
        for msg in messages:
            if msg.get("role") == "system":
                existing = msg.get("content") or ""
                if prompt_text in existing:
                    self._log("PRESENTE", dettaglio)
                    return body
                esistente = existing.strip()
                msg["content"] = (
                    f"{prompt_text}\n\n{esistente}" if esistente else prompt_text
                )
                self._log("AGGIUNTO", f"{dettaglio} -> system gia' presente")
                return body

        messages.insert(0, {"role": "system", "content": prompt_text})
        body["messages"] = messages
        self._log("INIETTATO", dettaglio)
        return body
