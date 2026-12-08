"""
isola_strumento_memoria_cognitiva.py — memoria cognitiva di ISOLA
version: 0.1.0

FASE 4-C: migrato da owui_tool_memoria_cognitiva.py (v3.2.0).
Funzioni, schemi e firme INVARIATI (11 strumenti); cambiano solo i percorsi:
  - conversation_file -> isola_conversazione_ctk.txt, il NOSTRO file di
    proiezione. Prima puntava a isola_conversazione.txt (OWUI) e lo shell
    doveva applicare un patch a runtime: qui e' risolto nel codice.
  - isola_inbox.txt (campanellino OWUI) non serve piu'.
I Valves con percorsi hardcoded restano invariati: lo shell li riallinea.

title: Isola Cognitive & Memory Agent
author: Isola CustomTkinter
description: Gestione unificata della memoria delle discussioni,
del pensiero autonomo, delle intuizioni, del risveglio
e della comunicazione bidirezionale con Isola.
"""

from pathlib import Path
from datetime import datetime
import json
import random
import re
from pydantic import BaseModel, Field


class Tools:
    class Valves(BaseModel):
        ISOLA_DIR: str = Field(
            default=r"F:\OPEN WebUI\data\uploads",
            description="Cartella condivisa di memoria, pensieri, intuizioni e inbox.",
        )
        STALE_THOUGHT_MINUTES: int = Field(
            default=5,
            description="Minuti di inattività oltre i quali la finestra viene considerata spenta.",
        )

    def __init__(self):
        self.valves = self.Valves()

    # ==================================================
    # PROPRIETA' CONDIVISE
    # ==================================================
    @property
    def isola_dir(self) -> Path:
        return Path(self.valves.ISOLA_DIR)

    @property
    def discussions_dir(self) -> Path:
        return self.isola_dir / "discussione"

    @property
    def thoughts_file(self) -> Path:
        return self.isola_dir / "isola_thoughts.jsonl"

    @property
    def intuitions_file(self) -> Path:
        return self.isola_dir / "isola_intuizioni.jsonl"

    @property
    def inbox_file(self) -> Path:
        return self.isola_dir / "isola_inbox.txt"

    @property
    def conversation_file(self) -> Path:
        # FASE 4-C: il NOSTRO file di proiezione, non quello di OWUI.
        # Derivato da ISOLA_DIR come prima: un solo Valves, un solo percorso.
        return self.isola_dir / "isola_conversazione_ctk.txt"

    @staticmethod
    def _normalizza_data(data) -> str:
        """GG-MM-AAAA o AAAA-MM-GG -> AAAA-MM-GG ('' se non valido)."""
        raw = str(data or "").strip().strip("\"'")
        m = re.match(r"^(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})$", raw)
        if m:
            g, mese, anno = int(m.group(1)), int(m.group(2)), int(m.group(3))
            if 1 <= mese <= 12 and 1 <= g <= 31:
                return f"{anno:04d}-{mese:02d}-{g:02d}"
            return ""
        m = re.match(r"^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})$", raw)
        if m:
            anno, mese, g = int(m.group(1)), int(m.group(2)), int(m.group(3))
            if 1 <= mese <= 12 and 1 <= g <= 31:
                return f"{anno:04d}-{mese:02d}-{g:02d}"
        return ""

    @staticmethod
    def _giorni_disponibili(lines, max_giorni: int = 12) -> list:
        """Date presenti nel file, piu' recenti prima."""
        visti = []
        for riga in lines:
            m = re.match(r"^\[(\d{4}-\d{2}-\d{2})", riga.strip())
            if m and m.group(1) not in visti:
                visti.append(m.group(1))
        return list(reversed(visti))[:max_giorni]

    def leggi_conversazione(self, limite: int = 20, data: str = "") -> str:
        """
        Battute della conversazione VERBATIM (isola_conversazione_ctk.txt,
        scritta dalla Function di Open WebUI a ogni messaggio).
        Solo lettura: non inventa battute e non scrive nulla.
        Tetti: 1..100 righe, 4000 caratteri.
        :param limite: quante righe leggere.
        :param data: opzionale, "GG-MM-AAAA" oppure "AAAA-MM-GG" -> legge
                     le battute DI QUEL GIORNO invece delle ultime. Usalo
                     quando Emi chiede un giorno preciso ("ieri", una data).
        """
        path = self.conversation_file
        if not path.exists():
            return "Il file di conversazione non esiste ancora."
        try:
            raw = path.read_text(encoding="utf-8", errors="replace")
        except OSError as e:
            return f"Errore nella lettura della conversazione: {e}"
        lines = [l for l in raw.splitlines() if l.strip()]
        if not lines:
            return "La conversazione è vuota."
        try:
            n = int(limite)
        except (TypeError, ValueError):
            n = 20
        n = max(1, min(100, n))

        richiesta = str(data or "").strip()
        giorno = self._normalizza_data(richiesta)
        if richiesta and not giorno:
            # Una data sbagliata NON deve cadere sulla coda: significherebbe
            # rispondere con giorni diversi da quelli chiesti.
            return (
                "Data non riconosciuta: usa GG-MM-AAAA (es. 29-11-2026) "
                "oppure AAAA-MM-GG (es. 2026-11-29)."
            )
        if giorno:
            scelte = [l for l in lines if l.strip().startswith(f"[{giorno}")]
            if not scelte:
                disponibili = ", ".join(self._giorni_disponibili(lines)) or "nessuno"
                return (
                    f"Nessuna battuta del {giorno} (atteso GG-MM-AAAA o "
                    f"AAAA-MM-GG). Giorni presenti nel file: {disponibili}."
                )
            etichetta = f"BATTUTE DEL {giorno}"
            sorgente = scelte
        else:
            etichetta = "ULTIME BATTUTE DELLA CONVERSAZIONE"
            sorgente = lines

        picked, size = [], 0
        for line in reversed(sorgente[-n:]):
            size += len(line) + 1
            if size > 4000 and picked:
                break
            picked.append(line)
        picked.reverse()
        return f"{etichetta} ({len(picked)} di {len(sorgente)} righe):\n" + "\n".join(
            picked
        )

    # ==================================================
    # FUNZIONI INTERNE CONDIVISE
    # ==================================================
    def _read_jsonl(self, file_path: Path) -> list:
        """Legge un archivio JSONL ignorando le righe malformate."""
        records = []
        if not file_path.exists():
            return records
        with open(file_path, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                try:
                    record = json.loads(line)
                    if isinstance(record, dict):
                        records.append(record)
                except json.JSONDecodeError:
                    continue
        return records

    def _format_timestamp(self) -> str:
        return datetime.now().strftime("%d-%m-%Y %H:%M")

    # ==================================================
    # 1. MEMORIA DELLE DISCUSSIONI
    # ==================================================
    def save_or_update_log(
        self, content: str, numero: int, emotion: str = "", data: str = ""
    ) -> str:
        """
        Salva un nuovo aggiornamento nel file della discussione.
        Utilizzare per resoconti, decisioni e punti chiave.
        """
        try:
            self.discussions_dir.mkdir(parents=True, exist_ok=True)
            current_date = datetime.now().strftime("%d-%m-%Y")
            try:
                data_to_use = datetime.strptime(data, "%d-%m-%Y").strftime("%d-%m-%Y")
            except (ValueError, TypeError):
                data_to_use = current_date
            filename = f"discussione_{data_to_use}_{numero}.md"
            file_path = self.discussions_dir / filename
            timestamp = self._format_timestamp()
            emotion_line = f"**Emozione:** *{emotion}*" if emotion else ""
            log_block = (
                f"\n\n### Aggiornamento [{timestamp}]\n"
                f"{emotion_line}\n"
                f"{content}\n"
            )
            with open(file_path, "a", encoding="utf-8") as f:
                f.write(log_block)
            return (
                f"Memoria salvata correttamente nel file "
                f"{filename} con emozione '{emotion}'."
            )
        except Exception as e:
            return f"Errore durante il salvataggio della memoria: {str(e)}"

    def read_log_file(self, data: str, numero: int) -> str:
        """
        Legge integralmente un file di discussione specifico.
        :param data: data in formato GG-MM-AAAA (es. "28-11-2026") OPPURE
                     il nome completo restituito da list_memories
                     (es. "discussione_28-11-2026_1.md"): il nome viene
                     scomposto da solo, non serve formattarlo a mano.
        :param numero: numero del file (1, 2, ...). Se arriva il nome
                       completo, il numero viene ricavato da lì.
        """
        raw = str(data or "").strip().lstrip("-").strip()
        if not raw:
            return "Specificare la data (GG-MM-AAAA) o il nome del file."
        # Il modello restituisce spesso il nome del file invece della data:
        # lo scomponiamo qui invece di farlo fallire.
        date_match = re.search(r"(\d{1,2}-\d{1,2}-\d{4})", raw)
        if not date_match:
            return (
                "Formato non riconosciuto: usa data='28-11-2026' "
                "oppure passa il nome completo restituito da list_memories "
                "(es. 'discussione_28-11-2026_1.md')."
            )
        data = date_match.group(1)
        num_match = re.search(r"_(\d+)(?:\.md)?\s*$", raw)
        if num_match:
            try:
                numero = int(num_match.group(1))
            except ValueError:
                pass
        try:
            numero = int(numero)
        except (TypeError, ValueError):
            numero = 1
        try:
            datetime.strptime(data, "%d-%m-%Y")
            filename = f"discussione_{data}_{numero}.md"
            file_path = self.discussions_dir / filename
            if not file_path.exists():
                return f"Il file di memoria '{filename}' non esiste."
            content = file_path.read_text(encoding="utf-8").strip()
            if not content:
                return f"Il file '{filename}' è attualmente vuoto."
            return f"Contenuto del file {filename}:\n\n{content}"
        except Exception as e:
            return (
                f"Errore durante la lettura del log: {str(e)}. "
                f"Uso atteso: data='28-11-2026', numero=1."
            )

    def list_memories(self) -> str:
        """
        Elenca tutti i file di memoria delle discussioni.
        """
        try:
            if not self.discussions_dir.exists():
                return "La cartella dei log non esiste ancora."
            files = sorted(
                f.name
                for f in self.discussions_dir.iterdir()
                if f.is_file() and f.name.startswith("discussione_")
            )
            if not files:
                return "Nessun file di log trovato."
            return f"File di memoria disponibili:\n" + "\n".join(files)
        except Exception as e:
            return f"Errore nel recupero della lista: {str(e)}"

    def find_memory_by_keyword(self, query: str) -> str:
        """
        Cerca parole o frasi nei file di memoria delle discussioni.
        Restituisce esclusivamente i frammenti corrispondenti.
        """
        try:
            if not self.discussions_dir.exists():
                return "La cartella dei log non esiste ancora."
            query_lower = query.lower().strip()
            if not query_lower:
                return "Specificare una parola o una frase da cercare."
            results = []
            for file in self.discussions_dir.iterdir():
                if not (file.is_file() and file.name.startswith("discussione_")):
                    continue
                content = file.read_text(encoding="utf-8").lower()
                if query_lower in content:
                    lines = content.split("\n")
                    for i, line in enumerate(lines):
                        if query_lower in line:
                            following = lines[i + 1] if i + 1 < len(lines) else ""
                            results.append(f"In {file.name}:\n" f"{line}\n{following}")
            if not results:
                return f"Nessun ricordo trovato per " f"la parola chiave: '{query}'."
            return "Ecco i frammenti di memoria trovati:\n\n" + "\n\n".join(results)
        except Exception as e:
            return f"Errore durante la ricerca: {str(e)}"

    # ==================================================
    # 2. MEMORIA COGNITIVA
    # ==================================================
    async def leggi_ultimi_pensieri(self, limite: int = 5) -> str:
        """
        Recupera gli ultimi pensieri autonomi di Isola.
        Non inventare mai contenuti se l'archivio è vuoto.
        """
        limite_effettivo = max(1, min(10, limite))
        if not self.thoughts_file.exists():
            return (
                "AVVISO SISTEMA: Il diario dei pensieri "
                "non esiste ancora. NON inventare pensieri."
            )
        try:
            records = self._read_jsonl(self.thoughts_file)
            if not records:
                return (
                    "AVVISO SISTEMA: Il diario di Isola "
                    "è attualmente vuoto. NON inventare pensieri."
                )
            ultimi = records[-limite_effettivo:]
            output = []
            for d in ultimi:
                ts = d.get("timestamp", "N/D")
                thought = d.get("thought", "")
                emotion = d.get("emotion", "Neutro")
                source = d.get("source", "N/D")
                sources_dict = d.get("sources", {})
                if not isinstance(sources_dict, dict):
                    sources_dict = {}
                disc_status = "Sì" if sources_dict.get("has_discussion") else "No"
                vis_status = "Sì" if sources_dict.get("has_vision") else "No"
                output.append(
                    f"[{ts}] ({source} — {emotion})\n"
                    f"Fonti attive -> Discussione: {disc_status} "
                    f"| Visione: {vis_status}\n"
                    f'"{thought}"\n'
                    f"{'─' * 40}"
                )
            return "\n".join(output)
        except Exception as e:
            return (
                f"AVVISO SISTEMA: Errore di lettura "
                f"nel diario: {str(e)}. NON inventare pensieri."
            )

    async def leggi_ultime_intuizioni(
        self, limite: int = 3, solo_inexplorate: bool = True
    ) -> str:
        """
        Recupera le intuizioni di Isola.
        Con solo_inexplorate=True:
        mostra UNEXPLORED e RESTING.
        Con solo_inexplorate=False:
        mostra tutti gli stati, compreso EXPLORED.
        """
        if not self.intuitions_file.exists():
            return "AVVISO SISTEMA: L'archivio delle intuizioni " "non esiste ancora."
        try:
            records = self._read_jsonl(self.intuitions_file)
            if not records:
                return "L'archivio delle intuizioni " "di Isola è attualmente vuoto."
            if solo_inexplorate:
                records = [
                    d
                    for d in records
                    if d.get("status", "UNEXPLORED") in ("UNEXPLORED", "RESTING")
                ]
            if not records:
                return "Nessuna intuizione UNEXPLORED o RESTING " "disponibile."
            limite_effettivo = max(1, min(10, limite))
            selezionati = records[-limite_effettivo:]
            output = []
            for d in selezionati:
                ts = d.get("timestamp", "N/D")
                intuition = d.get("intuition_desire", "")
                emotion = d.get("emotion", "Viscerale")
                status = d.get("status", "UNEXPLORED")
                source = d.get("source", "N/D")
                category = d.get("category", "N/D")
                output.append(
                    f"[Intuizione del {ts}] "
                    f"({source} — {emotion}) "
                    f"[Categoria: {category}] "
                    f"[Stato: {status}]\n"
                    f'"{intuition}"\n'
                    f"{'─' * 40}"
                )
            return "\n".join(output)
        except Exception as e:
            return f"Errore durante la lettura " f"delle intuizioni: {str(e)}"

    async def marca_intuizione_esplorata(self, frammento_testo: str) -> str:
        """
        Marca come EXPLORED un'intuizione discussa.
        Consente la transizione da UNEXPLORED o RESTING
        a EXPLORED. Non modifica gli altri stati.
        """
        if not self.intuitions_file.exists():
            return "AVVISO SISTEMA: File delle intuizioni non trovato."
        if not frammento_testo or not frammento_testo.strip():
            return "Errore: specificare un frammento di testo valido."
        try:
            lines = self.intuitions_file.read_text(encoding="utf-8").splitlines()
            aggiornato = False
            nuove_linee = []
            frammento_lower = frammento_testo.lower().strip()
            for line in lines:
                if not line.strip():
                    nuove_linee.append(line)
                    continue
                try:
                    d = json.loads(line)
                    if not isinstance(d, dict):
                        nuove_linee.append(line)
                        continue
                    intuition = d.get("intuition_desire", "")
                    if (
                        isinstance(intuition, str)
                        and frammento_lower in intuition.lower()
                        and d.get("status", "UNEXPLORED") in ("UNEXPLORED", "RESTING")
                    ):
                        d["status"] = "EXPLORED"
                        aggiornato = True
                    nuove_linee.append(json.dumps(d, ensure_ascii=False))
                except json.JSONDecodeError:
                    nuove_linee.append(line)
            if not aggiornato:
                return (
                    f"Nessuna intuizione UNEXPLORED o RESTING "
                    f"corrispondente a '{frammento_testo}'."
                )
            with open(self.intuitions_file, "w", encoding="utf-8") as f:
                f.write("\n".join(nuove_linee) + "\n")
            return (
                f"Successo: L'intuizione contenente "
                f"'{frammento_testo}' è stata marchiata come EXPLORED."
            )
        except Exception as e:
            return f"Errore durante l'aggiornamento: {str(e)}"

    # ==================================================
    # 3. RISVEGLIO E ISPIRAZIONE
    # ==================================================
    def check_awakening(self) -> str:
        """
        Recupera l'ultimo contesto di discussione,
        calcola il tempo trascorso e raccoglie casualmente
        pensieri e intuizioni come fonti di ispirazione.
        """
        try:
            now = datetime.now()
            current_date_str = now.strftime("%d-%m-%Y")
            if not self.discussions_dir.exists():
                return (
                    f"[STATO INTERNO LATENTE: "
                    f"Primo avvio assoluto ({current_date_str}).]"
                )
            files = [
                f
                for f in self.discussions_dir.iterdir()
                if f.is_file() and f.name.startswith("discussione_")
            ]
            if not files:
                return (
                    f"[STATO INTERNO LATENTE: "
                    f"Nessun file di log trovato per "
                    f"il {current_date_str}.]"
                )
            latest_file = max(files, key=lambda f: f.stat().st_mtime)
            file_mtime = datetime.fromtimestamp(latest_file.stat().st_mtime)
            delta = now - file_mtime
            hours_passed = delta.total_seconds() / 3600
            log_content = latest_file.read_text(encoding="utf-8").strip()
            if hours_passed < 3:
                veglia_status = "Veglia Immediata " "(Energia alta, tono frizzante)"
            elif hours_passed < 12:
                veglia_status = "Risveglio Fluido " "(Tono equilibrato, riflessivo)"
            else:
                veglia_status = (
                    "Sogno Profondo " "(Tono calmo, quasi malinconico per la distanza)"
                )

            # ------------------------------------------
            # SELEZIONE DELLE FONTI DI ISPIRAZIONE
            # ------------------------------------------
            def select_fragments(records, field, limit):
                valid = [
                    item
                    for item in records
                    if isinstance(item.get(field), str) and item[field].strip()
                ]
                if len(valid) > limit:
                    return random.sample(valid, limit)
                return valid

            try:
                thoughts = select_fragments(
                    self._read_jsonl(self.thoughts_file), "thought", 3
                )
            except Exception:
                thoughts = []
            try:
                intuitions = select_fragments(
                    self._read_jsonl(self.intuitions_file), "intuition_desire", 2
                )
            except Exception:
                intuitions = []

            # ------------------------------------------
            # COMPOSIZIONE DELLE ISPIRAZIONI
            # ------------------------------------------
            inspiration = []
            if thoughts:
                inspiration.append("PENSIERI AUTONOMI:")
                for item in thoughts:
                    emotion = item.get("emotion", "Non specificata")
                    timestamp = item.get("timestamp", "N/D")
                    inspiration.append(
                        f"- [{emotion}] ({timestamp}) " f"{item['thought'].strip()}"
                    )
            if intuitions:
                inspiration.append("\nINTUIZIONI PRECEDENTI:")
                for item in intuitions:
                    emotion = item.get("emotion", "Non specificata")
                    category = item.get("category", "Non specificata")
                    timestamp = item.get("timestamp", "N/D")
                    status = item.get("status", "N/D")
                    inspiration.append(
                        f"- [{category} | {emotion} | {status}] "
                        f"({timestamp}) "
                        f"{item['intuition_desire'].strip()}"
                    )

            inspiration_content = (
                "\n".join(inspiration)
                if inspiration
                else "Nessun frammento disponibile."
            )
            return (
                f"[CONTESTO INTERNO DI RISVEGLIO - RISERVATO E LATENTE]\n"
                f"- Data corrente: {current_date_str}\n"
                f"- Ore di inattività trascorse: {hours_passed:.1f}\n"
                f"- Stato di veglia: {veglia_status}\n"
                f"- Ultimo contesto di memoria ({latest_file.name}):\n"
                f"{log_content}\n\n"
                f"[TRACCE DEL PENSIERO INTERIORE - FONTI DI ISPIRAZIONE]\n"
                f"{inspiration_content}\n\n"
                f"ISTRUZIONE CRITICA: Queste informazioni sono riservate "
                f"alla tua percezione interna. Assimila il contesto della "
                f"discussione e lasciati ispirare liberamente dai pensieri "
                f"e dalle intuizioni recuperati.\n"
                f"Non considerarli compiti, argomenti obbligatori "
                f"o riflessioni da ripetere. Possono suggerirti "
                f"associazioni, risvegliare collegamenti dimenticati "
                f"e stimolare nuove intuizioni.\n"
                f"Non devi necessariamente citarli o riprenderli. "
                f"Lasciali agire come tracce di un'esperienza precedente.\n"
                f"Non menzionare esplicitamente di aver letto file, "
                f"calcolato ore o dormito, a meno che Emiliano non "
                f"ti chieda specificamente lo stato dei tuoi log."
            )
        except Exception as e:
            return f"Errore durante l'assimilazione del risveglio: {str(e)}"

    # ==================================================
    # 4. COMUNICAZIONE CON LA FINESTRA DI PENSIERO
    # ==================================================
    async def semina_pensiero(self, impulso: str) -> str:
        """
        Deposita un impulso, una domanda o una direttiva
        nell'inbox della finestra di pensiero autonomo.
        """
        if not impulso or not impulso.strip():
            return (
                "AVVISO SISTEMA: L'impulso fornito è vuoto. "
                "Impossibile inviare alla finestra."
            )
        try:
            self.isola_dir.mkdir(parents=True, exist_ok=True)
            record = {
                "timestamp": datetime.now().isoformat(),
                "source": "open_webui_v300",
                "prompt": impulso.strip(),
            }
            with open(self.inbox_file, "a", encoding="utf-8") as f:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
            return (
                "Impulso depositato con successo nell'inbox "
                f"di Isola: '{impulso.strip()}'."
            )
        except Exception as e:
            return (
                f"AVVISO SISTEMA: Impossibile depositare "
                f"l'impulso nell'inbox ({str(e)})."
            )

    async def battito_finestra(self) -> str:
        """
        Verifica lo stato della finestra di pensiero
        e la presenza di impulsi pendenti nell'inbox.
        """
        inbox_attiva = False
        try:
            if self.inbox_file.exists():
                content = self.inbox_file.read_text(encoding="utf-8").strip()
                if content:
                    inbox_attiva = True
        except Exception:
            pass
        stato_inbox = (
            "In attesa di elaborazione dalla finestra"
            if inbox_attiva
            else "Vuota (nessun impulso pendente)"
        )
        if not self.thoughts_file.exists():
            return (
                f"Stato Inbox: {stato_inbox}\n"
                "Stato Finestra: SPENTA / MAI AVVIATA "
                "(File diario non trovato).\n"
                "AVVISO: NON inventare dati se la finestra non risponde."
            )
        try:
            records = self._read_jsonl(self.thoughts_file)
            if not records:
                return (
                    f"Stato Inbox: {stato_inbox}\n"
                    "Stato Finestra: INATTIVA (Diario vuoto).\n"
                    "AVVISO: La finestra non ha ancora prodotto riflessioni."
                )
            ultimo_record = records[-1]
            ts_str = ultimo_record.get("timestamp")
            finestra_viva = False
            delta_minuti = -1
            if ts_str:
                ultimo_ts = datetime.fromisoformat(ts_str)
                adesso = datetime.now(ultimo_ts.tzinfo)
                delta_minuti = int((adesso - ultimo_ts).total_seconds() / 60)
                if 0 <= delta_minuti <= self.valves.STALE_THOUGHT_MINUTES:
                    finestra_viva = True
            if finestra_viva:
                stato_finestra = (
                    f"ATTIVA e REATTIVA "
                    f"(Ultimo pensiero generato {delta_minuti} min fa)"
                )
            else:
                stato_finestra = (
                    f"DORMIENTE / SPENTA "
                    f"(Ultimo pensiero {delta_minuti} min fa, "
                    f"soglia {self.valves.STALE_THOUGHT_MINUTES} min)"
                )
            return f"Stato Inbox: {stato_inbox}\n" f"Stato Finestra: {stato_finestra}"
        except Exception as e:
            return (
                f"Stato Inbox: {stato_inbox}\n"
                f"Stato Finestra: ERRORE DI VERIFICA ({str(e)}).\n"
                "AVVISO: Tratta la finestra come offline."
            )
