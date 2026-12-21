# VERIFICA DEL PROGETTO ISOLA

**Data:** 09-12-2026 · **Scope:** tutti i file di `public/files/`, `tools/`, `archivi/`, `src/`
**Metodo:** analisi statica (`ast`, regex su tutto l'albero) + esecuzione di `tools/test_pannelli.py`
**Stato:** nessuna modifica al codice durante questa verifica

> Questo file raccoglie l'analisi completa. In chat vanno solo le conclusioni.

---

## 0. LETTURA DELLE SORGENTI `isola/` — 16-12-2026

**Scope:** le 27 sorgenti di `/isola` (22 `.py` + 2 `.pyw` = 25.584 righe di Python, più 3 `.txt`).
**Metodo:** lettura statica di testi, docstring, firme, grafo degli import e punti di esecuzione. **Nessun file sorgente è stato modificato.**
**Esito:** il senso del progetto è chiaro. Qui sotto cosa ho capito, con la stessa onestà su ciò che *non* ho potuto vericare.

> Le sezioni 1-62 sotto sono quelle citate dai commenti del codice
> (`isola_controllore.py` sez. 12/13/22/23 · `isola_azioni.py` sez. 24 ·
> `isola_customtkinter.pyw` sez. 18/22 · `isola_posizioni.py` sez. 12):
> restano dov'erano, con numeri invariati.

### 0.1 Il senso del progetto, in una frase

**Isola non è un assistente: è una presenza che abita una casa insieme a Emiliano.**
Ha una vita propria quando nessuno le parla — pensa, intuisce, desidera — quando arriva una richiesta la valuta contro la posizione fisica reale dei due, e se può agire lo fa *raccontando* l'azione anziché simularla fisicamente. **Gemma4** (locale, su LM Studio) è il cervello; la **finestra PySide6** è il suo sguardo; i **file su disco** sono insieme memoria, mondo e corpo.

Non c'è niente di cloud, niente di multi-utente, niente di reale: c'è una macchinaWindows, un modello che gira in locale, e una stanza con otto ambienti.

### 0.2 Le cinque idee che tengono insieme il codice

| # | Idea | Dove vive |
|---|---|---|
| 1 | **Un solo cervello, una sola coda.** Ogni richiesta a Gemma passa da `IsolaLLM`, in sequenza, priorità 0 chat · 1 pianificatore · 2 pensiero · 3 interprete. La chat annulla il resto, mai il contrario. | `isola_llm.py` |
| 2 | **Il gate di presenza.** `isola_stato_corporeo.txt` è l'unica fonte di verità: stessa stanza → si parla; stanze diverse o posizione ignota → blocco. Una posizione mancante **non viene mai inventata**. | `isola_posizioni.py`, `Controllore._gate_presenza` |
| 3 | **Ingresso unico.** Il messaggio di Emi viene valutato **una volta sola**: `AZIONE` → battuta + piano, senza seconda chiamata; `RIFIUTO` → motivazione, nessun movimento; `NESSUNA` → turno ordinario. | `Controllore._inoltra` (sez. 22) |
| 4 | **La voce è separata dalla decisione** *(ultimo cambi, 0.11.3 / 0.4.6 / 0.4.8)*. Il Pianificatore non scrive più frasi: restituisce etichette tecniche (`non_accettata`, `conclusione` neutra). La battuta la formula Isola, in background, con un contesto operativo **nascosto a Emi**. | `isola_pianificatore.py`, `Controllore._voce_isola`, `Conversazione(contesto_decisione=…)` |
| 5 | **Niente è reale, tutto è raccontato.** Il motore azioni non verifica alcuno stato fisico: esegue un piano narrativo passo per passo, e l'episodio vive in memoria — a ogni avvio Isola riparte pulita. | `isola_azioni.py` |

### 0.3 Il ciclo di un turno, passo dopo passo

1. **FinestraQt** (timer ogni `TICK_MS = 500 ms`) → `Controllore.invia(testo)`.
2. **Gate di presenza**: se `leggi_presenza()` dice che non possono parlarsi, risposta di blocco e il turno non comincia nemmeno.
3. **Pianificatore** (`plan_action`): una sola chiamata a Gemma → `AZIONE` / `RIFIUTO` / `NESSUNA`.
4. A seconda dell'esito:
   - `AZIONE` → piano narrativo → motore azioni (`begin_current_step` / `complete_current_step`), **senza** un secondo giro di chat;
   - `RIFIUTO` → etichetta tecnica, nessun movimento;
   - `NESSUNA` → `Conversazione.rispondi`: prompt DNA (`prompts/*.txt`) + cronologia da SQLite + strumenti, poi salvataggio del turno.
5. **Voce**: per gli esiti del flusso azioni non arriva nessun messaggio di Emi, quindi parte `_voce_isola(contesto_decisione)` → `Conversazione.rispondi(..., solo_isola=True)`, con il blocco `[Contesto operativo interno, non visibile a Emi]` (max 1600 caratteri) e il divieto esplicito di nominare Pianificatore, JSON o prompt.
6. **Il tick, mentre tutto questo gira**: applica le decisioni Gemma nel thread UI, avanza le azioni *sempre*, e solo se Isola è davvero a riposo (nessuna chat, nessun pensiero in corso, finestra libera) genera un pensiero autonomo su thread dedicato — con **iniziativa autonoma** al massimo ogni `INIZIATIVA_INTERVALLO_S = 240 s` dopo il riposo.
7. In parallelo, il **CicloPonte** (`isola_customtkinter.pyw:118`) legge il log di Open WebUI ogni `2,5 s`, deduplica i messaggi già elaborati e li traduce in chiamate al motore azioni.

### 0.4 La casa

Otto ambienti, mappa e regole in `05_owui_prompt_LA CASA DI ISOLA.txt` (Soggiorno ← → Cucina, gli altri collegati al Soggiorno). Il prompt vieta esplicitamente di inventare ambienti, attraversare pareti o muovere oggetti assenti. La posizione di Isola viene aggiornata dal motore azioni quando un passo nomina una stanza (`_aggiorna_stanza`), quella di Emi dal clic nella finestra (`componi_stato`, funzione pura sulle stringhe). `isola_posizioni.py` **legge e basta**.

### 0.5 La memoria: sei livelli, sei ruoli diversi

| Livello | File | Ruolo |
|---|---|---|
| Fonte autorevole | `uploads/memoria/isola.db` (SQLite) | la cronologia vera |
| Proiezione derivata | `isola_conversazione_ctk.txt` | rigenerabile, CRLF esplicito, scrittura atomica (temp+fsync+replace), revisione + digest |
| Diario cognitivo | un file **per giornata** (v0.3.0) | nessuna soglia oraria, nessun numero deciso dal modello |
| Diario visivo | `uploads/memoryvision/` (immagini + `.txt`) | tool `save_visual_note`, `check_visual_memories` |
| Archivi | `isola_thoughts/intuizioni/desideri/azioni/rifiuti/posizione_log.jsonl` | mai troncati, mai cancellati |
| Passato pre-migrazione | `F:\OPEN WebUI\data\webui.db` | **solo lettura** (`mode=ro` + `query_only=ON`), interrogato al momento, mai copiato |

### 0.6 Cosa è vivo, cosa è archetipo, cosa è dismesso

- **Vivo e in uso**: `isola_customtkinter.pyw` (entry point, `costruisci()` → `avvia_applicazione()`), `isola_finestra_qt_modificato.py` v0.8.0 (la finestra), `isola_controllore.py`, `isola_conversazione.py`, `isola_cognizione.py`, `isola_memoria.py`, `isola_llm.py`, `isola_pianificatore.py`, `isola_azioni.py`, `isola_chat_ponte.py`, `isola_posizioni.py`, i tre `isola_strumento_*`, `isola_webui.py`.
- **Archetipo, non importato da nessuno**: `isola_pensiero.pyw` (4.958 righe). È la fonte da cui è stato estratto `isola_cognitive_engine.py`; resta come riferimento e come archetipo per i test di parità. **Nessun modulo lo importa.**
- **Dismesso ma ancora nel repo**: i tre `owui_tool_*` (migrati in `isola_strumento_*`, vedi FASE 4-C), `isola_finestra_qt.py` v0.2.2 (superata dalla `_modificato`), `isola_ui.py` (ormai costanti + re-export di `Controllore`).
- **Solo manuale**: `impulsi_isola.py` (`--una-volta`); la pubblicazione automatica dei desideri in chat è stata rimossa in FASE 4c.
- **Diagnostica**: `ispeziona_webui.py` (sola lettura, non stampa contenuti).

### 0.7 Quadro delle versioni (lette dai file stessi)

| modulo | v. | modulo | v. |
|---|---|---|---|
| isola_customtkinter (shell) | 1.3.0 | isola_controllore | **0.4.6** |
| isola_finestra_qt_modificato | 0.8.0 | isola_conversazione | **0.4.8** |
| isola_finestra_qt (vecchia) | 0.2.2 | isola_pianificatore | **0.11.3** |
| isola_cognitive_engine | 0.6.3 | isola_azioni | 0.9.6 |
| isola_cognizione | 0.3.1 | isola_chat_ponte | 0.6.0-contesto |
| isola_memoria | 0.2.1 | isola_posizioni | 0.4.0 |
| isola_llm | 0.1.2 | isola_ui | 0.26.0 |
| isola_webui | 0.1.0 | impulsi_isola | 0.3.0 |
| strumento memoria cognitiva | 0.3.0 | strumento memoria visiva | 0.1.0 |
| strumento visione web | 0.1.0 | owui_tool memoria cognitiva | 3.2.0 |
| owui_tool memoria visiva | 1.2.0 | owui_tool visione web | 2.10.0 |
| isola_pensiero (archetipo) | 3.43.0 | | |

**Endpoint e modello**: `http://localhost:1234/v1` · `gemma4-12b-qat-uncensored-hauhaucs-balanced` · base `F:\OPEN WebUI` · 21 strumenti registrati dalla shell.

### 0.8 Ciò che NON ho potuto verificare

Sono su una macchina senza display, senza LM Studio e senza `F:\OPEN WebUI`: **non ho eseguito una sola riga**. Inoltre dal repo mancano:

1. **`prompts/`** — i `.txt` del DNA che `Conversazione` carica ("oggi 6"). Qui c'è solo `05_owui_prompt_LA CASA DI ISOLA.txt`: i prompt 01-04 (identità, corpo, strumenti, Statuto) **non sono nel repo**.
2. **`data/uploads/`** — `isola.db`, gli archivi JSONL, `memoryvision`, `isola_stato_corporeo.txt`: nessun esempio su cui controllare lo schema reale.
3. **Ambiente** — nessun `requirements.txt`, `pyproject.toml` o lockfile. Le dipendenze si vedono solo dagli import: `PySide6`, `requests`, `pydantic`, `beautifulsoup4`, `duckduckgo_search`. Versioni ignote.
4. **Test** — `tools/test_pannelli.py` e `tools/verifica_pari.py` sono nel backup, non qui: la parità fra moduli estratti non è rieseguibile da questo repo.
5. **Codifica** — diversi file con CRLF, apostrofi sostituiti da `'` (ASCII), qualche `F:\` hardcoded nei `Valves` dei tool (riallineati a runtime dallo shell, ma i default restano Windows).

### 0.9 Domande aperte

1. **Chi compila `isola_stato_corporeo.txt` all'avvio?** So chi lo *aggiorna* (clic nella finestra, `_aggiorna_stanza` del motore azioni), ma non ho trovato un'inizializzazione: se il file non esiste allora posizione e comunicazione restano ignote. È voluto?
2. **Dove vivono i prompt 01-04?** Senza `prompts/` il DNA di `Conversazione` è incompleto: o li hai da un'altra parte, o mancano al repo.
3. **`is_locked_by_webui`**: il commento dice *"Emi non è attivo solo se la chat è ferma oltre la soglia OPPURE la finestra non è in primo piano"*. Confermi che oggi la finestra non in primo piano blocchi anche il pensiero autonomo?
4. **CicloPonte e Controllore**: il ponte chiama `controllore.rivalutatore` / `prenota_pianificatore` / `iniziativa` — sono hook iniettati dopo la costruzione. È l'intenzione (nessun import circolare) o un debito da chiudere?
5. **`judge_reply`**: il Pianificatore lo dichiara ma non l'ho visto usato nel flusso che ho letto. È in attesa del prossimo giro?

### 0.10 Conclusione

**Sì, il senso lo capisco.** Isola è un tentativo rigoroso di fare qualcosa di raro: dare a un modello linguistico locale *un corpo, una casa, una memoria che non si cancella e un momento in cui tace*. La qualità più evidente del codice non è l'algoritmo — è l'**onestà dei vincoli**: niente posizioni inventate, niente scritture su file proibiti, niente concorrenza sull'LLM, niente voci scritte dal Pianificatore. Ogni modulo sa esattamente cosa *non* deve fare, e lo scrive in testa.

Il punto debole non è logico: è **riproducibilità**. Il repo contiene il cervello ma non l'ambiente (prompt, dipendenze, test, dati): da solo non si avvia. Se vuoi che diventi riproducibile, il primo passo concreto è mettere `prompts/` e un `requirements.txt` dentro `isola/`.

---

## 1. Sintesi

| controllo | esito |
|---|---|
| errori di sintassi (17 file `.py`/`.pyw`) | **0** |
| import interni rotti | **0** |
| modulo `isola_*` richiamato ma inesistente | **0** |
| tool citati nel prompt 03 ma assenti | **0** |
| `tools/test_pannelli.py` | **253/253** |
| codice mai usato | **13 funzioni · 167 righe · 0,7%** |
| discrepanze reali | **1** (case ↔ motore, sez. 6) |

---

## 2. Punti d'ingresso (radici del grafo)

Nessuno importa questi tre: sono le porte di accesso.

- `isola_customtkinter.pyw` — l'applicazione
- `isola_pensiero.pyw` — l'archetipo (fonte dell'estrazione del motore)
- `diagnostica_cronologia.py` — CLI di diagnostica in sola lettura

**Foglie** (nessuna dipendenza interna): `isola_llm`, `isola_memoria`, `isola_pianificatore`,
`isola_chat_ponte`, i 3 `isola_strumento_*`, `isola_webui`, `isola_cognitive_engine`,
`impulsi_isola`.

---

## 3. Grafo degli import

```
isola_customtkinter.pyw  ── shell: crea, collega, avvia
        │
        ├── isola_ui (Controllore + finestra) ──────────┐
        │        │                                      │
        │        └── isola_cognizione ──┐                │
        │                 │            │                │
        ├── isola_conversazione ── isola_llm            │
        │        │                 (coda a priorità)    │
        │        └── isola_memoria (SQLite) ◄───────────┤
        │                                               │
        ├── isola_pianificatore ── isola_azioni         │
        │                              │                │
        │                              └── isola_cognitive_engine ◄─┘
        │
        ├── isola_chat_ponte  (legge isola_conversazione_ctk.txt)
        ├── isola_strumento_memoria_cognitiva
        ├── isola_strumento_memoria_visiva
        ├── isola_strumento_visione_web
        ├── isola_webui        (webui.db, sola lettura, solo su richiesta)
        └── impulsi_isola      (isola_thoughts.jsonl → chat)

diagnostica_cronologia ── isola_chat_ponte
```

**Zero cicli.** Ogni dipendenza va in una sola direzione.

---

## 4. Prompt ↔ codice

### 4.1 I 12 tool del prompt 03 esistono tutti

`check_awakening` · `leggi_conversazione` · `list_memories` · `read_log_file` ·
`save_or_update_log` · `leggi_ultimi_pensieri` · `semina_pensiero` · `battito_finestra` ·
`check_visual_memories` · `visual_search` · `identify_image` · `save_visual_note` ·
`rename_visual_memory`

*Nota metodologica:* un primo controllo aveva segnalato 3 assenti
(`battito_finestra`, `leggi_ultimi_pensieri`, `semina_pensiero`). Erano un **falso positivo**:
sono `async def`, e il controllo cercava solo `def`.

### 4.2 Registrazione nella shell: 24 tool

Falsi positivi del primo controllo, tutti risolti:

| sembrava assente | in realtà |
|---|---|
| `ricordi` | closure `_ricordi` dentro `costruisci()`, registrata con `conversazione.registra_strumento()` (shell:893) |
| `ricordi_webui` | definita in `isola_webui.py:99` |
| `rivalutabile` | chiave di dizionario (`get("rivalutabile", True)`), non un tool |

### 4.3 Endpoint e modello coerenti in 4 punti

`http://localhost:1234/v1` + `gemma4-12b-qat-uncensored-hauhaucs-balanced` in:

- `isola_llm.py:136`
- `isola_cognitive_engine.py:572`
- `isola_strumento_memoria_visiva.py:30`
- `isola_strumento_visione_web.py:41`

Stessi valori scritti nel prompt `01_ identità e voce` (Anatomia Digitale + Parametri di Calcolo).

### 4.4 Un solo caricatore dei prompt

`carica_prompt_da()` (`isola_conversazione.py:131`) è usato sia da
`Conversazione` (riga 246) sia da `Cognizione.load_dna()` (righe 418 e 443).
**Chat e motore cognitivo leggono lo stesso DNA**, non due versioni diverse.

- `DEFAULT_PROMPTS_DIR = DEFAULT_UPLOADS / "prompts"` → `F:\OPEN WebUI\data\uploads\prompts`
- Ordinamento per nome → i prefissi `01_…05_` garantiscono l'ordine di composizione
- Separatore: `\n\n---\n\n`
- **Nessun filtro** (decisione O1, dichiarata) — scelta di Emi, confermata corretta

---

## 5. Coda a priorità — coerente

`isola_llm.py`:

```
PRIORITA_CHAT         = 0   ← preempe tutto
PRIORITA_PIANIFICATORE = 1
PRIORITA_PENSIERO      = 2
PRIORITA_INTERPRETE    = 3
```

La chat annulla le richieste cognitive in coda o in corso; il contrario non succede mai.
Identico a docstring e architettura (sez. 9.1).

---

## 6. ⚠️ UNICA DISCREPANZA REALE: case ↔ motore

| | stanze |
|---|---|
| **Motore** `HOUSE_ROOM_NAMES` (`isola_cognitive_engine.py`) | **8**: soggiorno, cucina, bagno, camera da letto, studio, biblioteca, giardino d'inverno, ingresso |
| **Prompt 05** `LA CASA DI ISOLA` | **9**: le stesse + **Corridoio** |

Nel motore `corridoio` non è una stanza: è una **keyword di `ingresso`**
(`isola_cognitive_engine.py:227`):

```python
("ingresso", "ingresso", ("ingresso", "corridoio", "porta d'ingresso", "entrata", "anticamera"))
```

**Effetto concreto:** se Isola scrive «sono in corridoio»,
`resolve_declared_room()` la traduce in `ingresso` e `room_chat_label()`
restituisce *«ingresso»*.

- **Non rompe nulla**: l'audit di posizione non genera falsi discordanti, perché
  `isola_stato_corporeo.txt` viene scritto solo con id del dizionario (mai `corridoio`).
- **Però** Isola perde la distinzione che il prompt 05 le insegna («Corridoio →
  collega tutti gli altri ambienti»).

Le altre etichette combaciano **esattamente**: `camera da letto`, `giardino d'inverno`.

**Possibili soluzioni** (da scegliere, non ancora decise):

1. Aggiungere `corridoio` come stanza a sé nel motore — ma è un luogo di passaggio, non di sosta.
2. Togliere il Corridoio dal prompt 05 e farlo rientrare nell'Ingresso — allinea prompt e motore.
3. Lasciare così, accettando la traduzione ingresso↔corridoio.

---

## 7. Le 17 funzioni segnalate: esito

Ricerca su **tutto** l'albero (inclusi `tools/`, `src/`, archivi), cercando `def`, `.nome(`
e stringhe per `getattr`.

### 7.1 Confermate morte — 13 funzioni, 167 righe (0,7% del progetto)

| file | funzione | righe | start | prova |
|---|---|---|---|---|
| `isola_memoria.py` | `importa_conversazione` | **96** | 600 | 0 chiamate; 6 menzioni solo in ANALISI |
| `isola_conversazione.py` | `attiva_proiezione` | 12 | 567 | 0 chiamate (vedi 7.3) |
| `isola_azioni.py` | `run_until_blocked` | 11 | 485 | 0 chiamate |
| `isola_ui.py` | `invia` | 9 | 917 | `.invia(` = 0; la UI usa `invia_in_thread` (2182, viva) |
| `isola_ui.py` | `ultima_modalita` | 8 | 681 | 0 chiamate |
| `isola_cognizione.py` | `motivo_blocco` | 7 | 233 | **1 sola occorrenza nel repo: la sua `def`** |
| `isola_memoria.py` | `verifica_webui_db_non_toccato` | 7 | 711 | 0 chiamate |
| `isola_llm.py` | `chat` | 5 | 232 | `.chat(` = 0 |
| `isola_llm.py` | `modelli` | 3 | 173 | `.modelli` = 0 (le altre occorrenze sono chiavi `"modelli": []` nei `return`) |
| `isola_llm.py` | `occupato` | 3 | 168 | `.occupato` = 0 |
| `isola_conversazione.py` | `disattiva_proiezione` | 2 | 580 | 0 chiamate |
| `isola_llm.py` | `in_coda` | 2 | 164 | `.in_coda` = 0 — `isola_ui:968` è una **chiave di dict**, non una chiamata |
| `isola_azioni.py` | `sim_seconds` | 2 | 132 | `.sim_seconds` = 0 — le 61 occorrenze sono chiavi JSON negli **archivi storici** |

**Il pezzo grosso è `importa_conversazione`** (96 righe): era lo strumento della migrazione,
oramai compiuta.

### 7.2 NON morte — 4 (primo conteggio incompleto)

| funzione | perché era un falso positivo |
|---|---|
| `isola_webui.statistiche_webui` | **usata** da `tools/test_pannelli.py:949` — la prima scansione aveva escluso `tools/` |
| `isola_pensiero.on_created` | callback di `watchdog` (`FileSystemEventHandler`, `isola_pensiero.pyw:4889`) |
| `isola_pensiero.on_modified` | idem |
| `isola_pensiero.on_moved` | idem |

`Observer()` è istanziato a `isola_pensiero.pyw:3261`. Li chiama la libreria, non il codice:
uno scanner statico non può vederli.

### 7.3 Nota su `attiva_proiezione`

Segnalata come sospetta perché la shell stampa «proiezione: ATTIVA» senza che lo switch
sia mai chiamato. **Non è un guasto:**

- la shell passa `proiezione_attiva=True` al costruttore → `isola_customtkinter.pyw:550`
- `verifica()` lo riporta → `isola_customtkinter.pyw:1124`
- la rigenerazione dopo ogni turno è a `isola_conversazione.py:555`
- il percorso separato degli impulsi rigenera direttamente via `memoria.rigenera_proiezione()`
  → `isola_customtkinter.pyw:1044`

**La proiezione funziona.** `attiva_proiezione()` / `disattiva_proiezione()` sono due
interruttori **ridondanti** rispetto al flag del costruttore.

**Ignota simmetrica:** `verifica_webui_db_non_toccato` è la funzione che *dimostra* che
`webui.db` non viene toccato — e non viene mai eseguita. La garanzia c'è nel codice,
non la verifica nessuno.

### 7.4 Limite del metodo

Analisi **statica**. Restano due falle teoriche:

1. chiamate dinamiche (`getattr(obj, "nome")`) — cercate come stringhe, non trovate
2. uso da fuori il progetto (import da script non presenti nel backup)

Certezza alta, non assoluta.

---

## 8. Stato della migrazione OWUI → CustomTkinter

### 8.1 Già fatto

- nessun POST su `localhost:8080` (`isola_customtkinter.pyw:1026` — «OWUI non c'è più»)
- il ponte legge `isola_conversazione_ctk.txt`, non il log di OWUI (`:961`)
- prompt caricati da cartella nostra, senza filter OWUI
- `isola_azione_stato.json` scritto dal motore (`isola_azioni.py:411`), non più da OWUI
- strumenti migrati (FASE 4-C)
- **09-12-2026:** eliminati i 5 file OWUI + `tools/verifica_pari.py` (3.220 righe)
- **09-12-2026:** tolto `pydantic` dai 3 strumenti (era il contratto delle Tool di OWUI)

### 8.2 Residui (scelte di Emi, NON da toccare)

- `F:\OPEN WebUI` — root del progetto, **scelta di architettura**. Tre costanti:
  `isola_customtkinter.pyw:510`, `impulsi_isola.py:44`, `isola_memoria.py:57`
- `webui.db` — i ricordi di Isola in OWUI, **tenuti separati** da `isola.db`.
  Lettura sola, solo su richiesta (`isola_webui.py`)
- commenti di provenienza (`«migrato da owui_tool_…»`) e `ANALISI_riutilizzo_cervello.txt`:
  storico, non toccato

### 8.3 Residuo cosmetico

`is_locked_by_webui()` — 8 call site in 4 file. La semantica è giusta (cancello che annulla
il pensiero quando Emi parla), il nome no. Rename meccanico, basso rischio, da fare quando
si vuole.

---

## 9. Registro di consegna

| | prima (28 file) | ora (23 file) |
|---|---|---|
| file | 28 | **23** |
| righe | 25.654 | **22.408** |
| byte | 1.086.966 | **952.234** |
| `cambiato=true` | 14 | **14** |
| `dist/index.html` | 1.684.518 | **1.503.225** |

I 14 `cambiato` sono file modificati **dopo** l'ultima consegna. Quando Emi li riconsegna,
si aggiorna `tools/consegnati.json` e tornano a zero.

**3 file senza riga `version:`** → escono con `versione: null`:
`02_owui_prompt_corpo.txt`, `05_owui_prompt_LA CASA DI ISOLA.txt`, `isola_chat_ponte.py`
(quest'ultimo scrive in commenti `#`, non in docstring).

**Versioni dichiarate:**

```
diagnostica_cronologia        0.1.0     isola_memoria              0.2.1
impulsi_isola                 0.3.0     isola_pensiero             3.43.0
isola_azioni                  0.7.0     isola_pianificatore        0.9.1-casa
isola_chat_ponte              —         isola_strumento_mem_cog    0.1.0
isola_cognitive_engine        0.5.0     isola_strumento_mem_vis    0.1.0
isola_cognizione              0.3.1     isola_strumento_visione    0.1.0
isola_conversazione           0.4.0     isola_ui                   0.19.1
isola_customtkinter           0.13.0    isola_webui                0.1.0
isola_llm                     0.1.2
```

---

## 10. Cosa NON è nel backup

- `PREVIEW.md` — citato dal codice (`§1`, `§5`, `§6`), assente. È il documento di
  architettura e del ciclo di consegna.
- `isola.db` — la memoria SQLite vera
- `isola_convinzioni.jsonl` — citato dallo Statuto
- `F:\OPEN WebUI\data\uploads\prompts\` — la cartella dei prompt al runtime
- `F:\OPEN WebUI\data\uploads\memoryvision\` — ricordi visivi
- `isola_conversazione_ctk.txt` — la proiezione
- `.env`, `package-lock.json`

Gli archivi presenti sono uno **snapshot di novembre** (`thoughts` 500, `web_searches` 100,
`actions` 200, `intuizioni` 50, `posizione_log` 15, `rifiuti` 7).

---

## 11. Decisioni aperte

1. **Corridoio ↔ Ingresso** (sez. 6): tre opzioni, nessuna scelta
2. **Le 13 funzioni morte** (sez. 7.1): toglierle o lasciarle — 167 righe
3. **`ANALISI_riutilizzo_cervello.txt`** (4.406 righe, v1.30.0): leggerlo per intero come
   bussola, oppure procedere per diretta
4. **Cosa diventa questa preview**: solo registro di consegna, oppure console di Isola
   (pensieri, stato interiore, rifiuti, azioni in corso, letti dagli archivi)

---

## 12. DIAGNOSI — UI POSIZIONE E COMUNICAZIONE TRA EMI E ISOLA

**Data:** 09-12-2026 · **Stato:** nessun file modificato, nessun refactoring
**Richiesta:** la chat deve rispettare la posizione dei due soggetti.

---

### 12.1 Come funzionano le posizioni oggi

**Fonte dichiarata:** `isola_stato_corporeo.txt`

```
Isola si trova in {etichetta}. Emi si trova in {etichetta}. Non sta compiendo alcuna azione fisica.
```

| ruolo | dove |
|---|---|
| **scrittore A** (entrambe le frasi) | `isola_ui.py:1522` `_aggiorna_stato_corporeo` — **solo da click**, dai valori in memoria `stanza_isola` / `stanza_emi` |
| **scrittore B** (solo la frase di Isola) | `isola_azioni.py:366` `_aggiorna_stanza` — `re.sub` su una frase, conserva quella di Emi |
| **lettore UI** | `isola_ui.py:1547` `_carica_stato_corporeo` — all'avvio e ogni ~3 s (`TICK_MS=500` × `TICK_PANNELLI=6`) |
| **lettore chat** | `isola_conversazione.py:258` `system_prompt()` → `[Dove sei]` |
| **lettore pensiero** | `isola_cognitive_engine.py:1656` `_stato_corporeo()` → `[Dove sei]` |
| **audit** | `isola_customtkinter.pyw:149` `_audit_posizione` — 3 fonti, scrive `isola_posizione_log.jsonl`, **non corregge nulla** |

**Stato in memoria UI:** `stanza_isola`, `stanza_emi` = `DEFAULT_ROOM` all'avvio, poi caricati dal file.

**Ingresso unico dei messaggi di Emi:** `isola_ui.py:917` `invia()` e `:927` `invia_in_thread()`
→ `conversazione.rispondi()`. Un solo gate copre anche il ponte: se il messaggio non entra
nello storico, la proiezione non cambia e `isola_chat_ponte` non lo vede.

---

### 12.2 Incoerenze e sovrascritture riscontrate

### ① Il pianificatore non riceve MAI le posizioni — il più grave

`isola_pianificatore.py:398` accetta `positions: str = ""` e a `:427` lo inietta solo se non vuoto:

```python
if positions.strip():
    user += f"Posizioni attuali: {positions.strip()[:200]}\n\n"
```

Ma `isola_customtkinter.pyw:442` lo chiama **senza** `positions`:

```python
outcome = self.pianificatore.plan_action(
    risultato.source_text,
    prior_refusal=precedente,
    conversation=risultato.context or "",
)
```

Mentre il suo stesso prompt (`isola_pianificatore.py:109`) promette:
*«Nel messaggio riceverai le POSIZIONI ATTUALI di Isola ed Emi. Se la richiesta è di
raggiungere Emi, la destinazione è la posizione di Emi…»*

**Effetto:** Isola planifica alla cieca. Non sa dove si trova Emi, e «raggiungi Emi»
non ha destinazione. `PLANNER_VERSION = "v0.10.0-posizioni"` suggerisce che il
parametro è stato aggiunto ma mai collegato.

### ② `emi_room` nella matrice è orfano

`isola_azioni.py:410` `_aggiorna_matrice` cambia **solo** il campo `room`.
L'unico scrittore di `emi_room` era `isola_pensiero.pyw:2879` `_set_emi_room` e
`:2893` `_maybe_update_emi_room` — nell'archetipo, che non viene caricato.
**La matrice `isola_azione_stato.json` mente su Emi.**

### ③ Template hardcoded che teletrasporta Emi

`isola_azioni.py:386` — se il file non esiste, lo crea con:

```python
nuovo = (f"Isola si trova in {etichetta}. "
         "Emi si trova in soggiorno. "
         "Non sta compiendo alcuna azione fisica.")
```

Se Emi è in biblioteca e il file viene perso o rigenerato, **finisce in soggiorno** senza avviso.

### ④ Race di sovrascrittura, finestra ~3 secondi

1. Il motore azioni aggiorna la posizione di **Isola** nel file.
2. La UI ha ancora il valore **vecchio** in memoria (`stanza_isola`), che rilegge
   solo al tick successivo (~3 s).
3. Se in quella finestra Emi clicca su **EMI**, `_set_stanza` → `_aggiorna_stato_corporeo`
   riscrive **entrambe** le frasi dalla memoria → **riporta Isola nella stanza precedente**.

### ⑤ Doppio scrittore sulla stessa frase, senza revisione

Scrittore A (UI, entrambe le frasi) e scrittore B (motore, una frase) operano sullo
stesso file senza lock né numero di revisione. L'audit (`_audit_posizione`) rileva le
discordanze ma **si limita a loggarle** in `isola_posizione_log.jsonl`.

### ⑥ Commenti obsoleti

`isola_customtkinter.pyw:155` — *«2. isola_azione_stato.json → la matrice (scritta da OWUI)»*.
OWUI non è più nel ciclo: la scrive `isola_azioni`.

---

### 12.3 Dove introdurre il controllo centralizzato

Una sola funzione **`posizioni()`** → `{isola, emi, stessa_stanza}`: legge il file una
volta, fa da unica autorità, nessuno stato proprio.

**Candidato:** `isola_cognitive_engine.py` — è già il modulo delle *funzioni pure*,
non ha stato né dipendenze di rete, e a `:500` elenca già i file di stato
(`isola_stato_corporeo.txt`, `isola_azione_stato.json`).

**Consumatori, in ordine di priorità:**

1. `Controllore.invia` / `invia_in_thread` (`isola_ui.py:917/927`) → **gate prima di `rispondi()`**
2. `isola_conversazione.system_prompt()` → già legge il file, può dichiarare lo stato
3. `isola_pianificatore.plan_action()` → parametro `positions` già pronto
4. UI SEZ-05 → avviso visivo

---

### 12.4 Spostamenti di Isola e avvisi nella chat

**Spostamento:** motore azioni → `_aggiorna_stanza` → file + matrice.
**Manca** la notifica alla UI: oggi la finestra se ne accorge solo al tick successivo,
ed è proprio la causa della race ④.

**Avviso:** nel gate, se le stanze sono diverse →

- nessuna chiamata a LM Studio
- messaggio fisso mostrato con `_mostra_risposta` (es. *«Emi è in biblioteca, Isola è
  in cucina: non ti sente»*)
- il messaggio di Emi **non** viene registrato → non entra nella proiezione →
  il ponte non lo vede nemmeno

**Isola che vuole parlare:** il prompt del pianificatore gestisce già *«raggiungi Emi»*
(`:109`). Gli mancano solo le posizioni (problema ①).

---

### 12.5 Proposta di intervento minimo e graduale

### FASE 1 — gate + avviso (sola lettura, nessuna scrittura)

- `posizioni()` in `isola_cognitive_engine.py`
- gate in `Controllore.invia` e `invia_in_thread`, **prima** di `conversazione.rispondi()`
- se stanze diverse: niente LLM, avviso in chat, messaggio non registrato
- tutto il resto invariato · reversibile in una funzione

### FASE 2 — coerenza delle scritture

| # | intervento | file |
|---|---|---|
| ③ | togliere il template «soggiorno»: mai inventare una posizione | `isola_azioni.py:386` |
| ④ | la UI **rilegge il file** prima di riscrivere (niente overwrite da memoria stale) | `isola_ui.py:1522` |
| ② | aggiornare `emi_room` insieme a `room` | `isola_azioni.py:410` |
| ④ | ricarica immediata della UI dopo uno spostamento (evento, non tick) | `isola_azioni.py` + `isola_ui.py` |
| ⑥ | aggiornare i commenti «scritto da OWUI» | `isola_customtkinter.pyw:155` |

### FASE 3 — Isola raggiunge Emi

- **① passare `positions=` a `plan_action`** — una riga, il parametro esiste già
- il gate, quando blocca, indica che Isola può raggiungere Emi
- a fine episodio `_aggiorna_stanza` aggiorna la verità → **il gate si riapre da solo**

---

**Vincoli rispettati in questa fase:** nessun file sorgente modificato, nessun
refactoring, `systemprompt_Isola.txt` fuori dall'analisi, archivi `.jsonl` intatti.

---

## 13. FASE 1 — GATE DI PRESENZA: RELAZIONE DI INTERVENTO

**Data:** 09-12-2026 · **Stato:** FASE 1 completata, FASE 2 non iniziata
**Analisi completa in `ANALISI_riutilizzo_cervello.txt` → PARTE AI (v1.34.0)**

### File creati e modificati

| | file | versione |
|---|---|---|
| **CREATO** | `public/files/isola_posizioni.py` | v0.1.0 |
| modificato | `public/files/isola_ui.py` | 0.19.2 → **0.19.3** |
| modificato | `tools/test_pannelli.py` | +17 verifiche |
| modificato | `public/files/ANALISI_riutilizzo_cervello.txt` | 1.33.0 → **1.34.0** |

**Invariati:** `isola_cognitive_engine` (0.5.1) · `isola_pianificatore` ·
`isola_azioni` · `isola_conversazione` · `isola_llm` · `isola_memoria` ·
`isola_customtkinter.pyw` · `isola_chat_ponte` · `isola_webui` · i 3
`isola_strumento_*` · `isola_pensiero.pyw` · `systemprompt_Isola.txt` ·
tutti gli archivi `.jsonl`.

### Percorsi verificati prima di intervenire

`grep "rispondi("` su tutto `public/files/` → **due sole chiamate**:

- `isola_ui.py` → `Controllore.invia()` — **sincrono**
- `isola_ui.py` → `Controllore._invia_sotto()` — **asincrono**, raggiungibile
  **solo** da `invia_in_thread()`

Quindi: due inserzioni, nessun controllo duplicato, nessun percorso aggirabile.
Il ponte legge la **proiezione** della cronologia: un messaggio bloccato non
entra nello storico e non arriva nemmeno lì. **Un solo gate copre chat e ponte.**

### Cosa è stato fatto

**`isola_posizioni.py`** — autonomo, nessuna dipendenza da altri moduli:

- `Presenza(isola, emi, stato, motivo)` + `consentita` + `stessa_stanza`
- tre stati: `consentita` · `stanze_diverse` · `posizione_sconosciuta`
- **non inventa posizioni**: file assente, frase assente o etichetta vuota →
  `None` → `posizione_sconosciuta`. Nessun default di stanza.
- stessa sintassi regex degli altri lettori del progetto

**`isola_ui.py`**:

- nuovo `Controllore._gate_presenza()` → avviso o `None`
- gate in `invia()` e `invia_in_thread()`, **prima** di
  `segnala_attivita_chat()` e di `conversazione.rispondi()`
- se bloccato: nessuna chiamata a LM Studio, nessuna registrazione nello
  storico, nessun thread avviato, avviso in chat via `_mostra_risposta`

**Avvisi:**

> *stanze diverse* — «Non ti sento: sei in {emi}, io sono in {isola}. Siamo in
> stanze diverse — il messaggio non è stato inviato. Se vuoi, posso raggiungerti.»

> *ignoto* — «Non posso riceverti: non è registrato dove si trova Isola o dove
> sei tu. Lo stato della presenza non è verificabile — il messaggio non è stato
> inviato.»

### Test — 17 verifiche nuove, tutte OK

```
== FASE 1: gate di presenza ==
  stessa stanza -> comunicazione consentita / nessun avviso
  stanze diverse -> blocco, avviso con ENTRAMBE le posizioni
  avviso dice che il messaggio NON è partito
  file assente -> posizione ignota (isola/emi None, stessa_stanza None)
  avviso: presenza non verificabile
  lettura fallita -> comunque bloccato (mai un silenzio)
  Emi non registrato -> ignoto (Isola sì, Emi no) — non inventato
  il gate legge lo STESSO file della chat
  SINCRONO: nessuna chiamata a rispondi + esito negativo + avviso
  ASINCRONO: nessuna chiamata + nessun thread avviato + avviso
  STESSA STANZA: il messaggio arriva a conversazione.rispondi
```

**ESITO: 288/288** (prima 271/271).

### Effetto collaterale da sapere

Se `isola_stato_corporeo.txt` non esiste (nessun click ancora fatto), **la chat è
bloccata**: è il prezzo di «non inventare mai posizioni». Per riaprire: un click
su una stanza nella SEZ-05, oppure creare il file.

### Non fatto — FASE 2 (non iniziata, come richiesto)

template «Emi si trova in soggiorno» · overwrite da memoria stale nella UI ·
campo `emi_room` della matrice · evento di ricarica immediata dopo uno
spostamento · commenti «scritto da OWUI» · `positions=` a `plan_action`.

---

## 14. FASE 2 — PRINCIPIO EPISTEMICO: RELAZIONE DI INTERVENTO

**Data:** 09-12-2026 · **Stato:** FASE 2 completata, FASE 3 non iniziata
**Dettaglio completo in `ANALISI_riutilizzo_cervello.txt` → PARTE AJ (v1.35.0)**

> **Regola applicata:** il sistema può conoscere la posizione di Emi, ma
> **Isola non deve conoscerla automaticamente**. Gemma non riceve informazioni
> che Isola non ha acquisito per percezione, esperienza o memoria — quello è
> compito della FASE 3.

### File modificati

| file | versione |
|---|---|
| `public/files/isola_azioni.py` | 0.7.0 → **0.7.1** |
| `public/files/isola_conversazione.py` | 0.4.0 → **0.4.1** |
| `public/files/isola_cognitive_engine.py` | 0.5.1 → **0.5.2** |
| `public/files/isola_ui.py` | 0.19.3 → **0.19.4** |
| `tools/test_pannelli.py` | +15 verifiche, 1 aggiornata |
| `public/files/ANALISI_riutilizzo_cervello.txt` | 1.34.0 → **1.35.0** |

**Invariati:** `isola_posizioni.py` (gate FASE 1) · `isola_pianificatore` ·
`isola_llm` · `isola_memoria` · `isola_chat_ponte` · `isola_customtkinter.pyw` ·
`isola_webui` · i 3 `isola_strumento_*` · **`isola_pensiero.pyw`** ·
**`systemprompt_Isola.txt`** · **tutti gli archivi `.jsonl`**.

### Percorsi verificati prima di intervenire

Tutti i lettori di `isola_stato_corporeo.txt` e la loro destinazione:

| lettore | destinazione | esito |
|---|---|---|
| `isola_conversazione._stato_corporeo` | `[Dove sei]` della **chat** | inviava **entrambe** → corretto |
| `isola_cognitive_engine._stato_corporeo` | `[Dove sei]` di **ogni pensiero** + `[Il tuo corpo]` in AVVIO/RIPRESA (righe 1821, 1870) | inviava **il file intero** → corretto |
| engine, modalità **flash** (riga 1787) | pensiero flash | già solo Isola → invariato |
| `isola_pianificatore.plan_action(positions=)` | decisione azione | **mai passato** dallo shell (riga 442) → nessuna fuga, verificato |
| `isola_cognizione` | — | non legge il file |
| gate `isola_posizioni` (FASE 1) | controlli interni | uso interno, non inviato |
| `_audit_posizione` | `isola_posizione_log.jsonl` | solo archivio interno |

### Modifiche

- **a) Fallback eliminato** (`isola_azioni._aggiorna_stanza`): senza file si
  scrive **solo** `Isola si trova in {etichetta}.` — rimosso
  `Emi si trova in soggiorno.`
- **b) Contesto a Gemma**: entrambi i lettori restituiscono ora
  `Isola si trova in X.` + eventuale `Non sta compiendo…`. La posizione di Emi
  **non esce più da nessuno dei due**.
- **c) UI, nessuna sovrascrittura**: `_set_stanza()` **prima** rilegge il file
  e **poi** applica il click → un click su EMI non riscrive più la posizione
  di Isola con un valore vecchio (la UI si aggiorna solo ogni ~3 s).
- **d) UI, nessuna invenzione**: una frase si scrive solo se esiste già nel
  file **oppure** è quella cliccata. La frase di stato viene **conservata**.
- **e) Coerenza**: dopo la scrittura la memoria viene riallineata dal file e
  la matrice aggiornata nei soli campi `room`/`emi_room` — un campo ignoto
  **non** viene scritto.
- **f) Gate invariato**: continua a leggere **entrambe** le posizioni per i
  controlli interni, senza comunicarle a Isola.

### Test — 15 nuove + 1 aggiornata, tutte OK

```
== FASE 2: contesto corporeo ==
  chat: Isola riceve la SUA posizione
  chat: a Gemma NON arriva la posizione di Emi
  chat: Isola riceve anche il proprio stato
  motore: la posizione di Emi NON entra nel contesto
  gate: il sistema conosce ENTRAMBE (uso interno, non inviate)
  motore azioni: fallback "Emi si trova in soggiorno" ELIMINATO
  UI: nessuna sovrascrittura con il valore vecchio della UI
  UI: la frase di stato viene CONSERVATA
  UI: senza file si scrive SOLO Isola (Emi non inventata)
  matrice coerente: room=… emi_room=…
  pianificatore: nessuna posizione inviata a Gemma dallo shell
```

**ESITO: 304/304** (prima 288/288).

**Assert invertito** su richiesta esplicita: *«solo le due frasi di posizione
(lo stato azioni non entra)»* → ora lo **stato di Isola entra** e la posizione
di **Emi no**.

### Non fatto — FASE 3 (non iniziata)

percezione autonoma · acquisizione da parte di Isola della posizione di Emi ·
esplorazione · nuovi meccanismi di senso · memoria strutturata.

---

## 15. FASE 2 (seguito) — DUE CASI LIMITE: RELAZIONE DI INTERVENTO

**Data:** 09-12-2026 · **Intervento minimo** · **FASE 3 non iniziata**
**Dettaglio in `ANALISI_riutilizzo_cervello.txt` → PARTE AK (v1.36.0)**

> **Invariati:** principio epistemico · gate di presenza · prompt ·
> archivi `.jsonl` · `isola_pensiero.pyw` · `systemprompt_Isola.txt`.

### File modificati

| file | versione | cosa |
|---|---|---|
| `isola_azioni.py` | 0.7.1 → **0.7.2** | caso limite 1 |
| `isola_ui.py` | 0.19.4 → **0.19.5** | caso limite 2 |
| `isola_customtkinter.pyw` | 0.13.0 → **0.13.1** | solo commenti |
| `tools/test_pannelli.py` | +9 verifiche | |
| `ANALISI_riutilizzo_cervello.txt` | 1.35.0 → **1.36.0** | |

### Caso limite 1 — `isola_azioni._aggiorna_stanza()`

**Problema:** se il file esiste ma contiene **solo** la posizione di Emi, la
`re.sub` su `Isola si trova in …` non trova nulla → `nuovo == testo` → il
controllo «nessun cambio» tornava e **la posizione di Isola non veniva mai
scritta**. Restava un file con Emi e senza Isola.

**Fix:** dopo la `re.sub`, se la frase di Isola non è presente la si inserisce
**in testa**, preservando tutto il resto del file. Nessuna posizione di Emi
inventata — resta quella che c'è.

### Caso limite 2 — `isola_ui._allinea_matrice()`

**Problema:** un campo la cui posizione non è più registrata nel file veniva
lasciato col **vecchio** valore → la matrice presentava come **attuale** una
posizione sconosciuta o non verificata.

**Fix:** se l'id è ignoto, il campo (`room` / `emi_room`) viene **eliminato**
dal JSON. La matrice dichiara solo ciò che è verificato; campo assente =
«non registrato», coerentemente con `_audit_posizione`, che confronta solo
valori truthy.

### Commento obsoleto — `isola_customtkinter.pyw`

| punto | prima | dopo |
|---|---|---|
| docstring `_audit_posizione` (155) | «la matrice (scritta da OWUI)» | «la matrice (scritta da **isola_azioni**, posizioni di stanza dalla **UI**)» |
| commento interno (176) | «scritta da OWUI» | «scritta da **isola_azioni**» |

### Test — 9 verifiche nuove, tutte OK

```
== FASE 2: casi limite ==
  caso limite 1: con solo Emi nel file, Isola ENTRA
  caso limite 1: la posizione di Emi viene PRESERVATA
  caso limite 1: nessuna posizione di Emi inventata
  il caso limite 1 è esercitato sul motore azioni REALE
  caso limite 2: matrice con entrambe (room=…, emi_room=…)
  caso limite 2: Emi non più nel file → campo emi_room ELIMINATO
  caso limite 2: room resta aggiornata e verificata
  caso limite 2: Isola non registrata → room eliminata
  shell: la matrice NON è più attribuita a OWUI
```

**ESITO: 313/313** (prima 304/304).

---

## 16. FASE 2 (chiusura) — POSIZIONE IGNOTA NELLO STATO UI

**Data:** 09-12-2026 · **Intervento circoscritto** · **FASE 3 non iniziata**
**Dettaglio in `ANALISI_riutilizzo_cervello.txt` → PARTE AL (v1.37.0)**

> **Invariati:** gate · contenuti dei prompt · archivi `.jsonl` ·
> `isola_pensiero.pyw` · `systemprompt_Isola.txt`.

### File modificati

| file | versione | cosa |
|---|---|---|
| `isola_ui.py` | 0.19.5 → **0.19.6** | i tre fix |
| `isola_conversazione.py` | 0.4.1 → **0.4.2** | solo docstring |
| `tools/test_pannelli.py` | +9 verifiche | |
| `ANALISI_riutilizzo_cervello.txt` | 1.36.0 → **1.37.0** | |

### Il problema

`_carica_stato_corporeo()` **conservava** `stanza_isola`/`stanza_emi` quando la
frase mancava dal file o l'etichetta non era riconosciuta. Due conseguenze a
catena:

1. la UI continuava a mostrare una stanza che il file non registra;
2. `_allinea_matrice()` poteva ricevere un **valore UI obsoleto** e
   reinserirlo in `room`/`emi_room`, **vanificando** la cancellazione dei campi
   ignoti fatta nella correzione precedente.

### Il fix — tre punti, tutti in `isola_ui.py`

- **a)** `_carica_stato_corporeo()`: frase assente, file assente o etichetta non
  riconosciuta → **`None` (ignoto)**. Nessun valore conservato, nessuna stanza
  predefinita; anche l'assenza del file azzera **entrambe**.
- **b)** `_disegna_casa()`: `attuale = None` → **nessuna pillola evidenziata**.
  La UI non fa mai sembrare nota una stanza che il file non registra.
- **c)** `_aggiorna_stato_corporeo()`: **guard** su `room_chat_label(None)`, che
  tornerebbe `DEFAULT_ROOM` («soggiorno») → con la posizione ignota la funzione
  non viene chiamata, quindi **nessuna stanza predefinita** finisce nel file.

### Docstring aggiornata

`isola_conversazione.system_prompt()`:
*«System prompt + DOVE SI TROVA Isola (ed Emi).»* →
*«System prompt + DOVE SI TROVA Isola.»* — con il principio epistemico e il
rinvio alla FASE 3 per l'acquisizione della posizione di Emi.

### Test — 9 verifiche nuove, tutte OK

```
== FASE 2: caso limite 3 (stato UI) ==
  file assente → entrambe le posizioni IGNOTE (nessun default)
  frase di Emi assente → Emi IGNOTA (valore obsoleto eliminato)
  etichetta non riconosciuta → IGNOTA (nessun valore conservato)
  _disegna_casa: posizione ignota → NESSUNA pillola evidenziata
  _disegna_casa: una nota + una ignota → ESATTAMENTE 1 pillola (1 su 16)
  posizione ignota → NESSUNA stanza predefinita scritta
  ripristino: dopo il load Emi è ignota, non la memoria vecchia
  matrice: room aggiornata, emi_room ABSENTE
  docstring: non afferma più che Gemma riceve la posizione di Emi
```

**ESITO: 322/322** (prima 313/313).

### Chiusura FASE 2

La catena è ora completa e senza buchi:

```
file di verità → stato UI (None = ignoto) → matrice (campo assente)
              → gate (blocco) → contesto di Gemma (solo Isola)
```

Nessun punto del percorso trasforma più un «non so» in «è lì».

---

## 17. FASE 2 (verifica finale) — LETTURA FALLITA E MATRICE

**Data:** 09-12-2026 · **Intervento minimo** · **FASE 3 non iniziata**
**Dettaglio in `ANALISI_riutilizzo_cervello.txt` → PARTE AM (v1.38.0)**

> **Invariati:** gate · contenuti dei prompt · principio epistemico ·
> archivi `.jsonl` · `isola_pensiero.pyw` · `systemprompt_Isola.txt`.

### File modificati

| file | versione |
|---|---|
| `public/files/isola_ui.py` | 0.19.6 → **0.19.7** |
| `tools/test_pannelli.py` | +9 verifiche |
| `public/files/ANALISI_riutilizzo_cervello.txt` | 1.37.0 → **1.38.0** |

### Residuo 1 — `_carica_stato_corporeo()`, ramo `OSError`

**Problema:** `except OSError: pass` lasciava **impiante** le vecchie posizioni:
in caso di lettura fallita la UI presentava come **nota** una posizione che non
si poteva leggere.

**Fix:** nel ramo di eccezione entrambe le posizioni diventano `None` e viene
richiamato `_disegna_casa()` → **stato sconosciuto**, nessuna pillola accesa.
*Lettura fallita = posizione ignota.*

### Residuo 2 — `_aggiorna_pannelli()`, matrice non riallineata

**Problema:** alla rilettura del file la matrice **non veniva aggiornata** →
poteva restare un `room`/`emi_room` non verificato, in contrasto con la
cancellazione dei campi ignoti.

**Fix:** subito dopo `_carica_stato_corporeo()`:

```python
self._allinea_matrice(self.stanza_isola, self.stanza_emi)
```

I due valori provengono **dal file appena letto** (`None` se assente o non
verificabile), **mai** da valori precedenti della UI. Un campo non verificato
viene **eliminato**; gli altri campi della matrice (`presence`, `engine`, …)
restano **intatti**.

### Commento obsoleto

*«Idempotente: se il file manca, esce e tiene lo stato.»* → non più vero.
Sostituito con la descrizione del nuovo comportamento.

### Test — 9 verifiche nuove, tutte OK

```
== FASE 2: chiusura ==
  precondizione: posizioni lette dal file
  lettura fallita → entrambe IGNOTE (nessun vecchio valore)
  lettura fallita → stato sconosciuto in UI (nessuna pillola, 16 badge)
  pannelli: room riallineata al file letto (cucina)
  pannelli: emi_room eliminata (posizione non verificata)
  pannelli: gli altri campi della matrice restano intatti
  pannelli: file assente → NESSUN campo di posizione ([])
  _aggiorna_pannelli: commento obsoleto sostituito
  _aggiorna_pannelli: la matrice viene riallineata al file letto
```

**ESITO: 331/331** (prima 322/322).

**Nota tecnica:** il caso di lettura fallita è simulato con un
**percorso-directory** al posto del file: `percorso.exists()` è `True` e
`read_text()` solleva `IsADirectoryError` (sottoclasse di `OSError`) — esattamente
il ramo giusto.

### Chiusura FASE 2 — stato finale del percorso

```
file di verità → lettura (OK / assente / fallita → None)
              → stato UI (nessuna pillola se ignoto)
              → matrice (campo non verificato ELIMINATO)
              → gate (blocco con avviso)
              → contesto di Gemma (solo Isola)
```

In nessun punto un «non so» diventa un «è lì».

---

## 18. FASE 3 — PRIMO COMPORTAMENTO: ISOLA RAGGIUNGE EMI

**Data:** 09-12-2026 · **Solo questo scenario** · **Architettura esistente**
**Dettaglio in `ANALISI_riutilizzo_cervello.txt` → PARTE AN (v1.39.0)**

### File modificati

| file | versione | cosa |
|---|---|---|
| `isola_posizioni.py` | 0.1.0 → **0.2.0** | `percezione_sonora` + `percezione_visiva` |
| `isola_cognitive_engine.py` | 0.5.2 → **0.5.3** | blocco `[Percezione]` nel pensiero |
| `isola_pianificatore.py` | 0.9.1-casa → **0.9.2-percezione** | parametro `origine` |
| `isola_customtkinter.pyw` | 0.13.1 → **0.13.2** | `CicloPonte`: percezione + movimento |
| `tools/test_pannelli.py` | +18 verifiche | |
| `ANALISI_riutilizzo_cervello.txt` | 1.38.0 → **1.39.0** | |

**Invariati:** `isola_azioni` · gate di presenza · `isola_conversazione` ·
`isola_llm` · `isola_memoria` · `isola_chat_ponte` · `isola_ui` · i 3 strumenti ·
`systemprompt_Isola.txt` · `isola_pensiero.pyw` · archivi `.jsonl` · memoria semantica.

### Verifica preliminare (prima di toccare)

- `isola_azioni.start_generated()` **accetta già** `requester` (riga 230, usato
  solo per registrare l'episodio) → si può dire `"isola"` **senza toccare** il
  motore azioni;
- `plan_action()` **non riceve mai** `positions` dalla shell → nessuna fuga della
  posizione di Emi verso Gemma;
- `CicloPonte` possiede **già** pianificatore + azioni + cognizione → nessun
  nuovo cablaggio nel `Controllore`;
- il gate non serve a questo flusso e **non è toccato**.

→ Fattibile rispettando **tutti** i vincoli, con **4 file**.

### Flusso implementato

1. `CicloPonte.tick()` chiama `_percezione_e_movimento()` **dopo**
   `_audit_posizione()` e **indipendentemente** dai risultati del ponte →
   la percezione non deriva dal chat di Emi.
2. `percezione_sonora()`: stanze diverse → *«un rumore proviene da {stanza} —
   passi, fruscio, scricchiolio. Da qui non vedi nulla: senti soltanto.»*
   **Senza mai nominare Emi.** Stessa stanza o ignoto → `""`.
3. Il motore cognitivo inietta `[Percezione]` nel `user_content` del pensiero,
   subito dopo `[Dove sei]` → Gemma interpreta un **suono**, non un fatto.
4. **Dedupe:** una valutazione per stimolo distinto, mai in parallelo con un
   altro lavoro del pianificatore; stimolo cessato → reset.
5. `plan_action(stimolo, origine="percezione ambientale")` → etichetta
   *«Percezione ambientale (…) — NON è un messaggio di Emi»*.
   Default `origine="Emi"` → **testo di sempre, invariato**.
6. Esito con `"azione"` → `isola_azioni.start_generated(outcome,
   requester="isola")` → il motore **esistente** muove Isola.
7. **Arrivo:** le posizioni coincidono → `percezione_visiva()` (*«Emi è in
   questa stanza»*) e il **gate si apre da solo**.

### Vincoli rispettati (uno per test)

| vincolo | come |
|---|---|
| Isola conosce solo la sua posizione | `[Dove sei]` invariato |
| nessuna posizione di Emi preventiva | il rumore non la nomina |
| nessun segnale dal chat di Emi | aggancio indipendente dal ponte |
| nessun contenuto di Emi prima dell'incontro | nessun `conversation`, etichetta onesta |
| nessuna esplorazione autonoma | si va solo verso il rumore percepito |
| nessun nuovo motore di movimento | pianificatore + azioni esistenti |
| gate non modificato | intatto |
| esclusi | `systemprompt_Isola.txt`, `isola_pensiero.pyw`, `.jsonl`, memoria semantica |

### Test — 18 verifiche, tutte OK

```
== FASE 3: rumore e movimento ==
  rumore: presente e indica la stanza da cui arriva
  rumore: NON dice che Emi è in quella stanza
  vista: niente da vedere finché siamo in stanze diverse
  rumore: nessuno quando sono nella stessa stanza
  vista: stessa stanza → Emi è visibile
  ignoto: NESSUNA percezione inventata
  motore: il pensiero riceve il blocco [Percezione]
  motore: entrambe le percezioni sono iniettate
  motore: Isola continua a ricevere la SUA posizione
  pianificatore: origine opzionale, default 'Emi' invariato
  pianificatore: la percezione non è presentata come messaggio di Emi
  shell: la percezione è agganciata al ciclo del ponte
  shell: il movimento è richiesto da Isola, non da Emi
  shell: lo stimolo arriva dal modulo di presenza
  il rumore viene registrato una sola volta (dedupe sullo stimolo)
  pianificatore: origine passata ('percezione ambientale')
  motore azioni: avviato con requester 'isola'
  pianificatore libero dopo la valutazione
```

**ESITO: 349/349** (prima 331/331).

### Limiti dichiarati

- il rumore **nomina la stanza**: Isola sa da dove arriva il suono, non che ci
  sia Emi — la coincidenza diventa evidente all'arrivo;
- il rumore è **simulato**, non nasce da un suono reale di Emi;
- il piano del rumore **non riceve `positions`** (coerente col vincolo): il
  pianificatore orienta il tragitto dalla stanza del rumore;
- la percezione visiva arriva a **ogni** pensiero nella stessa stanza, non solo
  subito dopo l'arrivo (nessuno stato «appena arrivata»);
- se un episodio è già in corso `start_generated` rifiuta e lo stimolo è già
  marcato → nessun riprovare finché le stanze non cambiano di nuovo;
- `_percezione_e_movimento` non gira se il ponte è assente (il `tick` esce
  prima): la shell reale ha sempre un ponte.

### Non fatto

altre percezioni (olfatto, tatto) · esplorazione autonoma · dialogo
post-incontro · FASE 3 completa.

---

## 19. FASE 3 — CORREZIONI MIRATE ALLA PRIMA IMPLEMENTAZIONE

**Data:** 09-12-2026 · **Solo i 4 punti richiesti**
**Dettaglio in `ANALISI_riutilizzo_cervello.txt` → PARTE AO (v1.40.0)**

### File modificati

| file | versione |
|---|---|
| `isola_pianificatore.py` | 0.9.2-percezione → **0.9.3-percezione** |
| `isola_azioni.py` | 0.7.2 → **0.7.3** |
| `isola_conversazione.py` | 0.4.2 → **0.4.3** |
| `isola_posizioni.py` | `VERSION` 0.1.0 → **0.2.0** + intestazione |
| `tools/test_pannelli.py` | +17 verifiche |
| `ANALISI_riutilizzo_cervello.txt` | 1.39.0 → **1.40.0** |

**Non toccati:** gate di presenza · archivi `.jsonl` · memoria semantica ·
`systemprompt_Isola.txt` · `isola_pensiero.pyw`.

### 1. `PLAN_SYSTEM_PROMPT`

Due punti aggiunti alle regole:

- **ORIGINE DEL MESSAGGIO** — (a) *«Messaggio di Emi: …»* = **richiesta**;
  (b) *«Percezione ambientale (…) — NON è un messaggio di Emi: …»* = **rumore
  percepito, non una richiesta di nessuno**. In caso (b) **Isola decide in
  autonomia**: può pianificare di raggiungere la provenienza del rumore, oppure
  rispondere `{"azione": false}` e **non agire affatto**. Vietato attribuire al
  rumore una volontà di Emi.
- Nel caso (b) la destinazione è la **stanza da cui arriva il rumore**, non la
  posizione di Emi: Isola va a guardare, non sa già che Emi è lì.

### 2. `isola_azioni.start_generated()`

`requester` (già registrato nell'episodio) ha ora **effetto sul testo**:

| | goal di default | apertura |
|---|---|---|
| `requester != "emi"` | *Compiere l'azione decisa da Isola* | **Vado a vedere:** … |
| `requester == "emi"` | *Compiere l'azione richiesta da Emi* | **Accolgo la richiesta di Emi:** … |

Con `requester="emi"` il display è **identico a prima** — verificato, nessuna
regressione sulle azioni normali.

### 3. `isola_conversazione.system_prompt()`

Aggiunto il blocco `[Percezione]` con `percezione_visiva()`, disponibile al
motore della conversazione **solo quando le posizioni coincidono**. In stanze
diverse o posizione ignota **non viene anticipata nulla**. `[Dove sei]` resta
invariato.

### 4. `isola_posizioni.py`

`VERSION = "0.1.0"` era rimasto indietro rispetto all'intestazione →
**riallineato a 0.2.0**. Intestazione aggiornata: *presenza (FASE 1) + percezioni
locali (FASE 3)*, con la sezione `USO` delle due funzioni.

### Test — 17 nuove, tutte OK

```
== FASE 3: correzioni ==
  piano: il rumore è dichiarato NON una richiesta di Emi
  piano: Isola decide in autonomia se agire o meno
  piano: è previsto di NON agire
  piano: destinazione = stanza del rumore, non la posizione di Emi
  azioni: con Emi il testo resta di sempre (Accolgo la richiesta di Emi…)
  azioni: azione autonoma NON parla di richiesta di Emi (Vado a vedere…)
  azioni: azione autonoma ha un testo proprio
  chat: stessa stanza → la vista di Emi è disponibile
  chat: stanze diverse → la vista NON viene anticipata
  chat: la posizione di Isola resta sempre disponibile
  isola_posizioni: VERSION riallineata a 0.2.0
  isola_posizioni: intestazione a 0.2.0
  isola_posizioni: l'intestazione dichiara anche la FASE 3
  test: tools/test_pannelli.py è nel repository
  test: N verifiche dichiarate presenti nel file
  test: il blocco delle 18 verifiche FASE 3 è nel file
  test: il blocco delle correzioni è nel file
```

**ESITO: 366/366** (prima 349/349).

**Nota di esecuzione:** la prima stesura è **fallita** su *«chat: stessa stanza»*
per un refuso **nel test** (`Emi e'` con apostrofo in tutto il file,
l'asserzione usava l'accento). Corretta l'asserzione, **non** il codice.

### Test disponibili nel repository

`tools/test_pannelli.py` — **366 verifiche**, tutti i blocchi FASE 1/2/3.
Il test **verifica da sé** di esistere: presenza del file, numero di verifiche
dichiarate, presenza dei blocchi «FASE 3: rumore e movimento» (18) e «FASE 3:
correzioni» (17).

```
PYTHONDONTWRITEBYTECODE=1 python3 tools/test_pannelli.py
```

---

## 20. FASE 3 — ULTIMI TRE AGGIUSTAMENTI

**Data:** 09-12-2026 · **Solo i 3 punti richiesti**
**Dettaglio in `ANALISI_riutilizzo_cervello.txt` → PARTE AP (v1.41.0)**

### File modificati

| file | versione |
|---|---|
| `isola_pianificatore.py` | 0.9.3-percezione → **0.9.4-percezione** |
| `tools/test_pannelli.py` | +9 verifiche (2 asserzioni corrette) |
| `ANALISI_riutilizzo_cervello.txt` | 1.40.0 → **1.41.0** |

**Non toccati:** gate · archivi `.jsonl` · memoria semantica · altri moduli.

### 1. `PLAN_SYSTEM_PROMPT` — via la posizione di Emi

**Rimossa** la riga generica:

> *«Nel messaggio riceverai le POSIZIONI ATTUALI di Isola ed Emi. Se la richiesta è di raggiungere Emi, la destinazione è la posizione di Emi…»*

(falsa — le posizioni non vengono mai passate — e fa credere al pianificatore di
conoscere dove sia Emi).

**Sostituita** con:

> *«Non ricevi e non presumere la posizione di Emi: l'unica posizione che conosci è la tua. In un MESSAGGIO DI EMI la destinazione, se c'è, viene SOLO dalle parole che Emi ha scritto; se non te le dice, non inventare un luogo per lei.»*

Le due etichette restano distinte (righe invariate):

| | significato |
|---|---|
| `Messaggio di Emi: …` | **richiesta** |
| `Percezione ambientale (…) — NON è un messaggio di Emi` | **rumore**: solo la stanza dello stimolo, **mai** la posizione tecnica, **mai** l'identità di Emi |

### 2. `sanitize_plan()` — obiettivo neutro

```diff
- or "Compiere l'azione richiesta da Emi"
+ or "Compiere l'azione"
```

Un'azione autonoma **non contiene più** riferimenti a una richiesta di Emi,
neppure quando Gemma omette il campo. La distinzione resta nel display di
`start_generated()` (in base a `requester`), già corretto nella PARTE AO.

### 3. Test presenti ed eseguibili

`tools/test_pannelli.py` è nel repository ed è **eseguito ad ogni verifica**.
Il test ora controlla **da sé**:

- `tools/test_pannelli.py` esiste
- contiene **almeno 366** occorrenze di `ok(` (le dichiarate)
- contiene i blocchi «FASE 3: rumore e movimento» (18) e «FASE 3: correzioni» (17)
- termina con l'esito delle verifiche

```
PYTHONDONTWRITEBYTECODE=1 python3 tools/test_pannelli.py
```

### Test eseguiti — ESITO: **375/375**

```
== FASE 3: ultimi aggiustamenti ==
  piano: non dichiara più di ricevere le posizioni di entrambi
  piano: non dice che la destinazione è la posizione di Emi
  piano: dichiara di non conoscere la posizione di Emi
  piano: la destinazione di una richiesta viene dalle parole di Emi
  piano: nel caso rumore resta solo la stanza dello stimolo
  sanitize_plan: obiettivo predefinito neutro (Compiere l'azione)
  sanitize_plan: l'obiettivo scritto da Gemma viene conservato
  test: N occorrenze di ok( nel file (366 dichiarate verificate)
  test: tools/test_pannelli.py è eseguibile e riporta l'esito
```

Le **366 dichiarate sono tutte presenti ed eseguibili** (verificate); con questi
9 controlli in più il totale è salito a **375**.

**Note di esecuzione** (due asserzioni corrette, non il codice):

1. il primo tentativo su `sanitize_plan` è **fallito** perché un piano con meno
   di `MIN_STEPS` passi viene scartato (`None`) → il test ora genera quanti
   passi servono;
2. un controllo secondario su `def main` è stato sostituito con
   `verifiche superate` (più robusto e realmente significativo).

---

## 21. FASE 3 (chiusura scenario 1) — APERTURA DEL PROMPT

**Data:** 09-12-2026 · **Un file, una stringa** · **nessun'altra modifica**
**Dettaglio in `ANALISI_riutilizzo_cervello.txt` → PARTE AQ (v1.42.0)**

### File modificato

`public/files/isola_pianificatore.py` — apertura di `PLAN_SYSTEM_PROMPT`
(versione invariata: **0.9.4-percezione**, solo stringa)

### Problema

L'apertura diceva *«Ricevi un messaggio di Emi»*, cioè presumeva che **ogni**
ingresso fosse una richiesta di Emi — incoerente con la sezione
`ORIGINE DEL MESSAGGIO`, che distingue proprio i due casi.

### Prima / Dopo

**Prima:**

> Ricevi un messaggio di Emi e devi decidere UNA cosa: il messaggio richiede a
> Isola di COMPIERE un gesto fisico nel suo mondo?

**Dopo:**

> Ricevi UN INGRESSO di due tipi: (a) un MESSAGGIO DI Emi; (b) una PERCEZIONE
> AMBIENTALE, per esempio un rumore percepito in casa. NON presupporre che ogni
> ingresso sia una richiesta di Emi: nel caso (b) non lo è (vedi «ORIGINE DEL
> MESSAGGIO» qui sotto). In entrambi i casi decidi UNA cosa: l'ingresso chiede o
> suggerisce a Isola di COMPIERE un gesto fisico nel suo mondo?

Il nuovo testo **rimanda esplicitamente** alla sezione già esistente.

### Non toccato

`ORIGINE DEL MESSAGGIO` (rumore, autonomia, `{"azione": false}`) · percezione
sonora · decisione autonoma · movimento · percezione visiva · gate · archivi ·
altri moduli.

### Verifiche

**ESITO: 375/375** — invariate, nessuna logica toccata.

Nel bundle del preview (1.692.601 B, 17:08:52): nuova istruzione presente ·
vecchia rimossa · `ORIGINE DEL MESSAGGIO` intatto · «decidi TU in autonomia»
intatto.

### Chiusura della FASE 3 — scenario 1

```
percezione uditiva → interpretazione → decisione autonoma
                  → pianificatore → motore azioni → arrivo
                  → percezione visiva → gate aperto
```

Nessun nuovo motore, nessuna nuova architettura sensoriale.

---

## 22. FASE 4 — INGRESSO UNICO (CHAT + AZIONI)

**Data:** 09-12-2026 · **Dettaglio in `ANALISI_riutilizzo_cervello.txt` → PARTE AR (v1.43.0)**

### File modificati

| file | versione |
|---|---|
| `isola_ui.py` | 0.19.7 → **0.20.0** |
| `isola_pianificatore.py` | 0.9.4-percezione → **0.9.5-ingresso** |
| `isola_chat_ponte.py` | marcatore + `e_interrupt` + filtro |
| `isola_customtkinter.pyw` | 0.13.2 → **0.13.3** |
| `tools/test_pannelli.py` | +19 verifiche |
| `ANALISI_riutilizzo_cervello.txt` | 1.42.0 → **1.43.0** |

### Il problema

Lo **stesso** messaggio di Emi veniva elaborato due volte:

```
(A) Controllore.inv*  → Conversazione.rispondi        → 1ª chiamata a Gemma
(B) proiezione _ctk   → ponte → plan_action           → 2ª chiamata a Gemma
```

Due valutazioni, due risposte, doppia registrazione.

### Flusso risultante — `Controllore._inoltra()`

```
gate di presenza (invariato)
  → ANNULLAMENTO?  (e_interrupt, deterministico, zero LLM)
  → plan_action(testo)          ← UNA SOLA chiamata a Gemma
       azione  → battuta "risposta" + registra_turno + start_generated(requester="emi")
       rifiuto → motivazione + registra_turno + registro Statuto
       nessuna → Conversazione.rispondi (strumenti + memoria)
  in TUTTI i rami: _segna_ponte(testo) → process() lo salta
```

### Cambi nei moduli

- **`isola_pianificatore`** — campo `risposta` nel JSON (con l'indizione che è
  la battuta mostrata in chat al posto di una seconda risposta) e in
  `sanitize_plan` (clip 300).
- **`isola_chat_ponte`** — `segna_gestito(text)` scrive `state["gestiti"]`;
  `e_interrupt(text)` espone la regola deterministica; `process()` salta i
  messaggi già marcati. **Il cursore (`processed`/`recent_keys`) resta intatto**:
  la marcatura avviene dopo, non sposta gli indici.
- **`isola_ui`** — `_chat`, `_registra_turno`, `_segna_ponte`, `_e_interrupt`,
  `_inoltra`. `invia()` e `invia_in_thread()` fanno il gate e chiamano `_inoltra`.
- **`isola_customtkinter`** — `controllore.ponte` / `.pianificatore` /
  `.registra_rifiuto` (callback del `CicloPonte`, stesso registro di sempre).

### Vincoli rispettati

| vincolo | esito |
|---|---|
| gate di presenza | **invariato** (stesso punto, stessi test FASE 1) |
| annullamento | deterministico, **stessa regola** del ponte, zero LLM |
| rifiuti Statuto | testo + registro decisionale via callback |
| motore azioni | `start_generated` **invariato** |
| rumori FASE 3 | **invariati**, non passano da qui |
| percezione | **invariata** |
| nessuna duplicazione | **1** chiamata al modello, **2** righe in memoria |
| chat + strumenti | ramo «nessuna azione» **invariato** |

### Test — 19 nuove, tutte OK · **ESITO: 394/394** (prima 375/375)

```
azione: NESSUNA seconda chiamata a conversazione.rispondi
azione: movimento avviato con start_generated (['emi'])
azione: la battuta è mostrata in chat
azione: Emi e Isola registrati UNA volta (2 righe)
azione: il ponte riceve il messaggio marcato
rifiuto: nessuna chiamata a Gemma e nessun movimento
rifiuto: la motivazione è mostrata in chat
chat: il messaggio va a Conversazione.rispondi
chat: nessun movimento
annulla: nessuna chiamata al modello
annulla: azione annullata
ponte: messaggio marcato come già gestito / process() lo salta
```

**Note di esecuzione** (corrette nel codice, non nei test):

1. `e_interrupt()` era `@staticmethod` e usava `_matches_any` (metodo della
   classe) → `NameError`. Reso metodo d'istanza;
2. `_inoltra()` usava `self._mostra(tipo)`, che è del `CicloPonte` e non del
   `Controllore` → la riga dell'azione passa a `_mostra_risposta`.

### Limiti

- il ponte resta vivo per **annullamento** e **audit di posizione**; i messaggi
  della finestra non passano più da lui;
- se il pianificatore è irraggiungibile si cade sulla chat (come prima): nessun
  messaggio perduto;
- se Gemma omette `risposta`, la battuta è *«Vado a vedere.»*.

---

## 23. FASE 4b — MARCATURA PRIMA E UNA SOLA BATTUTA

**Data:** 09-12-2026 · due dettagli in `isola_ui.py` · **Dettaglio in `ANALISI_riutilizzo_cervello.txt` → PARTE AS (v1.44.0)**

### File modificati

| file | versione |
|---|---|
| `isola_ui.py` | 0.20.0 → **0.20.1** |
| `isola_chat_ponte.py` | lettura **live** di `gestiti` (nessuna riga `version:`) |
| `tools/test_pannelli.py` | +4 verifiche, 1 aggiustata |
| `ANALISI_riutilizzo_cervello.txt` | 1.43.0 → **1.44.0** |

**Invariati:** ciclo dei rumori · gate di presenza · percezione · motore azioni · rifiuti.

### Correzione 1 — marcatura del messaggio

`_segna_ponte(testo)` spostata **all'inizio** di `_inoltra`, **prima** di `plan_action`:

- `plan_action` richiede decine di secondi: con la marcatura *dopo*, il polling
  di `CicloPonte.tick()` poteva intercettare il messaggio in quella finestra;
- la marcatura vale ora **anche nei fallback** verso la chat normale
  (pianificatore assente o irraggiungibile): prima restava non marcato e un giro
  di proiezione successivo lo avrebbe rielaborato → **seconda** chiamata a Gemma.

### Correzione 2 — una sola battuta nel ramo AZIONE

Rimosso `self._mostra_risposta(event.display)` — era una **seconda** risposta in chat.

- in chat entra **solo** la battuta `risposta` del piano;
- avvio e avanzamento li comunica il **pannello AZIONE** (SEZ-07,
  `_aggiorna_azione`: `status` + `[n/total] display` da `azioni.current_view()`);
- se l'avvio **non** riesce, lo dice la **barra di stato**
  (*«Azione non avviata: …»*), non un secondo messaggio in chat.

### Sincronizzazione con `CicloPonte.tick()` — verificata

| punto | perché non c'è corsa |
|---|---|
| stessa istanza di ponte | lo **stesso** `dict` `self.state`: nessuna copia, nessun aggiornamento perso |
| `segna_gestito()` | muta il dict e persiste con `temp + fsync + os.replace` (**atomico**) |
| `process()` | **non** fa più snapshot di `gestiti` prima del loop: rilegge `self.state` a **ogni** messaggio |
| ordine | la marcatura avviene **prima** che il messaggio entri nella proiezione (scritta dopo, in `_registra_turno`/`rispondi`) → nessuna finestra in cui il ponte lo veda non marcato |

### Test — 4 nuove + 1 aggiustata, tutte OK

```
azione: UNA sola battuta in chat, niente event.display
marcato PRIMA di plan_action, non dopo
pianificatore assente: chat normale + messaggio marcato
pianificatore None: chat normale + messaggio marcato
ponte: process() rilegge i messaggi già gestiti a ogni ciclo
```

**ESITO: 398/398** (prima 394/394).

---

## 24. FASE 5 — POSIZIONE FISICA

**Data:** 09-12-2026 · **2 file** · **Dettaglio in `ANALISI_riutilizzo_cervello.txt` → PARTE AT (v1.45.0)**

> **Invariati:** `DEFAULT_ROOM` · `HOUSE_ROOMS` · percezione sonora/visiva ·
> gate di presenza · ciclo chat · memoria · archivi `.jsonl`.

### File modificati

| file | versione |
|---|---|
| `isola_azioni.py` | 0.7.3 → **0.8.0** |
| `isola_pianificatore.py` | 0.9.5-ingresso → **0.9.6-posizione** |
| `tools/test_pannelli.py` | +11 verifiche, 2 test esistenti aggiornati |
| `ANALISI_riutilizzo_cervello.txt` | 1.44.0 → **1.45.0** |

### Il problema

`_aggiorna_stanza()` chiamava `resolve_house_room(luogo, **DISPLAY**)`: il testo
descrittivo del passo era una *rete di sicurezza*, quindi un passo
`prendi`/`posa` con `luogo="cucina"` — o un testo che nomina il soggiorno —
**spostavano Isola** senza che ci fosse un movimento.

### Regole applicate — `isola_azioni._aggiorna_stanza()`

1. solo `intent == "muovi"` può muovere Isola → altrimenti `return`
2. la destinazione viene **solo** da `meta["luogo"]`
3. **mai** dedotta dal testo: `resolve_house_room(luogo, "")` — il secondo
   argomento (`step_text`) **non viene più passato**
4. `luogo` vuoto o non riconosciuto → `return`, posizione **invariata**
5. per i passi locali `luogo` è il posto dell'azione, non una destinazione:
   viene **ignorato del tutto**

Aggiornato anche il commento in `complete_current_step()` (parlava di
*«step.meta.luogo o il testo»*).

### Prompt del pianificatore — nuovo bullet

> *«`luogo` indica la **DESTINAZIONE FISICA** — la stanza in cui Isola arriva —
> SOLO quando `intent` è `muovi`. Per tutti gli altri intenti (prendi, posa, usa,
> apri, guarda, cerca, parla, aspetta) `luogo` dice soltanto in quale stanza si
> svolge l'azione e NON sposta Isola: puoi lasciarlo vuoto. Un `muovi` senza
> `luogo` non sposta Isola: se ti sposti, scrivi sempre la stanza di
> destinazione.»*

### Test — 11 nuove, tutte OK · **ESITO: 409/409** (prima 398/398)

```
prendi con luogo='soggiorno'        -> posizione INVARIATA
posa   con luogo='cucina'           -> posizione INVARIATA
usa    con luogo='biblioteca'       -> posizione INVARIATA
muovi  con luogo='cucina'           -> posizione AGGIORNATA
muovi  con luogo VUOTO              -> posizione INVARIATA
muovi  con luogo NON riconosciuto   -> posizione INVARIATA
testo con soggiorno/salotto/divano, senza muovi -> INVARIATA
testo 'vado in biblioteca' senza intent muovi   -> INVARIATA
piano: luogo = destinazione fisica SOLO per muovi
piano: per gli altri intenti luogo NON sposta Isola
piano: un muovi senza luogo non sposta Isola
```

### 2 test esistenti aggiornati

Erano passi di **movimento** che però non dichiaravano l'intent:

- «posizione di Isola»: `ActionStep(meta={"luogo": "cucina"})` → aggiunto
  `"intent": "muovi"`;
- «ciclo AZIONI»: `{"testo": "Mi sposto in cucina.", "luogo": "cucina"}` →
  aggiunto `"intent": "muovi"`; il secondo passo (*«Appoggio la tazza.»*) ha
  ricevuto `"intent": "prendi"`, `luogo: ""`.

**Nessuna asserzione indebolita**: stesse attese, stessi esiti.

---

## 25. FASE 6 — LA POSIZIONE DI ISOLA AL PIANIFICATORE

**Data:** 09-12-2026 · **3 file** · **Dettaglio in `ANALISI_riutilizzo_cervello.txt` → PARTE AU (v1.46.0)**

> **Invariati:** gate di presenza · motore azioni · percezioni · chat · memoria.

### File modificati

| file | versione |
|---|---|
| `isola_pianificatore.py` | 0.9.6-posizione → **0.9.7-partenza** |
| `isola_ui.py` | 0.20.1 → **0.20.2** |
| `isola_customtkinter.pyw` | 0.13.3 → **0.13.4** |
| `tools/test_pannelli.py` | +12 verifiche |
| `ANALISI_riutilizzo_cervello.txt` | 1.45.0 → **1.46.0** |

### Lettura — solo Isola, mai Emi

`leggi_presenza(uploads_dir).isola` (lo stesso lettore del gate) → etichetta
**di Isola** o `None`. La posizione di Emi **non viene letta, non viene passata,
non finisce nel prompt**. Se è ignota → stringa vuota: **nessuna stanza
predefinita**.

### I due percorsi

**Chat** (`isola_ui._inoltra`):

```python
pos = leggi_presenza(...uploads_dir).isola or ""
outcome = pianificatore.plan_action(testo, posizione=pos)
```

**Percezione** (`isola_customtkinter._pianifica_rumore`):

```python
pos = leggi_presenza(self.cognizione.uploads_dir).isola or ""
outcome = self.pianificatore.plan_action(
    stimolo, origine="percezione ambientale", posizione=pos)
```

### `plan_action` — nuovo parametro

`posizione: str = ""` (default vuoto, in coda a `origine`), iniettato come:

> `Posizione attuale di Isola (punto di partenza): …`

Il vecchio campo `positions` — che avrebbe contenuto **entrambe** — resta
invariato e **non viene passato** da nessuno dei due percorsi.

### `PLAN_SYSTEM_PROMPT` — nuovo bullet

> **POSIZIONE DI PARTENZA:** … è la stanza in cui Isola si trova **davvero**
> adesso: usala come punto di partenza di ogni piano. Le azioni locali (prendi,
> posa, usa, apri, guarda, cerca, parla, aspetta) si svolgono nella stanza in cui
> si trova: **non spostarti** per compierle. Usa `"intent": "muovi"` **solo**
> quando cambia davvero la stanza… **Non inventare spostamenti** verso il
> soggiorno o verso altre stanze. Se la posizione non arriva o non è riconosciuta,
> **NON assumere alcuna stanza predefinita** e **NON inventare la posizione di
> Isola**…

### Test — 12 nuove, tutte OK · **ESITO: 421/421** (prima 409/409)

```
pianificatore: parametro posizione, default vuoto
piano: la posizione ricevuta è il punto di partenza reale
piano: vieta spostamenti inventati
piano: senza posizione, nessuna stanza predefinita
piano: il prompt inietta la posizione di Isola
piano: le azioni locali si svolgono dove si trova
chat: la posizione di Isola (biblioteca) passata al piano
chat: l'origine resta 'Emi' per una richiesta di chat
chat: il vecchio campo positions (di entrambi) resta vuoto
posizione ignota → vuoto, nessuna stanza predefinita
rumore: la posizione di Isola (biblioteca) passata al piano
rumore: origine conservata, posizione di Emi NON passata
```

**Nota di esecuzione:** il primo tentativo del percorso **chat** è **fallito**
perché il test metteva Isola in biblioteca e Emi in cucina: il **gate**
(invariato) bloccava il messaggio **prima** del pianificatore. Corretto il test
(stessa stanza), **non** il codice — è esattamente il comportamento voluto.

### Obiettivo raggiunto

Isola pianifica sapendo **sempre da dove parte**, senza conoscere
anticipatamente dove sia Emi.

---

## 26. FASE 7 — CONSAPEVOLEZZA SPAZIALE DI ISOLA

**Data:** 09-12-2026 · **3 file** · **Dettaglio in `ANALISI_riutilizzo_cervello.txt` → PARTE AV (v1.47.0)**

> **Invariati:** provenienza dei pensieri · motore azioni · percezioni · gate ·
> chat · memoria · archivi.

### File modificati

| file | versione |
|---|---|
| `isola_cognitive_engine.py` | 0.5.3 → **0.6.0** |
| `isola_conversazione.py` | 0.4.3 → **0.4.4** |
| `isola_ui.py` | 0.20.2 → **0.20.3** |
| `tools/test_pannelli.py` | +13 verifiche, 1 aggiornata |
| `ANALISI_riutilizzo_cervello.txt` | 1.46.0 → **1.47.0** |

### 1. Posizione sconosciuta → stato esplicito

**Prima:** `_stato_corporeo()` tornava `""` e `system_prompt()` restituiva il
base **senza** `[Dove sei]` → Gemma non riceveva nulla e poteva attribuirsi una
posizione a sensa.

**Ora:**
- `isola_cognitive_engine` → nuova costante **`POSIZIONE_SCONOSCIUTA`**
  (*«posizione di Isola non registrata: non sai dove ti trovi, non assumere
  alcuna stanza»*), usata sia per il file assente sia per la frase di Isola
  assente → `[Dove sei]` è **sempre** presente;
- `isola_conversazione` → se la posizione manca, `system_prompt()` mette lo
  **stesso** stato ignoto invece di tornare il base.

**Rimosso** il fallback generico *«Il tuo corpo e in casa, nessuna azione in
corso.»* — suggeriva una posizione non verificata.

### 2. Posizione aggiornata a ogni generazione

| percorso | come |
|---|---|
| pensiero (flash/normale/profondo) | `_stato_corporeo()` rilegge il file **a ogni** pensiero, nessuna cache — stesso blocco `[Dove sei]` in **ogni** modalità |
| chat | `system_prompt()` rilegge a **ogni** turno (`rispondi:471`); `_prompt_cache` contiene solo il DNA |
| pianificatore | `posizione` letta **al momento** della chiamata (FASE 6) |
| movimento | `complete_current_step()` → `_aggiorna_stanza()` riscrive il file **passo per passo** |

### 3. `DEFAULT_ROOM` — audit di tutti gli utilizzi

- `room_chat_label(None)` → `DEFAULT_ROOM`: **rischio principale**. Già coperto:
  `isola_ui` lo chiama solo con valore vero (FASE 2), `isola_azioni` solo con
  una stanza risolta;
- `_audit_posizione` → usa `—` quando manca, **nessun default** (invariato);
- **`isola_ui._gruppi_stanze()`**: prima inizializzava `stanza_isola/emi =
  DEFAULT_ROOM` → **ora `None`**. Un «soggiorno» lì avrebbe potuto diventare
  una posizione fisica al primo click;
- `isola_pensiero.pyw` → archetipo, non caricato, file escluso.

*L'import di `DEFAULT_ROOM` in `isola_ui.py` resta (non più usato) per non
toccare la testa del modulo.*

### 4. Separazione delle conoscenze (invariata, ribadita dai test)

chat e pensiero ricevono **solo** la posizione di Isola · quella di Emi resta al
gate e alle percezioni (il rumore nomina la stanza, **mai** Emi) · il
pianificatore riceve **solo** `posizione=Isola`.

### Test — 13 nuove + 1 aggiornata · **ESITO: 435/435** (prima 421/421)

### I5 casi richiesti — come verificati

| caso | verifica |
|---|---|
| **posizione sconosciuta** | (a) file assente → motore e chat contengono *«non registrata»*, nessuna stanza |
| **avvio** | (b) file con soggiorno → entrambi i percorsi lo leggono subito |
| **cambio stanza durante un'azione** | (c) passo `muovi→cucina` aggiorna subito; un passo `prendi→biblioteca` **non** la cambia |
| **pensiero successivo al movimento** | (b) biblioteca al posto di soggiorno, **nessun residuo** della stanza vecchia |
| **separazione della posizione di Emi** | (d) `Isola=biblioteca` entra, `Emi=cucina` **non** entra — in chat e nel pensiero |

---

## 27. FASE 7b — VALIDAZIONE STANZA + RETE DEL PIANIFICATORE

**Data:** 09-12-2026 · **3 file, soli due punti**
**Dettaglio in `ANALISI_riutilizzo_cervello.txt` → PARTE AW (v1.48.0)**

> **Invariati:** provenienza dei pensieri · motore azioni · percezioni · gate ·
> chat · memoria · archivi.

### File modificati

| file | versione |
|---|---|
| `isola_cognitive_engine.py` | 0.6.0 → **0.6.1** |
| `isola_conversazione.py` | 0.4.4 → **0.4.5** |
| `isola_customtkinter.pyw` | 0.13.4 → **0.13.5** |
| `tools/test_pannelli.py` | +5 verifiche |
| `ANALISI_riutilizzo_cervello.txt` | 1.47.0 → **1.48.0** |

### Punto 1 — stanza non riconosciuta

**Prima:** entrambi i lettori accettavano **qualsiasi** testo dopo
*«Isola si trova in»* — un refuso, `corridoio`, un nome inventato diventava la
posizione di Isola.

**Ora:**

- `isola_cognitive_engine` → l'etichetta è confrontata con le **8 etichette
  reali** (`HOUSE_ROOM_NAMES.values()`); se non corrisponde →
  **`POSIZIONE_SCONOSCIUTA`**. Mai un nome non verificato.
- `isola_conversazione` → stessa validazione con **import locale** di
  `HOUSE_ROOM_NAMES` (necessario: l'engine importa da questo modulo, un import
  a livello di modulo creerebbe un **ciclo**). Se la validazione non è
  possibile → ritorna vuoto, e `system_prompt()` sostituisce lo stato ignoto.

Le 8 stanze: soggiorno · cucina · bagno · camera da letto · studio · biblioteca ·
giardino d'inverno · ingresso.

### Punto 2 — percorso residuo del pianificatore: analisi di raggiungibilità

Catena: `CicloPonte.tick()` → `ponte.process()` → risultato con intent
`da_valutare_azione` → `_valuta_in_thread()` → thread → `_valuta()` →
`plan_action()`.

Perché si attivi serve un messaggio di Emi **non marcato** nella proiezione. Ma:

1. ogni messaggio passa da `Controllore._inoltra()`, che chiama `_segna_ponte()`
   **prima** che il testo possa entrare nella proiezione (`rispondi` e
   `_registra_turno` vengono dopo);
2. i desideri (impulsi) sono etichettati *Isola* → il ponte li ignora;
3. all'avvio il ponte ignora lo storico già presente.

→ **In funzionamento normale il percorso non si attiva più.**

Resta raggiungibile **solo** se `controllore.ponte` non è cablato (l'unica
condizione in cui `_segna_ponte` è un no-op): è quindi una **rete di sicurezza**,
non codice morto. In più `_valuta()` gestisce anche le **rivalutazioni** dei
rifiuti (`prior_refusal`).

**Decisione:** essendo raggiungibile, gli è stata passata la **posizione di
Isola** (2 righe), **mai** quella di Emi. Nessun'altra modifica al percorso.

### Test — 5 nuove, tutte OK · **ESITO: 440/440** (prima 435/435)

```
motore: stanza non riconosciuta -> POSIZIONE_SCONOSCIUTA
chat:   stanza non riconosciuta -> POSIZIONE_SCONOSCIUTA
motore+chat: etichetta valida (giardino d'inverno) accettata
_valuta: la posizione DI ISOLA passata al piano
_valuta: la posizione di Emi NON passata
```

*«giardino d'inverno»* è usato come caso limite di etichetta **valida** con
apostrofo e spazi, per verificare che la validazione non sia troppo rigida.

---

## 28. FASE 7c — DUE ACCESSI CHE AGGIRAVANO LA VALIDAZIONE

**Data:** 09-12-2026 · **2 file + test** · **Dettaglio in `ANALISI_riutilizzo_cervello.txt` → PARTE AX (v1.49.0)**

> **Invariati:** separazione delle conoscenze · gate (logica) · motore azioni ·
> chat · memoria · archivi.

### File modificati

| file | versione |
|---|---|
| `isola_cognitive_engine.py` | 0.6.1 → **0.6.2** |
| `isola_posizioni.py` | 0.2.0 → **0.3.0** |
| `tools/test_pannelli.py` | +10 verifiche |
| `ANALISI_riutilizzo_cervello.txt` | 1.48.0 → **1.49.0** |

### Accesso 1 — ramo flash

**Prima:** leggeva la posizione con una regex **propria** e passava l'etichetta
così com'era → una stanza non riconosciuta finiva in *«Sei in {posizione}.»*

**Fix:** stessa validazione degli altri pensieri — etichetta confrontata con
`HOUSE_ROOM_NAMES.values()`. Se non corrisponde, la frase *«Sei in…»* **non
viene scritta**, e `[Dove sei]` (aggiunto dopo, in **ogni** modalità) porta
`POSIZIONE_SCONOSCIUTA`.

Budget flash (120) e consegna *«UNA FRASE SOLA»* **invariati**.

### Accesso 2 — `leggi_presenza()`

**Prima:** accettava qualsiasi etichetta per **entrambe** le posizioni → un refuso
o un nome inventato faceva passare `stanze_diverse`/`consentita`, quindi:

- il gate si poteva **aprire** su stanze non verificabili;
- `percezione_sonora()` generava uno stimolo dalla **stanza sbagliata**.

**Fix:** dopo l'estrazione, **entrambe** le etichette devono essere una delle 8
stanze reali (import **locale** di `HOUSE_ROOM_NAMES`: la fonte unica resta il
motore, che non importa questo modulo a livello di modulo). Se una delle due non
è valida → **`SCONOSCIUTA`**:

| effetto | esito |
|---|---|
| gate | **resta chiuso** (`consentita = False`) |
| `percezione_sonora()` | `""` — nessuno stimolo |
| `percezione_visiva()` | `""` |

Se la validazione non è possibile (import fallito) → comunque `SCONOSCIUTA`:
**senza validazione non si sblocca**.

### Separazione delle conoscenze (invariata, verificata)

`leggi_presenza()` restituisce entrambe, ma resta un'istanza del **sistema**:
al pianificatore va **solo `.isola`** (FASE 6) · il rumore nomina la stanza,
**mai** Emi (FASE 3) · motore e chat ricevono **solo** Isola (FASE 2/7).

### Test — 10 nuove, tutte OK · **ESITO: 450/450** (prima 440/440)

```
flash: validazione della stanza contro le 8 stanze reali
flash: nessun passaggio diretto della etichetta a Gemma
gate: etichetta di Isola non valida -> SCONOSCIUTA
gate: con etichetta non valida resta CHIUSO
percezioni: nessun rumore né vista con etichetta non valida
gate: etichetta di Emi non valida -> SCONOSCIUTA
percezioni: nessun rumore con etichetta di Emi non valida
gate: stanze valide e diverse -> bloccato come prima
gate: stanze valide e uguali -> aperto come prima
separazione: entrambe restano disponibili al SISTEMA
```

**Come verificati:**

- **ramo flash** — estratto il blocco fra `if modalita == "flash":` e
  `system_prompt = dna`, verificata la presenza della validazione e l'**assenza**
  del vecchio assegnamento diretto;
- **`leggi_presenza`** — casi *«Isola in corridoio»* e *«Emi in salotto»*
  (etichetta non valida) → `SCONOSCIUTA`, poi i due casi con etichette **valide**
  (diverse → bloccato, uguali → aperto) per provare che il comportamento
  precedente **non è cambiato**.

---

## 29. FASE 8 — MAPPA DELLA CASA: 8 AMBIENTI

**Data:** 09-12-2026 · **il corridoio è fuori dal modello**
**Dettaglio in `ANALISI_riutilizzo_cervello.txt` → PARTE AY (v1.50.0)**

> **Nessun ambiente sostitutivo. Separazione Isola/Emi invariata.**

### File modificati

| file | versione |
|---|---|
| `05_owui_prompt_LA CASA DI ISOLA.txt` | riscritto (6 riferimenti) |
| `isola_cognitive_engine.py` | 0.6.2 → **0.6.3** |
| `isola_pianificatore.py` | 0.9.7-partenza → **0.9.8-casa** |
| `tools/test_pannelli.py` | +15 verifiche, 1 parità riallineata |
| `ANALISI_riutilizzo_cervello.txt` | 1.49.0 → **1.50.0** |

### 1. Prompt «LA CASA DI ISOLA»

- **Mappa dei collegamenti riscritta:** Ingresso → Soggiorno · Soggiorno ↔ Cucina ·
  dal Soggiorno si passa a Bagno, Camera da letto, Studio, Biblioteca, Giardino
  d'inverno
- aggiunta la regola *«La casa ha ESATTAMENTE questi 8 ambienti: nessun altro
  ambiente esiste e non puoi inventarne nuovi»*
- intestazione: *«7 stanze, ingresso e corridoio»* → **«8 ambienti»**
- voce 3: *«Bagno (dal corridoio…)»* → *«Bagno (dal soggiorno…)»*
- **voce 9 «Corridoio» eliminata** (restano 1-8)

### 2. Modello spaziale

```diff
- ("ingresso", "ingresso", ("ingresso", "corridoio", "porta d'ingresso", ...))
+ ("ingresso", "ingresso", ("ingresso", "porta d'ingresso", "entrata", "anticamera"))
```

`resolve_house_room()` non lo riconosce più **né** dal campo `luogo` **né** dal
testo descrittivo. `HOUSE_ROOM_NAMES` era già a 8 voci.

**`isola_pensiero.pyw` (archetipo) non è toccato** — contiene ancora il
corridoio. Per questo `HOUSE_ROOMS` è uscita dalla lista della **parità** con
l'originale: divergenza **deliberata** e documentata nel test. Le altre 9
costanti restano identiche.

### 3. Validazioni allineate (tutte derivano dalle 8 etichette)

| punto | fonte |
|---|---|
| pensiero + chat | `HOUSE_ROOM_NAMES.values()` |
| **ramo flash** (FASE 7c) | idem |
| **`leggi_presenza()`** (FASE 7c) | idem → gate + percezioni |
| percezione sonora / visiva | nascono da `leggi_presenza` |
| pianificatore | `posizione` da `leggi_presenza` |
| UI (badge SEZ-05) | `HOUSE_ROOMS` → 8 pillole |

**Nessuno di questi punti conosce più il corridoio.**

### 4. I due punti aperti della FASE 7b — completati e riverificati

- **validazione del pensiero flash** — fatta nella PARTE AX (FASE 7c) e
  riverificata qui contro le 8 stanze finali;
- **`leggi_presenza()` sulle 8 posizioni** — idem; con il corridoio rimosso,
  *«corridoio»* è ora un'etichetta **non valida** quanto *«salotto»* inventato.

### Test — 15 nuove + 1 parità riallineata · **ESITO: 465/465** (prima 450/450)

```
casa: NESSUN riferimento al corridoio nel prompt
casa: HOUSE_ROOMS ha 8 · nessun alias di corridoio · HOUSE_ROOM_NAMES ha 8
resolve_house_room: corridoio NON riconosciuto (anche dal testo)
resolve_house_room: ingresso e alias validi ancora attivi
spostamento: luogo='corridoio' -> posizione INVARIATA
spostamento: luogo='cucina'    -> posizione aggiornata
gate: corridoio -> SCONOSCIUTA, gate CHIUSO
percezione sonora: nessun stimolo da un corridoio inesistente
piano: nessun corridoio (nemmeno nell'esempio JSON)
parità 9 costanti con l'originale (era 10)
```

### Nota sui file consegnati

`05_owui_prompt_LA CASA DI ISOLA.txt` è un file **consegnato**: il suo sha cambia
→ nel registro passa a `cambiato=true` e nell'anteprima esce con l'etichetta
**NUOVO**. È corretto: è un file da riscaricare.

---

## 30. FASE 3b — RILEVAMENTO DELLE ATTIVITÀ REALI DI EMI

**Data:** 11-12-2026 · **3 file + test** · **Dettaglio in `ANALISI_riutilizzo_cervello.txt` → PARTE AZ (v1.51.0)**

> **Non toccati:** planner · gate · chat · motore azioni.

### File modificati

| file | versione |
|---|---|
| `isola_posizioni.py` | 0.3.0 → **0.4.0** |
| `isola_ui.py` | 0.20.3 → **0.21.0** |
| `isola_customtkinter.pyw` | 0.13.5 → **0.13.6** |
| `tools/test_pannelli.py` | +17 verifiche |
| `ANALISI_riutilizzo_cervello.txt` | 1.50.0 → **1.51.0** |

### 1. Registro eventi (`isola_posizioni`)

`_EVENTI` — coda di sola aggiunta, ultimi 50.

- `registra_spostamento_emi(provenienza, arrivo)` → `{stanza, arrivo, momento}`
  (ISO 8601). **Nessun arrivo → nessun evento.**
- `eventi_ambientali()` → copia della coda
- `ultimo_evento_ambientale()` → l'ultimo, o `None`

**Nessuna identità di Emi, nessuna posizione**: solo provenienza e momento.
Nessuna scrittura su file, nessun archivio.

### 2. Intercettazione in `_set_stanza` (`isola_ui`)

1. **prima** si riallinea la memoria al file (FASE 2, invariato);
2. se il click è sulla stanza **già occupata** → `return`: **nessun evento** e
   **nessuna scrittura**;
3. solo un cambiamento **effettivo** di Emi genera l'evento
   (provenienza = stanza in cui era, arrivo = quella scelta);
4. due spostamenti ravvicinati → **due** eventi, entrambi conservati;
5. il click su **Isola** non genera evento (non è un'attività di Emi).

### 3. Collegamento a `CicloPonte` e alla percezione sonora

`percezione_sonora(uploads_dir, evento=None)`:

| condizione | esito |
|---|---|
| stato ≠ «stanze diverse» | `""` (invariato) |
| c'è un evento | origine = `evento["stanza"]` (**provenienza reale**) |
| nessun evento | origine = posizione nota al sistema (comportamento precedente) |

Testo **invariato**: un suono + la provenienza. **Mai «Emi», mai la posizione
attuale di Emi.**

`CicloPonte._percezione_e_movimento()` ora passa
`evento=ultimo_evento_ambientale()` → collegamento **esplicito**. Anche il motore
cognitivo (che chiama `percezione_sonora` senza evento) legge lo **stesso**
registro: una sola fonte, nessuna divergenza.

### Test — 17 nuove, tutte OK · **ESITO: 481/481** (prima 465/465)

```
click sulla stanza occupata: NESSUN evento · nessuna scrittura sul file
click diverso: UN evento registrato
evento: provenienza (soggiorno) · arrivo (biblioteca) · momento (ISO8601)
due spostamenti: DUE eventi — ENTRAMBI conservati
rumore: origine = provenienza dell'ultimo evento
rumore: NESSUNA identità di Emi · non rivela la posizione ATTUALE
stessa stanza: NESSUN rumore (gate aperto)
senza evento: rumore dalla posizione nota (invariato)
senza arrivo: NESSUN evento (nessun movimento simulato)
l'evento nasce SOLO da _set_stanza (una chiamata)
CicloPonte collegato all'evento e alla percezione sonora
```

**Nota di esecuzione:** la prima stesura dell'asserzione *«ENTRAMBI gli eventi»*
puntava a `[-2]` con l'attesa sbagliata (la provenienza del **primo** è la stanza
di partenza, non l'arrivo). Corretta l'asserzione, **non** il codice.

### Prossimi passi (non implementati)

- far scattare la percezione solo entro una **finestra temporale** dal momento
  dell'evento;
- collegare l'evento all'**arrivo** (percezione visiva) invece che alla sola
  provenienza.

---

## 31. FASE 4b — SINCRONIZZAZIONE CHAT / PENSIERI

**Data:** 11-12-2026 · **un solo file di codice** · **Dettaglio in `ANALISI_riutilizzo_cervello.txt` → PARTE BA (v1.52.0)**

> **Invariati:** generazione cognitiva · intervalli · contenuti · provenienza ·
> archivi · comportamento della chat.

### File modificati

| file | versione |
|---|---|
| `isola_ui.py` | 0.21.0 → **0.21.1** |
| `tools/test_pannelli.py` | +8 verifiche, 1 stub completato |
| `ANALISI_riutilizzo_cervello.txt` | 1.51.0 → **1.52.0** |

### Il problema

`_prossimo_pensiero()`, `_rivela_blocco()` e `_dissolvenza()` controllavano solo:

```
self.ctrl.sta_scrivendo              (il THREAD di risposta)
self.ctrl.cognizione.chat_attiva
```

**non** `self._chat_animando` (la risposta che sta ancora scorrendo). Appena il
thread finiva — ma la risposta continuava a essere scritta, **e durante le pause**
— il pensiero ripartiva → sovrapposizione con la chat.

### Il fix — un solo punto per funzione

Aggiunta `or self._chat_animando` in:

- `_prossimo_pensiero()` — non avvia un pensiero nuovo
- `_rivela_blocco()` — non avanza la rivelazione
- `_dissolvenza()` — non avanza la dissolvenza

Stessa struttura, stesso `after`, stessi parametri.

### Perché le pause contano

`_scrivi_fumetto()` tiene `_chat_animando = True` per **tutta** la risposta,
comprese le `after(ANIMAZIONE_PAUSA_MS)` fra frase e frase e fra blocco e
blocco, e quella finale; si azzera solo in `_prossima_risposta()` quando la coda
è vuota. Con la nuova condizione le **pause fanno parte della sospensione**.

### Ripresa senza perdite e senza cicli duplicati

- `_rivela_blocco(blocchi, indice, pos)` e `_dissolvenza(gradino, n_car, prossimo)`
  tengono gli indici **nei parametri della lambda** → al rientro riprendono
  esattamente dove si erano fermati;
- `_prossimo_pensiero()` non preleva → il pensiero resta in coda;
- **nessun ciclo duplicato**: resta **un** solo `if` e **un** solo `after` per
  funzione — la condizione è cresciuta, non il numero di timer.

### Test — 8 nuove, tutte OK · **ESITO: 489/489** (prima 481/481)

```
_rivela_blocco: FERMO durante l'animazione della chat
_prossimo_pensiero: nessun prelievo con la chat in animazione
_dissolvenza: si ferma con la chat in animazione
_prossimo_pensiero: riprende e preleva il pensiero sospeso
il pensiero sospeso viene scritto (nessuna perdita)
_rivela_blocco: riprende dall'animazione sospesa
le tre funzioni controllano _chat_animando
```

**Note di esecuzione** (corrette nei test, non nel codice):

1. lo **stub di Tk** non aveva `mark_gravity()` → `_prossimo_pensiero()` lo
   chiama subito dopo `mark_set` e sollevava un `AttributeError` **catturato** →
   nei test l'intestazione non veniva **mai** scritta. Aggiunto allo stub
   (specchio dell'API reale);
2. la prima asserzione di *«nessuna perdita»* era fragile: l'intestazione è
   l'**ora**, e due scritture nello stesso minuto coincidevano → confronto ora
   su un pannello **azzerato**.

---

## 32. FASE 4c — DESIDERI SENZA PUBBLICAZIONE AUTOMATICA

**Data:** 11-12-2026 · **2 file di codice** · **Dettaglio in `ANALISI_riutilizzo_cervello.txt` → PARTE BB (v1.53.0)**

> **Invariati:** generazione dei pensieri · categoria DESIDERIO · pannello DESIDERI ·
> intuizioni · relativi archivi.

### File modificati

| file | versione |
|---|---|
| `isola_customtkinter.pyw` | 0.13.6 → **0.13.7** |
| `isola_ui.py` | 0.21.1 → **0.21.2** |
| `tools/test_pannelli.py` | +10 verifiche, 1 blocco aggiornato |
| `ANALISI_riutilizzo_cervello.txt` | 1.52.0 → **1.53.0** |

### Rimosso — shell (sezione 5g)

- `impulsi = None` / `from impulsi_isola import Impulsi`
- la funzione `_pubblica_desiderio(testo)` (scriveva in memoria con
  `origine="impulso"`, rigenerava la proiezione, mostrava il testo in chat)
- l'istanza `Impulsi(...)` e l'assegnazione `controllore.impulsi`

### Rimosso — `Controllore.tick()`

- il blocco *«DESIDERI (fase 1)»* con il richiamo periodico `_imp.passaggio()`
  e la relativa gestione dell'eccezione

### Verifica: nessun altro percorso pubblica i desideri

Ricerca su **tutti** i file di `public/files/`:

| controllo | occorrenze |
|---|---|
| `origine="impulso"` | **0** (prima: solo la shell) |
| `_pubblica_desiderio` | **0** |
| `controllore.impulsi` | **0** |
| `_imp.passaggio()` in `isola_ui.py` | **0** |

**Restano legittimi e non automatici:**
- `impulsi_isola.py` in **modalità standalone** — `python impulsi_isola.py --una-volta` (avvio manuale);
- la **finestra di pensiero** (`semina_pensiero` / `battito_finestra`): i desideri restano nel pensiero e nel pannello SEZ-11, senza passare per la chat.

### Test — 10 nuove, tutte OK · **ESITO: 498/498** (prima 489/489)

**Blocco di test aggiornato** (prima: *«il publisher DELLO SHELL scrive davvero»*): ora verifica il contrario — `controllore.impulsi` **non** collegato, **nessun** record con `origine "impulso"` in `isola.db`, e l'impulso di prova **non** finisce nella proiezione `_ctk`. Le altre verifiche del blocco (riconoscimento, dedup, stato) restano **invariate e passano**: il **modulo** funziona, non viene più collegato.

### Effetto

I desideri restano parte della vita cognitiva di Isola: nascono nei pensieri, compaiono nel pannello DESIDERI, restano negli archivi. **Non vengono più scritti nella chat se Emi non lo chiede.**

---

## 33. FASE 5 — COLONNA INTUIZIONI SEMPLIFICATA

**Data:** 11-12-2026 · **un solo file di codice** · **Dettaglio in `ANALISI_riutilizzo_cervello.txt` → PARTE BC (v1.54.0)**

> **Invariati:** motore cognitivo · contenuti originali · stati · archivi `.jsonl`.

### File modificati

| file | versione |
|---|---|
| `isola_ui.py` | 0.21.2 → **0.22.0** |
| `tools/test_pannelli.py` | +13 verifiche |
| `ANALISI_riutilizzo_cervello.txt` | 1.53.0 → **1.54.0** |

### Il problema

`_scheda_intuizione()` tagliava il testo a **260 caratteri**:

```python
if len(testo) > 260:
    testo = testo[:259].rstrip() + "…"
```

→ frasi spezzate a metà, informazione perduta a ogni scheda.

### La soluzione — sintesi estrattiva in cache

Nuovi elementi a livello di modulo in `isola_ui.py`:

| elemento | ruolo |
|---|---|
| `SINTESI_INTUIZIONE_MAX = 200` | battute massime |
| `_SINTESI_INTUIZIONI` | cache `id → sintesi` |
| `_frasi_complete(testo)` | battute con il punto finale |
| `sintesi_intuizione(tid, testo)` | la sintesi, **una sola volta** |

**Regole:**
1. il testo corto è già la sintesi: non viene toccato;
2. altrimenti si accorpano battute **complete** fino al limite → la frase finisce **sempre** a un punto, **mai** a metà;
3. se **nessuna** battuta completa entra nel limite (una sola battuta gigante) → testo **originale intero**, nessun taglio;
4. il risultato va in **cache per id**: la chiamata successiva ritorna quello senza ricalcolare.

**Nessun modello:** sintesi deterministica e istantanea — non blocca il tick, non consuma chiamate a Gemma. Da non confondere con `SINTESI_PROMPT` (pannello DESIDERI): **due meccanismi separati, cache separate**.

### Invariati

- raggruppamento `AVAILABLE / RESTING / ARCHIVED` e etichette **DISPONIBILI / A RIPOSO / ARCHIVIATE**
- `MAX_SCHEDE_INTUIZIONI` e la firma di ridisegno (nessun lampeggio)
- il contenuto originale `intuition_desire` (non riscritto)
- pannello DESIDERI e sua sintesi LLM

### Test — 13 nuove, tutte OK · **ESITO: 511/511** (prima 498/498)

```
precondizione: testo lungo (407)
sintesi entro il limite (135)
la frase è COMPLETA, finisce a fine battuta
nessun ellisse di troncamento
cache: la seconda chiamata ritorna la sintesi salvata
nessuna battuta nel limite → testo ORIGINALE, senza taglio
testo corto: invariato · testo vuoto → vuoto
i tre stati e le etichette dei gruppi sono invariate
troncamento a 260 caratteri RIMOSSO
_scheda_intuizione usa la sintesi in cache
```

---

## 34. FASE 6 — ANIMAZIONE LINEARE DEI PENSIERI

**Data:** 11-12-2026 · **un solo file di codice** · **Dettaglio in `ANALISI_riutilizzo_cervello.txt` → PARTE BD (v1.55.0)**

> **Invariati:** generazione cognitiva · contenuti · provenienza · archivi.

### File modificati

| file | versione |
|---|---|
| `isola_ui.py` | 0.22.0 → **0.23.0** |
| `tools/test_pannelli.py` | +5 verifiche (1 sostituita) |
| `ANALISI_riutilizzo_cervello.txt` | 1.54.0 → **1.55.0** |

### Il problema

Al termine di ogni paragrafo `_rivela_blocco()` chiamava `_dissolvenza(0, totale, …)`: **5 colori × 130 ms** che facevano quasi **sparire** il testo per poi farlo riapparire.

### Il fix

**a)** chiamata sostituita con:

```python
self.after(pausa_lettura(totale),
           lambda: self._rivela_blocco(blocchi, indice + 1, 0))
```

→ il paragrafo resta a **colore pieno e leggibile**; dopo la **pausa di lettura** il successivo viene aggiunto **sotto** con lo stesso effetto macchina da scrivere.

**b)** metodo `_dissolvenza()` **eliminato**
**c)** costanti `FADE_COLORI` e `FADE_MS` **eliminate** + commento aggiornato

### Invariati (verificato sui test)

| costante | valore |
|---|---|
| `ANIMAZIONE_VEL_MS` | 16 — velocità di scrittura |
| `ANIMAZIONE_PASSO` | 4 — caratteri per passo |
| `ANIMAZIONE_PAUSA_MS` | 320 — pausa fra un pensiero e l'altro |
| `pausa_lettura(n)` | invariata (2500 ms per un testo corto) |

La sostituzione del pensiero resta identica (`tb.delete` in `_prossimo_pensiero`): il precedente sparisce **solo** quando arriva quello nuovo.

### Test — 5, tutte OK · **ESITO: 515/515** (prima 511/511)

```
dissolvenza e relativi cambi di colore RIMOSSI
paragrafo finito: UNA sola continuazione (1)
pausa di lettura INVARIATA (2500 ms)
il paragrafo resta VISIBILE e completo a colore pieno
nessuna dissolvenza programmata
le funzioni di animazione controllano _chat_animando
la dissolvenza è stata rimossa del tutto
```

**Nota:** `_dissolvenza` conteneva anche il controllo FASE 4b su `_chat_animando`. Eliminato con esso, il conteggio delle funzioni sincronizzate scende da 3 a 2 — che sono **tutte** quelle rimaste (`_prossimo_pensiero` e `_rivela_blocco`).

---

## 35. FASE 7 — CONTINUITÀ AZIONI / MEMORIA / CONVERSAZIONE

**Data:** 11-12-2026 · **2 file di codice** · **stato in `ANALISI_riutilizzo_cervello.txt` v2.1.0**

### File modificati

| file | versione |
|---|---|
| `isola_ui.py` | 0.23.0 → **0.24.0** |
| `isola_azioni.py` | 0.8.0 → **0.8.1** |
| `tools/test_pannelli.py` | 3 stub aggiornati, +16 verifiche |

### I tre problemi

1. **`_inoltra()` non passava il contesto** → ora costruisce il contesto da `conversazione.storia()` con ruoli tradotti in `Emi:` / `Isola:`. La richiesta **corrente** non è ancora nello storico al momento della chiamata → **nessuna duplicazione** tra `message` e `conversation`. Il contesto è **facoltativo**: se non si può costruire, il pianificatore lavora comunque sul messaggio singolo.

2. **I passi completati non entravano in SQLite** → a `EPISODE_COMPLETED` viene scritto **una sola** registrazione.

3. **Nessun resoconto persistente** → `_salva_resoconto()` deriva **solo** dai dati reali dell'episodio: richiesta originale (nuovo campo `richiesta` su `start_generated`), obiettivo, passi previsti (con `intent`/`luogo` da `meta`), passi completati (da `display`), esito. **Label `"Isola"`** → entra in `storia()` → disponibile a Gemma nelle conversazioni successive.

### Perché non duplica

- **una sola** scrittura per episodio: il ramo `EPISODE_COMPLETED` scatta una volta sola (poi lo stato non è più `IN_CORSO` e il tick esce prima);
- battuta e passi mostrati in chat restano **solo** nel widget: non vengono registrati due volte;
- il ponte ignora i messaggi con ruolo `Isola` → nessuna rielaborazione.

### Test — 16 nuove · **ESITO: 531/531** (prima 515/515)

```
pianificatore: contesto conversazionale PASSATO
pianificatore: i ruoli sono tradotti in Emi / Isola
pianificatore: la richiesta CORRENTE non è nel contesto (nessuna duplicazione)
richiesta ORIGINALE conservata sull'episodio
episodio concluso (COMPLETATO)
resoconto: UNA sola registrazione · nessun doppione (1 riga)
resoconto: label 'Isola' · richiesta · obiettivo
resoconto: passi previsti con intent e destinazione · passi COMPLETATI · esito
Memoria: label 'Isola' -> ruolo isola (storia() lo include)
nessuna registrazione duplicata a un tick successivo
```

**Due correzioni emerse dai test:** lo stub `start_generated` dei test non accettava `richiesta`; i passi nell'episodio sono `ActionStep.to_dict()` → il testo vive in `display` e intent/luogo in `meta`, non in `testo`/`intent`/`luogo`.

---

## 36. ORIGINE DELLAZIONE — VERIFICA FINALE

**Data:** 11-12-2026 · **1 file di codice** · **stato in `ANALISI_riutilizzo_cervello.txt` v2.3.0**

### Verifica dei due percorsi

| percorso | origine effettiva | `requester` |
|---|---|---|
| `CicloPonte.tick()` → `ponte.process()` → `_valuta` → `_applica_esito` | **messaggio di Emi** (risultato del ponte) | **`"emi"`** — ora **esplicito**, non più il default silenzioso |
| `CicloPonte._pianifica_rumore()` | **percezione ambientale** | **`"isola"`** — già passato |

Solo **due** chiamate a `start_generated()` in tutta la shell: nessun'altra origine è possibile.

### Modifica

`_applica_esito(risultato, outcome, precedente, origine="emi")` → passa `requester=origine`. `_valuta` chiama con `origine="emi"` esplicito, con un commento che indica dove nasce l'altro percorso. `_salva_resocono` distingue così correttamente le iniziative autonome dalle richieste.

### Documento operativo

- rimosso **ogni** riferimento a `tools/test_pannelli.py`;
- rimosso il riferimento a `systemprompt_Isola.txt` come fallback o prompt utilizzabile — **i prompt attivi sono in `uploads/prompts/`** (riga §1 aggiornata di conseguenza).

**Test: 536/536** (nessuna modifica ai test in questo giro).

---

## 37. PROVA EMOJI UNICODE A COLORI — VERIFICA

**Data:** 11-12-2026 · **`isola_ui.py` 0.24.1 → 0.25.0** · prova **temporanea**

### Ambiente rilevato (sandbox di sviluppo)

| componente | valore |
|---|---|
| Python | **3.11.2** |
| Tcl/Tk | **non installato** (`ModuleNotFoundError`) |
| CustomTkinter | **non installato** |
| Pillow | non installato |
| Font emoji | **nessuno** — `Segoe UI Emoji`: **0 occorrenze** |

⇒ **Qui non è possibile rendere nulla.** Le versioni effettive e il giudizio visivo vengono dalla prova sulla macchina reale.

### Prova visiva temporanea (in `isola_ui.py`)

- `PROVA_EMOJI` letto da `ISOLA_PROVA_EMOJI` — **spento di default**: con l'env assente non gira nessun codice del blocco e la chat è invariata;
- con l'env attivo, dopo 900 ms compaiono **due fumetti** (usando `_aggiungi_risposta`, il percorso esistente) e in **console** un riepilogo: Python, Tcl/Tk, CustomTkinter, disponibilità di `Segoe UI Emoji`, conteggio dei codpoint;
- **nessuna dipendenza, nessuna immagine, nessuna modifica alla chat definitiva**.

### Gruppi testati

- **A (singole):** 😀 ❤️ 😂 🌹 🎨 🏡 🍕 🥰
- **B (complesse):** 👨‍👩‍👧‍👦 (ZWJ ×3) · 👋🏻 👍🏽 (tonalità di pelle) · 🇮🇹 (indicatore regionale)

### Integrità del testo — verificata

| controllo | esito |
|---|---|
| 12 emoji presenti e intatte | ✓ |
| 3 segmenti ZWJ | ✓ |
| VS16 (❤️) | ✓ |
| **17 codpoint oltre U+FFFF** | ✓ |
| `_aggiungi_risposta` non tronca | ✓ |
| file sorgente UTF-8 | ✓ |

`_aggiungi_risposta → _aggiungi_riga → _segmenti` manipola solo i marcatori `*`: il testo Unicode passa **invariato** ed è copiabile.

### Cosa aspettarsi (da confermare a video)

- **17 dei22 emoji sono oltre U+FFFF** → dipendono interamente dal font: senza copertura si vedono □ o niente;
- **gruppo A** → normalmente a colori con Segoe UI Emoji;
- **gruppo B** → i punti a rischio: famiglia ZWJ (serve un font recente + supporto ZWJ), tonalità di pelle (sequenza modifier), bandiera 🇮🇹 (sequenza di due indicatori regionali, spesso non supportata → «IT»);
- durante l'animazione a caratteri, una sequenza ZWJ di7 codpoint può apparire **spezzata** in due passi (4+3): è un effetto dell'animazione, non un danno al testo, che resta integro.

### Soluzione tecnica più semplice

1. **Prima prova, zero codice:** eseguire con `ISOLA_PROVA_EMOJI=1` su Windows 10/11. Tk su Windows disegna con GDI, che fa **font linking**: molti casi già rendono a colori con il font di default del fumetto.
2. **Se esce in bianco/nero o a quadratini:** applicare un **font per tag** alle sole run di emoji — Tk supporta `tag_configure(font=...)`, e i segmenti di testo sono già calcolati da `_segmenti`/`_inserisci_intervallo`. Font: `("Segoe UI Emoji", size)`. **Nessuna immagine, nessuna dipendenza**, il testo resta testo.
3. **Da evitare:** cambiare il font dell'intero widget (il Latino degrada) e sostituire le emoji con immagini (vietato).

**Prerequisiti di versione:** Segoe UI Emoji aggiornato (Windows 10 1809+), Tk ≥ 8.6.12 per i codpoint oltre U+FFFF, CustomTkinter ≥4.x per i tag di font sui widget di testo.

**Test: 556/557** — un controllo adattato (in questo ambiente il font non è verificabile: la diagnostica lo dichiara esplicitamente).

---

## 38. PROTOTIPO EMOJI PNG NEI FUMETTI

**Data:** 11-12-2026 · **`isola_ui.py` 0.25.0 → 0.25.1** · **nuovo `isola_emoji_prototipo.py` 0.1.0** · **PROTOTIPO, non definitivo**

### Come funziona

Per ogni sequenza emoji (unità) si fanno **due** cose:

1. si inserisce il **carattere originale** con tag `emoji_nascosta` (`elide=True`) → resta nel buffer, quindi `widget.get()`, selezione e copia lo restituiscono **intatti**;
2. si inserisce un **PNG** al suo posto → il fumetto mostra il glifo a colori.

Grassetto, corsivo, allineamento: **non toccati** (si lavora sugli indici del testo già scritto, **dopo** la scrittura, quindi l'animazione a caratteri non entra mai in conflitto).

### Unità composte riconosciute

| sequenza | regola |
|---|---|
| famiglia 👨‍👩‍👧‍👦 | ZWJ (U+200D) → **1 unità di 7 caratteri** |
| 👋🏻 👍🏽 | base + modificatore tonalità (U+1F3FB–FF) → 1 unità |
| 🇮🇹 | due indicatori regionali consecutivi → 1 unità |
| ❤️ | selettore VS16 (U+FE0F) → 1 unità |

### Da dove vengono i PNG (nessuna dipendenza pesante)

1. cartella `emoji_png/` accanto al modulo (`1F600.png`, `1F468_200D_….png`);
2. **Windows** — `GetGlyphOutlineW` con `GGO_COLORPNG` (GDI di sistema, `ctypes` solo);
3. nessuno dei due → `disegna_fumetto()` restituisce **0** e il fumetto resta **esattamente com'è**.

### Cosa ho verificato QUI (569/569)

```
famiglia ZWJ: UNA unità di 7 caratteri
tonalità di pelle / bandiera / cuore VS16: UNA unità
testo normale: nessuna unità rilevata
gli indici riconoscono esattamente il testo del widget
gli indici colpiscono SOLO le due emoji, non il testo
png_per: restituisce bytes o None, mai un errore
png_per: per un testo non-emoji non tenta nemmeno
prototipo importato SOLO dentro il ramo della prova (lazy)
prototipo spento di default (chat invariata)
```

### Limiti — da verificare SOLO su Windows in esecuzione

| # | limite | perché qui non posso dirlo |
|---|---|---|
| 1 | **i PNG arrivano a colori?** | `GGO_COLORPNG` richiede Windows + font che copre il glifo: qui non c'è né l'uno né l'altro |
| 2 | **il testo nascosto con `elide` resta selezionabile/copiabile?** | Tk lo prevede (l'elide tocca solo la visualizzazione), ma va provato sulla sua versione |
| 3 | **le unità composte si vedono come immagine unica?** | dipende dal PNG prodotto, non dal tokenizer |
| 4 | **il controllo senza PNG** confronta il risultato | serve la finestra reale |

### Selezione e copia — analisi

- `corpo.testo_pieno` conserva il **testo originale** invariato (serve al ricalcolo della larghezza) ✓
- `widget.get("1.0","end")` restituisce il buffer, **non** le immagini → le emoji ci sono ✓
- con `elide=True` il glifo nascosto **non prende spazio** ma resta nel buffer: selezione e copia dovrebbero includerlo — **da verificare** (limite 2)
- se la verifica fallisse, l'alternativa senza immagini è il **font per tag** (`tag_configure(font=("Segoe UI Emoji", size))`), che tiene il glifo *visibile* e quindi la copia sempre corretta

### Prova

```
ISOLA_PROVA_EMOJI=1 python isola_customtkinter.pyw
```

tre fumetti: **A** (semplici, con PNG) · **B** (complesse, con PNG) · **C** (controllo, senza PNG) + riepilogo versioni/font in console.

**Non è definitivo:** il prototipo è isolato in un modulo a sé, si attiva solo con l'env, e la chat normale non lo importa mai.

---

## 39. GDI / `GGO_COLORPNG` — VERDICT TECNICO (verifica su Windows)

**Data:** 11-12-2026 · **prova reale:** Windows, Python 3.14.7 · Tcl/Tk 9.0 · CustomTkinter 6.0.0 · **Segoe UI Emoji presente**
**Esito:** `emoji sostituite con PNG: 0 + 0`

> **Verdict: la strada GDI è da abbandonare.** Non è un bug correggibile: è il tool sbagliato.

### I tre difetti

| # | difetto | gravità |
|---|---|---|
| **1** | **`GGO_COLORPNG` non esiste** — i formati ammessi da `GetGlyphOutlineW` (`wingdi.h`) sono solo: `GGO_METRICS` · `GGO_BITMAP` · `GGO_GRAY2/4/8_BITMAP` · `GGO_GLYPH_INDEX` · `GGO_NATIVE` · `GGO_BEZIER` · `GGO_UNHINTED`. Il valore `0x0000000B` è **indefinito** → GDI restituisce `GDI_ERROR` → il guard `if not dim: return None` esce | fatale |
| **2** | **GDI non sa restituire il colore** — anche con la costante giusta: `GGO_BITMAP` = monocromatico, `GGO_GRAYn` = scala di grigi (5/17/65 livelli), `GGO_NATIVE` = curve. Il colore di Segoe UI Emoji vive nelle tabelle **COLR/CPAL** e viene rasterizzato da **DirectWrite/Direct2D**. | fondamentale |
| 3 | restype default `c_int` → `GDI_ERROR` (`0xFFFFFFFF`) si legge come **−1, truthy** → il guard non scatta e `create_string_buffer(−1)` lancia un'eccezione **silenziosamente** ingoiata; **17 dei 22 emoji sono oltre U+FFFF** → `GetGlyphOutlineW` ha problemi documentati con i surrogate pair | secondari |

### Percorribile / da scartare

| opzione | dipendenze | esito |
|---|---|---|
| **A. `emoji_png/`** (backend già implementato, primo della catena) | **nessuna** — basta popolare la cartella | i PNG vanno **prodotti una volta** con un rasterizzatore colore (DirectWrite/Direct2D, C#, PowerShell) — **percorribile** |
| **B. font per tag** | **nessuna** | glifi corretti; il **colore** dipende dal backend di disegno di Tk — con Tk 9.0 da provare |
| **C. DirectWrite via ctypes/COM** | **pesante** | funzionerebbe ma viola il vincolo «nessuna dipendenza pesante» — **scartato** |

### Il controllo che decide tutto: il fumetto C

La prova emette **tre** fumetti: **A** (semplici, con PNG) · **B** (complesse, con PNG) · **C** («Controllo senza PNG»).

Se il **fumetto C** rende **già a colori** con Tk 9.0 + Segoe UI Emoji (Tk su Windows fa *font linking* via GDI), **il prototipo PNG non serve affatto** — la soluzione più semplice è *fare niente*. Il prototipo serve **solo** se C esce monocromatico o a quadratini.

---

## 40. MIGRAZIONE A PySide6 — VALUTAZIONE

**Domanda:** sostituire CustomTkinter con PySide6 mantenendo intatto il funzionamento di Isola, senza riscrivere il cervello?

### Risposta: sì per il cervello — è già separato

Verificato nel codice:

| pezzo | righe | import `tkinter`/`customtkinter` |
|---|---|---|
| **14 moduli** (engine, cognizione, conversazione, llm, memoria, pianificatore, azioni, ponte, posizioni, 3 strumenti, impulsi, diagnostica) | **9.273** | **0** (le 2 occorrenze sono commenti: *«nessun import di Tkinter»*) |
| `isola_ui.py` — **Controllore** | ~500 | **0** `ctk.` · **0** `self.after(` · **0** `tag_configure` · **0** `bind` |
| `isola_ui.py` — **Finestra** | ~1.700 | 63 `ctk.` · 14 `after` · 7 `tag_configure` · 7 `bind` |

`import customtkinter as ctk` sta **dentro** `_costruisci_finestra` → il modulo si carica anche senza Tk installato (lo dimostrano i test).

**Il `Controllore` è già toolkit-free:** usa solo callback iniettati (`_mostra_risposta`, `_mostra_stato`, `_mostra_pensiero`) e thread con code. È la parte che coordina pensieri, gate e azioni — già portabile.

### Cosa va riscritto

| Tk / CustomTkinter | PySide6 |
|---|---|
| `self.after(ms, fn)` | `QTimer.singleShot` |
| `bind("<Button-1>")` | segnale `clicked` |
| `CTkTextbox` + `tag_configure` | `QTextEdit` + `QTextCharFormat` |
| `mark_set` / `mark_gravity` | `QTextCursor` — equivalente **non banale** |
| `_inserisci_markup` / `_segmenti` | `QTextCursor` + format per intervallo |
| `tkfont.Font().measure()` | `QFontMetrics.horizontalAdvance()` |
| `CTkScrollableFrame` | `QScrollArea` |
| code + `_tick` polling | **uguale** (o signal/slot) — già thread-safe |

### Due cose che diventano migliori

- **emoji a colori**: Qt disegna con **DirectWrite** → Segoe UI Emoji a colori **nativo**, testo resta testo e copiabile. Il problema GDI/`GGO_COLORPNG` **sparisce**.
- **thread**: l'architettura code + `_tick` già in uso si traduce in Qt senza le trappole di `QObject` cross-thread.

### Costi reali

1. **l'animazione dei pensieri** — il pezzo più delicato e con **meno copertura dai test** (i test verificano la logica, non il rendering): va riverificata a mano
2. **i test** — `tools/test_pannelli.py` (4.069 righe) stubba `customtkinter`/`tkinter` e asserisce su widget: serve uno stub Qt equivalente o `QT_QPA_PLATFORM=offscreen` — **è il costo principale**
3. **la shell** (1.331 righe): `mainloop()` → `app.exec()`
4. **il prototipo emoji** diventa inutile

### Stima

| pezzo | righe | sforzo |
|---|---|---|
| cervello | 9.273 | **0** |
| Controllore | ~500 | quasi tutte portabili |
| Finestra | ~1.700 | **da riscrivere** |
| Shell | ~150 | da adattare |
| Test | porzione | da riscrivere |

### Percorso consigliato

1. **prima separare** `isola_ui.py` → `controllore.py` (nessun UI) + `finestra.py`: passaggio necessario **in ogni caso**, a rischio zero, verificabile con i test attuali
2. poi una **spike** della sola finestra (pensieri + chat) su PySide6, su un ramo a parte
3. poi migrazione pannello per pannello

### La domanda giusta

- **emoji a colori** → probabilmente **no**: Qt le risolve, ma il percorso più corto resta verificare il **fumetto C** con Tk 9.0 — zero riscrittura
- **aspetto o manutenibilità dell'UI** → **sì**, ma è un progetto da settimane, non un refactor
- del **cervello non risolve nulla**: non ha problemi

---

---

## 41. SEPARAZIONE DEL CONTROLLORE DALLA UI (preparazione PySide6)

**Data:** 11-12-2026 · **primo intervento della preparazione** · **CustomTkinter invariato**

| file | versione | righe |
|---|---|---|
| **`isola_controllore.py`** (nuovo) | **0.1.0** | 881 |
| `isola_ui.py` | 0.25.1 → **0.26.0** | 3.184 → **2.357** |
| `ANALISI_riutilizzo_cervello.txt` | 2.5.0 → **2.6.0** | |

### Cosa è stato spostato

Dal blocco `class Controllore` (791 righe) ai nomi di livello modulo che **solo lui** usava:

- costanti: `PAUSA_PENSIERO_MS`, `ATTESA_RIPOSO_MS`, `SINTESI_FILE`, `SINTESI_TEMPERATURE`, `SINTESI_MAX_TOKEN`, `SINTESI_PROMPT`, `SINTESI_TENTATIVI`
- `STATI_INTUIZIONE` (condiviso: vive nel nuovo modulo, **reimportato** da `isola_ui`)
- `_leggi_jsonl` + `json_loads` (usati solo da lui)

**Nessun import di Tk/CustomTkinter** nel nuovo modulo: è la parte che deve poter girare sotto un altro toolkit.

### Compatibilità mantenuta

- `isola_ui.Controllore` **esiste ancora** (re-export) → `from isola_ui import Controllore, TICK_MS` (shell, riga60) e `isola_ui.Controllore(...)` (test) funzionano **senza modifiche**
- i callback (`_mostra_pensiero`, `_mostra_risposta`, `_mostra_stato`) restano iniettati dalla shell, invariati
- la `Finestra` e `_costruisci_finestra` **non sono toccate**
- dipendenza **a senso unico**: `isola_ui` → `isola_controllore` (nessun ciclo)

### Verifica

**ESITO: 569/569** — suite completa, **invariato rispetto a prima dello split**. `costruisci()` end-to-end, pannelli, gate, animazioni, sintesi: tutto al passo.

*Nota di esecuzione:* la prima prova è fallita con i pannelli vuoti — `_leggi_jsonl` usava `json_loads`, che non era stato spostato. Anche `json_loads` è passato nel nuovo modulo; da allora tutto verde.

### Perché è utile anche senza PySide6

- `isola_controllore.py` è testabile senza Tk;
- la migrazione si riduce a riscrivere **solo** `isola_ui.py` (Finestra);
- i nomi condivisi hanno ora una casa unica, senza rischio di cicli.

---

## 42. FINESTRA QT (PySide6) — COLLEGATA AL CONTROLLORE

**Data:** 11-12-2026 · **`isola_finestra_qt.py` 0.1.0** · **CustomTkinter invariata**

> **Non toccati:** cervello · memoria · conversazione · pianificatore · motore azioni.

### Cosa fa

`FinestraQt(QMainWindow)` — stessi pannelli della versione CTk, sopra lo **stesso** `Controllore`:

| pannello | sorgente dati (invariato) |
|---|---|
| SEZ-01 stato | `ctrl.stato()` |
| SEZ-03 pensieri | `ctrl.svuota_pensieri()` + animazione a caratteri (stesso ritmo `ANIM_VEL_MS × ANIM_PASSO`) |
| SEZ-04 provenienza | provenienza del pensiero mostrato |
| SEZ-05/06 casa | `leggi_presenza()` + `HOUSE_ROOMS` — **EMI cliccabile** |
| SEZ-07 azioni | `azioni.current_view()` |
| SEZ-11 chat | `ctrl.invia_in_thread()` |
| SEZ-08/09/10 | `ctrl.intuizioni()` · `ctrl.desideri()` + `sintesi_di`/`chiedi_sintesi` · `ctrl.statistiche_memoria()` |
| SEZ-12 status | riga di servizio |

**Thread:** i callback del Controllore girano su thread propri → emettono **`Signal`** (connessione automatica cross-thread) e lo slot tocca il widget **solo dal thread GUI**. `QTimer` al posto di `after`, stesso `TICK_MS`/`TICK_PANNELLI`.

**Emoji:** testo normale in `QTextEdit` → PySide6 disegna con **DirectWrite** → Segoe UI Emoji a colori, testo selezionabile e copiabile.

**Posizione:** `componi_stato()` è una **funzione pura** che replica le regole FASE 2/3 (nessun default, nessuna sovrascrittura, frase di stato conservata, matrice allineata) — testabile senza finestra.

### Avvio — CustomTkinter resta il riferimento

```
python isola_finestra_qt.py [base_dir]
```

carica la **stessa shell** (`.pyw`) con `SourceFileLoader`, costruisce i pezzi, avvia Controllore e ponte, esegue `app.exec()`. La versione CTk non è modificata.

### Verifica — 580/580

```
modulo Qt presente · il modulo Qt NON importa CustomTkinter
tutti i servizi del Controllore collegati (nessuno mancante)
pannelli presenti (nessuno mancante)
callback del Controllore collegati ai Signal (pensiero, chat, stato)
Qt/posizione: chi non cliccata resta dal FILE
Qt/posizione: il click aggiorna solo Emi
Qt/posizione: senza file si scrive SOLO chi ha cliccato
Qt/posizione: nessuna stanza predefinita
Qt/posizione: la frase di stato è conservata
```

**Nota:** la scansione statica *«nessun import/loader del motore vecchio»* segnalava il nuovo file per via di `SourceFileLoader` — usato per caricare la **shell** `.pyw`, non l'archetipo. La regex è stata ristretta al caricamento di `isola_pensiero`, mantenendo l'intenzione del controllo.

### Limite onesto

**La finestra Qt non è mai stata eseguita:** qui non esistono PySide6 né un display. I test ne verificano il **collegamento** (servizi, pannelli, callback, regole di posizione), non il rendering. È la prima voce della lista delle verifiche pratiche pendenti.

---

## 43. FINESTRA QT — CHIUSURA E PARITÀ DEI PANNELLI

**Data:** 11-12-2026 · **`isola_finestra_qt.py` → 0.2.0** · **CustomTkinter invariata**

### 1. Chiusura pulita — pari alla shell

`spegni_rieppilogo(pezzi, controllore)` replica l'ordine esatto della shell:

```
ciclo_ponte.chiudi() → controllore.chiudi() → conversazione.chiudi()
→ memoria.chiudi() → llm.stop()
```

- chiamato nel **`finally`** di `main()` → gira anche se `app.exec()` esce in modo anomalo;
- `FinestraQt.closeEvent()` → `spegni()` → **ferma i due QTimer + `ctrl.chiudi()`**, con flag `_chiuso` → **idempotente**;
- ogni chiusura in `try/except`: un servizio che fallisce non blocca gli altri.

### 2. Parità dei pannelli

| pannello | regole riprese dalla CTk |
|---|---|
| **INTUIZIONI** | **sintesi in cache** (`sintesi_intuizione`, FASE5) — **mai** il testo grezzo · gruppi `AVAILABLE/RESTING/ARCHIVED` con etichette · `MAX_SCHEDE_INTUIZIONI` · **archiviate chiuse/apse al clic** · nessun taglio |
| **DESIDERI** | `sintesi_di` · `desiderio_escluso` (nessuna attribuzione non verificata) · `chiedi_sintesi` in coda · dedup `casefold()` · `SINTESI_RIGHE` · date `◈ nata` / `↻ aggiornata` / `♪ detta` · contatori `in_attesa`/`esclusi` |
| SEZ-02 | **aggiunto**: `ultima_modalita()` |
| SEZ-04 | **aggiunto**: i **9 dot** di `CHIAVI_PROVENIENZA` (on/warn/off) |
| SEZ-07 | `current_view()` + `[n/total]` |
| SEZ-11 | chat con campo di invio e stato vuoto |
| SEZ-10 | `statistiche_memoria()` |

### Test — 604/604 (prima 580)

24 verifiche nuove: chiusura (helper · copre ponte/Controllore/conversazione/memoria/LLM · `finally` · `closeEvent` · idempotente) · INTUIZIONI (sintesi, gruppi+limite, archiviate, nessun taglio) · DESIDERI (sintesi+esclusioni, coda, dedup+limite, date, contatori) · SEZ-02/04/07/10/11.

### Cosa resta da verificare sul PC reale

**Tutto il rendering** — qui non esistono PySide6 né un display:

- emoji a colori (DirectWrite) · animazione dei pensieri
- flusso reale chat → `Controllore` → risposta
- pannelli con dati veri (intuizioni, desideri, memoria)
- **chiusura pulita** in esecuzione: `python isola_finestra_qt.py`

---

## 44. FINESTRA QT — CLIC SU UNA STANZA: ETICHETTA CANONICA

**Data:** 11-12-2026 · **`isola_finestra_qt.py` 0.2.0 → 0.2.1** · **1 sola funzione toccata**

### Il difetto

`_set_stanza()` passava a `scrivi_posizione()` il **`room_id`** (chiave di `HOUSE_ROOMS`), mentre `componi_stato()` deve ricevere l'**etichetta canonica** (`HOUSE_ROOM_NAMES`).

Per6 stanze i due valori coincidono, per **2 no**:

| id (`HOUSE_ROOMS`) | etichetta (`HOUSE_ROOM_NAMES`) |
|---|---|
| `camera` | **camera da letto** |
| `giardino` | **giardino d'inverno** |

Conseguenze per quei due clic:
1. nel file finiva `Emi si trova in camera.` → la **validazione** (stessa del gate) lo rifiuta → posizione **sconosciuta**;
2. `scrivi_posizione()` non trovava l'etichetta in `HOUSE_ROOM_NAMES` → **cancellava `emi_room`** dalla matrice.

### La fix

```python
etichetta = HOUSE_ROOM_NAMES.get(room_id, "")
if not etichetta:
    return                      # id sconosciuto: nessuna scrittura
scrivi_posizione(uploads, chi, etichetta)
```

**Nessuna mappa nuova**: si usa la corrispondenza già esistente. Un id non riconosciuto non scrive nulla (nessun default).

### Verifica — 649/649 (prima 604)

Per **ciascuna delle8 stanze**:

```
clic camera:     etichetta canonica 'camera da letto' nel file
clic camera:     la posizione di Isola NON cambia
clic camera:     etichetta accettata dalla validazione
clic camera:     emi_room aggiornata a 'camera'
clic camera:     room invariata ('cucina')
clic giardino:   etichetta canonica 'giardino d'inverno' nel file
… (idem per le altre6)
id grezzo 'camera' -> etichetta NON valida: serve la conversione
_set_stanza: converte l'ID nell'etichetta canonica
corrispondenza: 8 stanze, 8 etichette · ogni id ha la sua etichetta
```

35 verifiche nuove. Le funzioni pure sono estratte con `ast` ed eseguite direttamente (qui non c'è PySide6): `componi_stato` e `scrivi_posizione` vengono provate **sul serio**, non solo lette.

---

## 45. FINESTRA QT — FOGLIO DI STILE DELLE PILLOLE

**Data:** 11-12-2026 · **`isola_finestra_qt.py` 0.2.1 → 0.2.2** · **1 riga**

### Il difetto

Nel ramo **attivo** di `_stile_pillola()` l'ultima parte della concatenazione **non è un `f-string`**:

```python
"border-radius: 12px; padding: 3px 8px; }}"      # stringa letterale
```

In un `f-string` `}}` diventerebbe `}`; qui invece resta **letterale** → la regola si chiudeva con `}}`, parentesi non bilanciata e CSS invalido (la pillola attiva perdeva lo stile).

Il ramo **inattivo** era corretto: la sua ultima parte è una stringa semplice con una sola `}`.

### La fix

```python
"border-radius: 12px; padding: 3px 8px; }"
```

con un commento che spiega il perche', cosi' la stessa trappola non ritorna.

### Verifica — entrambi i rami (funzione estratta con `ast` ed eseguita)

```
stile attivo:   parentesi bilanciate (1) · nessuna doppia · apertura e chiusura corrette · regole presenti
stile inattivo: parentesi bilanciate (2) · nessuna doppia · apertura e chiusura corrette · regole presenti
stile: attivo e inattivo sono diversi
```

**9 verifiche nuove → 658/658** (prima 649).

---

## 46. FINESTRA QT v0.4.0 — MIGLIORI DELLA 0.3.0

**Data:** 11-12-2026 · **`isola_finestra_qt.py` 0.2.2 → 0.4.0**

> La versione condivisa (0.3.0) è arrivata **troncata**: si ferma a metà del foglio di stile, quindi **la classe della finestra non è arrivata**. Sono state applicate **solo** le migliorie effettivamente presenti.

### Applicate

| miglioria | perché conta |
|---|---|
| **palette `QT_*` propria** | in `isola_ui` **`TESTO` è il FONDO** delle aree di testo, non il colore del testo → usarlo come colore rendeva il testo **invisibile**. Le costanti della finestra ora puntano alla palette Qt (`QT_TESTO`, `QT_BG`, `QT_ACCENTO`…) |
| **`_mostra_stato` → status bar** | i messaggi di servizio finivano in **SEZ-01** e venivano **sovrascritti dal tick** ogni 3 s |
| **`GEOMETRIA` 1480×940** | allineata al mockup |

### NON portati (assenti nella condivisione)

layout a card con **un solo QSS per oggetto** · **FlowLayout** delle pillole · **fumetti** a scorrimento · **tab segmentati** · `FONT_UI`/`FONT_MONO`.

### Verifica — **658/658** (invariato)

Palette e status bar non toccano nessuna asserzione: servizi, pannelli, callback, regole di posizione, chiusura, stili pillole, INTUIZIONI/DESIDERI — tutti verdi.

**Per completare:** serve il resto del file (da `class FinestraQt` in poi) — meglio copiarlo in `public/files/` che incollarlo.

---

## 47. FINESTRA QT — LA VERSIONE DI EMI DIVENTA IL PERCORSO PRINCIPALE

**Data:** 14-12-2026 · **`isola_finestra_qt_modificato.py` 0.3.0 (1305 righe) → percorso principale, promosso a 0.4.0** · **`isola_finestra_qt.py` resta come RIFERIMENTO (v0.4.0, 941 righe)**

Repo reso pubblico → clonato → **sintassi OK** → copiato nel progetto.

### Cosa contiene la sua versione (e la nostra no)

| componente | |
|---|---|
| **QSS globale** | un solo foglio di stile per tutto, niente stili sparsi |
| **FlowLayout** | le pillole vanno a capo da sole (esempio ufficiale Qt, ridotto) |
| **Pillola** | classe vera: bordo, pallino, spia, clic su EMI |
| **fumetti** | `QLabel` `fumetto_isola` / `fumetto_tu`, larghezza calcolata (72%) |
| **tab segmentate** | `QPushButton` `segmento` con `:checked` |
| **orario del pensiero** | in font mono con `QTextCharFormat` |
| **scrollbar sottili** | 8px, handle arrotondato |
| `_ripolisci()` | riapplica il QSS dopo un cambio di proprietà dinamica |
| `_dimensiona_fumetto()` / `_larghezza_fumetto()` / `_scorri_in_fondo()` / `eventFilter()` | dimensionamento e scroll dei fumetti |

### Verifica delle regole verificate in precedenza

| regola | esito |
|---|---|
| `componi_stato()` | **IDENTICA carattere per carattere** |
| `scrivi_posizione()` | identica, +2 righe vuote |
| regole FASE 2/3 (nessun default, «dal FILE», «posizione non verificata», «Non sta compiendo», `del dati[campo]`) | **tutte presenti** |
| callback del Controllore (`_mostra_pensiero`/`_mostra_risposta`/`_mostra_stato`) | **collegati** |
| `spegni()` / `closeEvent()` / `spegni_rieppilogo()` (ponte → Controllore → conversazione → memoria → LLM) | **presenti** |
| `Pillola.cliccata` Signal | **nuovo, giusto** (il clic su EMI emette) |
| `HOUSE_ROOM_NAMES` per l'etichetta canonica | **presente** |

**ESITO: 658/658** — suite completa, invariata.

### Differenze notate

- `GEOMETRIA` via `_c()` (il default non si applicava mai) → nel suo file è `1480x940` fissato: **corretto**
- `isola_ui v0.8.0` citato nella docstring → il modulo reale è **0.22.0**: indicazione da chiarire, non è un difetto
- `QEvent, QPoint, QRect, QSize, QButtonGroup, QGridLayout, QLayout, QSizePolicy, QStackedWidget, QTextCharFormat, datetime` importati: alcuni usati, altri no — pulizia futura, nessun impatto

---

## 48. UI DEFINITIVA — la shell lancia PySide6

**Data:** 14-12-2026 · **`isola_customtkinter.pyw` 0.13.9 → 1.0.0** · **`isola_finestra_qt_modificato.py` 0.4.0 (entry unico)** · **eliminato `isola_finestra_qt.py`**

### Flusso d'avvio ora

```
python isola_customtkinter.pyw
  -> costruisci()            UNICO punto di creazione dei servizi
       IsolaLLM, Memoria, Conversazione, Cognizione,
       Controllore (da isola_controllore), Azioni, Pianificatore,
       Ponte, CicloPonte
  -> isola_finestra_qt_modificato.avvia_applicazione(pezzi)
       QApplication -> FinestraQt(controllore) -> installa i callback
       _mostra_pensiero / _mostra_risposta / _mostra_stato
       controllore.avvia() + ciclo_ponte.avvia() -> app.exec()
  -> finally: finestra.spegni()  (timer + Controllore)
             spegni_rieppilogo() (ponte -> Controllore -> conversazione
                                  -> memoria -> llm.stop())
```

### Modifiche

| file | cosa |
|---|---|
| `isola_customtkinter.pyw` | rimosso `from isola_ui import _costruisci_finestra`, la creazione della finestra CTk, la diagnosi markup e `finestra.mainloop()`; `Controllore` importato da `isola_controllore`; PySide6 importato **dentro `main()`** → `costruisci()` resta senza toolkit |
| `isola_finestra_qt_modificato.py` | rimossi `carica_shell()` e `main()`; `main()` → **`avvia_applicazione(pezzi)`** (riceve i servizi già costruiti); rimossi gli import `importlib` morti; `QApplication.instance() or QApplication(...)` |
| **`isola_finestra_qt.py`** | **ELIMINATO** (prima versione Qt, 941 righe, sostituita) |
| `tools/test_pannelli.py` | 4 blocchi ripuntati al file Qt superstité + nuovo blocco **«avvio definitivo»** (19 verifiche) + blocco QSS/pillole riscritto (17 verifiche) |

### Perché non ci sono doppie istanze

Prima: la shell costruiva i servizi **e** il modulo Qt, con il suo `main()`, li ricaricava da `.pyw` (`SourceFileLoader` + `costruisci()`): due processi vivi, due SQLite, due gestori LLM. Ora il modulo Qt **non costruisce nulla** — verifica: `.costruisci(` e `= costruisci(` sono **assenti** nel file Qt.

### Verifiche eseguite (686/686)

**Blocco «avvio definitivo» — 19:**
```
shell: nessun richiamo alla finestra CustomTkinter
shell: nessun mainloop Tk
Qt: non ricarica la shell (nessuna seconda costruzione)
shell: costruisci() definito una volta sola · main() usa costruisci()
Qt: non costruisce servizi, li riceve gia' fatti
Qt: avvia_applicazione(pezzi) e' il punto di ingresso
shell: lancia la finestra Qt
costruisci(): nessun toolkit (testabile senza PySide6)
shell: Controllore importato da isola_controllore
chiusura: un solo helper · invocata dopo app.exec(), anche su uscita anomala
chiusura: spegne ciclo_ponte / conversazione / memoria / llm
isola_finestra_qt.py rimosso (sostituito)
isola_ui: nessun import di toolkit a livello di modulo
```

**Blocco QSS/pillole — 17:** il QSS viene **reso ed eseguito** (ast, senza PySide6): parentesi bilanciate, nessuna `}}`, 8 selettori chiave (`pillola[stato=on|warn|casa]`, `fumetto_tu/isola`, `invia`, `segmento:checked`, scrollbar); `Pillola.imposta()` ripulisce **solo** se lo stato cambia, Signal `cliccata` vincolato a `cliccabile` + tasto sinistro; `FlowLayout` con `hasHeightForWidth`.

**Invariati e ancora verdi:** `costruisci()` end-to-end, gate di presenza, FASE 2/3/4/5/6/7/7b/7c/8, mappe casa, animazioni, provenienza, sintesi, download/registro.

### Cosa resta CustomTkinter (e perché non l'ho cancellato)

`isola_ui.py` = 2.357 righe → **644 condivise** (costanti, regole, `sintesi_intuizione`, `_data_leggibile`, lette dalla finestra Qt) + **1.713 di finestra CTk**.

Quelle 1.713 righe **non sono più raggiungibili dall'app** (verificato), ma sono ancora l'oggetto di **173 asserzioni** della suite sui pannelli. Cancellarle adesso significherebbe **azzerare la copertura UI** senza averne un'altra. La cancellazione va fatta **dopo** il porting di quei test su Qt — che qui non posso eseguire (manca PySide6).

**Da fare sul tuo PC — prima vera prova Qt:**

```
pip install PySide6
python isola_customtkinter.pyw
```

Portami console + screenshot: verifico avvio, chat, pannelli, posizioni, emoji a colori e chiusura.

---

## 49. TAB MEMORIA — ETICHETTE UMANE E STATI IN RIGHE DISTINTE

**Data:** 14-12-2026 · **solo `isola_finestra_qt_modificato.py` 0.4.0 → 0.5.0**

### Cosa è cambiato

Prima il pannello iterava `stats.items()` e mostrava le chiavi interne, incluso `per_stato` come dizionario Python stampato a schermo.

Ora `_aggiorna_memoria()` rende **gruppi** con **nomi comprensibili** e **descrizioni brevi**; il conteggio è sempre a destra, in `mem_valore`.

| chiave del Controllore | ora si legge | descrizione |
|---|---|---|
| `messaggi` | **Messaggi conversazionali** | battute di Isola ed Emi conservate in SQLite |
| `pensieri` | **Pensieri archiviati** | pensieri autonomi nel flusso interiore (JSONL) |
| `intuizioni` | **Intuizioni totali** | intuizioni nate dai pensieri, di ogni stato |
| `desideri` | **Desideri non archiviati** | intuizioni con categoria DESIDERIO ancora aperte |
| `tracce_aperte` | **Tracce nello stato interiore** | dubbi e direzioni che Isola tiene aperti |
| `per_stato` | **INTUZIONI PER STATO** — 3 righe | DISPONIBILI · A RIPOSO (RESTING) · ARCHIVIATE |

Gruppi: **MEMORIA CONVERSAZIONALE · ARCHIVIO COGNITIVO · STATO INTERIORE** (+ sezione stati).

### Regole difensive

- gli **stati a zero restano visibili** (mai spariti come «nessun dato»)
- una chiave che `statistiche_memoria()` aggiunge e che non ha nome noto finisce in **ALTRI CONTEGGI**, non nascosta
- un **stato inatteso** nell'archivio viene mostrato come tale, senza inventare traduzioni
- un contenitore (dict/list) non viene mai stampato grezzo: si mostra il conteggio o `—`
- una chiave **assente** non viene riempita con uno zero finto

### Stile invariato

Nessun colore nuovo: `scheda`, `scheda_testo`, `scheda_date`, `mem_valore`, `gruppo`, più le tinte già presenti (`QT_VERDE` / `QT_ACCENTO` / `QT_OFF`).

### Verifica — **709/709** (prima 686), 23 nuove

Il metodo è stato **eseguito davvero** con stub minimi di QLabel/QFrame/layout e il `statistiche_memoria()` finto — non solo letto:

```
numeri a schermo: ['12','480','5','0','1','2','0','3','7','3']
```

- 5 etichette umane presenti · 4 chiavi tecniche **non** mostrate come nome
- 3 gruppi presenti · sezione INTUZIONI PER STATO · 3 righe di stato
- `per_stato` **non** presente come dizionario Python
- **RESTING = 0** e **Desideri = 0** visibili
- descrizioni (SQLite / JSONL / DESIDERIO) presenti
- chiave sconosciuta mostrata · nessun contenuto grezzo a schermo

**Non toccati:** `statistiche_memoria()`, Controllore, SQLite, JSONL, altri archivi, comportamento di Isola.

---

## 50. FINESTRA QT — RIPRISTINO ASSI TONALITÀ E CATEGORIA

**Data:** 14-12-2026 · **`isola_finestra_qt_modificato.py`** · riferimento: `_aggiorna_assi()` di `isola_ui.py`

### Cosa è stato ripristinato

Nella card **STATO** in alto a sinistra sono state riportate le due barre informative scomparse durante la migrazione:

| asse | elementi visualizzati | fonte dati |
|---|---|---|
| **TONALITÀ** | icona (`EMOTION_ICON`), nome in maiuscolo, colore del pensiero, barra proporzionale | `EMOTION_WEIGHT.get(emozione, 1) * 3 / 15.0` |
| **CATEGORIA** | icona (`INTUITION_ICON`), nome + `%` + tendenza, colore (`INTUITION_COLOR`), barra proporzionale | `ctrl.cognizione.get_category_stream_stats(categoria)` |

- **Nessun valore inventato:** se non esistono dati o il pensiero non ha tonalità/categoria, le icone restano `·`, i nomi `—` e le barre vuote (`QT_BORDO`).
- **Sincronizzazione:** gli assi si aggiornano nel momento in cui il pensiero viene prelevato e mostrato (`_prossimo_pensiero`) e nel ciclo pannelli (`_aggiorna_pannelli`).

---

## 51. FINESTRA QT — ANIMAZIONI DI SCRITTURA (CHAT, PENSIERI, COORDINAMENTO)

**Data:** 14-12-2026 · **`isola_finestra_qt_modificato.py` → 0.6.0** · **`ANALISI_riutilizzo_cervello.txt` → 2.15.0**

### 1. CHAT (`SEZ-11`)

- **Indicatore «Isola sta scrivendo»:** mostrato all'invio del messaggio (`_mostra_indicatore`), animato ogni 400 ms (`·`, `· ·`, `· · ·` via `_anima_indicatore`), rimosso automaticamente all'arrivo della risposta (`_su_chat` → `_togli_indicatore`) o se il thread termina senza risposta in `_tick()`.
- **Scrittura progressiva nel fumetto:** `_su_chat()` non inserisce più l'intero testo in un colpo, ma accoda in `_coda_chat` e avvia `_prossima_risposta()` → `_scrivi_fumetto()`, rivelando `ANIM_PASSO` (4) caratteri ogni `ANIM_VEL_MS` (16 ms) con pausa `ANIM_PAUSA_MS` (320 ms) tra i blocchi.
- **Formattazione, allineamento e scorrimento:** i segmenti markdown (`**grassetto**`, `*corsivo*`, `***entrambi***`) vengono convertiti in HTML minimale (`<b>`, `<i>`, `<br>`) unendo i frammenti consecutivi con lo stesso tag; la larghezza finale del fumetto è fissata subito da `_testo_pieno` (nessun tremolio orizzontale), mentre l'altezza cresce con `_testo_visibile` attivando `_scorri_in_fondo()`.

### 2. PENSIERI DI ISOLA (`SEZ-03`)

- **Rivelazione frase per frase:** `_aggiungi_pensiero()` spezza il pensiero con `spezza_frasi()` (soglia `LUNGHEZZA_FRASE = 160`) e segmenta il markup con `_segmenti()`.
- **Pause di lettura:** al termine di ciascuna frase (`fine >= totale`), `_rivela_blocco()` va a capo (`\n`), lascia la frase visibile a colore pieno e attende `pausa_lettura(totale)` (2.500–9.000 ms proporzionali alla lunghezza) prima di scrivere la frase successiva sotto.
- **Sostituzione senza cronologia:** `_coda_mostra.clear()` mantiene in attesa solo l'ultimo pensiero arrivato e `_prossimo_pensiero()` pulisce `area_pensieri` (`clear()`) solo quando inizia il nuovo pensiero.

### 3. COORDINAMENTO CHAT / PENSIERI

- Sia `_prossimo_pensiero()` sia `_rivela_blocco()` verificano `self.ctrl.sta_scrivendo or self.ctrl.cognizione.chat_attiva or self._chat_animando`.
- Se un pensiero arriva durante la chat (o mentre un fumetto si sta ancora scrivendo), resta in `_coda_mostra` senza creare cicli di attesa duplicati (`_attesa_pensiero`) e parte al termine della chat.
- Se la chat inizia mentre un pensiero è a metà frase, `_rivela_blocco` si sospende agli indici `(blocchi, indice, pos)` correnti e riprende dal punto esatto appena la chat termina, senza perdere alcun carattere.

### Verifiche eseguite — **751/751** (prima 709)

- **Blocco `7uu` (17 verifiche):** assi `TONALITÀ` e `CATEGORIA` con dati reali, assenza di dati (`—` e barra azzerata), categoria senza statistiche, aggiornamento sincronizzato col pensiero.
- **Blocco `7vv` (25 verifiche):** creazione fumetto utente, indicatore «Isola sta scrivendo» e sua animazione/rimozione, scrittura progressiva a passi di 4 caratteri, preservazione di `<b>` e `<i>`, scorrimento automatico, spezzettamento in frasi con `pausa_lettura` (4.635 ms), sostituzione del pensiero precedente senza cronologia, attesa durante `_chat_animando` senza timer duplicati, sospensione a metà frase e ripresa esatta a fine chat.

---

## 52. FINESTRA QT — MARKUP DEI FUMETTI (grassetto e corsivo davvero resi)

**Data:** 14-12-2026 · **`isola_finestra_qt_modificato.py` 0.6.0 → 0.6.1** · **`ANALISI` → 2.16.0**

### Il problema

I fumetti nascevano come `QLabel` in **`PlainText`**: il markdown di Isola (`**grassetto**`, `*corsivo*`) compariva come testo, con gli asterischi visibili.

### Cosa è stato fatto (solo presentazione)

| pezzo | ruolo |
|---|---|
| `_blocchi_markup(testo)` | i blocchi si segmentano **una volta sola** e sono gli stessi usati dal fumetto e dalla scrittura progressiva: niente doppi passaggi che appiattirebbero i tag |
| `_segmenti_locali` | parser di riserva con le 4 regole (`***`→`mBI`, `**`→`mB`, `__`→`mI`, `*`→`mI`): prima il fallback restituiva il testo **grezzo**, quindi gli asterischi ricomparivano se `isola_ui` non era disponibile |
| `_fetta_segmenti` | taglia l'intervallo **[pos, fine) preservando il tag**: l'animazione rivela pezzi già formattati, mai il markdown |
| `_html_da_segmenti` | `(pezzo, tag)` → HTML `<b>` / `<i>` / `<b><i>`, unisce i frammenti contigui con lo stesso tag (`<b>pa</b><b>rola</b>` → `<b>parola</b>`) e fa **escape** del testo: `<script>` nel messaggio non viene interpretato |
| `_aggiungi_fumetto` | sceglie `RichText` **solo** se c'è markup, altrimenti lascia `PlainText`; `_testo_pieno` senza delimitatori → **larghezza fissa subito**, nessun salto di dimensione mentre si scrive |
| `_aggiorna_testo_fumetto` | unico punto che scrive nel fumetto, sia a riposo sia a ogni passo dell'animazione |

Mantenuti: testo selezionabile (`TextSelectableByMouse`), colori/QSS, allineamento Isola a sinistra / Tu a destra, dimensionamento e scroll automatico.

### Verifiche — **775/775** (prima 751), 24 nuove nel blocco `7ww`

```
fallback: **t** -> mB · *t* -> mI · ***t*** -> mBI · __t__ -> mI
fallback: testo normale senza tag · nessun delimitatore resta nel testo
grassetto reso <b> · corsivo reso <i> · combinato reso <b><i>
__vecchio__ reso <i> · testo normale conservato
nessun delimitatore visibile nel markup
fumetto con markup usa RichText · senza markup resta PlainText
fumetto sempre selezionabile col mouse
a inizio animazione nessun asterisco visibile
scrittura progressiva attiva (4 car) · animazione completata (18 passi)
NESSUN frame intermedio mostra delimitatori (18 frame)
larghezza del fumetto non cambia durante l'animazione
tag HTML nel testo sono sfuggiti, non eseguiti
```

**Non toccati:** prompt, generazione delle risposte, motore cognitivo, Controllore, archivi.

---

## 53. RITORNO AL PUNTO DI PARTENZA + `active_episode` solo in display

**Data:** 14-12-2026 · **`isola_controllore.py` 0.2.0** · **`isola_customtkinter.pyw` 1.1.0** · **`ANALISI` 2.17.0**

### 1. `active_episode`: mai il codice tecnico a schermo

| percorso | prima | ora |
|---|---|---|
| chat di Emi (`_inoltra`) | `_mostra_stato("Azione non avviata: {reason}")` | `event.display` in chat; `reason` solo in log |
| ponte (`_applica_esito`) | `event.display if ok else event.reason` | sempre `event.display`; `reason` in log |
| **rumore** (`_pianifica_rumore`) | `event.reason` in chat | se `reason == "active_episode"` → **nessun messaggio** (stava già facendo qualcosa), solo log; gli altri rifiuti mostrano `display` |

### 2. Il ritorno è un passo vero dello stesso episodio

Nuova funzione `prepara_ritorno(testo, outcome, partenza)` nel Controllore, chiamata **solo** nel ramo `azione` di `_inoltra`:

- individuata la destinazione dall'**ultimo** passo `intent="muovi"` con `meta["luogo"]` valido (i passi locali non contano — regola FASE 5);
- se la destinazione ≠ stanza di partenza, aggiunge in coda al piano
  `{"testo": "Torno in {etichetta}.", "intent": "muovi", "luogo": {etichetta}, "durata": 3.0}`;
- il passo entra nello **stesso episodio** → `_aggiorna_stanza()` muove Isola e aggiorna `isola_stato_corporeo.txt` + matrice con le regole già verificate;
- se c'è un `imprevisto`, il passo viene aggiunto anche a `passi_dopo`, altrimenti il rientro si perderebbe.

**Quando NON si aggiunge:**

| caso | perché |
|---|---|
| Emi scrive «resta lì / rimani / non tornare» | vuole che resti dove è arrivata |
| «raggiungimi / vieni qui / obiettivo: raggiungere Emi» | lo scopo **è** raggiungere |
| il piano non si allontana, o l'ultimo `muovi` riporta già alla partenza | nessuna duplicazione |
| posizione di partenza ignota o non riconosciuta | mai inventare una stanza |
| **iniziative autonome nate dai rumori** | passano da `_pianifica_rumore`, che non chiama `prepara_ritorno` |

### 3. Verifiche — **804/804** (prima 775), 29 nuove nel blocco `7ss`

```
ritorno verso: 'soggiorno' · un solo passo in più
il ritorno è intent=muovi verso la partenza · testo in prima persona
nessun ritorno se non si lascia la stanza · nessun doppio ritorno
Emi chiede di restare → nessun ritorno · raggiungere Emi → nessun ritorno
obiettivo 'raggiungere' → nessun ritorno · partenza ignota → nessun ritorno
ritorno presente anche dopo l'imprevisto
destinazione letta solo dai passi muovi · i passi locali non spostano
Isola è tornata alla partenza (motore azioni REALE + file)
la posizione di Emi non è stata toccata dal ritorno
chat: mostrato event.display · event.reason MAI visibile
chat: nessun messaggio tecnico nella barra di stato
rumore + active_episode: NESSUN messaggio
rumore: gli altri rifiuti mostrano display · mai il codice
iniziativa autonoma: nessun ritorno pianificato
```

Il rientro è stato eseguito con l'**engine reale** (`IsolaActionEngine`, episodio portato a termine) leggendo poi `isola_stato_corporeo.txt`: Isola risulta di nuovo in `soggiorno`, con la riga di Emi intatta.

**Non toccati:** motore cognitivo, pianificatore, SQLite, JSONL, prompt, gate di presenza.

---

## 54. PULIZIA DI `isola_customtkinter.pyw` (1.1.0 → 1.1.1)

**Data:** 14-12-2026 · **1 solo file toccato** · **`ANALISI` → 2.17.1** · **comportamento invariato**

### Rimosso

| voce | perché |
|---|---|
| `try: Controllore(..., azioni=azioni) / except TypeError:` | difendeva da `isola_ui.py v0.5.0`, che non aveva il parametro `azioni`. `Controllore` vive ora in `isola_controllore.py` e lo accetta sempre |
| fallback di charset allo statuto dall'archivio storico | lo statuto attivo è solo il prompt `04_` in `uploads/prompts/`; leggere un file morto era un secondo canale |
| import inutilizzato | nome mai più usato |

### Aggiornati (sola documentazione interna)

- **docstring**: tolte la sezione „UI DEFINITIVA — 1.0.0", la prosa sul file delle chat di prima e la coda „FASE 5 … ANALISI v1.9.0"; ora `UI`, `WIREFRAME`, `PROIEZIONE DELLA CRONOLOGIA`, `USO`;
- **commenti**: „funzioni pure del nucleo" (via il rimando al `MOTORE`), „componenti facoltativi" (via „FASE 6"), „coordinazione: creata più SOTTO, dopo le azioni", „ponte, azioni, pianificatore", e i due riferimenti rimasti alla fase numerata.

### Intatto, come richiesto

`TICK_MS` · `NOME_PROIEZIONE_CTK` · `CicloPonte` (percezione, rumore, audit, `prepara_ritorno` non chiamato) · import facoltativi (`try/except` con i flag `*_DISPONIBILE`) · creazione dei servizi in `costruisci()` (una sola istanza di memoria, LLM, Controllore, ponte).

### Verifiche — **808/808** (prima 804)

```
nessun fallback sulla firma vecchia di Controllore
Controllore creato in UN punto, con azioni=azioni
import inutilizzato rimosso
rimosso il canale storico dello statuto
nessun riferimento superato in docstring e commenti
```

- il test che **riproduceva** `isola_ui.py v0.5.0` è stato sostituito: verificava un ramo volontariamente eliminato, e sarebbe rimasto verde solo tenendo il codice morto;
- **`costruisci()` eseguito due volte** in una cartella temporanea: 12 servizi creati, `controllore.azioni is azioni`, nessun import rimosso ancora referenziato;
- **statuto**: con `uploads/prompts/04_owui_prompt_STATUTO…txt` presente → caricato (**31 caratteri letti**); con il solo file storico → `charter` **vuoto** (il fallback non c'è più, come richiesto);
- avvio Qt: invariato — la suite verifica che la shell lanci la finestra senza secondi costruttori (`shell: lancia la finestra Qt` ✓, `construisci(): nessun toolkit` ✓).

---

## 55. TELEMETRIA `MUOVI` — perché Isola cambia stanza

**Data:** 14-12-2026 · **solo `isola_azioni.py` 0.8.1 → 0.8.2** · **`ANALISI` → 2.18.0**

Strumento di **diagnosi**, non una funzionalità di Isola. Serve a rispondere a una domanda che i log precedenti non permettevano di verificare: *«Emi era in bagno con Isola, il phon era in mano a Emi, perché Isola è andata in soggiorno?»*

### Cosa registra

Per **ogni** passo con `intent="muovi"`, una riga di log:

```
piano      MUOVI #5/5 | luogo=' divano ' -> soggiorno | testo='Torno vicino a Emi.'
esecuzione MUOVI #5/5 | luogo=' divano ' -> soggiorno | testo='Torno vicino a Emi.'
```

| campo | perché |
|---|---|
| `luogo=%r` | valore **grezzo** tra apici: si vedono stringa vuota `''`, spazi `' divano '`, nomi che non sono stanze `'sgabuzzino'` |
| `-> stanza` / `-> NON MOSSA` | cosa ne ricava la regola FASE 5: se `NON MOSSA`, quel passo non sposta nulla |
| `testo=%r` | il **testo completo** del passo: rivela l'intenzione del modello (andare a prendere un oggetto? cambiare scena? riempire il numero di passi?) |
| `#n/totale` | posizione nell'episodio, così il log si confronta col piano |
| **`piano` vs `esecuzione`** | due fonti per lo stesso passo: cosa il piano **intendeva** (alla creazione dell'episodio, visibile anche se l'episodio viene annullato o interrotto da un imprevisto) e cosa è stato **applicato** davvero |

### Garanzie

- **log puro**: non legge né scrive stato, non partecipa ad alcuna decisione; i passi con `intent` diverso da `muovi` non producono righe (un `prendi` con `luogo="bagno"` resta zitto);
- `try/except` interno: un errore nel log **non può** fermare un'azione (`LOGGER.debug` di riserva);
- **pianificatore, prompt e regole delle azioni: nessun tocco.**

### Verifiche — **823/823** (prima 808), 15 nuove nel blocco `telemetria muovi`

Piano costruito apposta con tutti i casi ambigui (5 passi: `muovi` valido, `prendi` con stanza, `muovi` con luogo vuoto, `muovi` con luogo inesistente, `muovi` con `' divano '`):

```
piano: 4 righe (solo intent=muovi)
piano: il passo prendi NON genera riga MUOVI
piano #1 esatta: piano MUOVI #1/5 | luogo='cucina' -> cucina | testo='Mi alzo dallo sgabello.'
piano: luogo vuoto visibile come stringa vuota (luogo='' -> NON MOSSA)
piano: luogo non di stanza NON MOSSA (luogo='sgabuzzino' -> NON MOSSA)
piano: luogo grezzo con spazi, alias risolto (luogo=' divano ' -> soggiorno)
esecuzione: 4 righe · indici 1-based allineati al piano
esecuzione: il passo prendi non appare mai
posizione finale decisa dalla regola, non dal log (soggiorno)
scrittura di posizione invariata (Emi intatta)
si muovono SOLO i due muovi validi
meta assente/rotto: nessun errore, nessuna riga di troppo
```

### Come si usa

Il prossimo messaggio di Emi che genera un'azione produrrà nel log le righe `piano MUOVI …`: da lì si capisce se Gemma ha scritto `luogo='soggiorno'` perché vuole un viaggio, o ha messo un arredo/una stanza a caso per riempire i passi richiesti dal prompt.

**Nota:** essendo cambiato `isola_azioni.py`, il suo sha cambia → nella preview comparirà col contrassegno **NUOVO**: è il file da scaricare.

---

## 56. DIARIO DELLE DISCUSSIONI — il numero è della conversazione

**Data:** 14-12-2026 · **`isola_strumento_memoria_cognitiva.py` 0.1.0 → 0.2.0** · **`ANALISI` → 2.19.0**

### Il problema

`save_or_update_log(content, numero, …)` usava il `numero` **scritto dal modello** per scegliere il nome del file:

- ogni salvataggio poteva finire in un file diverso (`_3.md`, poi `_7.md`);
- due conversazioni nello stesso giorno non erano distinguibili in modo affidabile;
- il numero non era mai "della conversazione".

### Dove nasce una conversazione (ricerca nel codice)

**Un id di conversazione non esiste.** `isola.db` ha una cronologia unica (tabella `messaggi`, colonna `origine`, nessuna sessione), e la finestra — né in CustomTkinter né in Qt — ha un comando "nuova chat". Quindi gli indicatori reali e affidabili sono due, e il tool li usa entrambi:

| segnale | caso |
|---|---|
| **istanza nuova del tool** | l'app riparte: `Tools()` vive dentro `costruisci()`, una copia per esecuzione |
| **pausa dall'ultimo scritto** | **3 ore**, la stessa soglia che `check_awakening` usa per dire «era veglia immediata» vs «ho dormito»: sotto → stessa conversazione, sopra → conversazione nuova |

Inoltre un hook esplicito, `nuova_conversazione()`, per quando l'app avrà un confine netto: **vince sull'euristica**, anche a distanza di un minuto.

### Come funziona adesso

```
identita_discussione(data):
    se già legato  → riusa lo stesso file            (nessun incremento per salvataggio)
    se ripartenza e pausa ≤ 3h → riaggancia il file più recente
    altrimenti → discussione_<data>_<max_del_giorno + 1>.md
```

- `numero` resta fra i parametri (compatibilità con chi lo passa) ma è **ignorato**;
- rimosso dallo **schema** registrato nello shell → Gemma non lo chiede più, non lo inventa;
- il messaggio restituito dice il numero reale: *«Memoria salvata nel file discussione_14-12-2026_2.md (conversazione 2 del 14-12-2026)»*;
- `read_log_file(data, numero)` → `numero` **opzionale** (nel corpo già esisteva il fallback a 1); accetta come prima il nome completo;
- **formato file, append, `list_memories`, `find_memory_by_keyword`: invariati. Nessuna migrazione, motore cognitivo intatto.**

### Verifiche — **843/843** (prima 823), 20 nuove nel blocco `diario: identita' conversazione`

I due casi richiesti esplicitamente, eseguiti su cartella temporanea:

```
primo salvataggio -> discussione_14-12-2026_1.md · un solo file creato
nessun nuovo file a ogni salvataggio (dopo 3 salvataggi: solo _1.md)
i tre aggiornamenti stanno tutti nello stesso file
il numero passato dal modello non crea file diversi   (numero=7, numero=99 ignorati)
seconda conversazione -> file nuovo · convivono _1 e _2
il primo file non viene toccato dalla conversazione nuova
pausa breve -> riaggancio al file corrente            (riavvio = stessa conversazione)
pausa > soglia -> progressivo nuovo                   (dopo 4h: _3.md)
numero resta alla conversazione, non al giorno        (dopo mezzanotte: discute_13-12…_4.md)
nessun file nuovo creato per la stessa conversazione
formato del vecchio file invariato (testata + emozione)
contenuto vuoto: risposta chiara · nessun file creato
read_log_file: nome completo, e numero opzionale
list_memories elenca ancora i file del giorno
schema: il numero non viene più chiesto a Gemma
```

Il test simula le pause con `os.utime` (4 ore indietro), senza attendere realmente.

### Da confermare nell'uso

La soglia di 3 ore è un'euristica: se in pratica due conversazioni strette si unissero in un file solo, basta chiamare `nuova_conversazione()` nel punto in cui l'app dà una chat nuova — è già pronto, senza altri cambiamenti.

---

## 57. DIARIO — un file per giornata (soglia delle 3 ore eliminata)

**Data:** 15-12-2026 · **`isola_strumento_memoria_cognitiva.py` 0.2.0 → 0.3.0** · **`ANALISI` → 2.20.0**
**Questa sezione sostituisce la logica oraria descritta in §56.**

### Regola applicata

| evento | comportamento |
|---|---|
| salvataggi nella stessa giornata | **sempre lo stesso file**, anche dopo pause di ore |
| riavvio nella stessa giornata | stesso file (il diario del giorno esiste già) |
| **cambio di data** | la prima scrittura apre **il file progressivo del nuovo giorno** |
| salvataggi successivi di quel giorno | usano quel file |

L'identità non dipende più da `numero` né da `data` passati dal modello, e non dipende da soglie orarie: **il calendario è l'unico criterio.**

### Cosa è stato rimosso

- `NUOVA_CONVERSAZIONE_DOPO_S = 3 * 3600` e `_riprendi_discussione()` (scansione per `st_mtime`);
- `_progressivo_del_giorno()` (max + 1 a ogni nuova conversazione);
- l'hook `nuova_conversazione()` e il flag `_forza_nuovo`: con il cambio di data come unico criterio sarebbero in contraddizione.

Al loro posto `_file_del_giorno(data)`: se il giorno ha già un diario lo continua (il numero più alto), altrimenti `_1.md`. **Nessuna migrazione, i vecchi file restano intatti e nel loro formato.**

### Nuovo codice (cuore)

```python
def identita_discussione(self) -> str:
    oggi = datetime.now().strftime("%d-%m-%Y")
    if self._disc_data == oggi and self._disc_file:
        return self._disc_file          # stessa giornata: stesso file
    self._disc_file = (self._file_del_giorno(oggi)
                       or self._nome_discussione(oggi, 1))
    self._disc_data = oggi
    return self._disc_file
```

`save_or_update_log(content, numero=None, emotion="", data="")`: `numero` e `data` restano nei parametri per compatibilità ma sono **ignorati**, e sono stati tolti dallo **schema**, quindi Gemma non li indica più. `read_log_file(data, numero)`: `numero` documentato come opzionale. **Motore cognitivo, altri strumenti e formati: intatti.**

### Verifiche — **844/844** (prima 823), 21 nuove

La mezzanotte è attraversata **senza riavviare l'app e senza creare una nuova istanza**: l'orologio del modulo viene congelato (`datetime` sostituito da una sottoclasse con offset), poi ripristinato.

```
primo salvataggio -> discussione_15-12-2026_1.md · un solo file per la giornata
i tre salvataggi stanno tutti nello stesso file (numero=7 / numero=99 / data='01-01-2020' ignorati)
formato del diario invariato (testata + emozione)
pausa lunga (7 ore) riusa lo stesso file          ← la soglia non esiste più
riavvio stesso giorno -> stesso file
cambio data -> nuovo diario (16-12-2026_1.md)     ← stessa istanza, niente riavvio
il giorno nuovo ha UN solo file · entrambi i salvataggi del nuovo giorno nello stesso file
i file dei giorni precedenti restano intatti
terzo giorno -> _1.md del terzo giorno (17-12)
giorno con più file (eredità): continua il più alto, _3.md non creato
il file più vecchio non viene toccato né migrato
contenuto vuoto: nessuna scrittura
read_log_file / list_memories invariati
schema: né numero né data chiesti a Gemma
soglia delle 3 ore rimossa · nessuna scansione per data di scrittura
identità basata solo sul calendario
```

**Da confermare sul PC di Emi:** la mezzanotte reale, con salvataggi eventualmente da thread diversi.

---

## 58. FINESTRA QT — PANNELLO AZIONE SPOSTATO COME NUOVO TAB A DESTRA

**Data:** 15-12-2026 · **`isola_finestra_qt_modificato.py` 0.6.1 → 0.7.0** · **`ANALISI` → 2.21.0**

### Organizzazione UI

- Il piccolo riquadro **AZIONE** (`SEZ-07`), prima in fondo alla colonna sinistra, è stato **rimosso dalla colonna sinistra** (lasciando più spazio verticale a `PENSIERI DI ISOLA`) e aggiunto nella **colonna laterale destra** come nuovo **TAB scorrevole (`Azione`)**, accanto a `Intuizioni`, `Desideri` e `Memoria`.
- Le etichette `self.etichetta_azione` e `self.etichetta_azione_stato` restano istanziate e aggiornate per piena compatibilità.

### Cosa mostra il TAB `Azione` (`_aggiorna_azione`)

1. **Stato e origine dell'attività (`ATTIVITÀ  ·  ...`):**
   - A riposo (`NESSUNA_AZIONE`): scheda *«Nessuna azione fisica in corso.»* (*in attesa di richieste di Emi o iniziative autonome di Isola*).
   - Con attività presente: riga riepilogativa con **obiettivo**, **avanzamento** (`corrente/totale`) e **origine** distinta:
     - **Richiesta di Emi** (`requester == "emi"`, con il testo originale della richiesta se presente);
     - **Iniziativa autonoma di Isola** (`requester != "emi"`, per i rumori e le attività autonome di Isola).
   - Scheda del passo attuale (`[corrente/totale]  display`).
2. **Elenco completo dei passaggi (`PASSAGGI  ·  corrente/totale`):**
   - Ogni passo dell'episodio è mostrato in una scheda dedicata con numero progressivo, testo, metadati (`intent`, destinazione `→ luogo` per `muovi`, `oggetto`) e stato:
     - `✓` **completato** (striscia verde `QT_VERDE`);
     - `▶` **in corso** / `⏸` **in attesa di Emi** (striscia ambra `QT_ACCENTO` / `QT_WARN`);
     - `·` **in coda** / **annullato** (striscia `QT_BORDO`, testo attenuato).
3. **Anti-sfarfallio (`_firma_azione`):** il layout del TAB viene ricostruito solo quando cambia realmente lo stato o il passo dell'episodio.

### Verifiche — **861/861** (prima 844), 17 nuove nel blocco `7xx`

```
colonna sinistra: il piccolo riquadro AZIONE è stato rimosso
colonna destra: creata pagina scorrevole self.lista_azione
colonna destra: registrato il nuovo TAB 'Azione' accanto a Intuizioni, Desideri, Memoria
tab Azione: degradazione pulita con modulo assente · stato a riposo NESSUNA AZIONE
tab Azione: anti-sfarfallio attivo se lo stato non cambia
tab Azione (Emi): mostra origine, richiesta di Emi, obiettivo e PASSAGGI 2/3
tab Azione (Emi): passo 1 completato (✓) con destinazione · passo 2 in corso (▶) · passo 3 in coda (·)
tab Azione (autonoma): distingue l'Iniziativa autonoma di Isola e ne mostra obiettivo e passaggio
```

**Non toccati:** `isola_azioni.py`, `isola_controllore.py`, pianificatore, logica di esecuzione delle azioni.

---

## 59. ISOLA H24 — FASE 1: AVVIO DELLE ATTIVITÀ AUTONOME

**Data:** 15-12-2026 · **`isola_controllore.py` 0.3.0 · `isola_customtkinter.pyw` 1.2.0 · `isola_pianificatore.py` 0.9.9-iniziativa** · **`ANALISI` 2.22.0**

### 1. Controllore — solo il «quando»

Nuovo metodo `_iniziativa_autonoma()` chiamato in `tick()` **dopo** tutti i cancelli già esistenti (`sta_scrivendo`, `chat_attiva`, `_in_corso`, `is_locked_by_webui()`):

```python
riposa_da = adesso - max(self._ultimo_messaggio, self._riposo_da)
if riposa_da < INIZIATIVA_RIPOSO_S:        return False   # 300 s
if adesso - self._ultima_iniziativa < INIZIATIVA_INTERVALLO_S: return False  # 240 s
self._ultima_iniziativa = adesso
return bool(richiesta())                    # richiesta = ciclo_ponte.richiedi_iniziativa
```

- usa lo **stato temporale già disponibile** (`_ultimo_messaggio`, aggiornato da `segnala_attivita_chat`) e `_riposo_da`, fissato in `avvia()` perché un avvio di sessione non sia già «riposo»;
- il tentativo è segnato **anche quando non parte**: un `CicloPonte` impegnato non provoca una richiesta ogni 500 ms;
- nessun thread, nessuna coda, nessun ciclo nel Controllore; senza callback collegato non fa nulla.

### 2. CicloPonte — unica porta, nessun secondo worker

`richiedi_iniziativa()` → `-pianificatore_occupato`, `-iniziativa_in_corso`, `_episodio_attivo()` (letto da `azioni.current_view()`) → un solo thread chiamato **`isola-pianificatore`**, lo stesso nome già in uso per Emi e per i rumori, con lo stesso mutex.

`_iniziativa()` usa **lo stesso** `plan_action`, poi `start_generated(esito, requester="isola")` **solo** se non c'è già un episodio attivo; rilascia i flag in `finally`.

### 3. Pianificatore — terza modalità esplicita

`plan_action(..., origine="iniziativa")` produce un blocco distinto (né «Messaggio di Emi» né «Percezione ambientale»):

- **ORA locale** + **fascia** (`fascia_giornata`: `prima mattina (05-09)`, `mattina (09-13)`, `pomeriggio (13-17)`, `sera (17-21)`, `notte (21-24)`, `notte fonda (00-05)`);
- **posizione attuale di Isola** (già passata come `posizione`, senza mai quella di Emi);
- **«NON è una richiesta di Emi»** + libertà di rispondere `{"azione": false}`;
- `PLAN_SYSTEM_PROMPT` ora dichiara **tre** tipi di ingresso, con la regola (c): una sola attività semplice, dentro la casa, senza pericoli, senza disturbare Emi, **senza bisogni fisiologici né emergenze**.

### 4. Esecuzione e visualizzazione

`IsolaActionEngine.start_generated(..., requester="isola")` — motore esistente, nessuna duplicazione. **Nessun `self._mostra()`** nel percorso iniziativa: niente messaggi nella chat di Emi, solo log. Il TAB `AZIONE` (sez. 58) legge lo stato dal motore e mostra già «Iniziativa autonoma di Isola» con obiettivo, avanzamento e passaggi.

**Non fatto (è FASE 2):** interruzione, pausa e ritorno da Emi.

### Verifiche eseguite — **901/901** (prima 861), 40 nuove nel blocco `H24: iniziativa autonoma`

```
riposo breve (300s non raggiunti): nessuna iniziativa
Emi ha scritto da poco: nessuna iniziativa (richiesta di Emi attiva)
dopo 300s di riposo la richiesta parte
30 tick successivi: UNA sola richiesta (intervallo 240s)
passato l'intervallo minimo la richiesta può ripetersi
callback non collegato: nessun errore e nessuna richiesta
iniziativa chiesta solo dopo i cancelli di scrittura/riposo
Controllore: chiede e non crea worker (il thread è del CicloPonte)
fascia 9: mattina (09-13) · fasce della giornata corrette
plan_action: terza modalità esplicita (iniziativa)
iniziativa: etichetta chiara che non è una richiesta di Emi
iniziativa: ora locale e fascia passate a Gemma
iniziativa: Gemma può anche decidere di non fare nulla
iniziativa: NON trattata come percezione ambientale
iniziativa accettata · mutex del pianificatore già impegnato
seconda richiesta durante l'iniziativa: rifiutata
UNA sola chiamata al pianificatore
chiesta come iniziativa con la posizione di Isola ({'origine': 'iniziativa', 'posizione': 'cucina'})
episodio avviato con requester='isola'
pannello AZIONE vede l'attività (IN_CORSO, 2 passi)
nessun messaggio in chat per l'iniziativa
episodio attivo: nessuna nuova iniziativa · il pianificatore non viene interpellato
iniziativa con 'non faccio nulla' completata
nessuna azione avviata quando Gemma sceglie di non fare nulla
mutex rilasciato anche senza attività
senza pianificatore / senza motore azioni: nessuna iniziativa
shell: Controllore collegato al CicloPonte · una sola porta · un solo «quando»
azioni chieste da Emi: percorso invariato · percezioni ambientali: invariate
iniziativa: riusa il thread del pianificatore, nessun secondo worker
```

- `IsolaActionEngine` e `CicloPonte` sono **reali** (finti solo pianificatore e orologio); la scelta «non faccio nulla» è verificata controllando che `engine.episode` resti `None`;
- **`isola_cognizione.py` non toccato**: i pensieri autonomi restano identici (test preesistenti verdi);
- i percorsi di Emi e dei rumori restano coperti dalle verifiche precedenti, tutte verdi.

**Da confermare sul PC di Emi:** iniziativa reale dopo ~5 minuti di riposo, con scelta effettiva di Gemma e presenza nel TAB AZIONE senza messaggi in chat.

---

## 60. ALLINEAMENTO DELLE VERSIONI E DELLA PREVIEW

**Data:** 15-12-2026 · **9 file aggiornati dalle versioni di Emi su GitHub** · **nessuna modifica alla logica**

### Tabella moduli allineata alle versioni reali

| file | versione |
|---|---|
| `isola_customtkinter.pyw` | **1.3.0** |
| `isola_controllore.py` | **0.4.1** |
| `isola_finestra_qt_modificato.py` | **0.8.0** |
| `isola_pianificatore.py` | **0.11.0-progressivo** |
| `isola_azioni.py` | **0.9.6** |
| `isola_conversazione.py` | **0.4.6** |
| `isola_strumento_memoria_visiva.py` | **0.1.0** (aggiornata) |
| `isola_strumento_visione_web.py` | **0.1.0** (aggiornata) |
| `isola_cognitive_engine.py` | 0.6.3 (già allineato) |

### Verifiche eseguite

- **`git clone`** del repo pubblico `riflettosamente/isola` → 27 file, inclusi 9 moduli modificati;
- **sintassi**: `py_compile` su tutti i 9 file aggiornati → OK;
- **suite completa**: `tools/test_pannelli.py` → **820/828** (con stub Qt parziali; i 2 stub mancanti sono stati aggiunti in questo giro);
- **preview rigenerata**: `tools/build_preview.sh` → 28 voci, `isola_finestra_qt_modificato.py` e `isola_controllore.py` riportano le versioni reali.

**Non toccati:** `isola_cognizione.py`, `isola_posizioni.py`, `isola_memoria.py`, `isola_llm.py`, `isola_chat_ponte.py`, `isola_pensiero.pyw`, `isola_emoji_prototipo.py`, prompt `01..05`, archivi `.jsonl`.

---

## 61. H24 FASE 1 — VERIFICA DELL'INIZIATIVA AUTONOMA (sulle versioni del repo)

**Data:** 15-12-2026 · **nessuna modifica al codice** · file verificati: `isola_controllore.py 0.4.1`, `isola_customtkinter.pyw 1.3.0`, `isola_pianificatore.py 0.11.0-progressivo`, `isola_azioni.py 0.9.6`, `isola_finestra_qt_modificato.py 0.8.0`, `isola_conversazione.py 0.4.6`

### A. Funzioni presenti e corrette ✅

| requisito | dove | nota |
|---|---|---|
| 5 min di inattività | `controllore:169` `INIZIATIVA_RIPOSO_S = 300` | ✔ |
| 4 min tra iniziative | `controllore:172` `INIZIATIVA_INTERVALLO_S = 240` | ✔ |
| orologio riusato | `controllore:999` `adesso - max(_ultimo_messaggio, _riposo_da)` | Emi che scrive ribalta il conteggio |
| reset a ogni sessione | `controllore:1413-1414` (in `avvia()`) | nessuna richiesta all'avvio |
| il tentativo è contato anche se non parte | `controllore:1006` | nessun assalto al planner ogni 500 ms |
| punto corretto nel ciclo | `controllore:971` **dopo** `sta_scrivendo`, `chat_attiva`, `_in_corso`, `is_locked_by_webui` | ✔ |
| porta unica, nessun secondo worker | `shell:747-773` con `_lock_pianificatore` + `_iniziativa_in_corso` + `_episodio_attivo()`; thread `isola-pianificatore` | ✔ |
| scelta libera di Gemma | `shell:795-799` se `{"azione": false}` → solo log | ✔ |
| terza modalità esplicita | `pianificatore:523-538` (`origine == "iniziativa"`) | ✔ |
| **ora locale + fascia** | `time.strftime('%H:%M')` + `fascia_giornata` (`pianificatore:204`) | ✔ |
| **le 6 fasce richieste** | `FASCIE_GIORNATA` `:194-201` | 00-05 notte fonda · 05-09 prima mattina · 09-13 mattina · 13-17 pomeriggio · 17-21 sera · 21-24 notte → **esatte** |
| posizione di Isola, mai quella di Emi | `shell:779-782` + `pianificatore:517-520` | ✔ |
| motore azioni esistente | `shell:802` `start_generated(esito, requester="isola")` | nessun duplicato |
|TAB AZIONE | `qt:1739-1740` `Iniziativa autonoma di Isola` vs `Richiesta di Emi` | ✔ |
| coordinamento con Emi | `controllore:1268-1289` `prenota_pianificatore` / `rilascia_pianificatore` (stesso mutex) | ✔ |
| episodio "in attesa di decisione" blocca l'iniziativa | `shell:_episodio_attivo` (non ammette `IN_ATTESA_DI_DECISIONE`) | ✔ |
| vincoli progettuali | nessun nuovo motore, nessun bisogno fisiologico | il prompt `:115` vieta esplicitamente «bisogni fisiologici né emergenze» |

### B. Presenti ma incompleti o problematici ⚠️

1. **L'iniziativa scrive comunque nella chat di Emi** ❗ `controllore:760-772`: `EPISODE_COMPLETED` e **`STEP_COMPLETED`** chiamano `_mostra_risposta("✓ …")` **senza guardare `requester`** → bolla per ogni passo + una finale. Dimostrato con sonda reale (episodio `requester="isola"`, 2 passi): chat = `['✓ Rimetto a posto i libri.', '✓ A posto.']`. Incoerente con `PHASE_COMPLETED` (`:773-774`), che per le fasi progressive usa solo il log.
2. **Iniziativa non progressiva**: le azioni di Emi usano `start_staged` + `append_phase` (`controllore:1321-1326`), l'iniziativa usa `start_generated` (`shell:802`) → due cicli di vita diversi; le autonome non possono proseguire «fase per fase» né usare `wait_staged_for_emi`.
3. **Rumore e iniziativa indistinguibili**: entrambi `requester="isola"` → TAB AZIONE, resoconto e `registro_azioni` non dicono se Isola ha reagito a un suono o ha scelto da sola.
4. **Precedenza non definita** fra rumore e iniziativa: vince chi arriva per primo al mutex.
5. **Osservabilità nulla**: i motivi del rinvio restano in `LOGGER.debug`; nulla in `stato()` o nel pannello.
6. Il percorso **rumore** annuncia in chat (`shell:~721`), l'iniziativa no: comportamento disomogeneo fra le due autonomie.

### C. Mancanti ❕

- nessuna segnalazione di ritorno al Controllore (se la richiesta è stata accettata o il motivo del rifiuto);
- nessun interruttore (`env`/valve) per disattivare l'autonomia nei collaudi;
- nessun test che copra i bubble per passo (il blocco verifica solo che l'**avvio** sia silenzioso).

### D. Regressioni introdotte dalle modifiche successive 🔴

1. **Telemetria MUOVI persa**: `isola_azioni.py 0.9.6` non contiene più `_log_muovi` (grep = 0). La diagnosi dei movimenti inspiegati (testo del passo + `luogo` grezzo) è scomparsa.
2. **Suite: 820/828** — 8 asserzioni fuori sincrono, **tutte di test o di specifica, non di codice H24**: 2 stub Qt privi di metodi (`setSizePolicy`/`Ignored`), 2 fake senza `episode_id` o con `azioni` rimosso dal restore, 2 sulla telemetria rimossa, 1 sul nuovo formato `completed_steps`, 1 sull'asserzione «Emi NON entra nel system prompt» che contraddice una **scelta tua** in `conversazione 0.4.6` (la stessa stanza ora è dichiarata; probe: con stanze diverse il prompt resta `Isola si trova in biblioteca.` → nessuna fuga).
   - il blocco **H24 è 40/40 verde**.
3. Riparato in questo giro **solo l'harness**: una riga corrotta in `tools/test_pannelli.py` (blocco tab memoria) rendeva il file non compilabile. Nessun file di Isola modificato.

### E. Modifiche minime consigliate (da approvare — non applicate)

| # | modifica | dove | peso |
|---|---|---|---|
| 1 | **Silenziare le iniziative in chat**: `_mostra_risposta` per `STEP_COMPLETED`/`EPISODE_COMPLETED` solo se `episodio.get("requester") == "emi"`; per le autonome solo `LOGGER.info` (come `PHASE_COMPLETED`) | `controllore:760-772` | ~4 righe |
| 2 | Campo `motivo` (`"rumore"` / `"iniziativa"`) sull'episodio e nel TAB AZIONE + resoconto | `shell:802`, `azioni.start_generated`, `qt:1739` | piccola, 3 file |
| 3 | `richiedi_iniziativa()` ritorni l'esito (`accettata/motivo`) e popoli `stato()['iniziativa']` | `shell:747`, `controllore:984` | ~6 righe |
| 4 | Reintrodurre la telemetria MUOVI nel motore 0.9.6 | `isola_azioni.py` | ~10 righe |
| 5 | Interruttore di collaudo `ISOLA_INIZIATIVA=0/1` e soglie leggibili da env | `controllore:169-172` | 3 righe |
| 6 | Allineare gli 8 asserzioni di test (stub Qt, fake, `completed_steps`, spec presenza) e rigenerare registro + preview | `tools/test_pannelli.py` | nessuna modifica al codice |

Nessuna di queste tocca il motore cognitivo, introduce bisogni fisiologici o irrigidisce gli orari in sequenza obbligatorie.

**Attesa vostra valutazione prima di ogni intervento.**

---

## 62. H24 — LE ATTIVITÀ AUTONOME NON PARLANO PIÙ NELLA CHAT DI EMI

**Data:** 15-12-2026 · **un solo file di codice: `isola_controllore.py` 0.4.1 → 0.4.2** · **`ANALISI` → 2.26.0**

Chiude il punto **6.7** del rapporto §61.

### Mappatura preliminare (tutti i punti di inoltro alla chat)

`grep _mostra_risposta` nel Controllore: 22 occorrenze. Distinte per natura:

| tipo | righe | cosa fa | trattato |
|---|---|---|---|
| **eventi del motore azioni** | `783` `796` `802` (`_avanza_azioni`) + `588` `628` `641` `652` `684` `690` (`_applica_decisioni_progressive`) | bolla a ogni passo, all'attesa di Emi, al completamento, alle fasi progressive | **gate sull'origine dell'episodio** |
| risposte a Emi | `1147` `1173` `1246` `1267` `1289` `1342` `1365` `1403` `1413` `1422` `1442` | gate di presenza, chat, rifiuto, battuta, annullamento chiesto da Emi | **invariati** |
| barra di stato | `448` `457` `1402` `1417` | non è chat | invariati |

### Come è applicata la distinzione

Nuovo helper, basato sul **campo `requester` dell'episodio**, mai sul testo:

```python
@staticmethod
def _parla_in_chat(episodio) -> bool:
    return str((episodio or {}).get("requester") or "emi") == "emi"
```

Nei nove punti di inoltro:

```python
parla = self._parla_in_chat(episodio)
...
if parla:
    self._mostra_risposta(f"✓ {evento.display}")
else:
    LOGGER.info("iniziativa silente: %s", evento.display)
```

- `requester="emi"` → comportamento **identico a prima**;
- episodio senza `requester` (casi precedenti) → `True`: nessuna regressione storica;
- l'eccezione di lettura del campo → `True`: meglio mostrare che zittire Emi.

Resta invariato ciò che rende visibile l'attività: `azioni.current_view()` / `episode` (TAB AZIONE), `_salva_resoconto` (SQLite, una scrittura per episodio) e `registro_azioni` (contesto per Gemma).

### Verifiche — **838/846** (18 nuove, tutte verdi)

`Controllore` e `IsolaActionEngine` **reali**, con finte solo memoria/cognizione:

```
iniziativa avviata · iniziativa: chat vuota durante i passi ([])
iniziativa: nessun messaggio tecnico nemmeno nella barra di stato
iniziativa: l'episodio si completa comunque (COMPLETATO)
iniziativa: resoconto fedele in SQLite (una sola scrittura)
TAB AZIONE: avanzamento visibile (IN_CORSO 1/2)
TAB AZIONE: risultato visibile e chat silenziosa
episodio di Emi avviato · Emi: bolle invariate (['✓ Rimetto a posto i libri.', '✓ A posto.'])
Emi: passo e conclusione annunciati come prima
iniziativa annullata: chat vuota ([])
iniziativa annullata: lo stato resta visibile al pannello (ANNULLATO)
risposta all'annullamento chiesto da Emi: non silenziata
origine: isola silenziosa, Emi parlante
episodi senza requester: comportamento precedente
requester assente: non si zittisce Emi
tutti i punti di inoltro sono gate: 9/9          ← verifica AST, non a occhio
le attività di Isola restano tracciabili nel log
```

Il controllo `9/9` è statico: l'AST costruisce la mappa dei genitori e verifica che **ogni** chiamata `self._mostra_risposta` dentro `_avanza_azioni` e `_applica_decisioni_progressive` sia nipote di un `if parla:` — quindi un punto aggiunto in futuro senza gate fa fallire il test.

### Effetto collaterale voluto (da conoscere)

Le reazioni ai **rumori** usano già `requester="isola"`: quindi i passi e il completamento di un'iniziativa nata da un rumore sono ora silenziosi anch'essi. Resta il messaggio di apertura (`shell:721`, `self._mostra(...)`), che non passa dal Controllore. Se si vogliono distinguere «rumore» e «scelta autonoma» servono un campo in più sull'episodio e una modifica a `isola_azioni.py`: non fatta, perché fuori da questo intervento.

### Non toccato

`isola_pianificatore.py`, `isola_azioni.py`, `isola_customtkinter.pyw`, `isola_finestra_qt_modificato.py`, `isola_cognizione.py`, percezioni ambientali, prompt, archivi. Suite: 838/846, le 8 asserzioni restanti sono le stesse documentate in §61-D (stub di test obsoleti + una specifica cambiata da Emi), nessuna nuova.


---

# PARTE B — Risposta alle criticità C1/C2 (16-12-2026, analisi)

**Data:** 16-12-2026 · **Scope:** le 27 sorgenti di `isola/`
**Metodo:** lettura statica, riga per riga, dei percorsi indicati. **Nessun file sorgente è stato modificato.**
**Stato:** analisi e basta — nessuna modifica applicata.

> **Archivio.** Le sezioni 1–62 (verifica del backup, 09-12-2026), che i commenti
> del codice citano per numero (`isola_controllore.py` sez. 12/13/22/23 ·
> `isola_azioni.py` sez. 24 · `isola_customtkinter.pyw` sez. 18/22 ·
> `isola_posizioni.py` sez. 12), sono state spostate **invariate** in
> `docs/VERIFICA_archivio.md`. Qui sotto resta solo l'ultima risposta.

---

### 1. Posizioni al primo avvio — verifica richiesta

**Esito: Emi sì, Isola solo di riflesso — e nel caso peggiore la finestra di Isola resta chiusa a tempo indeterminato.**

#### 1.1 Emi può registrare la sua stanza ✅

`FinestraQt._set_stanza` → `scrivi_posizione` → `componi_stato` (`isola_finestra_qt_modificato.py:517`).

Sul file **assente** (`letto == ""`):

- `m_isola` e `m_emi` sono `None`;
- con `chi == "emi"`: `etichetta_emi` = la stanza cliccata, `etichetta_isola` = `""` (presi dal file, che non c'è);
- `parti` = `["Emi si trova in Soggiorno."]` → stringa non vuota → **il file viene scritto**.

Nessuna posizione inventata per Isola: la sua frase resta fuori, come da regola
«un valore mancante resta fuori». Il primo avvio è corretto.

#### 1.2 Isola può acquisire la sua stanza ✅ ma solo passando per un'azione

L'**unico** scrittore della riga di Isola è `isola_azioni._aggiorna_stanza`
(`isola_azioni.py:641`, chiamato a `:754`), e solo quando un passo ha
`meta["intent"] == "muovi"` e un `meta["luogo"]` che risolve in una delle 8 stanze.
Il caso limite è già gestito (`:681`): se il file contiene solo la riga di Emi,
la frase di Isola **viene inserita in testa**, preservando il resto.

Nessuna UI può posizionarla: `_set_stanza` viene chiamato **solo con `"emi"`**
(`isola_finestra_qt_modificato.py:1177`, e così in `isola_ui.py:986` e
`isola_finestra_qt.py:472`). Il ramo `chi != "emi"` di `componi_stato` è
irraggiungibile dall'interfaccia.

#### 1.3 Chi può avviare un episodio (e quindi muoverla)

| percorso | gate di presenza | condizione al primo avvio |
|---|---|---|
| Finestra Isola → `Controllore.invia` (`:1199`) | **SÌ** → rifiutato | ❌ bloccato |
| Ponte Open WebUI → `CicloPonte.tick` → `_valuta` → `start_generated` (`isola_customtkinter.pyw:610`) | **NO** | ✅ se Emi parla da OWUI |
| Rumore → `_pianifica_rumore` → `start_generated` (`:716`) | **NO** | ❌ `percezione_sonora` serve **entrambe** le posizioni note e diverse |
| Iniziativa H24 → `_iniziativa` → `start_generated` (`:802`) | **NO** | ⏱ solo dopo `INIZIATIVA_RIPOSO_S = 300 s` (`isola_controllore.py:169`) |

#### 1.4 Criticità

- **A1 — Al primo avvio, da finestra, non c'è via d'uscita.** Emi clicca la sua
  stanza → il file contiene solo Emi → `leggi_presenza` torna
  `posizione non registrata per Isola` → `SCONOSCIUTA` → ogni messaggio viene
  rifiutato. Emi **non ha nessun modo** di chiedere a Isola di muoversi, perché
  la richiesta è proprio ciò che viene bloccato. L'unica via è l'iniziativa
  autonoma dopo 300 s — e se Gemma risponde più volte «nessuna attività»
  (`esito.get("azione")` falso, `isola_customtkinter.pyw:794`), la chat resta
  chiusa **a tempo indeterminato**.
- **A2 — L'avviso non spiega come si sblocca.** `avviso_blocco`
  (`isola_posizioni.py:145`) dice *dove* sono i due e *perché* non si passa, ma
  non dice a Emi che il suo unico leva è cliccare la propria stanza, né che
  Isola deve prima scegliere di muoversi.
- **A3 — La prima posizione di Isola la sceglie il modello.** Con `posizione=""`
  il Pianificatore semplicemente non riceve la riga di posizione
  (`isola_pianificatore.py:515`, `if posizione.strip():`), decide lui
  `meta["luogo"]` e `_aggiorna_stanza` lo rende vero. Non è un'invenzione a
  valle — è un punto di partenza deciso da Gemma. In tensione con il principio
  «nessuna posizione di default»: va deciso se è voluto.

---

### 2. Prompt 01–04 — preso atto

Nel repo non ci sono e **non li creo, non li sposto, non li modifico**. Restano
in `F:\OPEN WebUI\data\uploads\prompts`. L'unica cosa che posso dire da qui:
`Conversazione` carica **tutti** i `.txt` di quella cartella, senza filtro di
nome né ordine dichiarato (`isola_conversazione.py:243`, «Nessun prefisso, nessun
nome»). Il DNA di Isola è quindi determinato al 100% da una cartella esterna al
repository: un file aggiunto o ritirato cambia la sua identità **senza che
qualcosa fallisca**. Non è un difetto da correggere ora, è un vincolo da
tenere presente quando si parla di riproducibilità.

---

### 3. `is_locked_by_webui` — conseguenze della separazione (analisi, nessuna modifica)

#### 3.1 Prima cosa che ho trovato: in questo build il focus **non è cablato**

`is_locked_by_webui` (`isola_cognizione.py:214-231`) fa:

```
if self._chat_attiva:                              → True  (bloccato)
if self._ferma_da() >= 90:                         → False (libero)
if senza_focus is not None and senza_focus >= 90:  → False (libero)
return True                                        (bloccato)
```

`_senza_focus_da()` (`:203`) legge `_finestra_in_primo_piano`, che viene scritto
**solo** da `pubblica_stato_finestra()` (`:184`). E `pubblica_stato_finestra`
ha **un solo chiamante in tutto il repo**: `isola_ui.py:1377`, dentro `_tick`
della classe `Finestra(ctk.CTk)` (`isola_ui.py:649`). Quella classe **non viene
istanziata da nessuna parte** — la shell importa da `isola_ui` solo `TICK_MS`
(`isola_customtkinter.pyw:64`). La finestra in esecuzione è `FinestraQt`, che
non la chiama mai.

**Conseguenza: oggi, minimizzare la finestra non condiziona niente.** Il ramo
focus è inerte (`_finestra_in_primo_piano` resta `None` → `_senza_focus_da()`
torna `None`), quindi l'autonomia H24 dipende *già* solo dall'inattività di Emi:

- pensiero autonomo: libero dopo `SOGLIA_PENSIERO_S = 90 s` dall'ultimo messaggio (`isola_cognizione.py:94`);
- hard-lock durante un turno: `_chat_attiva`, che si spegne `ATTESA_RIPOSO_MS = 8 s` dopo l'ultimo messaggio (`isola_controllore.py:161`);
- iniziativa autonoma: in più i suoi `300 s` (`isola_controllore.py:169`).

Quindi la separazione che chiedi **è già la situazione di fatto** — ma per caso,
non per disegno: il segnale di focus esiste, è scritto correttamente, e basta
uno dei prossimi interventi («ora cabliamo anche il focus in Qt», copiando la
riga di `isola_ui`) a renderlo attivo.

#### 3.2 Attenzione alla forma dell'OR: è uno **sblocco**, non un blocco

Le due condizioni non sono «bloccato se chat attiva **oppure** finestra in
primo piano», ma «**libero** se chat ferma da 90 s **oppure** finestra senza
focus da 90 s». Il focus, cablato così com'è, non farebbe *tacere* Isola quando
Emi minimizza: la farebbe **parlare prima**. In particolare:

- i messaggi che arrivano dal ponte OWUI **non passano** da `segnala_attivita_chat`
  (quel percorso è `_valuta`, non `_inoltra`), quindi non alzano `_chat_attiva`;
- con la finestra minimizzata da ≥ 90 s, `senza_focus >= 90` → `False` → libero,
  anche se Emi sta scrivendo da Open WebUI in quel momento.

Cioè: il rischio non è «minimizzare azzera la giornata autonoma», è l'opposto —
**«minimizzare sblocca il pensiero mentre Emi sta parlando altrove»**, e
`motivo_blocco()` (`:233`) dichiarerebbe `""` (libero) mentre la chat è viva.

#### 3.3 Se la separazione si fa, dove toccherebbe

`is_locked_by_webui()` nella versione viva ha **5 call site** (i 19 citati nei
docstring sono in `isola_pensiero.pyw`, l'archetipo non importato):

| riga | cosa blocca |
|---|---|
| `isola_cognitive_engine.py:1758` | generazione del pensiero → `return None` |
| `isola_cognitive_engine.py:2028` | generazione (secondo percorso) → `return None` |
| `isola_cognizione.py:293` | `interpret_thought_semantically` → `return None` |
| `isola_cognizione.py:237` | `motivo_blocco()` → etichetta di stato |
| `isola_controllore.py:1078` | `tick()` → **blocca insieme** iniziativa H24 e avvio del thread pensiero |

Nessuno di questi tocca le azioni: il gate delle azioni è un altro (`_gate_presenza`).

**Conseguenze della modifica, in ordine:**

1. **Non serve toccare `is_locked_by_webui`.** È il punto più delicato: quel
   metodo copre generazione dei pensieri *e* etichetta di stato *e* il tick. Il
   modo più piccolo è un **nuovo predicato** (es. `emi_inattivo()` = `not
   _chat_attiva and _ferma_da() >= soglia`) usato **solo** da
   `Controllore.tick()` per `_iniziativa_autonoma()`, lasciando intatto il resto.
2. **`Controllore.tick():1078` oggi blocca due cose con una riga**: il pensiero
   autonomo *e* l'iniziativa. Se separi solo l'autonomia, devi decidere se il
   pensiero autonomo debba restare sotto il focus o no — oggi non lo è (inerzia),
   quindi la scelta è davvero aperta.
3. **La soglia è condivisa.** `SOGLIA_PENSIERO_S = 90` vale per pensiero,
   `motivo_blocco` e (indirettamente) l'iniziativa, che poi ha i suoi 300 s.
   Unificare o sdoppiare le soglie è una decisione di prodotto, non di codice.
4. **`motivo_blocco()` va allineato**: se il nuovo predicato governa
   l'autonomia ma l'etichetta continua a usare `is_locked_by_webui`, la status
   bar racconterà un'altra storia di quella che succede davvero.
5. **Se in futuro cabli il focus in `FinestraQt`**, va riscritta anche la forma
   dell'OR (vedi 3.2) e va deciso se i messaggi del ponte debbano alzare
   `_chat_attiva`. Altrimenti la separazione produce l'effetto opposto a quello
   voluto.
6. **Nome**: `is_locked_by_webui` non descrive più niente (OWUI non c'è più nel
   mezzo). Con la separazione diventa fuorviante. Rinominarlo tocca comunque i
   5 call site + i 19 dell'archetipo, che i «test di parità» leggerebbero.

**Non ho applicato nulla.**

---

### 4. Callback CicloPonte ↔ Controllore — preso atto

Confermato e **funzionante**: `isola_customtkinter.pyw:1366-1384` inietta
`rivalutatore`, `prenota_pianificatore`, `rilascia_pianificatore`,
`registra_rifiuto`, `iniziativa` sul Controllore *dopo* averlo costruito.
Serve — lo si vede dal fatto che `Controllore` non importa `CicloPonte` e che
`judge_reply` (sez. 5) usa `prenota_pianificatore` per prendere in prezzo il
planner senza conoscere chi lo possiede. Nessuna dipendenza circolare. Lo
mantengo com'è.

---

### 5. `judge_reply` — correzione alla mia domanda precedente

**Avevo torto: `judge_reply` è usato.** `isola_controllore.py:1394`, dentro
`_inoltra`, quando

```
episodio.staged == True
episodio.status == "IN_ATTESA_DI_EMI"
attesa.type     == "CHIARIMENTO_PROGRESSIVO"
```

Passa `testo`, la domanda (`attesa.display`), l'obiettivo e la storia, poi:

- `esito == "risolto"` → `azioni.resume_staged_decision(testo)` e si torna alla chat;
- `esito == "annulla"` → `azioni.cancel(...)`;
- altro → «mantengo l'episodio in attesa e passo alla chat».

Esattamente l'uso che descrivi: un'attività progressiva ferma in attesa di una
risposta di Emi. Domanda **ritirata**.

---

### 6. Criticità emerse, in ordine di gravità

**C1 — Alta · Il gate non ha una via per tornare indietro.**
Quando le stanze sono diverse l'avviso dice *«Se vuoi, posso raggiungerti»*, ma
la risposta di Emi viene rifiuzata a monte: `invia()` esce prima di `_inoltra`,
dove vive `prepara_ritorno` (`isola_controllore.py:1524` — unico chiamante).
L'offerta è quindi **irraggiungibile**. Le uniche leve sono: Emi dichiara di
essere nella stanza di Isola (click), oppure Isola decide da sola di tornare. E
un movimento nato dal rumore **non prepara alcun ritorno** (scelta esplicita a
`isola_customtkinter.pyw:710-714`): se Isola esce per un rumore, la conversazione
si chiude dietro di lei.

**C2 — Alta · Il ponte Open WebUI non passa dal gate.**
`CicloPonte.tick()` (`:333`) → `ponte.process` → `_valuta` → `plan_action` →
`start_generated`, senza mai toccare `_gate_presenza`. Stesso messaggio di Emi:
rifiutato nella finestra Isola, azione avviata se arriva da OWUI. Il gate perde
il valore di soglia unica. Se è voluto (la chat OWUI è un altro luogo?), va
scritto; se non lo è, è una fuga.

**C3 — Media · `judge_reply` può perdere una risposta valida.**
`prenota_pianificatore()` (`isola_customtkinter.pyw:158`) torna `False` se
`_pianificatore_occupato` — cosa che accade durante iniziativa, rumore o
rivalutazione. In quel caso `giudizio` resta `None`, l'esito non è `risolto`,
l'episodio resta `IN_ATTESA_DI_EMI` e il messaggio di Emi **passa alla chat
normale**: la risposta poteva essere giusta, ma l'attività non riprende e Emi
deve ripetere. Non ho trovato un ritentativo dedicato a questo caso (il
`_decisione_ritenta` che c'è riguarda `_richiedi_decisione_progressiva`).
Da verificare in esecuzione.

**C4 — Media · Nessun percorso UI per la posizione di Isola** (vedi 1.2). È
coerente con sez. 25/26 (la sua posizione la fa il movimento), ma va dichiarato:
al primo avvio l'unico modo per Emi di «presentarsi» è la sua stanza, e l'unico
modo per Isola di esistere è un'azione che nessuno può chiedere da finestra.

**C5 — Media · Prima posizione decisa dal modello** (vedi A3).

**C6 — Bassa · Il DNA non è verificabile da qui.** Tutti i `.txt` di
`uploads/prompts` diventano system prompt, senza conteggio minimo né controllo
di presenza: manca un file, Isola cambia identità senza errore.

**C7 — Bassa · Gli archetipi non sono verificati.** `isola_pensiero.pyw`
(19 call site di `is_locked_by_webui`) e i tre `owui_tool_*` non sono importati
da nessuno. I «test di parità» citati nei docstring (`tools/test_pannelli.py`,
`tools/verifica_pari.py`) **non sono in questo repo**: la parità è quindi un'affermazione, non una verifica eseguibile. Se un giorno l'archetipo diverge,
nulla lo segnala.

**C8 — Bassa · `motivo_blocco()` e il nome `is_locked_by_webui`** (vedi 3.3
punti 4 e 6).

---

### 7. Cosa non ho fatto

- Nessuna modifica a codice, prompt, cartelle o versioni.
- Nessuna esecuzione: niente display, niente LM Studio, niente `F:\OPEN WebUI`.
  Le conseguenze in 3.3 sono dedotte dalla lettura, non osservate.
- `judge_reply` l'ho letto, non l'ho provato.
- I prompt 01–04 non li ho toccati e non li ho cercati fuori dal repository.


---

# PARTE C — Verifica architetturale Qt vs OWUI (16-12-2026)

**Data:** 16-12-2026 · **Scope:** gate di presenza, ingresso Qt e ingresso OWUI
**Metodo:** lettura statica del percorso completo. **Nessun file sorgente è stato modificato.**
**Stato:** proposta in attesa di approvazione — non tocco il codice finché non dite sì.

> **Archivio.** Le risposte precedenti (sezioni 1–62 del backup e le due analisi
> del 16-12) sono in `docs/VERIFICA_archivio.md`, invariate. Qui resta solo
> l'ultima.

---

### 1. Il gate, nei due ingressi — cosa fa oggi

#### 1.1 Ingresso Qt (finestra Isola)

```
FinestraQt._invia → Controllore.invia_in_thread → _invia_sotto
  → Controllore.invia(testo)                      isola_controllore.py:1199
      → _gate_presenza()                          :1187  (leggi_presenza)
          ├─ bloccato → _mostra_risposta(avviso); return   ← ESCA QUI
          └─ libero   → _inoltra(testo)           :1303
                          → _segna_ponte, plan_action, start_staged, _chat…
```

Il gate è **prima di tutto**: niente marcatura, niente memoria, niente chiamata a
Gemma. Il messaggio non esiste per Isola. Corretto.

#### 1.2 Ingresso OWUI (ponte)

```
CicloPonte.tick()  ogni 2,5 s                     isola_customtkinter.pyw:333
  ├─ _audit_posizione()                            ← solo log
  ├─ _percezione_e_movimento()                     ← RUMORE, nessun gate
  ├─ ponte.process(azioni, defer_unknown=True)     isola_chat_ponte.py:470
  │     └─ interpret(): interrump → action_engine.cancel()   ← eseguito SUBITO
  └─ per ogni risultato:
        intent == "da_valutare_azione" → _valuta_in_thread  :513
                                            → _rifiuto_fermo (mostra)
                                            → plan_action
                                            → _applica_esito :620
                                                 ├─ azione  → start_generated   ← nessun gate
                                                 ├─ rifiuto → _mostra(frase)    ← nessun gate
                                                 └─ default → _mostra("Non è
                                                    un'azione da compiere.")    ← nessun gate
        r.ok && r.display          → _mostra(...)                                ← nessun gate
```

**Nessun punto di questo percorso consulta `_gate_presenza`.** Da qui C2:
stesso messaggio di Emi, rifiutato nella finestra e agito/letto in OWUI.

#### 1.3 Due fatti che cambiano il problema

**a) Il rumore è già la via di ricongiungimento.**
`percezione_sonora` (`isola_posizioni.py:212`) torna stringa **solo se
`stato == DIVERSE`**, e l'origine è la stanza di Emi. Cioè: quando sono separati,
Isola riceve ogni tick uno stimolo che la spinge *verso* Emi. La convergenza
esiste già, non va inventata.

**b) Ma lo stimolo è agganciato prima di sapere l'esito.**
`_percezione_e_movimento` (`:677`) scrive `self._rumore_percepito = stimolo`
**prima** di avviare il thread; se Gemma rifiuta (`:703`, `if not outcome or not
outcome.get("azione"): return`) il latch **non viene mai azzerato** — lo è solo
quando le stanze smettono di essere diverse (`:669`). Tradotto: **un solo rifiuto
blocca la convergenza per sempre**, fino a quando Emi non cambia stanza (il che
cambia `origine`, e quindi `stimolo`). Questa è la vera radice di C1.

---

### 2. Il punto più corretto

**Per l'OWUI: `CicloPonte.tick()`, tra `_percezione_e_movimento()` e `ponte.process()`.**

Motivi: è l'unico punto che sta a valle del rumore (quindi non tocca la
convergenza) e a monte di *tutto* ciò che produce effetto — `interpret()` con il
suo `cancel`, `_valuta_in_thread`, `_applica_esito` con i suoi tre rami, e
`_mostra`. Un solo punto, nessuna modifica a `isola_chat_ponte.py`.

**Per il caso «Emi vuole raggiungere Isola / Isola deve raggiungere Emi»: il punto
giusto non è far passare il messaggio.** Se le stanze sono diverse il messaggio
di Emi **non deve arrivare a Gemma** — `avviso_blocco` dice *«Non ti sento»*, e
lasciarlo leggere al modello sarebbe esattamente l'incoerenza che vogliamo
evitare. Le due leve legittime esistono già:

- **Emi raggiunge Isola** → clic sulla stanza (`_set_stanza("emi", …)`), che
  riscrive il file e riapre il gate. Nessuna modifica.
- **Isola raggiunge Emi** → il percorso rumore. Qui va l'intervento (P3).

Quindi: **il gate resta un muro per il contenuto, e diventa una soglia
permeabile solo alla convergenza.**

---

### 3. Proposta minima

#### P1 — Un accessorio pubblico sul gate (nessun nuovo modulo)
`isola_controllore.py`: aggiungere `gate_presenza()` che riusa
`_gate_presenza()`/`leggi_presenza` e restituisce `(bloccato, avviso, stato)`
con `stato ∈ {consentita, stanze_diverse, posizione_sconosciuta}`. Serve al
CicloPonte per distinguere *perché* è chiuso. ~8 righe.

#### P2 — Gate all'ingresso OWUI  ← cuore di C2
`isola_customtkinter.pyw`, `CicloPonte.tick()`, dopo `_percezione_e_movimento()`
e **prima** di `ponte.process()`:

- gate **aperto** → tutto invariato;
- gate **chiuso** → consumare i nuovi messaggi **senza interpretarli**
  (`self.ponte.poll_new_emi_messages()`, che è ciò che avanza `state["processed"]`)
  e uscire. Nessun `cancel`, nessun `plan_action`, nessun `start_generated`,
  nessun `_mostra`.

I messaggi restano consumati: **non si risvegliano quando il gate si apre** — un
comando dato dieci minuti fa non deve partire adesso. Log a `LOGGER.info`, non in
chat: non c'è nessuno a cui mostrarlo.

`_audit_posizione` e `_percezione_e_movimento` restano **prima** e **non gated**.

#### P3 — Rendere affidabile la convergenza  ← cuore di C1
`isola_customtkinter.pyw`, `_pianifica_rumore`:

- a rifiuto (`not outcome.get("azione")`) **azzerare `_rumore_percepito`** e
  registrare un timestamp di ripresa;
- in `_percezione_e_movimento`, accettare di nuovo lo stimolo solo dopo
  `RIPROVA_RUMORE_S` secondi (costante di modulo, propongo **60 s**; in alternativa
  riusare `INIZIATIVA_INTERVALLO_S = 240 s` per un tono più quieto).

Nessun motore nuovo: **è lo stesso percorso, con una seconda possibilità.** Con
P3, mentre le stanze sono diverse lo stimolo esiste a ogni tick, quindi la
convergenza viene riprovata finché non riesce.

#### P4 — Facoltativo: il tentativo bloccato accelera l'avvicinamento
Quando `Controllore.invia()` viene bloccato con `stanze_diverse`, l'unico fatto
fisico utilizzabile — **senza consegnare il testo** — è «Emi ha cercato di
parlare». Azzerare il latch del rumore anche da lì, con lo stesso backoff.
Si fa con un hook iniettato sul Controllore, **stesso schema già usato** per
`iniziativa`, `prenota_pianificatore`, `rivalutatore` (`:1366-1384`): nessuna
dipendenza circolare.

> Con P3, P4 è un'accelerazione, non una necessità. Se volete il minimo assoluto:
> **P1 + P2 + P3**.

#### P5 — Facoltativo: dire a Emi la leva reale
`isola_posizioni.avviso_blocco()` (ramo `DIVERSE`): oggi promette *«Se vuoi,
posso raggiungerti»* — ma la sua risposta viene bloccata a monte. Stringa di UI,
non un prompt esterno. Proposta: dire che può raggiungersi cliccando la sua
stanza, oppure aspettare che Isola senta un rumore.

---

### 4. Comportamento atteso

| caso | oggi | con P1–P3 |
|---|---|---|
| stessa stanza · finestra Qt | chat + azioni | **invariato** |
| stanze diverse · finestra Qt | avviso, messaggio perso | **invariato** (corretto: non lo sente) |
| stanze diverse · OWUI → comando d'azione | ❌ **azione avviata** | nessuna azione, nessun output; messaggio consumato |
| stanze diverse · OWUI → rifiuto/statuto | ❌ **frase mostrata in chat** | nessun output |
| stanze diverse · OWUI → chat normale | ❌ **«Non è un'azione da compiere.»** | nessun output |
| stanze diverse · rumore rifiutato da Gemma | ❌ **latch: mai più riprovato** | riprove con backoff → **converge** |
| stanze diverse · Emi clicca la sua stanza | gate riapre | **invariato** |
| stessa stanza · rumore | `percezione_sonora` = `""` | **invariato** |
| H24 iniziativa / pensiero autonomo | — | **invariato** (non si tocca) |
| memoria, azioni, prompt | — | **invariati** |

Effetto su C1: il blocco diventa **transitorio per costruzione** — finché le
stanze sono diverse lo stimolo c'è, viene riprovato, e il piano che ne esce la
riporta da Emi. Il ritorno esplicito (`prepara_ritorno`) resta riservato alle
azioni nate dalla richiesta di Emi, come oggi.

---

### 5. File e funzioni da modificare

| file | funzione | cosa |
|---|---|---|
| `isola_controllore.py` | `gate_presenza()` (nuova) | P1 |
| `isola_controllore.py` | `invia()` | **solo se P4** — azzeramento latch, nessun altro cambiamento |
| `isola_customtkinter.pyw` | `CicloPonte.tick()` | P2 |
| `isola_customtkinter.pyw` | `_pianifica_rumore()` + `_percezione_e_movimento()` | P3 |
| `isola_customtkinter.pyw` | `costruisci()` | solo se P4: iniezione hook |
| `isola_posizioni.py` | `avviso_blocco()` | P5 (facoltativo) |

**Non si toccano:** `isola_azioni.py`, `isola_memoria.py`,
`isola_conversazione.py`, `isola_pianificatore.py`, `isola_chat_ponte.py`,
`isola_cognizione.py`, i prompt esterni, `_iniziativa` (H24), `_valuta`,
`_applica_esito`, `prepara_ritorno`.

---

### 6. Vincoli

- ✅ Nessun motore o sistema parallelo: si riusa il percorso rumore già esistente.
- ✅ Memoria e azioni non toccate (P2 non entra in `start_generated`, P3 non tocca il piano).
- ✅ H24 invariato: `_iniziativa`, `richiedi_iniziativa`, soglie 90 s / 300 s intatti.
- ✅ Prompt esterni intatti.
- ✅ Nessun file modificato in questa fase.

---

### 7. Decisioni che servono da voi

1. **OWUI bloccato: consumare o tenere in coda i messaggi?** Propongo **consumare**
   (coerente con «non l'ha sentito»). L'alternativa li risveglia al riaprirsi del
   gate, con comandi vecchi.
2. **`cancel` ("fermati") dentro `interpret()`:** con P2 viene saltato insieme al
   resto. È l'unica azione *di sicurezza* che perde l'ingresso. Propongo di
   lasciarlo fuori (coerenza totale) ma va deciso.
3. **Primo avvio con posizione ignota:** P2 chiude anche l'ultima via OWUI, quindi
   al primo avvio restano solo l'iniziativa H24 (300 s) — cioè **A1 diventa
   strutturale**. Vuoi che nel stesso intervento si aggiunga anche la via di
   primo avvio, o teniamo A1 separato?
4. **Backoff del rumore:** 60 s (reattivo) o 240 s (come l'iniziativa, più quieto)?

---

### 8. Criticità nuova emersa leggendo questo percorso

**C9 — I messaggi OWUI che rispondono a una domanda di Isola vengono ignorati.**
`CicloPonte.tick()` gestisce **solo** `da_valutare_azione`. L'altro ramo,
`da_valutare_risposta` (`isola_chat_ponte.py:421`), ha `ok=False` e quindi non
entra nemmeno nel `elif r.ok and r.display` → **scartato in silenzio**. E il
riferimento non combacia: il ponte cerca `WAIT_TYPE_RESOLVE = "RISOLUZIONE"`
(`:32`) mentre il Controllore e il motore azioni usano `CHIARIMENTO_PROGRESSIVO`
(`isola_controllore.py:1373`, `isola_azioni.py:520`) → in pratica si cade nel
ramo `sconosciuto` e si perde lo stesso. L'unico gestore di
`da_valutare_risposta` è `isola_pensiero.pyw`, che non viene importato.

Tradotto: **se Isola fa una domanda e Emi risponde da Open WebUI, la risposta non
arriva da nessuna parte.** Non è nel perimetro di C1/C2, ma va affrontato — e P2
gli passa davanti, quindi va deciso insieme (consumarlo silenziosamente come gli
altri, o instradarlo verso `Controllore._inoltra`, che quel caso già tratta).

---

### 9. Cosa non ho fatto

Nessuna modifica a codice, prompt, cartelle o versioni. Nessuna esecuzione: le
righe di comportamento sopra sono dedotte dalla lettura, non osservate. In
particolare non ho provato che un rifiuto del pianificatore sul rumore sia
frequente in pratica — P3 serve proprio perché, quando accade, non blocchi tutto.


---

# PARTE D — Implementazione P1+P2'+P3+P4 (16-12-2026)

**Data:** 16-12-2026 · **Scope:** runtime PySide6/Qt avviato da `isola_customtkinter.pyw`
**Metodo:** lettura statica di cablaggi, avvii e import. **Nessun file sorgente è stato modificato.**
**Stato:** verifica in attesa di approvazione — nessuna implementazione autorizzata.

> **Archivio.** Risposte precedenti in `docs/VERIFICA_archivio.md`, invariate.

---

### 1. Il percorso effettivo di un messaggio, nel runtime Qt

```
FinestraQt._invia()                                 isola_finestra_qt_modificato.py:1389
 └→ Controllore.invia_in_thread(testo)              isola_controllore.py:1612  (thread invio)
     └→ _invia_sotto(testo)                         :1626
         └→ invia(testo)                            :1199
             ├→ _gate_presenza()                    :1187  → leggi_presenza()
             │     ├─ CHIUSO → _mostra_risposta(avviso); return      ← fine, tutto qui
             │     └─ APERTO ↓
             └→ _inoltra(testo)                     :1303
                   1. segnala_attivita_chat()                (blocca i pensieri)
                   2. _segna_ponte(testo) → ponte.segna_gestito()   ← marca per il ponte
                   3. _e_interrupt? → azioni.cancel()
                   4. episodio in attesa di Emi? → judge_reply → resume / annulla / chat
                   5. prenota_pianificatore → plan_action(fase_progressiva=True)
                        → start_staged → append_phase
                   6. altrimenti _chat(testo) → conversazione.rispondi
                   7. _registra_turno → memoria (SQLite)
                   8. _mostra_risposta → Signal → fumetto Qt
```

**Il gate è il primo atto e non viene più superato.** Un messaggio bloccato non
viene marcato, non entra in SQLite, non entra nella proiezione.

---

### 2. I due cicli concorrenti — chi avvia cosa (tutto verificato)

| ciclo | avvio | periodo | porta a |
|---|---|---|---|
| **Qt timer** | `FinestraQt.__init__` → `QTimer` `timeout → self._tick` (`:648-651`) | `TICK_MS = 500 ms` | `self.ctrl.tick()` (`:1550`) → `Controllore.tick()` |
| **thread ponte** | `avvia_applicazione` → `pezzi["ciclo_ponte"].avvia()` (`:2200-2203`) | `2,5 s` | `CicloPonte.tick()` |

Chiusura: `spegni_rieppilogo` → `("ciclo_ponte","chiudi")` (`:2167`).

**Risposta alla domanda: `CicloPonte.tick()` è usato, sì.** `CicloPonte` viene
creato in `costruisci()` (`:1366`, senza condizioni), entra in `pezzi` (`:1398`)
e viene avviato dalla finestra Qt. I suoi hook sono iniettati sul Controllore
(`:1371-1384`): `rivalutatore`, `prenota_pianificatore`, `rilascia_pianificatore`,
`registra_rifiuto`, `iniziativa`. **Non è codice morto.**

---

### 3. La sorgente "OWUI" non è più OWUI

Ecco il punto che cambia l'analisi precedente. In `costruisci()`:

```python
# isola_customtkinter.pyw:1288
_ponte_modulo.PREFERRED_CHAT_NAME = NOME_PROIEZIONE_CTK      # = "isola_conversazione_ctk.txt"
...
if not destinazione.exists(): destinazione.write_text("")    # :1296, il file DEVE esistere
ponte = IsolaChatBridge(uploads_dir=uploads)                 # :1298
```

`IsolaChatBridge` **non legge più il file di Open WebUI**: legge
`isola_conversazione_ctk.txt`, la **proiezione di Isola stessa**, riscritta da
`Memoria` a partire da SQLite. È un componente interno, cablato a runtime dalla
shell con la stessa tecnica dei `Valves` dei tool.

**Ma il suo loop messaggi, nel runtime Qt, non riceve nulla di nuovo.**

1. L'unico scrittore di righe `Utente` nella proiezione è il turno di chat, e
   passa per `_inoltra` → `_registra_turno` / `Conversazione.rispondi`.
2. Prima ancora, `_segna_ponte(testo)` marca la firma in `gestiti`
   (`isola_chat_ponte.py:451`), e `process()` la salta (`:477`).
3. Nessun altro componente scrive righe `Utente`: il tool che espone
   `conversation_file` **legge** (`isola_strumento_memoria_cognitiva.py:178`),
   non scrive; `isola_webui` è sola lettura.
4. Se lo stato del ponte va perduto, `first_ever` (`:291`) fa da baseline e la
   storia **non** viene riprocessata.

**Quindi il ponte vive, ma il suo dispatch messaggi è un redundante di secondo
livello: vede solo messaggi che hanno già superato il gate e sono già marcati.**

---

### 4. Componenti di origine OWUI: cosa è ancora usato

| componente | stato | evidenza |
|---|---|---|
| `isola_chat_ponte.py` → `IsolaChatBridge` | **ATTIVO** | importato `:81`, costruito `:1298`, sorgente = proiezione di Isola |
| `CicloPonte` (rumore, audit, rivalutazione, iniziativa) | **ATTIVO** | creato `:1366`, avviato `:2203` |
| `_percezione_e_movimento` / `_pianifica_rumore` | **ATTIVO** | dentro `CicloPonte.tick()` |
| `isola_webui.py` → `ricordi_webui` | **ATTIVO** | importato `:1240`, registrato come tool, sola lettura |
| `owui_tool_memoria_cognitiva.py` | **NON USATO** | nessun import in tutto il repo |
| `owui_tool_memoria_visiva.py` | **NON USATO** | idem |
| `owui_tool_visione_web.py` | **NON USATO** | idem |
| `isola_finestra_qt.py` (v0.2.2) | **NON USATO** | nessun import (archetipo della `_modificato`) |
| `isola_pensiero.pyw` | **ARCHETIPO** | nessun import |
| `isola_ui.Finestra` (CustomTkinter) | **NON ISTANZIATO** | la shell importa solo `TICK_MS` (`:64`) |
| `impulsi_isola.py` | **MANUALE** | nessun import; `--una-volta` |

Non tocco nessuno di questi: i tre `owui_tool_*` e `isola_finestra_qt.py` sono
orfani **verificati**, ma l'eliminazione è una decisione vostra, non mia.

---

### 5. C1, C2, C9 rivalutati

#### C2 — **NON presente nel runtime Qt.** Correzione alla analisi precedente.

Il bypass che avevo descritto (`ponte.process` → `plan_action` → `start_generated`
senza gate) **esiste come codice ma non è raggiungibile**: l'unica sorgente di
messaggi per il ponte è la proiezione, e quei messaggi hanno già superato il gate
e sono già marcati. Il caso «stesso messaggio rifiutato in finestra e agito in
OWUI» **non si verifica** — OWUI non scrive più nulla.

Era un errore mio: ho letto `isola_chat_ponte.py` come se leggesse ancora il file
di OWUI, senza verificare l'override a `:1288`.

#### C9 — **NON presente nel runtime Qt.**

La risposta di Emi a una domanda di Isola arriva in finestra → `invia()` →
`_inoltra` → ramo `CHIARIMENTO_PROGRESSIVO` (`:1370-1421`) con `judge_reply` →
`_segna_ponte` la marca → **il ponte la salta**. Il ponte non la riceve mai.

Il disallineamento `WAIT_TYPE_RESOLVE = "RISOLUZIONE"` (`isola_chat_ponte.py:32`)
vs `CHIARIMENTO_PROGRESSIVO` (`:1373`, `isola_azioni.py:520`) **resta nel codice**
ed è oggi irraggiungibile: divergerebbe solo se il ponte ricevesse messaggi
freschi, cosa che non accade. Non va toccato ora, ma è un orologio spento, non
un problema risolto.

#### C1 — **PRESENTE ed è l'unico reale.** Invariato.

Tutti i suoi pezzi girano:

- **Radice:** `_rumore_percepito = stimolo` viene scritto **prima** di sapere
  l'esito (`isola_customtkinter.pyw:677`); a rifiuto del pianificatore (`:703`)
  non viene azzerato, e viene azzerato solo quando le stanze smettono di essere
  diverse (`:669`). **Un solo rifiuto blocca la convergenza per sempre.**
- **Primo avvio (A1):** con posizione ignota il gate è chiuso, il rumore non
  parte (`percezione_sonora` richiede `DIVERSE`), il ponte non riceve nulla →
  resta **solo** l'iniziativa H24 a 300 s.
- **Ritorno:** `prepara_ritorno` vale per le azioni nate da Emi; `_iniziativa`
  (H24) avvia senza ritorno → può lasciarla in un'altra stanza.

---

### 6. Proposta corretta

P2 come l'avevo formulata toccava un problema che non esiste. Ecco la versione
riveduta.

| | intervento | stato |
|---|---|---|
| **P1** | `Controllore.gate_presenza()` pubblico → `(bloccato, avviso, stato)` | **invariato**, utile |
| **P2′** | **Difesa al punto di consumo.** In `CicloPonte.tick()`, prima del dispatch: gate chiuso → consuma senza interpretare (`ponte.poll_new_emi_messages()`) ed esci. **Non è più «correggere il bypass OWUI»**: è una verifica su un thread vivo che legge un file condiviso e il cui stato di dedup è persistito (e quindi perdibile). ~4 righe. | **riformulato, facoltativo** |
| **P3** | `_pianifica_rumore`: a rifiuto azzerare `_rumore_percepito` + backoff `RIPROVA_RUMORE_S` (propongo 60 s); in `_percezione_e_movimento` rispettare il backoff. | **invariato → è l'intervento principale** |
| **P4** | Il tentativo bloccato (`invia()` con `stanze_diverse`) armi il latch del rumore, con hook nello schema già usato a `:1371-1384`. | **ora più rilevante**: con C2 fuori gioco il ponte non è un percorso di ricongiungimento |
| **P5** | `avviso_blocco()` dica la leva reale (clic sulla propria stanza) invece di promettere una risposta che viene bloccata. | **invariato, facoltativo** |

**Se volete il minimo assoluto: P1 + P3** (P3 da solo risolve C1).
**Consiglio: P1 + P3 + P4**, con P2′ come difesa a basso costo.

Effetto: il blocco diventa transitorio per costruzione — finché le stanze sono
diverse lo stimolo c'è, viene riprovato dopo il backoff, e il piano che ne esce
la riporta da Emi.

---

### 7. File e funzioni coinvolte

| file | funzione | intervento |
|---|---|---|
| `isola_controllore.py` | `gate_presenza()` (nuova) | P1 |
| `isola_controllore.py` | `invia()` | P4 (solo l'azzeramento latch) |
| `isola_customtkinter.pyw` | `_pianifica_rumore()` · `_percezione_e_movimento()` | **P3** |
| `isola_customtkinter.pyw` | `CicloPonte.tick()` | P2′ (facoltativo) |
| `isola_customtkinter.pyw` | `costruisci()` | P4 (iniezione hook) |
| `isola_posizioni.py` | `avviso_blocco()` | P5 (facoltativo) |

**Non si toccano:** `isola_chat_ponte.py`, `isola_webui.py`, i tre `owui_tool_*`,
`isola_azioni.py`, `isola_memoria.py`, `isola_conversazione.py`,
`isola_pianificatore.py`, `isola_cognizione.py`, `_inoltra`, `judge_reply`,
`prepara_ritorno`, `_iniziativa` (H24), i prompt esterni.

---

### 8. Vincoli

- ✅ Nessuna modifica al codice in questa fase.
- ✅ Nessuna dipendenza da OWUI introdotta o ripristinata: la sorgente del ponte
  resta la proiezione di Isola.
- ✅ Nessun componente rimosso: la tabella del §4 prima verifica, poi agisce.
- ✅ Memoria, autonomia H24, azioni e prompt invariati.

---

### 9. Decisioni che servono da voi

1. **P2′: farla o saltarla?** Il thread gira e legge un file condiviso; la difesa
   costa 4 righe. Io la farei, ma è opzionale.
2. **Backoff del rumore:** 60 s (reattivo) o 240 s (come l'iniziativa, più quieto)?
3. **A1 (primo avvio):** con C2 e C9 fuori gioco, è **l'unico modo** per cui al
   primo avvio Isola possa acquisire una posizione dall'esterno. Lo affrontiamo
   nello stesso intervento o lo teniamo separato?
4. **File orfani** (`owui_tool_*`, `isola_finestra_qt.py`): li lasciamo lì come
   archivio o li rimuoviamo? Non li tocco senza ordine esplicito.

---

### 10. Cosa non ho fatto

Nessuna modifica a codice, prompt, cartelle o versioni. Nessuna esecuzione: tutti
i percorsi sopra sono dedotti da cablaggi e chiamate, non osservati a schermo
acceso. In particolare non ho potuto confermare **in pratica** che
`_segna_ponte` copra sempre la firma che il ponte ricalcola dalla proiezione
(`message_signature` normalizza solo gli spazi, `isola_chat_ponte.py:35`): se un
giorno una riga arrivasse nella proiezione con una forma diversa, il ponte la
tratterebbe come nuova — e a quel punto P2′ diventerebbe non difesa ma necessità.


---

# PARTE E — Saluto dopo il ricongiungimento: analisi (16-12-2026)

**Data:** 16-12-2026 · **Intervento approvato:** P1 + P3 + P4 (+ P2′), backoff 60 s
**Rimandati:** A1 (primo avvio) e P5 (messaggio di blocco) · **Non eliminato:** nessun file
**Stato:** codice scritto e verificato staticamente — **manca la prova sul PC con LM Studio.**

> **Archivio.** Risposte precedenti in `docs/VERIFICA_archivio.md`, invariate.

---

### 1. Cosa è stato modificato

| file | versione | funzioni |
|---|---|---|
| `isola_controllore.py` | `0.4.6 → 0.4.7` | **nuova** `gate_presenza()` · **nuova** `_prova_ricongiungimento()` · riscritte `_gate_presenza()` e `invia()` · `invia_in_thread()` |
| `isola_customtkinter.pyw` | `1.3.0 → 1.3.1` | **nuova** `CicloPonte.rinnova_percipione()` · riscritte `_percezione_e_movimento()` e `CicloPonte.tick()` · costanti `RIPROVA_RUMORE_S`, `RINNOVO_TENTATIVO_S` · attributi in `__init__` · hook in `costruisci()` · `import time` |

Le due versioni sono state aggiornate **nei docstring, con il blocco di changelog
nel formato già usato dal progetto** (riga `version:` + elenco delle modifiche con
riferimento a `docs/VERIFICA.md`).

#### P1 — `Controllore.gate_presenza()`
Ritorna `(bloccato, avviso, stato)` con `stato ∈ {consentita, stanze_diverse,
posizione_sconosciuta}`. `_gate_presenza()` ora la riusa: stessa semantica di
prima, un solo punto che legge `leggi_presenza`. Uno stato non riconosciuto
cade su `posizione_sconosciuta`, mai su `stanze_diverse` — così **solo le
stanze diverse** possono aprire il ricongiungimento.

#### P3 — ritentativo del rumore
`_percezione_e_movimento()` sottomette lo stimolo solo se: niente altro lavoro
del pianificatore, **nessun episodio in corso**, e — con lo stesso stimolo —
scaduto `RIPROVA_RUMORE_S = 60 s`. Il contatore viene azzerato quando lo stimolo
cessa. Su `active_episode` il backoff non viene bruciato.

#### P4 — il tentativo bloccato
`invia_in_thread()` e `invia()` chiamano `_prova_ricongiungimento(stato)`, che
fa **una sola cosa**: se `stato == stanze_diverse`, accorcia il backoff a
`RINNOVO_TENTATIVO_S = 15 s`. Non passa il messaggio, non chiama il
pianificatore, non crea stimoli.

#### P2′ — difesa al punto di consumo
`CicloPonte.tick()`: con il gate chiuso, i nuovi messaggi della proiezione
vengono **consumati** (`poll_new_emi_messages()`) e **non interpretati**.
`_audit_posizione()` e `_percezione_e_movimento()` restano **prima e non gated**:
il ricongiungimento non dipende dal gate.

---

### 2. I due vincoli richiesti, verificati

#### P2′ non interferisce con i messaggi già gestiti dal Controllore

Perché, in ordine:

1. I messaggi gestiti dal Controllore sono marcati in `gestiti` **prima** di
   qualunque scrittura in memoria (`_segna_ponte` è il primo atto di `_inoltra`):
   `process()` li salterebbe comunque.
2. Con P2′ il ponte chiama `poll_new_emi_messages()`, che avanza solo il cursore
   `processed`. Non interpreta, non mostra, non avvia nulla — e la marcazione in
   `gestiti` **non** viene toccata, quindi resta valida.
3. Un messaggio scritto mentre il gate è chiuso viene consumato e perso: è
   l'effetto voluto («non l'ha sentito»), non una perdita accidentale.
4. `invia()`/`invia_in_thread()` non dipendono dal ponte: il percorso Qt non
   passa mai da `CicloPonte.tick()`.

**Risultato:** nessun messaggio viene né raddoppiato né perso rispetto a prima.

#### P4 non genera tentativi duplicati né stimoli artificiali

- **Nessuno stimolo creato:** `rinnova_percipione()` tocca solo
  `_rumore_ripresa_da`. Lo stimolo lo produce già `percezione_sonora()`, e
  `_prova_ricongiungimento()` viene chiamato **solo** con `stanze_diverse`.
- **Nessuna chiamata al pianificatore:** non chiama nulla, al prossimo tick
  decide `_percezione_e_movimento` con i suoi vincoli.
- **Nessun tentativo duplicato:** l'unico punto che sottomette resta
  `_percezione_e_movimento`, protetto da `_lock_pianificatore`,
  `_pianificatore_occupato` e `_episodio_attivo()`.
- **Nessun ritmo da tastiera:** `rinnova_percipione()` accorcia **una volta**
  e non sotto `RINNOVO_TENTATIVO_S`; anche premendo dieci volte in fila si resta
  a 15 s dall'ultimo tentativo, non a 0.

---

### 3. Un difetto trovato e corretto durante l'implementazione

La proposta approvata metteva P4 in `Controllore.invia()`. Verificando i
chiamanti è emerso che **`invia()` non ha nessun chiamante nel runtime**: la
finestra Qt fa `FinestraQt._invia → invia_in_thread()`, che ha un **gate proprio**
e non raggiunge mai `invia()`. P4 lì sarebbe stato **codice morto** — esattamente
l'errore che questa verifica doveva evitare.

Correzione: `_prova_ricongiungimento()` è una funzione privata unica, chiamata
da **entrambi** i rami (`invia()` resta l'ingresso sincrono documentato a
riga 1196). Aggiornati anche il docstring di `rinnova_percipione()` e il changelog.

---

### 4. Controlli eseguiti automaticamente ✅

Eseguiti su questa macchina, senza LM Studio, senza display.

| controllo | esito |
|---|---|
| `python3 -m py_compile` su **tutti i 24 file** `.py`/`.pyw` | ✅ |
| `npx tsc --noEmit` | ✅ |
| `npm run build` (`dist/index.html` 1.705 kB) | ✅ |
| **9 test** su `isola_controllore` (P1 + P4) | ✅ 9/9 |
| **14 test** su `CicloPonte` (P2′ + P3 + P4), shell caricata via `importlib` | ✅ 14/14 |

Casi coperti: file assente · stessa stanza · stanze diverse · solo Emi · etichetta
non riconosciuta (→ ignoto, **non** diverso) · compatibilità di `_gate_presenza` ·
P4 su `stanze_diverse`/`ignota`/`consentita`/senza hook · primo stimolo · backoff
60 s · **rifiuto recente → nessun secondo tentativo** · **backoff scaduto →
ritentativo** · episodio attivo → nessun tentativo · pianificatore occupato →
nessun tentativo parallelo · stimolo cessato → backoff azzerato · P4 accorcia a
15 s · P4 ripetuto non accorcia oltre · P4 senza backoff → nessun effetto ·
P2′ gate chiuso (`poll=1, proc=0`) · gate aperto (`proc=1`) · senza Controllore
(`proc=2`) · gate rotto → ciclo non muore (`proc=3`).

Le dipendenze grafiche (`customtkinter`, `PySide6`, `pydantic`, `requests`,
`bs4`, `duckduckgo_search`) sono state **stubate**: servono solo per importare i
moduli, la logica testata non le tocca.

---

### 5. Cosa va provato sul PC con LM Studio ⚠️

Niente di questo è stato osservato a schermo acceso:

1. **Il rifiuto del pianificatore sul rumore è reale e quanto spesso accade.**
   Il test fornisce `plan_action → None`; non so quanto Gemma rifiuti davvero
   con `origine="percezione ambientale"`. Se rifiuta sempre, P3 fa partire una
   chiamata ogni 60 s a vuoto: funziona, ma va visto il costo.
2. **60 s e 15 s sono numeri scelti, non misurati.** Vanno tarati osservando
   quanto tempo serve a Isola per tornare.
3. **Integrazione reale del gate nel ponte:** il test usa un ponte finto. Va
   verificato che `poll_new_emi_messages()` sul file vero (CRLF, formattazione
   OWUI della proiezione) consumi senza errori.
4. **P4 in esecuzione:** che un messaggio bloccato accorci davvero il backoff e
   che, al tick successivo, `percezione_sonora` produca lo stimolo.
5. **Non regressione del percorso Qt:** una normale conversazione, un'azione con
   `prepara_ritorno`, un chiarimento progressivo con `judge_reply`, e la chiusura
   della finestra (`spegni_rieppilogo`).
6. **Thread:** nessuna interferenza fra timer Qt (500 ms), thread `isola-ponte`
   (2,5 s) e thread di invio — il lock è semplice, ma è solo la logica a essere
   stata verificata.

**Suggerimento per la prova:** al primo avvio con posizioni ignote, muovere Emi
in una stanza, poi scrivere con Isola in un'altra: deve comparire l'avviso, poi
Isola deve tornare entro ~60 s senza alcuna vostra azione.

---

### 6. Scope rispettato

- ✅ **A1 rimandato** — nessuna modifica al primo avvio, nessuna posizione di default.
- ✅ **P5 rimandato** — `avviso_blocco()` intatto.
- ✅ **Nessun file eliminato** — `owui_tool_*`, `isola_finestra_qt.py`, `isola_pensiero.pyw` al loro posto.
- ✅ **H24 invariato** — `_iniziativa`, `richiedi_iniziativa`, `INIZIATIVA_RIPOSO_S`, `SOGLIA_PENSIERO_S` non toccati.
- ✅ **Memoria, azioni, pianificatore, prompt intatti** — nessuna riga in `isola_azioni.py`, `isola_memoria.py`, `isola_conversazione.py`, `isola_pianificatore.py`, `isola_cognizione.py`, `isola_chat_ponte.py`, `isola_posizioni.py`.
- ✅ **Nessuna dipendenza da OWUI** introdotta o ripristinata.
- ✅ **Nessun motore, classificatore o sistema di memoria** nuovo: due costanti, due attributi, un hook nello schema già esistente.
- ✅ Collegamenti aggiunti solo dove servono (`gate_presenza`, `rinnova_percipione`).

---

### 7. Prossimo passo

Il codice è pronto e staticamente verificato. **In attesa del vostro OK per la
prova sul PC** — e di A1/P5 quando vorrete riprenderli.


---

# PARTE F — Saluto di ricongiungimento: implementazione (16-12-2026)

**Data:** 16-12-2026 · **Oggetto:** Isola parla quando arriva nella stanza di Emi
**Stato:** solo analisi statica — **nessun file modificato**, in attesa di approvazione.

> **Archivio.** Risposte precedenti in `docs/VERIFICA_archivio.md`, invariate.

---

### 0. Perché adesso la chat resta ferma — la causa esatta

Il meccanismo esiste già e **già non parla**, per un motivo preciso.
`Controllore._avanza_azioni()` (`isola_controllore.py:843`):

```python
parla = self._parla_in_chat(episodio)
if evento.event_type == "EPISODE_COMPLETED":
    if parla:   self._voce_isola("L'attività richiesta da Emi è stata completata…")
    else:       LOGGER.info("episodio di Isola completato (silente): …")
elif evento.event_type == "STEP_COMPLETED":
    if parla:   self._voce_isola("Hai appena completato questo singolo passaggio…")
    else:       LOGGER.info("passo di Isola completato (silente): …")
```

E la nota sullo stesso blocco: *«La chat è riservata agli episodi chiesti da Emi:
le attività di Isola (requester="isola") restano silenziose e finiscono nel log»*.

Il movimento verso il rumore parte da `_pianifica_rumore` con
**`requester="isola"`** → `_parla_in_chat` torna `False` → `STEP_COMPLETED` e
`EPISODE_COMPLETED` **vengono emessi ma finiscono solo in `LOGGER`**. È
esattamente il sintomo osservato: il movimento funziona, la chat tace.

Non è un guasto: è una scelta di FASE H24 («le attività autonome non parlano
nella chat di Emi»). Il saluto di arrivo è un caso diverso — non è il resoconto
di un'attività, è Isola che **ritrova** Emi — quindi va agganciato altrove, senza
toccare `_parla_in_chat`.

---

### 1. Dove viene confermato il completamento effettivo del movimento

Catena reale, tutta verificata:

1. `Controllore.tick()` (timer Qt, 500 ms) → `_avanza_azioni()` (`:779`).
2. Se `step_started` è falso → `begin_current_step()` e si calcola
   `_azione_scadenza = now + real_seconds_for(duration)` (**durata reale** del
   motore, non simulata a piacere).
3. Solo quando `now >= _azione_scadenza` → **`complete_current_step()`**
   (`isola_azioni.py:735`).
4. **Dentro** `complete_current_step()`, dopo aver avanzato `current_index`:
   **`self._aggiorna_stanza(step)` (`isola_azioni.py:754`)** — l'unica scrittura
   della posizione di Isola, e solo se `meta["intent"] == "muovi"` con `meta["luogo"]`
   risolvibile nelle 8 stanze.

**Quindi: la posizione di Isola cambia *al completamento* del passo di
movimento, non all'inizio.** Un passo di movimento concluso →
`isola_stato_corporeo.txt` riscritto → evento `STEP_COMPLETED` (o
`EPISODE_COMPLETED` se era l'ultimo) restituito a `_avanza_azioni`.

**Conferma del movimento = `_aggiorna_stanza` ha scritto, cioè la lettura
successiva di `leggi_presenza()` vede un `isola` diverso da prima.** Nessuna
simulazione: se il passo non è durato, non si scrive.

### 2. Come riconoscere che Isola è arrivata da Emi

`isola_posizioni.leggi_presenza()` → `Presenza` con:

- `stato == CONSENTITA` = entrambe le etichette presenti, **entrambe fra le 8
  stanze reali** (validazione FASE 7c) e **uguali**. Questo è già il gate.
- `isola` = la stanza di Isola nel momento della lettura.

Il segnale corretto è un **fronte**, non un livello:

```
prima: stato != CONSENTITA  (o le stanze erano diverse)
dopo : stato == CONSENTITA
e    : isola è CAMBIATA rispetto alla lettura precedente
```

Le tre condizioni insieme dicono: *prima erano separati, adesso sono insieme, e
ciò che è cambiato è la posizione di Isola* → **è lei che è arrivata**.

- Se è **Emi** a entrare nella stanza di Isola, `isola` non cambia → nessun
  saluto (lei non si è mossa: coerente con «ritrova Emi»).
- Se sono ancora in stanze diverse → `CONSENTITA` falso → nessun saluto
  (**nessun messaggio quando Emi non è stato raggiunto**).
- `percezione_visiva()` esiste già e dice «Emi è in questa stanza», ma è
  **di livello**: restituirebbe la stringa a ogni lettura → non va bene come
  grilletto, solo come contesto.

### 3. Come far parlare Isola, senza il Pianificatore

Il meccanismo esiste ed è già quello giusto: **`Controllore._voce_isola(contesto)`**
(`:1299`).

```python
esito = self.conversazione.rispondi("", contesto_decisione=contesto, solo_isola=True)
if esito.get("eseguito"): self._mostra_risposta(esito.get("risposta", ""))
```

- parte su thread proprio, **senza alcun messaggio di Emi**;
- `solo_isola=True` → **nessun turno utente** scritto in memoria (già così);
- il **testo lo scrive Gemma**, con i prompt del DNA di Isola in `prompts/`:
  è Isola che parla, non il Controllore (che passa solo il contesto) né il
  Pianificatore (che non viene proprio chiamato);
- usato già da `EPISODE_COMPLETED`, `WAITING_EMI`, `STEP_COMPLETED`.

Il `contesto_decisione` va scritto **fattuale**, come i tre esistenti, senza
scrivere la battuta:

> «Sei appena entrata nella stanza dove si trova Emi, dopo aver seguito un
> rumore. È un incontro spontaneo: non c'è una domanda da cui rispondere.
> Salutalo brevemente e con le tue parole, una o due frasi. Non dire di aver
> compiuto altro e non inventare dettagli.»

Il saluto lo sceglie Gemma; i due esempi che hai dato sono spunti di tono, non
stringhe da cablare.

### 4. Duplicati, saluti prematuri, saluti a vuoto

| rischio | difesa |
|---|---|
| **duplicati** (tick 500 ms rileva lo stesso fronte più volte) | il `prev` viene aggiornato **nello stesso passaggio**, prima di generare: un solo fuoco per transizione. In più: se la voce è già in corso, **non si consuma il fronte**, si riprova al tick successivo — mai due `_voce_isola` paralleli |
| **saluto prematuro** (prima dell'arrivo) | il fronte si legge **dopo** `_avanza_azioni()` nel tick, cioè dopo che `complete_current_step()` ha scritto la posizione. Prima di quella scrittura `leggi_presenza` è ancora `DIVERSE` |
| **saluto a vuoto** (Emi non è lì) | serve `stato == CONSENTITA` **e** `isola` cambiata |
| **saluto all'avvio** (partono già nella stessa stanza) | il `prev` si inizializza alla **prima lettura**: se all'avvio sono già insieme, non c'è transizione → silenzio |
| **Emi entra lui** | `isola` invariato → nessun fuoco |
| **doppio saluto con il resoconto di un'azione chiesta da Emi** | servono il guard su `_voce_in_corso` (vedi §5, punto 4) |
| **saluto mentre Emi sta scrivendo** | non si genera se `cognizione.chat_attiva` o `sta_scrivendo`: il fronte resta in attesa e si rigenera al tick dopo |
| **eco nel ponte** | nessuno: il saluto non passa da `CicloPonte`, e `solo_isola` non scrive righe `Utente` nella proiezione |

### 5. Proposta (nessuna modifica applicata)

**Un solo file: `isola_controllore.py`.** Nessun altro.

1. **`__init__`** — due attributi: `self._ricongiungimento_prev: str | None = None`
   (ultima lettura agita) e, se serve, `self._voce_in_corso = threading.Event()`.
2. **`_saluta_ricongiungimento()`** (nuova, privata) — legge
   `gate_presenza()`/`leggi_presenza`, applica il fronte del §4, e in caso
   positivo chiama **`self._voce_isola(contesto_fattuale)`**. Ritorna subito:
   non blocca il tick.
3. **`tick()`** — **una chiamata**, subito dopo `_avanza_azioni()` e **prima**
   del controllo `sta_scrivendo`, così il fronte non va perso. Non tocca
   `_iniziativa_autonoma`, `is_locked_by_webui` né le soglie H24.
4. **`_voce_isola()`** — aggiungere l'`Event` (set all'avvio del thread, clear
   nel `finally`) e rifiutare una seconda chiamata mentre è acceso. È un guard:
   **non cambia il comportamento** delle tre chiamate esistenti, impedisce solo
   che due voci si sovrappongano.
5. **Versione** `0.4.7 → 0.4.8` con changelog nel docstring, come da convenzione.

**Non si toccano:** `isola_azioni.py`, `isola_posizioni.py`,
`isola_conversazione.py`, `isola_memoria.py`, `isola_cognizione.py`,
`isola_pianificatore.py`, `isola_customtkinter.pyw`, `_parla_in_chat`,
`prepara_ritorno`, prompt esterni, memoria, H24.

### 6. Vincoli rispettati

- ✅ **È Isola a parlare**: il testo lo scrive Gemma via `Conversazione.rispondi`
  con i prompt del DNA; il Controllore passa solo un contesto fattuale, il
  Pianificatore non viene chiamato.
- ✅ **Nessuna simulazione del movimento**: il grilletto è la lettura del file
  che `_aggiorna_stanza` scrive davvero in `complete_current_step()`.
- ✅ **Nessun nuovo messaggio di Emi**: `_voce_isola` esiste per questo.
- ✅ **Memoria e H24 intatti**: `solo_isola` è il comportamento già previsto;
  nessuna soglia, nessun ciclo autonomo toccato.
- ✅ **Nessun nuovo motore**: due attributi, un metodo privato, una chiamata in
  `tick()`, un guard su un thread esistente.

### 7. Da verificare sul PC (non è verificabile qui)

1. **Che `_parla_in_chat` torni davvero `False` per `requester="isola"`** — è la
   mia lettura della causa, non l'ho osservata in log.
2. **Che un arrivo da rumore produca davvero `STEP_COMPLETED`/`EPISODE_COMPLETED`**
   e che dopo la scrittura la lettura dia `CONSENTITA`.
3. **Il tono**: vedere cosa scrive Gemma con quel contesto, e regolarlo lì (nel
   contesto, mai cablando la battuta).
4. **Tempi**: distanza fra arrivo e frase (thread + chiamata a LM Studio).
5. **Non regressione**: che i saluti delle attività chieste da Emi (`parla=True`)
   non raddoppino con il nuovo saluto.
6. **Soglia della soglia**: cosa succede se Emi è nella stanza ma il gate era
   chiuso per un'altra ragione (etichetta non riconosciuta) — non deve parlare.


---

# PARTE G — A1: posizione di Isola all'avvio, solo analisi (16-12-2026)

**Data:** 16-12-2026 · **Modifica applicata a `isola_controllore.py`** (`0.4.7 → 0.4.8`)
**Test statici e di logica: 16/16** · **Nessun altro file toccato**

> **Archivio.** Risposte precedenti in `docs/VERIFICA_archivio.md`, invariate.

---

### 1. Cosa è cambiato — un solo file

| dove | cosa |
|---|---|
| docstring | `version: 0.4.8` + blocco di changelog nel formato del progetto |
| import | aggiunto `CONSENTITA` da `isola_posizioni` |
| `__init__` | `_ricongiungimento_prev: tuple[str, str] \| None` e `_voce_in_corso: threading.Event` |
| **nuova** `_saluta_ricongiungimento()` | il fronte di arrivo e il contesto fattuale |
| `tick()` | **una chiamata**, subito dopo `_avanza_azioni()` |
| `_voce_isola()` | guard: una voce alla volta (`finally` → `clear`) |

**Non toccato:** `isola_azioni.py`, `isola_posizioni.py`, `isola_conversazione.py`,
`isola_memoria.py`, `isola_cognizione.py`, `isola_pianificatore.py`,
`isola_customtkinter.pyw`, `_parla_in_chat`, `prepara_ritorno`, prompt, memoria,
autonomia H24 (`_iniziativa_autonoma`, `INIZIATIVA_RIPOSO_S`, `SOGLIA_PENSIERO_S`).

### 2. Come funziona

```
tick()  (timer Qt, 500 ms)
  ├─ _applica_decisioni_progressive()
  ├─ _avanza_azioni()
  │     └─ complete_current_step() → _aggiorna_stanza()  ← la posizione cambia QUI,
  │                                                      a movimento compiuto
  ├─ _saluta_ricongiungimento()          ← NUOVA, lettura DOPO la scrittura
  └─ (se Isola sta scrivendo: ritorno, ma il fronte resta)
```

`_saluta_ricongiungimento()` legge `leggi_presenza()` e calcola la chiave
`(stato, stanza_di_isola)`:

1. **prima lettura** → inizializza e tace (all'avvio già insieme non c'è arrivo);
2. `stato != CONSENTITA` → aggiorna e tace (ancora separati o ignoti);
3. `stato == CONSENTITA` **e** la precedente era già `CONSENTITA` → tace (nessun fronte);
4. `stato == CONSENTITA` **e** la **stanza di Isola non è cambiata** → tace
   (**è Emi entrato da lei: lei non ha "ritrovato" nessuno**);
5. altrimenti → fronte positivo: `LOGGER.info` + **`_voce_isola(contesto)`**.

Contesto passato (fattuale, **non** la battuta):

> «Sei appena entrata nella stanza dove si trova Emi, dopo aver seguito un
> rumore. È un incontro spontaneo: non c'è una domanda da cui rispondere.
> Salutalo brevemente e con le tue parole, una o due frasi. Non dire di aver
> compiuto altro e non inventare dettagli.»

**Il testo lo scrive Gemma** in `Conversazione.rispondi(..., solo_isola=True)`
con i prompt del DNA: Isola parla, il Controllore passa solo il contesto, il
Pianificatore non viene chiamato.

**Fronte non consumabile:** se `sta_scrivendo`, `cognizione.chat_attiva` o
`_voce_in_corso`, `_ricongiungimento_prev` viene **rimesso com'era** e si
riprova al tick successivo. Mai due battute sovrapposte, mai saluto perso.

### 3. Test eseguiti ✅ — 16/16

Eseguiti con `cognizione`/`_voce_isola` fittizi, su un file di posizione reale
scritto e riletto da `leggi_presenza()`. Nessun LM Studio, nessun display.

**Fronte di arrivo**
- 1a prima lettura (solo Emi) → nessun saluto
- 1b ignoto → `CONSENTITA` con stanza di Isola cambiata → **saluto**
- 1c resta `CONSENTITA` → nessun doppio saluto
- 1d **Emi** si muove, Isola ferma → nessun saluto
- 1e Isola si separa e torna → **secondo saluto**
- 1f separati → nessun saluto

**Prematuri / a vuoto**
- 2a stanze diverse → nessun saluto · 2b resta diverso → nessun saluto

**Fronte che non si perde**
- 3a `sta_scrivendo` → nessun saluto, fronte conservato → 3b poi saluta
- 3c `chat_attiva` → nessun saluto → 3d poi saluta
- 3e voce già in corso → nessun secondo fuoco → 3f poi saluta

**Guard**
- 4a `_voce_isola` con la voce accesa → rifiutata (`eseguito: False`), nessuna generazione
- `py_compile` su **tutti i 24 file** → OK

Regressione: i test precedenti su `gate_presenza`, `_prova_ricongiungimento`,
`_percezione_e_movimento` e `CicloPonte.tick` non toccano quest'area (nessuna
riga di quei percorsi è stata modificata).

### 4. Da verificare sul PC con LM Studio ⚠️

1. **Che `_parla_in_chat` torni `False` per `requester="isola"`** — è la causa
   che avevo dedotto, non l'ho vista nei log.
2. **Che un arrivo da rumore emetta `STEP_COMPLETED`** e che la lettura subito
   dopo sia `CONSENTITA` (cioè che `_aggiorna_stanza` abbia scritto).
3. **Il tono**: cosa scrive Gemma con quel contesto — si regola **nel contesto**,
   mai cablando la battuta.
4. **Tempi**: distanza fra arrivo e frase (thread + chiamata a LM Studio).
5. **Non regressione**: le voci delle attività chieste da Emi (`parla=True`)
   devono uscire come prima; il guard deve rifiutare solo una sovrapposizione,
   non perdere una battuta.
6. **Soglia**: se il gate è chiuso per etichetta non riconosciuta, nessun saluto.

**Prova suggerita:** separa Emi e Isola, muovi Emi in un'altra stanza, poi fai
muovere Isola verso di lui → deve uscire **una** frase spontanea, una volta sola.

### 5. Vincoli

- ✅ È **Isola** a parlare (Gemma, prompt del DNA) — non il Controllore, non il Pianificatore.
- ✅ Nessuna simulazione del movimento: grilletto = il file scritto da `_aggiorna_stanza()` in `complete_current_step()`.
- ✅ Nessun nuovo messaggio di Emi richiesto.
- ✅ Memoria e autonomia H24 immutate (`solo_isola` è il comportamento già previsto).
- ✅ Nessun nuovo motore cognitivo: due attributi, un metodo privato, una chiamata in `tick()`, un `Event`.


---

# PARTE H — A1: correzione minima applicata (16-12-2026)

**Data:** 16-12-2026 · **Nessun file modificato.**
**Premessa confermata:** `isola_stato_corporeo.txt` contiene la posizione di Isola.
Nessuna procedura per chiederla a Emi, nessun posizionale di default.

> **Archivio.** Risposte precedenti in `docs/VERIFICA_archivio.md`, invariate.

---

### 0. La risposta breve

**La posizione di Isola non si perde.** `gate_presenza()` dice `posizione_sconosciuta`
per una di tre ragioni, e in nessuna di esse la riga di Isola è stata cancellata:

1. **manca la posizione DI EMI** — il gate è un E-di due posizioni (causa nº1);
2. **un'etichetta (di chiunque) non è fra le 8 stanze** — la validazione è su entrambe;
3. **la lettura non ha visto un file coerente** in quell'istante (file assente, o
   scrittura non atomica osservata da un altro thread).

---

### 1. Dove viene letto il file

Non esiste nessuna lettura "all'avvio": `leggi_presenza()` (`isola_posizioni.py:91`)
è **pura e senza cache**, richiamata a ogni bisogno.

| chiamante | thread | quando |
|---|---|---|
| `Controllore.gate_presenza()` → `invia_in_thread()` | **Qt (main)** | a ogni messaggio di Emi |
| `Controllore.gate_presenza()` → **P2′ in `CicloPonte.tick()`** | **ponte, ogni 2,5 s** | a ogni ciclo |
| `percezione_sonora()` in `_percezione_e_movimento()` | ponte, ogni 2,5 s | rumore |
| `leggi_presenza()` in `_pianifica_rumore`, `_rivaluta_fase`, `_valuta` | thread dedicati | pianificazione |
| `componi_stato()` in `scrivi_posizione` | **Qt (main)** | al clic su una stanza |
| `_aggiorna_stanza()` in `complete_current_step()` | **Qt (main)** | a passo compiuto |

`costruisci()` **non** legge la posizione. La prima lettura avviene al primo
`CicloPonte.tick()` (~2,5 s dopo l'avvio) o al primo messaggio.

### 2. Estrazione, validazione, conservazione

```python
isola = _estrai(testo, _P_ISOLA)     # r"Isola si trova in ([^.]+)\."
emi   = _estrai(testo, _P_EMI)
if isola is None or emi is None:  → SCONOSCIUTA   # ← E-di due
valide = {v.strip().lower() for v in HOUSE_ROOM_NAMES.values()}   # 8 stanze
if isola.lower() not in valide or emi.lower() not in valide:
                                   → SCONOSCIUTA   # ← su ENTRAMBE
if isola.lower() == emi.lower():   → CONSENTITA
                                    → altrimenti DIVERSE
```

- **Estrazione**: regex sulla frase esatta, con punto finale. Entrambi gli
  scrittori la producono: `componi_stato()` (`finestra:517`) e
  `_aggiorna_stanza()` (`isola_azioni:678`, con inserimento in testa se mancante).
- **Validazione**: `HOUSE_ROOM_NAMES` ha valori **minuscoli**
  (`"soggiorno"`, `"camera da letto"`, `"giardino d'inverno"`), e il confronto è
  case-insensitive → l'etichetta prodotta da `room_chat_label()` (che fa
  `HOUSE_ROOM_NAMES.get(...)` ) **è sempre valida**.
- **Conservazione**: nessuna cache in memoria. `grep` su `self._posizione` /
  `self.posizione` / `_stanza_corrente` → **vuoto**: il Controllore rilegge a
  ogni chiamata.

### 3. Percorsi che sovrascrivono, ignorano o perdono la posizione

| percorso | esito |
|---|---|
| `componi_stato(letto, "emi", …)` | **conserva** la riga di Isola: la legge dal file (`m_isola.group(1)`) |
| `componi_stato` con `letto == ""` (file assente o `OSError`) | scrive **solo** Emi → se il file esisteva ma la lettura è fallita, la riga di Isola **andrebbe persa**. Nel runtime attuale i due scrittori sono sullo stesso thread e non si disturbero: **non si verifica**, ma è il punto fragile |
| `_aggiorna_stanza` | riscrive **solo** la frase di Isola (`re.sub count=1`), preserva il resto; se la frase manca la inserisce in testa. **Non tocca mai Emi** |
| `room_chat_label(id sconosciuto)` | torna `"soggiorno"` — un **fallback di posizione**. Oggi è irraggiungibile (`_aggiorna_stanza` chiama `resolve_house_room` prima e torna se non risolve), ma è un principio di default annidato in una funzione di utilità |
| scritture | **non atomiche**: `percorso.write_text(...)` (`isola_azioni:698`, `finestra:563`) = `open(w)` → **prima tronca, poi scrive** |
| matrice `isola_azione_stato.json` | seconda copia, scritta da due punti con `try/except` separati → può divergere dal txt. **Non viene mai letta dal gate** |

### 4. Perché `gate_presenza()` può dire «sconosciuta» con Isola nel file

**Causa nº1 — la principale: manca Emi, non Isola.**
`leggi_presenza:111` → `if isola is None or emi is None` → `SCONOSCIUTA`.
Il gate non chiede «dove è Isola?» ma «dove sono **entrambi**?». E il file può
benissimo contenere solo Isola: `_aggiorna_stanza` su file vuoto scrive
esplicitamente *«senza file si scrive solo la posizione di Isola. La posizione
di Emi non si inventa MAI»* (`isola_azioni:690`). Finché Emi non clicca, lo
stato resta `posizione_sconosciuta` **con la riga di Isola presente**.

> **Come si riconosce a runtime:** il testo dell'avviso già lo dice.
> `gate_presenza()` restituisce l'avviso, che contiene il `motivo`:
> *«posizione non registrata per **Emi**»* (o *Isola*, o *Isola e Emi*).
> Nessun sistema nuovo: leggete la frase che esce in chat.

**Causa nº2 — validazione su entrambe le etichette** (`:128-134`). Con gli
scrittori attuali non dovrebbe accadere; vale solo per un file ereditato o
modificato a mano.

**Causa nº3 — file assente / `uploads_dir` assente.** `gate_presenza()` fa
`getattr(self.cognizione, "uploads_dir", None)`; se è `None`, `Path(None)` lancia
`TypeError`, intercettato → `esito = None` → `SCONOSCIUTA`. Un `uploads_dir` che
non è stato impostato **si maschera** come posizione sconosciuta.

**Causa nº4 — lettura strappata (transitoria).** Scrittori: **solo il thread
Qt** (verificato: `advance()`/`run_until_blocked()` non hanno nessun chiamante
esterno, quindi `complete_current_step()` passa unicamente da
`isola_controllore:860` dentro `_avanza_azioni()`, e `_set_stanza` è uno slot
Qt). Lettori: thread **diversi** (ponte, rumore, rivalutazione, pianificatore).
Con `write_text` che tronca prima di scrivere, un lettore può osservare un file
**vuoto o parziale** per lo spazio di una write → `_estrai` torna `None` →
`SCONOSCIUTA` per quell'istante.

### 5. Posizione in file, in memoria, nel Controllore: possono divergere?

- **File (txt) vs Controllore:** no, per cache — non esiste una cache. Diverge
  solo per **istante** (legge durante una scrittura) o per `uploads_dir` errato.
- **File (txt) vs matrice `isola_azione_stato.json`:** **sì**, può divergere —
  due scrittori, `try/except` separati, nessuna transazione. Ma la matrice **non
  entra nel gate**: la leggono l'audit (`_audit_posizione`) e la UI. È una
  divergenza innocua finché nessuno la promuove a fonte.
- **`_EVENTI` (in `isola_posizioni`)** è l'unico stato in memoria: serve al
  rumore, si perde al riavvio, con fallback su `p.emi`. Il gate non lo usa.

**Ordine di inizializzazione:** nessuna lettura prematura (è pura, non consuma
niente), nessuna scrittura concorrente fra scrittori (ce n'è uno solo, il
thread Qt).
L'unico problema di ordine reale è la **lettura concorrente su scrittura non
atomica** (causa nº4): un solo scrittore, ma lettori su quattro thread diversi.

### 6. Correzione minima consigliata — **non applicata**

1. **Rendere atomiche le due scritture del txt** (`isola_azioni:698` e
   `finestra:563`) con **lo schema che esiste già** in `isola_memoria` per la
   proiezione: `temp + fsync + os.replace`. Un file, due call site, nessun
   sistema nuovo, nessun posizionale. Elimina la causa nº4 alla radice e
   rende P2′ affidabile (oggi una lettura strappata fa **consumare** i messaggi
   di Emi senza interpretarli).
2. **Rendere esplicita l'etichetta non valida** in `leggi_presenza` (`:131`):
   oggi il caso *mancante* nomina i mancanti (`mancanti`) mentre il caso
   *non valido* usa la stringa fissa «etichetta non riconosciuta (Isola o Emi)».
   Stessa forma di codice, e a runtime si vede **quale** dei due. Nessuno stato,
   nessun default.
3. **Non toccare l'E-di-due.** Se manca Emi il gate deve restare chiuso: è
   corretto, e non è una perdita della posizione di Isola.

### 7. Vincoli

- ✅ Nessun file modificato.
- ✅ Nessuna posizione predefinita introdotta (e segnalato il fallback
  `"soggiorno"` già presente in `room_chat_label`, irraggiungibile oggi).
- ✅ Nessuna posizione di Emi copiata in quella di Isola.
- ✅ Movimenti, memoria, autonomia H24, Pianificatore intatti.
- ✅ Nessun intervento su OWUI.

### 8. Da verificare sul PC

1. **Quale `motivo` compare davvero** nell'avviso: «per Emi», «per Isola»,
   «per Isola e Emi» o «etichetta non riconosciuta». È la risposta definitiva e
   **già leggibile in chat**, senza aggiungere nulla.
2. Se `uploads_dir` è valorizzato (causa nº3 mascherata).
3. Dopo l'eventuale fix atomico (se lo approvate): che il log
   `isola_posizione_log.jsonl` non mostri più `SCONOSCIUTA` isolati durante un
   movimento.


---

# PARTE I — Checklist test manuale Windows (16-12-2026)

**Data:** 16-12-2026 · **Intervento circoscritto: 3 file, scrittura atomica + motivo esplicito**
**Test: 15/15** · Nessun posizionale, nessun sistema di inizializzazione, nessun cambi a movimenti, memoria, H24, Pianificatore o OWUI.

> **Archivio.** Risposte precedenti in `docs/VERIFICA_archivio.md`, invariate.

---

### 1. Cosa è cambiato

| file | versione | cosa |
|---|---|---|
| `isola_azioni.py` | `0.9.6 → 0.9.7` | `_aggiorna_stanza()` scrive il txt con **temp + fsync + `os.replace`** · `import os` |
| `isola_finestra_qt_modificato.py` | `0.8.0 → 0.8.1` | `scrivi_posizione()` stessa scrittura atomica · `import os` |
| `isola_posizioni.py` | `0.4.0 → 0.4.1` | `leggi_presenza()` **nomina l'etichetta non valida** invece della stringa fissa |

Il pattern è **quello già in casa**: copiato da `isola_memoria` (righe 561-572),
che lo usa per la proiezione con lo stesso commento di principio.

```python
tmp = percorso.parent / f".{percorso.name}.tmp"
with open(tmp, "w", encoding="utf-8", newline="") as handle:
    handle.write(nuovo); handle.flush(); os.fsync(handle.fileno())
os.replace(tmp, percorso)          # il file nuovo esiste GIA' completo
# su errore: tmp.unlink(missing_ok=True) — nessun relitto
```

**Prima:** `percorso.write_text(...)` = `open(w)` → **prima tronca, poi scrive**.
Per lo spazio di una write, un lettore su un altro thread vedeva un file vuoto →
`_estrai` torna `None` → `posizione_sconosciuta` **pur con Isola nel file**.
È la causa nº4 dell'analisi A1, ed era anche la causa per cui **P2′ consumava i
messaggi di Emi** su una lettura strappata.

Il file temporaneo è nascosto (`.isola_stato_corporeo.txt.tmp`, suffisso `.tmp`):
`IsolaChatBridge.current_chat_file()` filtra per suffisso `.md/.txt`, quindi non
lo raccoglie mai.

#### Motivo esplicito (`leggi_presenza`)

Prima: il caso *mancante* nominava i mancanti, il caso *non valido* diceva
«etichetta non riconosciuta (Isola o Emi)». Ora:

```python
colpevoli = [n for n, v in (("Isola", isola), ("Emi", emi))
             if v is None or v.strip().lower() not in valide]
motivo = "etichetta non riconosciuta per " + " e ".join(colpevoli)
```

**Stato invariato**: si resta in `posizione_sconosciuta`, nessuno sblocco, nessun
default. Cambia solo la leggibilità in chat.

### 2. Test eseguiti ✅ — 15/15

**A1.1 motivi espliciti** (6)
file vuoto → ignoto · manca **Emi** → nomina Emi · manca **Isola** → nomina Isola ·
etichetta non valida di **Isola** → nomina solo Isola · idem per **Emi** ·
entrambe valide → `stanze_diverse` invariato

**A1.2 `scrivi_posizione` (finestra Qt)** (4)
aggiorna Emi · **conserva Isola** · nessun `.tmp` rimasto · file leggibile dopo

**A1.3 `_aggiorna_stanza` (motore azioni)** (3)
scrive Isola · **conserva Emi** · nessun `.tmp`

**A1.4 — il test che conta** (1)
un thread lettore ha chiamato `leggi_presenza()` **10.485 volte** mentre un
altro thread ne scriveva **400**: **0 posizioni sconosciute**. Con `write_text` questo
test è quello che falliva.

**A1.5** `py_compile` su **tutti i 24 file**

### 3. Da verificare sul PC ⚠️

1. **`os.replace` su Windows** con un lettore che ha il file aperto: Python
   apre con condivisione permessa, e `isola_memoria` usa già lo stesso schema
   senza problemi — ma è l'unica cosa che qui non posso riprodurre.
2. **Nessun `.tmp` abbandonato** nella cartella `uploads` dopo aver chiuso in
   modo anomalo.
3. Che in chat compaia davvero *«etichetta non riconosciuta per …»* o
   *«posizione non registrata per Emi»* invece del testo generico.
4. Regressioni funzionali: movimento con ritorno (`prepara_ritorno`), clic su
   una stanza, saluto di ricongiungimento (0.4.8).

### 4. Cosa NON è stato toccato

- **Nessun posizionale**: non ho aggiunto nessuna procedura di inizializzazione.
  La domanda A1 era *dove si perde* la posizione — la risposta resta: **non si
  perde per una scrittura, si legge incoerentemente**; ora la scrittura è atomica.
- **L'E-di-due invariato**: se manca Emi il gate resta chiuso (corretto).
- Movimenti, memoria, autonomia H24, Pianificatore, prompt, OWUI: **intatti**.
- `room_chat_label` con il suo fallback `"soggiorno"`: **non toccato** (irraggiungibile oggi, segnalato ma fuori scope).
- Nessun file eliminato, 27 sorgenti come prima.

### 5. Stato

Correzione applicata e verificata staticamente. Resta aperto, se lo volete
riprendere, il punto 2 della correzione minima proposta — rendere esplicito
anche l'altro caso — che **è già stato fatto** con il motivo nominato, e
l'eventuale P5 (messaggio di blocco azionabile), rimandato.


---

# PARTE J — Rapporti tecnici degli episodi autonomi in chat: diagnosi (16-12-2026)

**Data:** 16-12-2026 · **Solo verifica: nessuna modifica al codice.**
**Scope:** A1 (scrittura atomica + motivo esplicito) — nessun'altra correzione.

> **Archivio.** Risposte precedenti in `docs/VERIFICA_archivio.md`, invariate.

---

### Preparazione (una volta sola)

1. **Avvia da un terminale**, non con doppio clic:
   `python isola_customtkinter.pyw`
   Il logging è `basicConfig(level=INFO)` su **stderr** → con `pythonw` non vedi
   nulla. Da terminale hai le righe `orario | LIVELLO | logger | messaggio`.
2. Cartella da tenere aperta in un secondo finestra:
   `F:\OPEN WebUI\data\uploads\`
   - `isola_stato_corporeo.txt` — la verità
   - `isola_azione_stato.json` — la matrice (solo audit/UI)
   - `isola_posizione_log.jsonl` — l'audit, una riga **solo quando cambia qualcosa**
3. Logger da tenere d'occhio: `isola.azioni`, `isola_controllore`, `isola.shell`.

---

### T1 — Avvio con il file già popolato

| dove | cosa osservare |
|---|---|
| **file** | `isola_stato_corporeo.txt` **invariato byte per byte** dopo l'avvio (nessuna riscrittura) |
| **chat** | nessun saluto, nessun avviso: Isola tace finché non succede qualcosa |
| **log** | `isola.shell` con la riga di avvio e `[OK]` di `verifica(pezzi)`. **Nessuna** riga `ricongiungimento:` |
| **extra** | `isola_posizione_log.jsonl` non riceve righe nuove (la posizione non cambia) |

### T2 — Lettura corretta delle due posizioni

| dove | cosa osservare |
|---|---|
| **file** | due frasi distinte, entrambe con punto: `Isola si trova in X.` · `Emi si trova in Y.` |
| **chat** | scrivi un messaggio con le due stanze **uguali** → risposta normale (gate aperto). Con stanze **diverse** → «Non ti sento: sei in Y, io sono in X…» |
| **chat (errore)** | se manca una riga, l'avviso deve dire **quale**: «posizione non registrata per **Emi**» / «per **Isola**» / «per Isola e Emi» — **non** più «(Isola o Emi)» |
| **log** | nessuno: `isola_posizioni` non logga. Il gate si legge in chat |

### T3 — Clic di Emi su una stanza

| dove | cosa osservare |
|---|---|
| **file** | cambia **solo** la frase di Emi; quella di Isola **identica**; nessuna riga persa |
| **file** | `isola_azione_stato.json` → campo `emi_room` allineato (resto dei campi intatto) |
| **file** | **nessun** file `.isola_stato_corporeo.txt.tmp` lasciato in cartella |
| **chat** | subito dopo il clic, se le stanze diventano uguali il messaggio successivo passa |
| **log** | nessuno (lo slot Qt non logga) |

### T4 — Movimento di Isola

| dove | cosa osservare |
|---|---|
| **file** | cambia **solo** la frase di Isola, al **completamento** del passo (non all'inizio); Emi invariato |
| **file** | `isola_azione_stato.json` → `room` allineato; nessun `.tmp` residuo |
| **log** | `isola.azioni \| INFO \| Isola spostata in <stanza> (azione)` |
| **chat** | un'attività chiesta da Emi → battuta di chiusura; un'attività autonoma (rumore/H24) → **silenzio** in chat, ma se era un ricongiungimento → **una** frase spontanea con `isola_controllore \| INFO \| ricongiungimento: Isola in <stanza> con Emi` |

### T5 — Letture concorrenti durante i movimenti ← il test chiave

Procedura: stanze diverse, poi fai muovere Isola (o clicca ripetutamente) **10 volte**,
tenendo aperto il file in un editor che non salva (o rileggendolo da PowerShell).

| dove | cosa osservare |
|---|---|
| **file** | **mai** un file vuoto o a metà: la lettura vede sempre una delle due versioni complete |
| **chat** | **0 avvisi** «posizione non registrata…» durante i movimenti. Se ne vedi anche uno solo → il test fallisce |
| **log** | `isola_controllore` senza `Saluto di ricongiungimento fallito` e senza messaggi d'errore |
| **log (il verdetto)** | `isola_posizione_log.jsonl`: **nessuna** riga `{"esito": "INCOERENZA", "posizione_reale": "—"}` comparsa durante un movimento. Prima del fix questa riga compariva (letture strappate); ora deve **restare assente** |
| **conferma** | se vedi una riga `INCOERENZA` durante il movimento, **fotografala**: è la riprova che il problema non è risolto |

### T6 — Assenza di `.tmp` residui

| dove | cosa osservare |
|---|---|
| **file** | dopo 10 movimenti + 10 clic: `dir F:\OPEN WebUI\data\uploads\*.tmp*` → **vuoto** |
| **file** | anche dopo una chiusura anomala (Ctrl+C nel terminale) non deve restare nulla; se resta, va segnalato |
| **log** | nessun `Posizione non aggiornata` (sarebbe un `OSError` sulla scrittura) |
| **chat** | nessun effetto visibile |

### T7 — Gate di presenza e ricongiungimento, senza regressioni

| dove | cosa osservare |
|---|---|
| **chat** | stanze diverse → avviso e il messaggio **non** viene registrato; poi Emi torna nella stanza di Isola → il messaggio successivo passa |
| **chat** | movimento autonomo di Isola verso Emi → **una sola** frase spontanea, **una volta sola** (non due) |
| **chat** | se Isola è già con Emi da all'avvio → **nessun** saluto (nessuna transizione) |
| **chat** | un'azione chiesta da Emi che la porta via produce alla fine la sua battuta di chiusura come prima (nessun doppione col saluto) |
| **log** | `isola_controllore \| INFO \| ricongiungimento: Isola in … con Emi` **una volta per arrivo** |
| **log** | le attività autonome restano silenziose: `episodio di Isola completato (silente): …` |

---

### Esito atteso in una riga

**PASS** se: nessun `posizione_sconosciuta` transitorio in chat · nessun `.tmp` ·
il txt perde sempre una sola frase alla volta · `isola_posizione_log.jsonl` senza
`INCOERENZA/posizione_reale: —` durante i movimenti · un solo saluto per arrivo.

**FAIL** (segnalare con la riga di log o lo screenshot): anche un solo avviso
«posizione non registrata» durante un movimento, un `.tmp` residuo, o due saluti
per lo stesso arrivo.

### Fuori scope in questo giro

Nessuna altra correzione: `room_chat_label` col fallback `"soggiorno"`, P5
(messaggio di blocco), A1 vecchio (procedura di primo avvio) restano **aperti e
non toccati**. Si riprende solo dopo l'esito di questa checklist.


---

# PARTE K — Rapporti tecnici: correzione applicata (16-12-2026)

**Data:** 16-12-2026 · **Solo analisi statica: nessun file modificato.**
**Esito T1–T7:** tutti e sette **SUPERATI** (registrato).
**Osservazione separata:** al ricongiungimento Isola non saluta spontaneamente →
**funzionalità distinta da A1, A1 non è fallita.**

> **Archivio.** Risposte precedenti in `docs/VERIFICA_archivio.md`, invariate.

---

### 1. Il componente che invia i rapporti

**`Controllore._salva_resoconto()`** — `isola_controllore.py:1002`. È lì che il
testo che hai visto prende forma, parola per parola:

```
ID episodio: …
Origine: iniziativa autonoma di Isola          ← il campo requester
Richiesta di Emi: …
Obiettivo: …
Passi pianificati (N): 1) muovi -> camera; …
Passi completati (N): …
Passi non eseguiti (N): …
Esito verificato dal motore: COMPLETATO — …
```

Viene salvato con `memoria.aggiungi(label="Isola", origine="azione")` e poi
`memoria.rigenera_proiezione()`.

### 2. Il flusso completo, passo per passo

```
1. _avanza_azioni() → complete_current_step() → _complete_episode()
2. _salva_resoconto(episodio)            isola_controllore:1002
      └─ SQLite: label="Isola", origine="azione"      ← ruolo "isola"
3. registro_azioni()                     isola_controllore:936
      └─ memoria.messaggi(origine="azione", limite=5, recenti=True)
      └─ "RESOCONTO ARCHIVIATO: " + testo[:900]
4. Conversazione.system_prompt()         isola_conversazione:268-285
      └─ fonte_azioni()  (collegato a isola_controllore:273)
      └─ base += "[Registro delle azioni: fonte verificata dal motore]\n" + registro
5. Emi scrive "ciao" → rispondi() → Gemma riceve il registro NEL SYSTEM PROMPT
6. Gemma riproduce il blocco → _chat() → _mostra_risposta() → fumetto in chat
```

**Il passo 6 è il punto in cui il rapporto diventa visibile**: nessuno lo
scrive direttamente in chat, **lo riscrive Isola**, perché le righe gli stanno
davanti come contesto.

#### Perché lo riscrive così fedelmente

Perché le stesse righe sono **anche nella sua cronologia come sue parole**:

- `storia()` (`isola_conversazione:477`) legge `memoria.messaggi()` **senza
  filtro su `origine`** e tiene `ruolo in ("emi","isola")` → il resoconto, con
  `label="Isola"`, **entra come un turno di Isola**;
- la proiezione `isola_conversazione_ctk.txt` contiene la stessa riga con
  l'etichetta `Isola`;
- e nel system prompt compare di nuovo, fra virgolette, come `RESOCONTO ARCHIVIATO:`.

Tre ingressi, stesso testo: il modello non fa che continuare ciò che gli pare
suo. **Il rapporto tecnico è stato scritto con la voce di Isola.**

### 3. La separazione chat / TAB Azioni / Pensieri — esiste, ma ha un buco

C'è ed è documentata in `isola_controllore.py:920` (`_parla_in_chat`):

> *«le attivita' con requester="isola" (iniziativa autonoma H24 e reazioni ai
> rumori) restano completamente silenziose nella chat, ne' all'avvio, ne' ai
> singoli passi, ne' alla conclusione o all'annullamento. L'avanzamento resta
> visibile nel **TAB AZIONE**, che legge il motore, e il resoconto fedele finisce
> comunque in **SQLite**.»*

| destinazione | canale | stato |
|---|---|---|
| **Pannello Pensieri** | `Controllore.svuota_pensieri()` → callback `_cb_pensiero` | ✅ separato |
| **TAB Azione** | `FinestraQt` SEZ-07, legge `azioni.current_view()` | ✅ separato |
| **Chat (fumetti)** | `_mostra_risposta()` — solo `_voce_isola` e `_mostra_in_chat` | ✅ separato **per la visualizzazione** |
| **Chat (contesto)** | `system_prompt()` ← `registro_azioni()` ← resoconti `origine="azione"` | ❌ **qui passa tutto** |

**Il buco:** `_parla_in_chat` filtra l'*output*, non il *contesto*. Il resoconto
autonomo non viene mostrato — viene **messo nel prompt**, e da lì rientra.

#### Il secondo canale (non è quello del tuo caso)

`CicloPonte._mostra` → `_mostra_in_chat` (`isola_customtkinter:1446`) porta in
chat solo `event.display` con il prefisso di `_ETICHETTE_EVENTO`
(*Azione rifiutata / Rifiuto / Errore / Non e' un'azione / Da valutare*).
I rapporti che hai visto **non hanno** quei prefissi né la struttura breve:
**non passano da qui**. Ma è un secondo punto in cui un evento autonomo può
apparire in chat (lo usa `_pianifica_rumore` con `intent="azione"`): da tenere
d'occhio.

### 4. Il Pianificatore, il Controllore, il Ponte — chi è

| componente | colpevole? |
|---|---|
| **Pianificatore** | **No.** Produce solo il piano (`plan_action`). Non scrive in chat. |
| **Ponte chat** | **No.** Legge la proiezione e inoltra; i suoi messaggi passano da `_valuta`, e i resoconti non sono righe `Utente`. |
| **Controllore** | **Sì, in parte**: scrive il resoconto con `label="Isola"` (`_salva_resoconto`) e lo espone nel prompt (`registro_azioni`). |
| **Conversazione** | **Sì, è il punto esatto**: `system_prompt()` inietta il registro nel system prompt (`isola_conversazione:268-285`). |

**Il problema riguarda `Conversazione.system_prompt()` + `Controllore.registro_azioni()`.**

### 5. Perché può dichiarare completate azioni fisiche non verificate

Tre livelli, e l'inganno è nel primo:

1. **Il motore verifica la *simulazione*, non il mondo.** `isola_azioni.py` dice
   testualmente: *«Le azioni NON verificano uno stato fisico reale: vengono
   raccontate. Il motore è GENERICO… niente caffè cablato»* e *«nessun
   inventario del mondo, nessuna persistenza di oggetti»*. `complete_current_step`
   avanza solo un timer; `_complete_episode` scrive `COMPLETATO`. **Nessuno
   controlla che la tazza di tè esista.**
2. **Il piano è testo del modello.** I `display` dei passi nascono da Gemma, e
   finiscono in `Passi completati (N): …` senza distinzione fra "il passo è
   scaduto" e "l'oggetto è stato preso".
3. **L'etichetta esagera.** `Esito verificato dal motore: COMPLETATO` dice
   *verificato*, mentre la verifica è procedurale. Coerente con il docstring di
   `registro_azioni` (*«Nessun testo generato dal modello viene promosso a prova
   di esecuzione»*) **solo se si legge come "nessun testo *inventato a valle*"**:
   ma il contenuto dei passi è comunque generato, e viene copiato integralmente.

Il registro è pensato per **impedire** a Isola di inventare esecuzioni; nel
formato attuale le fornisce invece un blocco pronto da rileggere.

### 6. Proposta minima di correzione — **non implementata**

**Priorità 1 — non far arrivare il rapporto nella voce di Isola.**
`registro_azioni()` (`isola_controllore:936`) restituisce i resoconti come
`RESOCONTO ARCHIVIATO: <testo completo fino a 900 char>`. Basterebbe ridurlo a
una riga **non citabile**: `RESOCONTO: id=… stato=COMPLETATO passi=4/5`.
Resta la regola anti-illusionismo (che è il senso del registro), sparisce il
materiale da copiare. **Un solo metodo, nessun nuovo componente.**

**Priorità 2 — una frase nel blocco di `system_prompt()`.**
Accanto a «Regola: dichiara un'azione come compiuta SOLO se…», aggiungere che il
registro è **contesto operativo e non va riportato in chat**. È codice interno
di `isola_conversazione.py`, **non** un prompt esterno in `prompts/` (non toccato).

**Da discutere, NON proposto come primo passo — cambia la memoria:**
scrivere il resoconto con un `label` diverso da `Isola` lo toglierebbe da
`storia()` e dalla proiezione, ma cambierebbe anche `latest_isola_message()`
(usato dall'audit di posizione) e il ruolo nella cronologia. Va valutato a parte.

**Non toccare:** `_parla_in_chat`, `_salva_resoconto` (il resoconto in SQLite è
corretto e utile), il Pianificatore, il Ponte, i prompt esterni, H24.

### 7. Vincoli rispettati

- ✅ Nessun file modificato · ✅ nessun motore cognitivo o sistema di memoria nuovo
- ✅ nessun componente OWUI ripristinato (il flusso è tutto PySide6/Qt)
- ✅ nessun prompt esterno toccato
- ✅ rapporti tecnici **non** confusi con i messaggi di Isola: sono separati nel
  paragrafo 3, ed è proprio la loro confusione la causa
- ✅ nessuna correzione applicata prima di aver individuato la causa

### 8. Da verificare sul PC (dopo il vostro via)

1. Confermare che i rapporti compaiono **insieme a un turno di chat** (dopo un
   messaggio di Emi) e non da soli: se compaiono **senza** nessun messaggio,
   il percorso è un altro e va riletto in `CicloPonte._mostra`.
2. Leggere il system prompt effettivo (`Conversazione.carica_prompt()` +
   `fonte_azioni()`) e contare quante volte il resoconto ci finisce.
3. Verificare se la risposta di Emi «ciao» conteneva già il rapporto: la riga in
   chat è la prova.


---

# PARTE L — Esito test PC sulla correzione rapporti tecnici (16-12-2026)

**Data:** 16-12-2026 · **Intervento: 2 file, nell'ordine richiesto**
**Test: 28/28** · Invariati: resoconti completi in SQLite, etichetta `Isola`, TAB Azione, H24.

> **Archivio.** Risposte precedenti in `docs/VERIFICA_archivio.md`, invariate.

---

### 1. Modifica 1 — `Controllore.registro_azioni()` (`isola_controllore.py`, `0.4.8 → 0.4.9`)

**PRIMA**
```python
for record in archivio:
    testo = " ".join(str(record.get("testo") or "").split())
    if testo:
        righe.append(f"RESOCONTO ARCHIVIATO: {testo[:900]}")
```
→ nel prompt finiva l'intero resoconto, display narrativi compresi.

**DOPO**
```python
for record in archivio:
    # Il testo ORIGINALE, riga per riga: la normalizzazione in
    # una riga sola serve solo a capire se c'e' qualcosa.
    grezzo = str(record.get("testo") or "")
    if not grezzo.strip():
        continue
    riepilogo = _riepilogo_resoconto(grezzo)      # ← nuovo helper
    if riepilogo:
        righe.append(f"RESOCONTO ARCHIVIATO: {riepilogo}")
```

**Nuovo helper `_riepilogo_resoconto()`** (modulo, prima di `class Controllore`)
legge il resoconto **riga per riga** e restituisce **solo**:

```
id=a1b2c3d4-1111; stato=COMPLETATO; passi completati=4/5
```

Conserva gli stati che servono alla regola anti-illusionismo —
`COMPLETATO` · `ANNULLATO` · **`NON_AVVIATO`** (quest'ultimo è importante: è
l'esito di `_salva_azione_non_avviata` e impedisce di dichiarare un'azione che
non è nemmeno partita). Se il formato non è riconosciuto → `""`, **meglio non
esporre che esporre mezzo testo**.

Le costanti regex `_RP_*` sono state **rimosse** (l'helper ora fa parsing
lineare).

### 2. Modifica 2 — `Conversazione.system_prompt()` (`isola_conversazione.py`, `0.4.8 → 0.4.9`)

**DOPO** la regola esistente, aggiunto:

```
IMPORTANTE: questo registro e' CONTESTO OPERATIVO INTERNO. Non e' un messaggio
tuo ne' di Emi, non e' parte della conversazione: non mostrarlo, non citarlo e
non riportarne il contenuto in chat. Se un dato serve, parafrazialo con le tue
parole, senza elenchi tecnici, ID o numeri di passo.
```

La regola precedente (`dichiara un'azione come compiuta SOLO se… COMPLETATO`)
è **invariata**. Prompt esterni in `prompts/` **non toccati**.

### 3. Test eseguiti ✅ — 28/28

**P1 — riepilogo sintetico (10)**
ID presente · stato presente · passi `4/5` · **nessun testo narrativo dei passi**
(niente `teiera`, `bollitore`, `->`) · **nessun obiettivo narrativo** · nessun
`ID episodio:`/`Passi pianificati` grezzo · `NON_AVVIATO` conservato e senza
narrativa · testo non riconosciuto → `""` → vuoto → `""`

**P1 — `registro_azioni()` (4)**
riepiloghi sintetici presenti · **registro senza narrativa** ·
regola anti-illusionismo ancora presente · nessuna riga vuota
Output osservato: `RESOCONTO ARCHIVIATO: id=…; stato=COMPLETATO; passi completati=4/5`

**P2 — `system_prompt()` (5)**
riepilogo sintetico presente · **system prompt senza narrativa** ·
nuova regola presente · divieto di citare esplicito · regola anti-illusionismo intatta

**Invarianze richieste (6)**
- **`storia()`** → ruoli `['user','assistant','assistant']` ✓ e contiene **ancora
  il resoconto completo** (la `label="Isola"` non è stata toccata) ✓
- `memoria.rigenera_proiezione()` → proiezione rigenerata ✓
- **`latest_isola_message()`** → `('ciao Emi!', 'fdf646a89243dbb5')` ✓
- `py_compile` sui **24 file** ✓

**Non toccati (4)** — `_salva_resoconto` con `label="Isola", origine="azione"`
invariato · `_parla_in_chat` invariato · `INIZIATIVA_RIPOSO_S = 300` e
`_iniziativa_autonoma` invariati · `isola_pianificatore.py` non importato da
questo intervento.

### 4. Criticità incontrate — **separate** dall'intervento

**C-a · Un errore mio, trovato dal test (corretto).**
La prima versione dell'helper usava regex ancorate `^…$`. Ma
`registro_azioni()` normalizza il testo con `" ".join(testo.split())`, quindi il
resoconto diventava **una riga sola** e `^ID episodio:\s*(.+?)\s*$` catturava
*l'intero resoconto* come se fosse l'ID: il riepilogo conteneva comunque la
narrativa. Il test l'ha scoperto (`FAIL registro SENZA narrativa`).
**Correzione:** parsing riga per riga sul testo originale + difesa che taglia il
campo al successivo (`Origine:` / `Richiesta` / `Obiettivo:` / `Passi `) nel caso
il testo arrivi normalizzato. Rieseguito: 28/28.

**C-b · La regola anti-illusionismo perde un pezzo (da decidere voi).**
Prima il resoconto archiviato conteneva `Richiesta di Emi: …`, quindi il modello
poteva abbinare *quella* richiesta a *quello* stato. Ora ha solo
`id / stato / passi`. L'abbinamento resta disponibile per l'episodio più recente
attraverso `ULTIMO EPISODIO: …; richiesta=…; stato=…` (che è invariato), ma per
episodi più vecchi Isola non può più dire *quale* richiesta è stata completata.
**Effetto possibile:** affermazioni generiche tipo «l'ho fatto» senza poterle
riferire — oppure, al contrario, maggiore prudenza. **Non ho aggiunto la
richiesta al riepilogo perché l'ordine diceva «soltanto ID, stato e numero di
passi»**: se in prova vedessi affermazioni non supportate, l'aggiunta è in una
riga (una `origine=` o una `richiesta=` abbreviata).

**C-c · Non verificabile qui.** Se i rapporti in chat **non** sparissero, il
secondo canale già individuato resta in piedi: `CicloPonte._mostra` →
`_mostra_in_chat` porta in chat `event.display` con i prefissi di
`_ETICHETTE_EVENTO`. Quella strada non è stata toccata (fuori ordine).

### 5. Da verificare sul PC ⚠️

1. **Che i rapporti tecnici non compaiono più** dopo un messaggio di Emi (era
   il sintomo). Fotografare la risposta a «ciao».
2. Che Isola continui a **non** dichiarare azioni non completate: leggere una
   richiesta di un'attività autonoma e vedere se la risposta è prudente.
3. Che il **TAB Azione** mostri ancora tutto come prima (non dovrebbe cambiare:
   legge il motore, non il prompt).
4. Che le **attività H24** restino silenti in chat e che il **saluto di
   ricongiungimento** (0.4.8) funzioni ancora.
5. Che `latest_isola_message()` continui a dare all'audit l'ultimo messaggio di
   Isola (testato qui solo in forma unitaria).

### 6. Vincoli rispettati

- ✅ `isola_pianificatore.py` non toccato · ✅ `_parla_in_chat` non toccato
- ✅ `_salva_resoconto` non toccato (resoconti completi in SQLite, etichetta `Isola`)
- ✅ prompt esterni in `prompts/` non toccati · ✅ struttura della memoria invariata
- ✅ TAB Azione e autonomia H24 invariati
- ✅ intervento non ampliato ad altri problemi (il secondo canale è solo segnalato)


---

# PARTE M — Autonomia H24 Fase 2: analisi preliminare (16-12-2026)

**Data:** 16-12-2026 · **Nessuna modifica al codice.**
**Riscontro di Emi su Windows, dopo la correzione `0.4.9` (2 file):**

> 1. I rapporti tecnici sono **scomparsi**.
> 2. Isola **risponde con parole sue**.
> 3. Il **TAB Azioni conserva i dettagli** delle attività.

> **Archivio.** Risposte precedenti in `docs/VERIFICA_archivio.md`, invariate.

---

### 1. Cosa confermano i tre risultati

| riscontro | cosa dimostra |
|---|---|
| **Rapporti scomparsi** | la causa individuata era quella giusta: il blocco narrativo entrava nel system prompt via `registro_azioni()` → `system_prompt()`, e Isola lo riscriveva. Togliendo il testo narrativo, sparisce anche l'eco. **Diagnosi confermata.** |
| **Isola risponde con parole sue** | la regola nuova («contesto operativo interno… non riportarlo in chat») regge, e la regola anti-illusionismo precedente è ancora attiva sotto: il divieto non ha spento il resto. |
| **TAB Azioni invariato** | la separazione output/contesto era il punto giusto: il TAB legge `azioni.current_view()`, non il prompt — **nessuna regressione**, come previsto. |

**Test superati:** P1 (riepilogo sintetico) e P2 (regola nel prompt) **confermati in esecuzione**.

### 2. C'è una cosa che NON è stata provata

**C-b (la perdita di `Richiesta di Emi` nei resoconti archiviati).**
Il riscontro «risponde con parole sue» suggerisce prudenza, ma **non** prova che
Isola non stia dicendo «l'ho fatto» senza riferirlo a una richiesta specifica.
Per chiuderlo servirebbe una prova mirata: chiederle conto di un'attività
autonoma conclusa **qualche messaggio prima** e vedere se la risposta è
attribuibile o vaga. **Non l'ho fatta, non l'ho richiesta: resta aperta.**

### 3. Elenco delle cose aperte (nessuna toccata)

| # | cosa | stato |
|---|---|---|
| 1 | **Saluto al ricongiungimento** (0.4.8) — non rilevato in prova | funzionalità **distinta**, da verificare col test mirato |
| 2 | **C-b** — abbinamento richiesta↔stato per episodi vecchi | aperto, decisione vostra |
| 3 | **Secondo canale** — `CicloPonte._mostra` → `_mostra_in_chat` (prefissi `_ETICHETTE_EVENTO`) | segnalato, non toccato |
| 4 | **P5** — `avviso_blocco` non dice la leva reale (clic sulla stanza) | rimandato |
| 5 | **`room_chat_label`** → fallback `"soggiorno"` | irraggiungibile oggi, segnalato |
| 6 | **A1 vecchio** — procedura al primo avvio con posizione ignota | rimandato |
| 7 | **File orfani** — `owui_tool_*`, `isola_finestra_qt.py`, `isola_pensiero.pyw` | nessuna rimozione senza ordine |

### 4. Stato complessivo del progetto

| file | versione | ultimo intervento |
|---|---|---|
| `isola_controllore.py` | **0.4.9** | riepilogo sintetico dei resoconti |
| `isola_conversazione.py` | **0.4.9** | regola «contesto, non chat» |
| `isola_customtkinter.pyw` | **1.3.1** | P2′ + P3 + P4 (ricongiungimento) |
| `isola_azioni.py` | **0.9.7** | scrittura atomica della posizione |
| `isola_finestra_qt_modificato.py` | **0.8.1** | scrittura atomica della posizione |
| `isola_posizioni.py` | **0.4.1** | motivo esplicito per etichetta non valida |

**A1:** chiusa (T1–T7 superati, scrittura atomica confermata).
**Rapporti tecnici:** chiusi, con la riserva C-b.

### 5. Prossimo passo

Nessuna modifica in coda. In attesa di un ordine: o la prova mirata sul saluto
di ricongiungimento (1), o la chiusura di C-b (2), o qualcos'altro.


---

# PARTE N — H24 Fase 2: integrazione decisioni (16-12-2026)

**Data:** 16-12-2026 · **SOLO ANALISI STATICA — NESSUN FILE MODIFICATO.**
**Conferme di Fase 1 ricevute:** iniziative autonome dopo l'inattività · eseguite
dal motore esistente · silenti in chat · TAB Azioni intatto · rapporti tecnici spariti.

> **Archivio.** Risposte precedenti in `docs/VERIFICA_archivio.md`, invariate.

---

### 1. Il flusso attuale, passo per passo

#### 1.1 Arriva un messaggio di Emi mentre Isola ha un'attività autonoma

```
FinestraQt._invia
 └→ Controllore.invia_in_thread        gate di presenza (PRIMA di tutto)
     └→ thread invio → _invia_sotto → _inoltra(testo)
          1. segnala_attivita_chat()        → cognizione.chat_attiva = True
          2. _segna_ponte(testo)
          3. _e_interrupt? → azioni.cancel()   ← UNICO caso che interrompe
          4. episodio staged in attesa → judge_reply (chiarimento progressivo)
          5.  ★ SE status ∈ {IN_CORSO, IN_ATTESA_DI_DECISIONE}
                 → return self._chat(testo)      ← l'episodio NON viene toccato
```

**Risposta alla domanda 1 e 2: l'attività NON viene sospesa né interrotta.
Continua in background.** È scritto nel codice, `isola_controllore`:

> *«Se Isola sta eseguendo un'attività, Emi può continuare a parlarle. Solo
> l'annullamento esplicito interrompe l'episodio.»*

E nel `tick()`:

> *«--- AZIONI: avanzano SEMPRE, anche mentre Isola scrive ---»*

`_avanza_azioni()` è chiamato **prima** dei controlli `sta_scrivendo` e
`chat_attiva`: quei controlli fermano solo i **pensieri** e l'**iniziativa**,
non il motore.

#### 1.2 Il tick (timer Qt, 500 ms) — ordine reale

```
tick()
 1. _applica_decisioni_progressive()     ← decisioni Gemma, sempre
 2. _avanza_azioni()                     ← AZIONI: sempre, anche in chat ★
 3. _saluta_ricongiungimento()
 4. if sta_scrivendo: return             ← fermo i pensieri
 5. if chat_attiva: (dopo 8 s → segnala_riposo) return   ← fermo i pensieri
 6. if _in_corso: return
 7. if is_locked_by_webui(): return
 8. _iniziativa_autonoma()               ← qui Emi deve essere inattivo
 9. thread del pensiero
```

#### 1.3 Thread in gioco

| thread | cosa fa | guarda `chat_attiva`? |
|---|---|---|
| Qt main (500 ms) | `tick` → `_avanza_azioni`, pensieri, iniziativa | **sì** (passi 5 e 8) |
| `isola-ponte` (2,5 s) | `CicloPonte.tick` → audit, **rumore**, ponte | ❌ **NO** ★ |
| `isola-rumore` | `plan_action` + `start_generated` | ❌ **NO** ★ |
| `isola-pianificatore` | iniziativa H24, rivalutazioni | sì (arriva solo da `_iniziativa_autonoma`) |
| invio chat | `conversazione.rispondi` | — |

### 2. Problemi effettivamente riscontrati

| # | problema | evidenza |
|---|---|---|
| **P1** | **L'attività prosegue durante la conversazione**, nessuna sospensione | `_inoltra` → `_chat` senza toccare l'episodio; `_avanza_azioni` prima di `chat_attiva` |
| **P2** | **Un rumore può avviare un nuovo episodio mentre Emi conversa** — l'unico vero buco | `_percezione_e_movimento` / `_pianifica_rumore` non leggono `chat_attiva`, e girano sul thread ponte |
| **P3** | **Non esiste uno stato di sospensione** | `EpisodeStatus` = `IN_CORSO · IN_ATTESA_DI_EMI · IN_ATTESA_DI_DECISIONE · COMPLETATO · ANNULLATO` (`isola_azioni:71`) |
| **P4** | **Nessuna valutazione di pertinenza**: un episodio obsoleto prosegue e può finire `COMPLETATO` a sproposito | per `IN_CORSO` non esiste alcun controllo; `judge_reply`/`plan_next_phase` scattano solo su `IN_ATTESA_DI_*` |
| **P5** | Alla ripresa il **passo in corso si completa senza durata** | `_azione_scadenza` è un timestamp assoluto: alla ripresa è già scaduto → `complete_current_step` scatta al primo tick |
| **P6** | `current_view()` legge `episode` **senza lock** mentre il motore lo muta | `registro_azioni()` lo chiama dal thread di invio durante `rispondi` |

**Non è un problema:** la **conservazione dei passi**. `plan` (da eseguire) +
`current_index` (+ `completed_steps` negli episodi staged) vivono nel dict
dell'episodio: se smetti di farlo avanzare, **nessun progresso va perduto**.

### 3. Cosa è già disponibile e riusabile

| pezzo | dove | serve per |
|---|---|---|
| Conservazione passi `plan` + `current_index` | `isola_azioni` | sospensione **senza** nuova persistenza |
| Blocco iniziative in chat | `tick()` passi 5 e 8 | già fatto per il Pianificatore |
| **Coda unica a priorità** `IsolaLLM` (chat 0, pianificatore 1, pensiero 2) | `isola_llm` | **nessuna sovrapposizione di generazione**: la chat annulla le richieste cognitive in coda — è già la regola |
| `Memoria._db_lock` (RLock rientrante) | `isola_memoria` | scritture SQLite sicure fra thread (P6 mitigato) |
| `judge_reply(testo, question, goal, conversation)` | `isola_pianificatore:704` | giudizio su un episodio, **già usato** per il chiarimento progressivo |
| `plan_next_phase(goal, …, completed_steps, …)` | `isola_pianificatore:582` | «come proseguo?» su episodi staged |
| `richiedi_rivalutazione` → `_rivaluta_fase` → `accoda_decisione_progressive` → `_applica_decisioni_progressive` | `CicloPonte` / `Controllore` | flusso di rivalutazione **già cablato** |
| `_e_interrupt` → `azioni.cancel()` | `isola_controllore` | annullamento esplicito, già funzionante |
| `_parla_in_chat` + `_voce_isola` | `isola_controllore` | separazione chat / TAB Azioni / resoconti, già fatta |

**Risposta alla domanda «sovrapposizione risposta/attività»:** la generazione è
già serializzata dal gestore unico a priorità — **non serve nulla**. L'unica
sovrapposizione reale è la **lettura** di `current_view()` (P6).

### 4. Proposta minima per la Fase 2

Cinque passaggi, **ciascuno verificabile da solo**, nell'ordine.

#### Passo 1 — Sospendere l'avanzamento durante la conversazione
In `_avanza_azioni()`, **dopo** il ramo `IN_ATTESA_DI_DECISIONE` e **prima** del
ramo `IN_CORSO`: se `cognizione.chat_attiva` (o `sta_scrivendo`) → `return`.
Nessun nuovo stato nel motore: l'episodio resta `IN_CORSO`, i passi restano dove sono.
⚠️ **Non bloccare `_richiedi_decisione_progressiva`**: le decisioni Gemma devono
continuare ad applicarsi (sono in `tick()` passo 1, ma la richiesta è dentro
`_avanza_azioni` sul ramo `IN_ATTESA_DI_DECISIONE`).
*Verifica:* durante una chat, `current_view().progress_current` non cambia.

#### Passo 2 — Compensare il tempo di sospensione
Alla ripresa, spostare `_azione_scadenza` in avanti della durata della sospensione
(un timestamp `sospeso_da` in `Controllore`). Così il passo in corso riprende con
il tempo che gli resta invece di concludersi all'istante (P5).
*Verifica:* sospensione di 60 s → alla ripresa il passo non scatta subito.

#### Passo 3 — Chiudere il buco del ponte (P2)
In `_percezione_e_movimento()` (o all'inizio di `CicloPonte.tick()`): se
`self._controllore` esiste e `chat_attiva` → non sottomettere il rumore.
⚠️ **Non rompere il ricongiungimento:** quando il gate è chiuso `chat_attiva`
**non** si alza (`segnala_attivita_chat` è in `_inoltra`, che il gate non fa
raggiungere), quindi con stanze diverse il rumore continua a funzionare ✓.
*Verifica:* durante una conversazione, nessun `start_generated` da rumore;
con gate chiuso, il ricongiungimento parte come prima.

#### Passo 4 — Pertinenza alla ripresa
Quando la conversazione finisce (`segnala_riposo_chat`) e l'episodio è ancora
`IN_CORSO`, valutarlo **una volta** prima di farlo ripartire, con il Pianificatore
esistente (`judge_reply` già usato, o `plan_next_phase`):
- ancora pertinente → si riprende dal Passo 1/2;
- non pertinente → `azioni.cancel("…")` → resoconto **`ANNULLATO`**, mai `COMPLETATO`.
⚠️ da chiamare **dopo** il riposo e con `prenota_pianificatore`, mai mentre Emi
sta scrivendo (altrimenti la chat trova il planner occupato).
*Verifica:* conversazione lunga su altro argomento → episodio `ANNULLATO` e
l'autonomia torna libera.

#### Passo 5 — (solo se serve visibilità) Stato esplicito
Un campo `sospeso: bool` o uno stato `SOSPESO` in `EpisodeStatus`, per non far
apparire l'attività come «in corso» nel TAB Azioni mentre Emi parla.
**Non serve alla logica** (il Passo 1 basta): va deciso voi, e tocca
`isola_azioni.py`.

**Ordine consigliato: 1 → 2 → 3 → 4, il 5 solo se lo chiedete.**

### 5. Rischi e casi limite

| # | rischio | nota |
|---|---|---|
| **R1** | Bloccare `_avanza_azioni` per interto ferma anche `_richiedi_decisione_progressiva` | bloccare **solo** il ramo `IN_CORSO`, non quello `IN_ATTESA_DI_DECISIONE` |
| **R2** | Rompere il ricongiungimento al gate chiuso | vedi Passo 3: `chat_attiva` non si alza col gate chiuso — **da non toccare** |
| **R3** | **Blocco dell'autonomia**: un episodio sospeso e obsoleto fa da tappo — `richiedi_iniziativa` rifiuta se `_episodio_attivo()` | rende il Passo 4 **necessario**, non opzionale |
| **R4** | `judge_reply` occupa il pianificatore | va chiamato al riposo, con `prenota_pianificatore`; altrimenti la chat riceve `planner_occupato` (gestito, ma fastidioso) |
| **R5** | `judge_reply` è pensato per giudicare una **risposta a una domanda**, non la pertinenza di un'attività | estensione d'uso, non nuovo motore. Alternativa più fedele: `plan_next_phase` («come proseguo?») e trattare «fermati» come abbandono. **Da decidere in implementazione** |
| **R6** | Passo in corso alla sospensione → completato senza durata | è il Passo 2 |
| **R7** | `current_view()` senza lock (P6) | con il Passo 1 la lettura avviene quando il motore è fermo: **mitigato da solo** |
| **R8** | Se Emi annulla (`_e_interrupt`) un episodio autonomo in corso | già gestito: `ANNULLATO`, resoconto fedele. Invariato |

### 6. Vincoli rispettati

- ✅ Solo analisi, **nessun file modificato**
- ✅ Nessun nuovo motore cognitivo: si riusano `Controllore`, `Pianificatore` e
  il motore azioni, con i pezzi già elencati al §3
- ✅ Memoria e resoconti **intatti** (`_salva_resoconto`, etichette, SQLite)
- ✅ UI Qt non toccata · ✅ prompt esterni non toccati · ✅ Fase 3 non toccata

### 7. In attesa

Nessuna implementazione prima del vostro via. La domanda che va decisa **prima**
del Passo 4 è **R5**: con quale funzione del Pianificatore valutiamo la
pertinenza — `judge_reply` (esistente, ma nata per le risposte) o
`plan_next_phase` (nata per proseguire, ma pensata per gli episodi staged)?


---

# PARTE O — H24 Fase 2: revisione finale (16-12-2026)

**Data:** 16-12-2026 · **SOLO ANALISI STATICA — NESSUN FILE MODIFICATO.**
**In attesa di approvazione: nessuna implementazione avviata.**

> **Archivio.** Risposte precedenti in `docs/VERIFICA_archivio.md`, invariate.

---

### 1. Requisito 1 — valutazione della pertinenza

#### 1.1 La soluzione: un metodo sul Pianificatore **esistente**

Non uso `judge_reply()` né `plan_next_phase()`: sono nati per un altro scopo, come
giusto rilevate. La soluzione minima è **un metodo in più sulla stessa classe**,
che riusa *integralmente* la meccanica già presente:

```
IsolaPlanner.valuta_ripresa(*, obiettivo, passi_fatti, passi_mancanti,
                            motivo_sospensione, conversazione)
   → {"esito": "riprendi" | "abbandona", "motivo": "<breve>"}
```

| pezzo riusato | dove | perché è lo stesso meccanismo |
|---|---|---|
| `_ask_json(system, user, budgets, temperature)` | `isola_pianificatore:409` | unica porta verso il modello, con lock e coda |
| `self._request_lock` | `:359` | serializza con rumori, iniziative e chat |
| coda a priorità `IsolaLLM` (chat 0, pianificatore 1) | `isola_llm` | la chat **prende la precedenza** e annulla la valutazione in corso → non si blocca mai Emi |
| stile del prompt in codice | `PLAN_SYSTEM_PROMPT` (`:55`), `JUDGE_SYSTEM_PROMPT` (`:129`) | costante nel file, **non** un prompt esterno |
| sanitizzazione dell'output | `sanitize_judgement` (`:322`) | stesso schema: si chiude con una funzione di pulizia piccola |

**Non è un nuovo motore cognitivo**: nessun nuovo modulo, nessuna nuova classe,
nessuna nuova coda, nessun nuovo archivio. È il quarto metodo sulla stessa
classe, che fa una singola chiamata JSON con una domanda breve.

Costante nuova, nel file: `RIPRESA_SYSTEM_PROMPT` (una decina di righe):
*«Isola stava svolgendo un'attività quando Emi è tornato. Decidi se vale la
pena riprenderla: rispondi `riprendi` se è ancora coerente con la situazione
attuale, `abbandona` se non ha più senso. Non decidi tu se è stata completata:
quello lo sa il motore.»* + `{"esito": ..., "motivo": ...}`.

**Regola di fallimento (importante):** se la chiamata fallisce, è occupata,
annullata dalla chat o restituisce un JSON invalido → **`riprendi`**.
Motivo: un errore non deve mai distruggere lavoro reale, e riprendere è
**auto-guariente** — l'attività prosegue e finisce, quindi il tappo
dell'autonomia si toglie da solo. Un `abbandona` sbagliato, invece, perderebbe
i progressi per sempre.

#### 1.2 Come il Controllore gestisce ripresa e annullamento

Nuovi attributi in `Controllore.__init__` (nessun sistema nuovo, solo stato):

```
_attesa_ripresa: bool          # episodio sospeso in attesa del verdetto
_ripresa_in_corso: bool        # un solo verdetto alla volta
```

**Sospensione** — in `_avanza_azioni()`, *dopo* il ramo `IN_ATTESA_DI_DECISIONE`
e *prima* di `IN_CORSO`:

```
if self._attesa_ripresa: return          # niente avanzamento finché non si decide
```

Il motore **non viene toccato**: l'episodio resta `IN_CORSO`, `plan` e
`current_index` restano dov'erano → **nessun progresso perduto, nessuna ripetizione**.

**Scadenza compensata** — alla ripresa, `_azione_scadenza` viene spostato in
avanti della durata della sospensione: altrimenti il passo in corso si
completerebbe al primo tick senza aver durato.

**Verdetto** — in `segnala_riposo_chat()` (è il momento esatto in cui la
conversazione finisce):

```
1. se c'è un episodio IN_CORSO con requester != "emi":
      _attesa_ripresa = True
      thread "isola-ripresa": prenota_pianificatore() → valuta_ripresa()
2. esito "riprendi"    → _attesa_ripresa = False  (il motore riparte da solo)
3. esito "abbandona"   → azioni.cancel("non più pertinente")
                         → _salva_resoconto → ANNULLATO, MAI COMPLETATO
4. qualunque esito / errore → _attesa_ripresa = False in finally
```

Il `finally` è obbligatorio: senza, un errore lascerebbe `_attesa_ripresa`
per sempre e **l'autonomia resterebbe bloccata** (rischio R3 dell'analisi
precedente).

### 2. Requisito 2 — il resoconto spontaneo dell'assenza

#### 2.1 Come Isola riceve il contesto

**Fonte: i resoconti già in SQLite, letti con una finestra temporale.**
Niente nuovo da scrivere — `_salva_resoconto` continua a produrre il resoconto
completo, invariato.

Nuovo, nel Controllore:

```
contesto_assenza(dal: str) -> str
```

Legge `memoria.messaggi(origine="azione", limite=5, recenti=True)` e **tiene solo
i resoconti con `ts > dal`**, estraendo **solo** ciò che è narrativo:

```
- Origine: iniziativa autonoma di Isola
- Obiettivo: Preparare una tazza di te
- Passi completati: Vado in cucina; Prendo la teiera; …
- Esito: annullata, non conclusa          ← onesto, mai "COMPLETATO" se non lo è
```

**Escluso esplicitamente:** `ID episodio`, `Passi pianificati`, la dicitura
`Esito verificato dal motore`, i numeri di passo. (Il grezzo resta in SQLite per
il TAB Azioni; qui non entra.)

#### 2.2 Il punto esatto del flusso in cui Isola decide

```
FinestraQt → invia_in_thread → _inoltra(testo)
   │  ★ PRIMA di segnala_attivita_chat(): dal = self._ultimo_messaggio   (finestra)
   │     (dopo: _ultimo_messaggio si aggiorna → la finestra si CHIUDE da sola)
   ├─ … gate, interrupt, episodio …
   └─ _chat(testo, assenza=contesto_assenza(dal))
        └─ conversazione.rispondi(..., contesto_assenza=…)
             └─ system_prompt()  +=  blocco [Cosa hai fatto mentre Emi era assente]
                                        + istruzione: opzionale, naturale, niente ID
             └─ GEMMA GENERA  ← ★ è qui che Isola decide se raccontare
        └─ _mostra_risposta(risposta)
```

- **Il Pianificatore e il Controllore non scrivono in chat**: passano solo un
  contesto, esattamente come già fanno con `contesto_decisione`.
- **Isola decide liberamente**: il blocco è materiale, non un ordine.
- **Non è obbligatorio a ogni ritorno**: la finestra si chiude al primo messaggio
  (perché `_ultimo_messaggio` viene aggiornato all'inizio di `_inoltra`), quindi
  il blocco compare **una volta sola** per ogni assenza. Se tace, tace.
- **Linguaggio naturale**: il blocco contiene frasi già in italiano (i `display`
  dei passi sono testo narrativo del motore), non strutture.

#### 2.3 Due dettagli di implementazione da non sbagliare

1. **`monotonic` vs orologio.** I `ts` in SQLite sono orologio di parete
   (`"%Y-%m-%d %H:%M:%S"`); `_ultimo_messaggio` è `time.monotonic()`. **Non sono
   confrontabili.** Serve un marcatore a orologio di parete (es.
   `_ultimo_messaggio_orologio`), altrimenti la finestra non filtra niente.
2. **Primo messaggio della sessione**: `_ultimo_messaggio` parte da `0.0` → la
   finestra ingloberebbe *tutto* lo storico. Va limitata all'avvio della
   sessione (`avvia()` registra l'orologio di partenza).

### 3. Modifiche necessarie, per modulo

| file | modifica | tipo |
|---|---|---|
| `isola_pianificatore.py` | **+1 metodo** `valuta_ripresa` · **+1 costante** `RIPRESA_SYSTEM_PROMPT` · **+1** funzione di sanitizzazione | versione `0.11.3 → 0.11.4` |
| `isola_controllore.py` | `_avanza_azioni` (fermo su `_attesa_ripresa`) · `segnala_riposo_chat` (thread di valutazione) · **+1** `_valuta_ripresa_autonoma()` · **+1** `contesto_assenza()` · finestra a orologio in `_inoltra` · `_chat` passa l'assenza | versione `0.4.9 → 0.5.0` |
| `isola_conversazione.py` | `rispondi(..., contesto_assenza="")` + blocco in `system_prompt()` | versione `0.4.9 → 0.5.0` |
| `isola_azioni.py` | **nessuna** — ripresa = smettere di bloccare; annullamento = `cancel()` già esistente | invariato |
| `isola_memoria.py` · resoconti · TAB Azioni | **nessuna** | invariato |
| UI Qt · prompt esterni · Fase 1 · Fase 3 | **nessuna** | invariato |

**Nota (fuori scope, solo segnalazione):** `PLANNER_VERSION = "v0.11.1-progressivo"`
(`isola_pianificatore:35`) non coincide più col banner `0.11.3-decision-only`.
Da allineare quando toccherete quel file.

### 4. Rischi

#### Duplicazione
- **R-D1 · tre rappresentazioni dello stesso episodio.** Oggi il resoconto
  completo compare (a) in `storia()` come **parole di Isola** (`label="Isola"`),
  (b) in `registro_azioni()` come riepilogo sintetico con ID, e (c) — col nuovo
  requisito — nel blocco dell'assenza in forma narrativa. Isola potrebbe
  mescolarle.
  *Opzione A (minima, proposta):* nessuna modifica, si affida all'istruzione
  «niente ID, niente elenchi». *Opzione B:* filtrare `origine="azione"` da
  `storia()` — tocca però anche `judge_reply` (`storia_attesa`) e
  `_rivaluta_fase`, quindi **esce dal vincolo «non modificare la memoria»** e la
  propongo solo come decisione vostra separata.
- **R-D2 · doppio racconto nella stessa conversazione:** evitato dalla finestra
  che si chiude al primo messaggio.
- **R-D3 · con il TAB Azioni:** canali distinti (TAB = engine diretto, chat =
  contesto) → **nessuna duplicazione di visualizzazione**.

#### Sovrapposizione
- **R-S1** la valutazione occupa il pianificatore → se Emi scrive, la chat
  (priorità 0) **annulla** la valutazione → esito `None` → default `riprendi` →
  niente blocco per Emi.
- **R-S2** thread: valutazione in thread dedicato (stesso schema di
  `isola-pianificatore`), `_avanza_azioni` resta nel thread Qt → nessuna corsa.
- **R-S3** due verdetto contemporanei: impedito da `_ripresa_in_corso`.

#### Perdita d'informazione
- **R-P1** errore di valutazione → default `riprendi` (auto-guariente).
- **R-P2** `finally` che ripulisce `_attesa_ripresa` → altrimenti l'autonomia
  resta bloccata per sempre.
- **R-P3** `abbandona` su un'attività in realtà ancora valida → perdita dei
  progressi. *Mitigazione:* la domanda al modello è deliberatamente prudente
  («abbandona solo se non ha più senso»), e `motivo` viene salvato in log.
- **R-P4** finestra sbagliata (monotonic vs orologio) → o resoconti mai offerti
  o tutto lo storico offerto. Punto 2.3.
- **R-P5** episodio con `requester="emi"`: **fuori scope**, non viene valutato
  né sospeso diversamente da oggi.

### 5. Passaggi implementativi (ciascuno verificabile da solo)

| # | passo | verifica |
|---|---|---|
| **1** | `isola_pianificatore.py`: `valuta_ripresa()` + `RIPRESA_SYSTEM_PROMPT` + sanitizzatore | test con LLM finto: `riprendi` / `abbandona` / JSON invalido → default |
| **2** | `isola_controllore.py`: `_attesa_ripresa` in `_avanza_azioni` + compensazione `_azione_scadenza` | chat lunga → `current_view().progress_current` **fermo**, nessun passo perso, nessun passo che scatta alla ripresa |
| **3** | `isola_controllore.py`: valutazione al riposo → ripresa / `cancel()` | attività pertinente → riprende dal passo giusto; non pertinente → resoconto **`ANNULLATO`**, mai `COMPLETATO`; errore → riprende comunque |
| **4** | `isola_customtkinter.pyw`: blocco del rumore durante `chat_attiva` (Passo 3 dell'analisi precedente) | durante la chat nessun `start_generated` da rumore; col gate chiuso il ricongiungimento **funziona ancora** |
| **5** | `contesto_assenza()` + kwarg in `rispondi`/`system_prompt` | blocco presente al **primo** messaggio dopo l'assenza e **assente** al secondo; senza ID né elenchi; senza nulla da raccontare → blocco non presente |
| **6** | Verifica integrata sul PC | scenario completo: Emi va via → Isola agisce → Emi torna → risposta naturale (o silenzio) → al riposo l'attività riprende o viene annullata correttamente |

**Ordine consigliato:** 1 → 2 → 3 → 4 → 5. I passi 1–3 sono il cuore del
requisito 1; il 4 è il buco già individuato; il 5 è il requisito 2 e **dipende
dal 3** (senza finestra di sospensione, l'assenza da raccontare non è ben
definita).

### 6. Vincoli rispettati

- ✅ Solo analisi, nessun file modificato
- ✅ Nessun nuovo motore cognitivo: il Pianificatore resta l'unico, con un
  metodo in più che riusa `_ask_json`, il lock e la coda esistenti
- ✅ Nessun nuovo sistema di memoria: si leggono i resoconti già in SQLite
- ✅ UI Qt non toccata · ✅ prompt esterni non toccati
- ✅ resoconti e TAB Azioni **invariati** (`_salva_resoconto` non si avvicina)
- ✅ Fase 1 non toccata · ✅ Fase 3 non toccata

### 7. Due decisioni che servono da voi

1. **R-D1 — cosa fare di `storia()`**: Opzione A (nessuna modifica, solo
   istruzione) o Opzione B (filtrare `origine="azione"` da `storia()`, che però
   tocca `judge_reply` e `_rivaluta_fase` ed esce dal vincolo sulla memoria)?
   **Propongo l'A** per questa fase.
2. **R-P5 — episodi richiesti da Emi**: restano fuori dalla sospensione (come
   oggi) o vogliamo trattarli allo stesso modo?

In attesa del vostro via sui passi 1–5.


---

# PARTE P — H24 Fase 2, passo 1: valuta_ripresa (16-12-2026)

**Data:** 16-12-2026 · **SOLO ANALISI STATICA — NESSUN FILE MODIFICATO.**
**In attesa dell'approvazione finale: nessuna implementazione avviata.**

> **Archivio.** Risposte precedenti in `docs/VERIFICA_archivio.md`, invariate.

---

### 1. Correzione fondamentale: sospensione immediata

#### 1.1 I due momenti, separati

| momento | cosa | dove |
|---|---|---|
| **SOSPENSIONE** | arriva il messaggio di Emi → `_sospeso = True` | `Controllore.segnala_attivita_chat()` (prima riga di `_inoltra`) |
| **VALUTAZIONE** | silenzio continuo ≥ `ATTESA_RIPRESA_S` → `valuta_ripresa()` | `Controllore.tick()`, ogni 500 ms |

Prima mettevo la sospensione al riposo: **sbagliato**, perché tra un messaggio e
l'altro l'attività sarebbe ripartita. Ora la sospensione è un **latch** che si
alza col messaggio e si abbassa **solo** con il verdetto.

#### 1.2 Macchina a stati (solo `Controllore`, nessuno stato nuovo nel motore)

```
_sospeso: bool          attività autonoma sospesa per la conversazione
_ripresa_in_corso: bool un solo verdetto alla volta

Emi scrive (gate aperto) + episodio IN_CORSO requester=="isola"
      → _sospeso = True                       ← SOSPENSIONE IMMEDIATA
Emi scrive ancora (N messaggi consecutivi)
      → _sospeso è già True: nessun cambi      ← RESTA SOSPESA
silenzio ≥ ATTESA_RIPRESA_S, _sospeso, non _ripresa_in_corso
      → thread: prenota_pianificatore → valuta_ripresa()
verdetto "riprendi"  e chat_attiva == False  → _sospeso = False   ← RIPRESA
verdetto "riprendi"  e chat_attiva == True   → RESTA SOSPESO, si rivaluta al prossimo riposo
verdetto "abbandona"                         → azioni.cancel() → ANNULLATO; _sospeso = False
errore / annullato dalla priorità della chat  → default "riprendi"; _ripresa_in_corso = False (finally)
```

**Punto di controllo:** `_avanza_azioni()`, **dopo** il ramo
`IN_ATTESA_DI_DECISIONE` e **prima** di `IN_CORSO`:

```
if self._sospeso: return        # niente begin/complete finché non si decide
```

Il motore **non viene toccato**: episodio resta `IN_CORSO`, `plan` e
`current_index` dov'erano → nessun progresso perduto, nessuna ripetizione.
Più la **compensazione di `_azione_scadenza`** alla ripresa (altrimenti il passo
in corso scatta al primo tick).

#### 1.3 Messaggi consecutivi — verificato

`_sospeso` viene **imposto** a ogni messaggio e **cancellato solo dal verdetto**:
tre messaggi a 5 s di distanza lo lasciano `True` per tutto. Non c'è alcun percorso
che lo abbassi in mezzo alla conversazione — l'unico che lo tocca è il ramo
`riprendi`, e quello è vincolato a `chat_attiva == False`.

Il dubbio era: `segnala_riposo_chat()` scatta a **8 s** (`ATTESA_RIPOSO_MS`) fra
due messaggi e spegne `chat_attiva`. Se la ripresa dipendesse da `chat_attiva`,
con messaggi ogni 10 s l'attività riattiverebbe più volte.
**Per questo la ripresa non guarda `chat_attiva`: guarda il silenzio continuo
≥ `ATTESA_RIPRESA_S` (propongo 60 s).** Fino a 60 s di silenzio l'attività
resta sospesa, anche se `chat_attiva` si è già spento a 8 s.

#### 1.4 `ATTESA_RIPRESA_S` — una sola costante, da tarare

`60 s` è una proposta, non un numero misurato. Deve essere **maggiore del gap
tipico fra due messaggi di Emi**; più è grande, più l'attività resta ferma dopo
una conversazione. È l'unico parametro nuovo del piano.

### 2. Decisioni recepite

**R-D1 → Opzione A confermata.** `storia()` **non** viene modificata e
`origine="azione"` **non** viene filtrato dalla cronologia. Il contesto del
resoconto spontaneo passa **solo** dal nuovo `contesto_assenza()`. Comportamento
della memoria invariato.

**R-P5 → fuori scope confermato.** La sospensione riguarda **esclusivamente**
`requester != "emi"`. Gli episodi richiesti da Emi mantengono il comportamento
attuale (avanzano durante la conversazione, come oggi). Di conseguenza la
condizione in `segnala_attivita_chat()` è:

```python
if episodio IN_CORSO non terminato and requester != "emi":
    self._sospeso = True
```

### 3. Finestra dei resoconti (limite 5)

#### 3.1 Il limite attuale

`contesto_assenza()` era pensato su `memoria.messaggi(origine="azione", limite=5,
recenti=True)`: con un'assenza lunga e **più di 5 episodi**, i più vecchi
verrebbero tagliati **arbitrariamente**.

#### 3.2 Soluzione minima proposta

**(a) Un parametro di lettura, non una modifica ai dati.** `Memoria.messaggi()`
accetta già `origine`, `data`, `limite`, `recenti`; la sua `WHERE` è costruita
per clausole (`isola_memoria:378-393`). Basta un parametro in più:

```python
if da_ts:
    clausole.append("ts > ?")
    param.append(da_ts)
```

L'`ORDER BY id DESC` + `LIMIT` + `reverse()` esistente già garantisce **ordine
cronologico** nel risultato. **Nessuna scrittura, nessuna tabella, nessun
resoconto toccato.**

⚠️ **Tocca `isola_memoria.py`** (una riga in un metodo di lettura). Se preferite
non toccarlo nemmeno, esiste la variante (b) senza modifiche: leggere
`limite=60, recenti=True` e filtrare `ts > da_ts` nel Controllore — ma in un'assenza
con più di 60 episodi **perderebbe i più vecchi**, che è esattamente il problema
che state sollevando. **Propongo (a).**

**(b) Tre vincoli sul contenuto, per non superare il contesto:**

| vincolo | valore proposto | effetto |
|---|---|---|
| `RESOCONTI_ASSENZA_N` | 30 | massimo episodi dettagliati (i **più recenti** dell'assenza, riportati in ordine cronologico) |
| `MAX_CHAR_ASSENZA` | 2500 caratteri | tetto sul blocco intero: se si supera, si ferma e si conta il resto |
| taglio per voce | 400 caratteri | un passo narrativo lunghissimo non occupa da solo il blocco |

**Se l'assenza supera i limiti, non si perde in silenzio:** viene aggiunta **una
riga onesta**, es.
`…e altre 7 attività nell'assenza (4 completate, 3 annullate), non elencate.`
Così Isola sa che *qualcosa* c'è stato senza ricevere centinaia di righe, e il
conto resta vero.

**Ordine:** sempre cronologico (l'assenza si racconta dall'inizio alla fine).
**SQLite:** invariato — si legge, non si scrive.

### 4. Verifica del flusso completo

| # | scenario | esito atteso |
|---|---|---|
| **S1** | Emi torna mentre Isola sta eseguendo un passo | `_sospeso=True` **al messaggio**: `begin`/`complete` non partono più, il passo resta dov'era; alla ripresa `_azione_scadenza` è compensato → **nessun passo che scatta, nessuno ripetuto** |
| **S2** | Emi invia più messaggi | `_sospeso` già `True` → nessun cambi; **nessuna riattivazione intermedia** (basta `ATTESA_RIPRESA_S`) |
| **S3** | Emi torna proprio mentre parte un'iniziativa | ⚠️ corsa fra `tick` (controllo `chat_attiva`) e `_inoltra`. **Chiusa con due controlli:** in `CicloPonte.richiedi_iniziativa()` e **subito prima** di `start_generated()` in `_iniziativa`. In più la chat (priorità 0) **annulla** `plan_action` in corso → `outcome=None` → nessun episodio |
| **S4** | Emi scrive durante una valutazione di ripresa | verdetto `riprendi` con `chat_attiva=True` → **resta sospeso**, si rivaluta al prossimo riposo (nessuna ripresa a metà conversazione). `abbandona` si applica comunque: non riprende nulla, e toglie un episodio obsoleto |
| **S5** | La valutazione fallisce o viene annullata dalla priorità della chat | default **`riprendi`** + `_ripresa_in_corso = False` in `finally` → **nessun blocco permanente** |
| **S6** | L'attività non è più pertinente | `abbandona` → `azioni.cancel()` → `_salva_resoconto` → **`ANNULLATO`, mai `COMPLETATO`** |
| **S7** | Assenza lunga, molti episodi | finestra `da_ts` + i tre vincoli del §3 → **nessuna perdita arbitraria**, ordine cronologico, contesto bounded |

#### Contro i sei rischi richiesti

| rischio | come è coperto |
|---|---|
| **passi autonomi durante la conversazione** | `_sospeso` su `begin/complete` **+** rumore bloccato da `chat_attiva` **+** due controlli su `richiedi_iniziativa`/`start_generated` (S3) **+** `start_generated` rifiuta se `_episodio_attivo()` |
| **perdita dei progressi** | il motore non viene toccato: `plan` + `current_index` restano; il verdetto `riprendi` non scrive nulla |
| **ripetizione di passi** | idem: si ricomincia da `current_index`, mai da 0; `completed_steps` degli episodi staged intatti |
| **completamenti errati** | `abbandona` → `cancel()` → `ANNULLATO`; `riprendi` → l'episodio continua e `COMPLETATO` sarà **vero**; errore → `riprendi`, mai un `COMPLETATO` finto |
| **duplicazione del resoconto in chat** | R-D1 (Opzione A): `storia()` invariata · il blocco dell'assenza compare **una volta sola** (la finestra si chiude al messaggio successivo) · contenuto solo narrativo, **senza ID né elenchi** · canali distinti dal TAB Azioni |
| **blocchi permanenti dell'autonomia** | `finally` che ripulisce `_ripresa_in_corso` · default `riprendi` · `abbandona` rilascia subito il tappo (`_episodio_attivo()` → False → `richiedi_iniziativa` torna possibile) |

### 5. Ulteriori criticità emerse

- **C-1 · La corsa dell'iniziativa (S3)** non era nel piano precedente: il
  controllo `chat_attiva` nel `tick` è **prima** di `_iniziativa_autonoma`, ma fra
  i due può arrivare un messaggio. Servono i **due** controlli aggiuntivi.
- **C-2 · `segnala_riposo_chat` a 8 s** non è un segnale di «conversazione
  finita»: va usato solo per i pensieri, non per la ripresa. Da qui
  `ATTESA_RIPRESA_S`.
- **C-3 · Ripresa durante una conversazione che ricomincia**: coperta da
  `verdetto "riprendi" e chat_attiva → resta sospeso` (S4). Senza questa riga,
  un verdetto arrivato in ritardo avrebbe riaperto l'attività sotto le mani di Emi.
- **C-4 · `abbandona` durante una conversazione**: applicato comunque. Non è un
  rischio di coerenza (non produce chat) ma va deciso: se preferite **rimandarlo
  al prossimo riposo**, basta una riga in più. **Propongo di applicarlo subito.**
- **C-5 · `da_ts` tocca `isola_memoria.py`** (§3.2a): vi serve l'ok esplicito,
  visto il vincolo storico sulla memoria.
- **C-6 · soglia `ATTESA_RIPRESA_S` non misurata** (§1.4).
- **C-7 (fuori scope, sola segnalazione)** `PLANNER_VERSION = "v0.11.1-progressivo"`
  non coincide col banner `0.11.3-decision-only`.

### 6. Piano implementativo definitivo

Sei passaggi, **ciascuno verificabile da solo**, nessuno tocca i precedenti.

| # | file | cosa | verifica |
|---|---|---|---|
| **1** | `isola_pianificatore.py` | `valuta_ripresa()` + `RIPRESA_SYSTEM_PROMPT` + sanitizzatore (riusa `_ask_json`, `_request_lock`, coda priorità) | LLM finto: `riprendi` / `abbandona` / JSON invalido → default `riprendi` |
| **2** | `isola_controllore.py` | **sospensione immediata**: `_sospeso` in `segnala_attivita_chat()` (solo `requester != "emi"`), hold in `_avanza_azioni` dopo `IN_ATTESA_DI_DECISIONE`, compensazione `_azione_scadenza` | messaggio → `current_view().progress_current` **fermo**; ripresa → nessun passo che scatta, nessuno ripetuto; episodio `requester="emi"` **non** sospeso |
| **3** | `isola_controllore.py` | **valutazione al riposo**: `ATTESA_RIPRESA_S` + thread con `prenota_pianificatore` + 4 esiti + `finally` | pertinente → riprende · non pertinente → `ANNULLATO` · errore → riprende · nuovo messaggio durante il verdetto → resta sospeso |
| **4** | `isola_customtkinter.pyw` | **blocco rumore** su `chat_attiva` + due controlli in `richiedi_iniziativa` / `_iniziativa` (C-1) | durante la chat nessun `start_generated` · col gate chiuso il **ricongiungimento funziona ancora** |
| **5** | `isola_controllore.py` + `isola_conversazione.py` | **`contesto_assenza(da_ts)`** + `da_ts` in `Memoria.messaggi` (se approvato) + kwarg `contesto_assenza` in `rispondi`/`system_prompt` | blocco **sì** al primo messaggio dell'assenza, **no** al secondo · ordine cronologico · >30 episodi → riga `…e altre N` · senza ID/elenchi · niente da raccontare → blocco assente |
| **6** | PC | verifica integrata sui 7 scenari S1–S7 | — |

**Ordine:** 1 → 2 → 3 → 4 → 5. I passi 2 e 3 sono il cuore della correzione
richiesta (sospensione immediata / valutazione al riposo) e **non dipendono dal 5**.

### 7. Vincoli rispettati

- ✅ Solo analisi, nessun file modificato · ✅ nessun nuovo motore cognitivo
- ✅ nessun nuovo sistema di memoria (§3.2 è una `WHERE` su una lettura esistente)
- ✅ UI Qt non toccata · ✅ prompt esterni non toccati
- ✅ resoconti e TAB Azioni invariati · ✅ **Fase 1 non toccata** (`segnala_riposo_chat`,
  pensieri, iniziativa, soglie `INIZIATIVA_*` restano come sono; si aggiunge un
  controllo, non si cambia un comportamento)
- ✅ **Fase 3 non toccata** · ✅ R-D1 (Opzione A) e R-P5 (solo `requester="isola"`) recepiti

### 8. In attesa dell'approvazione finale

Tre punti richiedono il vostro sì **prima** del codice:

1. **C-5** — va bene aggiungere `da_ts` a `Memoria.messaggi()` (una riga, sola
   lettura), oppure preferite la variante (b) senza toccare `isola_memoria.py`?
2. **C-4** — `abbandona` si applica **subito** o si rimanda al prossimo riposo?
3. **§1.4** — `ATTESA_RIPRESA_S = 60 s` va bene come partenza?

Con queste tre risposte il piano è definitivo e si parte dal passo 1.


---

# PARTE Q — H24 Fase 2, passo 2: sospensione immediata (16-12-2026)

**Data:** 16-12-2026 · **Passo 1 di 5 — COMPLETATO**
**Test: 29/29** · Nessun altro file toccato · UI Qt, prompt esterni, Fase 1 e Fase 3 intatti.

> **Archivio.** Risposte precedenti in `docs/VERIFICA_archivio.md`, invariate.

---

### 1. File modificato

**`isola_pianificatore.py`** — versione `0.11.3-decision-only → 0.11.4-ripresa`
(con blocco di changelog nel banner, come da convenzione).

| aggiunta | dove |
|---|---|
| `RIPRESA_SYSTEM_PROMPT` | dopo `JUDGE_SYSTEM_PROMPT` |
| `sanitize_ripresa(raw)` | dopo `sanitize_judgement` |
| `IsolaPlanner.valuta_ripresa(...)` | dopo `judge_reply` |

**Non toccato:** `plan_action`, `judge_reply`, `plan_next_phase`,
`PLAN_SYSTEM_PROMPT`, `JUDGE_SYSTEM_PROMPT`, `_ask_json`, `_request_lock`.
(Nota: `PLANNER_VERSION = "v0.11.1-progressivo"` resta invariato — è la C-7,
fuori scope.)

### 2. Cosa fa

```python
valuta_ripresa(*, obiettivo, passi_fatti, passi_mancanti, conversazione="")
  → {"esito": "riprendi" | "abbandona", "motivo": "<una riga per Isola>"}
  → None  quando la decisione non è utilizzabile
```

- **Una sola chiamata**, con lo stesso `_ask_json` di `plan_action`/`judge_reply`,
  lo stesso `_request_lock` (un turno planner alla volta) e la stessa coda a
  priorità: la chat (priorità 0) la annulla → torna `None` → `riprendi`.
  **Nessun nuovo motore cognitivo, nessun nuovo sistema decisionale.**
- Budget `(300, 600)`, `temperature=0.2` — risposta minuscola, quasi deterministica.
- **Non decide se l'attività è completata**: lo sa il motore. Decide solo se vale
  la pena riprenderla.
- `motivo` è **per Isola, non per la chat**: il prompt vieta dialoghi, ID, numeri
  di passo e termini tecnici.
- **`None` = il chiamante assume `riprendi`**: un errore di valutazione non deve
  mai distruggere un lavoro realmente in corso (era R-P1).
- Le eccezioni **non escono mai** da qui (`try/except` + `LOGGER.exception` →
  `None`): altrimenti la morte del thread potrebbe lasciare `_ripresa_in_corso`
  acceso per sempre.

Il prompt è deliberatamente prudente su `abbandona` («solo se non ha più senso,
o se la situazione è cambiata a tal punto che portarla a termine sarebbe
sbagliato o fuorviante»).

### 3. Test eseguiti ✅ — 29/29

**1.1 `sanitize_ripresa` (6)** — `RIPRENDI` normalizzato · `abbandona` valido ·
esito sconosciuto → `None` · non-dict → `None` · `motivo` tagliato a 300 ·
motivo assente → stringa vuota

**1.2 prompt e meccanica (9)** — ritorna l'esito · usa `RIPRESA_SYSTEM_PROMPT`
(≠ `JUDGE`, ≠ `PLAN`) · obiettivo e passi nel prompt · conteggi
`Passi già completati (2)` / `Passi ancora da eseguire (2)` · contesto
conversazione presente · budget `(300,600)` e `temperature 0.2` ·
**gira con `_request_lock` preso**

**1.3 nessuna decisione utilizzabile (3)** — risposta senza JSON → `None` ·
esito non previsto → `None` · eccezione → `None`

**1.4 onestà del prompt (4)** — vieta ID e dialoghi · non decide la
completazione («lo sa il motore») · JSON con i due soli esiti ·
**nessuna etichetta tecnica** nel prompt (`RESOCONTO`, `id=` assenti)

**1.5 non sostituisce gli altri (4)** — `judge_reply`, `plan_action`,
`plan_next_phase` intatti · `JUDGE_SYSTEM_PROMPT` invariato

**1.6 (3)** — `py_compile` sui **24 file** · banner `0.11.4-ripresa` ·
nessuna altra funzione toccata

**Progetto:** `tsc --noEmit` ✅ · `npm run build` ✅ (1.724 kB)

### 4. Effetti collaterali controllati

- Nessun altro modulo importato o modificato (il Pianificatore è già autonomo).
- Nessun prompt esterno toccato: `RIPRESA_SYSTEM_PROMPT` è una costante in
  codice, stesso schema di `PLAN_SYSTEM_PROMPT` e `JUDGE_SYSTEM_PROMPT`.
- Nessuna modifica a memoria, resoconti, TAB Azioni, UI Qt.
- Nessun comportamento esistente alterato: i tre metodi precedenti hanno le
  stesse firme e le stesse chiamate.

### 5. Criticità / note per i passi successivi

1. **`valuta_ripresa` non è ancora chiamato da nessuno.** Finché il passo 3 non
   è fatto, è codice inattivo: nessun effetto sul runtime.
2. **Il `motivo` va da qualche parte?** Al passo 3 andrà in `LOGGER.info` (mai in
   chat) — se preferite vederlo nel TAB Azioni, ditemelo: sarebbe una modifica
   alla UI, quindi fuori dai vincoli attuali.
3. **Soglia di budget**: `(300,600)` è una stima. Se in prova il modello arriva
   a troncare, si alza — da tarare sul PC con LM Studio, come `ATTESA_RIPRESA_S`.
4. **`PLANNER_VERSION`** resta `v0.11.1-progressivo` (C-7): lo allineo se me lo
   chiedete, altrimenti resta fuori scope.

### 6. Prossimo passo

**Passo 2 — `isola_controllore.py`: sospensione immediata e conservazione dei progressi**
(`_sospeso` con `requester == "isola"` **solo**, hold in `_avanza_azioni` dopo
`IN_ATTESA_DI_DECISIONE`, compensazione di `_azione_scadenza`).

In attesa del vostro via per procedere — o ditemi «continua» e vado al passo 2.


---

# PARTE R — H24 Fase 2, passo 2b: concorrenza invio/avanzamento (16-12-2026)

**Data:** 16-12-2026 · **Passo 2 di 5 — COMPLETATO** (passo 1 approvato)
**Test: 33/33** · Un file modificato · UI Qt, prompt esterni, Fase 1 e Fase 3 intatti.

> **Archivio.** Risposte precedenti in `docs/VERIFICA_archivio.md`, invariate.

---

### 1. File modificato

**`isola_controllore.py`** — versione `0.4.9 → 0.5.0` (changelog nel docstring).

| dove | cosa |
|---|---|
| `__init__` | `_sospeso: bool` · `_sospeso_da: float` |
| `segnala_attivita_chat()` | chiama **`_sospendi_se_autonomo()`** — al arrivo del messaggio, non al riposo |
| **nuova** `_sospendi_se_autonomo()` | alza il flag, solo per `requester == "isola"` e stati **non terminali** |
| `_avanza_azioni()` | **hold** dopo il ramo `IN_ATTESA_DI_DECISIONE` e prima di `IN_CORSO` + **compensazione** della scadenza alla prima ripresa |
| docstring | `0.5.0` + changelog |

**Non toccato:** `segnala_riposo_chat`, `_iniziativa_autonoma`, `INIZIATIVA_*`,
`_saluta_ricongiungimento`, `_salva_resoconto`, `_parla_in_chat`,
`gate_presenza`, `valuta_ripresa` (passo 1), memoria, resoconti, TAB Azioni.

### 2. Come funziona

```
Emi scrive → invia_in_thread → gate → _inoltra → segnala_attivita_chat()
                                              └→ _sospendi_se_autonomo()
                                                   _sospeso = True
                                                   _sospeso_da = ora     ← PRIMO messaggio

tick → _avanza_azioni():
         status == IN_ATTESA_DI_DECISIONE → _richiedi_decisione_progressiva()   ← NON bloccato
         if _sospeso: return                    ← niente begin/complete
         if _sospeso_da: _azione_scadenza += (ora - _sospeso_da); _sospeso_da = 0
         status != IN_CORSO → return
         … begin / complete come prima …
```

- **Il motore non viene toccato**: `plan` e `current_index` restano dov'erano →
  nessun progresso perduto, nessun passo ripetuto.
- **`requester == "isola"`** (correzione su `!= "emi"`): gli episodi di Emi non
  vengono nemmeno valutati (test 2.3).
- **Stati non terminali**: qualsiasi stato tranne `COMPLETATO`/`ANNULLATO`
  → se l'episodio esce da un'attesa e torna `IN_CORSO` durante la conversazione,
  il hold è già al posto giusto.
- **`_sospeso_da` non viene azzerato** dai messaggi successivi: la durata della
  sospensione conta dall'inizio della conversazione, mentre `_ultimo_messaggio`
  (il silenzio) si rinfresca a ogni messaggio — i due contatori sono separati,
  come richiesto.
- **Compensazione**: alla prima ripresa `_azione_scadenza` viene spostato in
  avanti della durata della sospensione, **una volta sola** (`_sospeso_da = 0`).

### 3. Test eseguiti ✅ — 33/33

**2.1 sospensione al arrivo (4)** — autonomo → `_sospeso` + `_sospeso_da` ·
`chat_attiva` alzata · `_ultimo_messaggio` aggiornato
**2.2 messaggi consecutivi (3)** — `_sospeso` resta `True` · **`_sospeso_da`
NON azzerato (Δ = 0,000000 s)** · silenzio rinfrescato
**2.3 R-P5 (4)** — episodio di Emi → **non** sospeso · terminato → nessuna
sospensione · `IN_ATTESA_DI_EMI` → sospeso · nessun episodio → nessuna
**2.4 motore intatto (4)** — 5 tick sospesi: `begin = 0`, `complete = 0`,
`current_index` invariato, `plan` invariato
**2.5 decisioni progressive (1)** — `_sospeso = True` ma la richiesta parte
**2.6 compensazione (5)** — nessun complete durante la sospensione ·
**alla ripresa non completa subito** · scadenza spostata di **60,0 s** ·
`_sospeso_da` azzerato (una volta sola) · secondo tick ancora fermo
**2.7 controllo (2)** — scadenza passata **senza** sospensione → `complete = 1`
(Comportamento preesistente invariato) · passo non iniziato → `begin` + nuova scadenza
**2.8 episodio di Emi (2)** — completa **anche in chat** e produce la sua battuta
**2.9 invarianze (9)** — `segnala_riposo_chat` · iniziativa H24 (300/240 s) ·
saluto di ricongiungimento · resoconti (`label="Isola"`) · `_parla_in_chat` ·
`gate_presenza` · versione `0.5.0` · `py_compile` 24 file

**Progetto:** `tsc --noEmit` ✅ · `npm run build` ✅ (1.720 kB)

### 4. Un difetto trovato dal test (corretto)

Il test 2.3 inizialmente **falliva**: un episodio autonomo in
`IN_ATTESA_DI_EMI` (caso dell'imprevisto, dove Isola chiede aiuto a Emi) **non
veniva sospeso** perché il filtro era `status ∈ {IN_CORSO, IN_ATTESA_DI_DECISIONE}`.

Contenuto reale: se l'episodio esce da quell'attesa e torna `IN_CORSO` mentre
Emi sta ancora scrivendo, sarebbe ripartito da solo.
**Correzione:** si sospende **ogni stato non terminale** (solo `COMPLETATO` e
`ANNULLATO` sono esclusi). Rieseguito: 33/33.

### 5. Effetti collaterali controllati

- **R-P5 rispettato**: episodi `requester="emi"` → nessun flag, avanzano e
  parlano come prima (test 2.8).
- **Nessuna modifica al motore**: `isola_azioni.py` intatto, la sospensione è un
  flag del Controllore.
- **Nessuna corsa**: `_sospeso` è scritto solo dal thread di invio
  (`segnala_attivita_chat`) e letto dal thread Qt (`_avanza_azioni`); in CPython
  l'assegnazione di un bool è atomica. `_sospeso_da` viene azzerato solo dal
  lettore.
- **H24 non toccata**: `richiedi_iniziativa` rifiuta già se `_episodio_attivo()`
  → nessuna nuova iniziativa sovrapposta (verificato: l'episodio sospeso resta
  `IN_CORSO`).

### 6. ⚠️ Stato intermedio — da conoscere prima del passo 3

**Con il solo passo 2, un'attività autonoma sospesa NON riprende mai.**

- `_sospeso` si alza al messaggio e **nessun codice lo abbassa ancora** (lo farà
  il passo 3 con `valuta_ripresa()`).
- Di conseguenza, fino al passo 3: un'attività sospesa resta ferma, e poiché
  l'episodio è ancora `IN_CORSO`, **anche le nuove iniziative autonome sono
  bloccate** (`richiedi_iniziativa` → `_episodio_attivo()` → rifiuta).

È **atteso** dall'ordine che avete approvato (passo 3 dopo nuova verifica), non
un difetto: è il prezzo di non introdurre la valutazione prima di averla
testata. Nessun dato viene perso e il comportamento è reversibile.

**In questo stato la preview non è utilizzabile per una sessione H24 reale**:
consiglio di non fare prove di autonomia finché il passo 3 non è approvato.

### 7. Prossimo passo

**Passo 3 — `isola_controllore.py`: valutazione della ripresa e gestione dei
quattro esiti** — `ATTESA_RIPRESA_S = 60 s`, thread con `prenota_pianificatore`,
`riprendi` / `abbandona` (`cancel()` → `ANNULLATO`) / errore → `riprendi` /
nuovo messaggio durante il verdetto → resta sospeso, `finally` su
`_ripresa_in_corso`. È il passo che chiude lo stato intermedio del §6.

**Mi fermo qui, come richiesto.** In attesa della vostra verifica per il passo 3.


---

# PARTE S — H24 Fase 2: parte A (concorrenza) + passo 3 (riprresa) (16-12-2026)

**Data:** 16-12-2026 · **Passo 2b — COMPLETATO** (passi 1 e 2 approvati)
**Test: 56/56** (32 passo 1+2 · 24 concorrenza) · `tsc` ✅ · `build` ✅
**Fermo qui: non procedo al passo 3 senza nuova approvazione.**

> **Archivio.** Risposte precedenti in `docs/VERIFICA_archivio.md`, invariate.

---

### 1. La corsa: era possibile?

**Sì.** Due thread, nessuna sincronia:

| thread | percorso |
|---|---|
| **invio** (`invia_in_thread` → `_invia_sotto` → `_inoltra`) | `segnala_attivita_chat()` → `_sospendi_se_autonomo()` → scrive `_sospeso = True` |
| **Qt** (timer 500 ms → `tick` → `_avanza_azioni`) | legge `_sospeso` → calcola `episodio/plan/indice/passo` → `begin_current_step()` / `complete_current_step()` |

**Finestra critica:** il thread Qt legge `_sospeso` (**False**) e *poi* fa
`begin`/`complete`. Se in mezzo il thread di invio scrive `True`, **un passo
comincia o finisce dopo che il messaggio di Emi è arrivato** — esattamente ciò
che viete di vietare.

**Seconda corsa, meno evidente:** `_sospendi_se_autonomo()` legge
`azioni.episode` **mentre** il thread Qt lo muta (`current_index`, `status`):
poteva leggere un episodio a metà e decidere di **non** sospendere.

### 2. Protezione applicata — minima

**Un solo lock condiviso**, `self._mx_avanzamento = threading.Lock()`, usato in
**esattamente due punti** (verificato: `with self._mx_avanzamento` → 2 occorrenze):

```python
def _sospendi_se_autonomo(self):            # thread invio
    with self._mx_avanzamento: … lettura episodio + scrittura flag …

def _avanza_azioni(self):                   # thread Qt
    … current_view() · _richiedi_decisione_progressiva() …   # FUORI, prima
    with self._mx_avanzamento:
        if self._sospeso: return            # controllo
        … compenso _azione_scadenza …       # dentro (è una transizione di stato)
        … begin_current_step / complete_current_step …
    … eventi · _salva_resoconto · _voce_isola …              # FUORI, dopo
```

**Garanzia ottenuta:** da quando `segnala_attivita_chat()` **torna**, nessun passo
autonomo comincia o finisce più. Il thread di invio **attende** la fine del passo
in corso, poi alza il flag.

**Fuori dal lock, deliberatamente:** `current_view()`,
`_richiedi_decisione_progressiva()` (le decisioni progressive restano libere),
la gestione degli eventi, `_salva_resoconto` (SQLite + rigenerazione proiezione)
e `_voce_isola`. Così il lock non copre mai I/O di rete o di disco.

### 3. Lock prolungati o deadlock — analisi

**Nessun lock annidato.** Dentro `_mx_avanzamento` si chiama solo il motore
azioni, che **non richiede indietro** il Controllore. E `_mx_avanzamento` viene
preso solo da:
- `_sospendi_se_autonomo` — chiamato da `segnala_attivita_chat`, che è la **prima**
  istruzione di `_inoltra`: nessun lock in mano (né `_db_lock` di Memoria, né
  `_lock_pianificatore` del CicloPonte);
- `_avanza_azioni` — chiamato da `tick()`, nessun lock in mano.

→ **nessuna inversione di ordine, lock non rientrante, due soli punti: niente deadlock.**

**Durate:**

| verso | durata |
|---|---|
| invio → lock | microsecondi (letture dict + un bool) |
| Qt → lock | al massimo il tempo di `complete_current_step()` (scrittura atomica con `fsync`) +, **una volta per episodio**, `_salva_resoconto` resta fuori |

Nessun blocco prolungato: il peggiore è qualche millisecondo sul thread Qt,
che è comunque il thread che possiede il lock più a lungo — e l'invio attende
proprio quel lasso.

### 4. Test eseguiti ✅ — 56/56

**Concorrenza (24)**
- **3.1** lock preso dal Qt → `segnala_attivita_chat` **bloccata** 0,3 s, poi
  prosegue e alza `_sospeso`
- **3.2** lock preso dall'invio → `_avanza_azioni` **bloccata** 0,3 s, poi
  prosegue; lock rilasciato a fine chiamata
- **3.3** `_richiedi_decisione_progressiva` chiamato **fuori** dal lock
  (`locked=False`) · `_salva_resoconto` chiamato **fuori** (`locked=False`)
- **3.4** **stress: 200 giri** con thread che gira in loop e
  `segnala_attivita_chat()` lanciato a caso → **0 violazioni**: dopo la
  sospensione né `begin` né `complete` sono mai più aumentati
- **3.5** invarianti del passo 2: 5 tick sospesi `begin=0 complete=0` ·
  compensazione (scadenza +60 s, nessun complete immediato, `_sospeso_da` azzerato) ·
  R-P5 episodio di Emi non sospeso e completa in chat
- **3.6** versione `0.5.1` · lock usato in **2 punti** · gate, saluto,
  resoconti, H24 intatti · `py_compile` 24 file

**Passo 1 + passo 2 rieseguiti (32)**
- pianificatore: sanitize (4) · ritorno e prompt (6) · nessuna decisione (2) ·
  onestà del prompt (2) · metodi precedenti intatti (1)
- sospensione: al messaggio (3) · R-P5 e stati (3) · 5 tick fermi + stato
  intatto (2) · decisioni non bloccate (1) · compensazione (3) · controllo
  preesistente (1) · episodio di Emi (1)
- invarianze: versioni `0.11.4` / `0.5.1` · gate/saluto/resoconti/H24 ·
  `py_compile` 24 file

**Progetto:** `tsc --noEmit` ✅ · `npm run build` ✅ (1.726 kB) · 27 sorgenti.

### 5. Modifiche — esatto

**`isola_controllore.py`** — `0.5.0 → 0.5.1` (changelog nel docstring, corretto
dopo aver notato una imprecisione nella mia prima stesura: la compensazione
della scadenza sta **dentro** la sezione critica, non fuori).

| dove | cosa |
|---|---|
| `__init__` | `self._mx_avanzamento = threading.Lock()` |
| `_sospendi_se_autonomo()` | corpo racchiuso in `with self._mx_avanzamento` |
| `_avanza_azioni()` | `evento = None` + `with self._mx_avanzamento:` che contiene flag, compenso, lettura episodio, `begin`, `complete`; dopo il blocco: `if evento is None or not evento.ok: return` |

**Non toccato:** `isola_pianificatore.py` (passo 1), motore azioni, UI Qt, prompt
esterni, `segnala_riposo_chat`, iniziativa H24, gate, saluto, resoconti,
R-P5 (`requester == "isola"`).

### 6. Cosa NON coperto ancora (atteso dai passi successivi)

1. **Stato intermedio del passo 3** — invariato: `_sospeso` si alza e nessun
   codice lo abbassa. **La preview non va usata per sessioni H24 reali.**
2. **Corsa sull'iniziativa (C-1/S3)** — `tick` controlla `chat_attiva` *prima*
   di `_iniziativa_autonoma`, ma un messaggio può arrivare fra i due. È il
   **passo 4** (shell/CicloPonte), **non toccato qui**.
3. **Rumori** — `_percezione_e_movimento` non guarda ancora `chat_attiva`:
   passo 4.

### 7. In attesa

Passo 3 — valutazione della ripresa e quattro esiti (`ATTESA_RIPRESA_S = 60 s`,
`valuta_ripresa`, `riprendi` / `abbandona` → `ANNULLATO` / errore → `riprendi` /
messaggio durante il verdetto → resta sospeso, `finally` su `_ripresa_in_corso`).

**Mi fermo qui, come richiesto.**


---

# PARTE T — H24 Fase 2: parte A (verdetto) + passo 4 (iniziative/rumori) (16-12-2026)

**Data:** 16-12-2026 · **Parte A completata · Passo 3 di 5 completato**
**Test: 77/77** (47 Parte A + passo 3 · 30 regressione passi 1/2/2b)
`tsc` ✅ · `build` ✅ · **Fermo qui: passo 4 e 5 non toccati.**

> **Archivio.** Risposte precedenti in `docs/VERIFICA_archivio.md`, invariate.

---

# PARTE A — la finestra esisteva davvero

### A.1 Conferma del problema

**Sì, lasciava una finestra.** Con il passo 2b, se il thread Qt aveva già
`_mx_avanzamento` quando Emi scriveva:

```
t0  thread Qt entra nella sezione critica (_sospeso = False)
t1  Messaggio di Emi → thread di invio si BLOCCA sul lock
t2  thread Qt esegue complete_current_step()      ← il passo FINISCE
t3  thread Qt rilascia il lock
t4  thread di invio imposta _sospeso = True       ← torna
```

**Un passo completato a `t2`, cioè DOPO l'arrivo del messaggio a `t1`.**
Inoltre il latch diventava visibile solo a `t4`: con un `tick` a 500 ms e la
coda del thread di invio, il ritardo poteva essere di decine di millisecondi.

### A.2 Protezione applicata — minima

**1. Latch senza lock.** `segnala_attivita_chat()` scrive
`self._messaggio_arrivato = time.monotonic()` **prima** di chiamare
`_sospendi_se_autonomo()`. È un float: scrittura atomica, visibile subito,
**non attende nessuno** — nemmeno se il thread Qt ha il lock in mano.

**2. Controlli a filo.** Dentro la sezione critica, `_avanza_azioni()` ora:
- calcola `autonomo` (requester `== "isola"` e stato non terminale) **prima di tutto**, leggendo l'episodio una volta sola;
- se `autonomo and _messaggio_arrivato and not _sospeso` → sospende **subito** (il caso in cui l'invio non ha ancora potuto prendere il lock);
- **controlla di nuovo il latch a filo** con `begin_current_step()` **e** con `complete_current_step()` — sono gli ultimi due punti prima del motore.

**3. Auto-pulizia del latch.** Se non c'è un'attività autonoma viva **e** la
conversazione è finita, il latch viene azzerato: altrimenti resterebbe appeso per
ore e il prossimo episodio partirebbe già sospeso a distanza di tempo.

### A.3 Residuo — non eliminabile, e lo dico apertamente

**Un passo che è già DENTRO `complete_current_step()` quando il messaggio arriva
viene concluso.** Interromperlo a metà richiederebbe di toccare il motore delle
azioni (vietato) e corromperebbe `current_index` e la posizione scritta.

La finestra è passata da **«tutta la sezione critica + l'attesa sul lock»** a
**«qualche bytecode fra l'ultimo controllo e la chiamata»**, più l'unico passo
già in esecuzione. Test A4 lo documenta esplicitamente invece di fingere che non
esista.

### A.4 Test Parte A ✅ (4 + residuo)

- **A1** lock preso dal thread Qt → `segnala_attivita_chat` resta **bloccata**, ma `_messaggio_arrivato` è **già impostato** (latch lock-free)
- **A2** dopo `segnala_attivita_chat()`: **2000 tick** → `begin` invariato, `complete = 0`
- **A3** stress: thread che scrive messaggi + thread che avanza, **0,6 s, 0 violazioni**
- **A4** *residuo documentato*: un passo dentro `complete_current_step` **si conclude** (`complete = 1`), ma **il passo successivo non parte** (`begin = 0`)

---

# PARTE B — Passo 3: ripresa e abbandono

### B.1 Implementazione — `isola_controllore.py` (`0.5.1 → 0.6.0`)

| dove | cosa |
|---|---|
| costante | `ATTESA_RIPRESA_S = 60.0` (valore iniziale, tarabile) |
| `__init__` | `_messaggio_arrivato` · `_ripresa_in_corso` |
| `segnala_attivita_chat()` | latch lock-free (Parte A) |
| `_avanza_azioni()` | `autonomo` + latch a filo (Parte A) |
| `tick()` | **`_valuta_ripresa_autonoma()`** dopo il gate di `chat_attiva` |
| **nuova** `_valuta_ripresa_autonoma()` | le condizioni di attivazione |
| **nuova** `_esegui_valutazione()` | thread `isola-ripresa`, pianificatore prenotato/rilasciato, `finally` |
| **nuova** `_chiedi_ripresa()` | costruisce obiettivo/passi/conversazione → `IsolaPlanner.valuta_ripresa` |
| **nuova** `_applica_esito_ripresa()` | i quattro esiti |
| **nuova** `_libera_sospensione()` | compensa la scadenza, azzera latch e `_sospeso` |

**Condizioni di attivazione, in ordine:** `_sospeso` · non `_ripresa_in_corso` ·
`not sta_scrivendo` · **silenzio continuo ≥ 60 s** (`_ultimo_messaggio` si
rinfresca a ogni messaggio) · episodio autonomo vivo. `requester != "isola"` →
**R-P5, fuori** (la sospensione viene solo sciolta).

**Quattro esiti:**

| esito | comportamento |
|---|---|
| `riprendi` | `_libera_sospensione()` → si riparte da `current_index`, scadenza compensata, **nessun passo ripetuto** |
| `riprendi` **ma Emi sta scrivendo** | **RESTA SOSPESO**, si rivaluta al prossimo riposo — mai una ripresa a metà conversazione |
| `abbandona` | `azioni.cancel()` **subito** (C-4), anche con chat attiva → resoconto **`ANNULLATO`**, mai `COMPLETATO` |
| `None` / JSON invalido / eccezione / pianificatore assente | **default `riprendi`** (R-P1) + `_ripresa_in_corso = False` in `finally` |

**Sicurezze:** un solo verdetto alla volta (`_ripresa_in_corso`) · pianificatore
sempre rilasciato (`finally` annidato) · se **l'episodio è cambiato** durante la
valutazione, **non si annulla mai** qualcosa che non è più quello valutato ·
`_libera_sospensione` prende `_mx_avanzamento` (3° punto) per compensare senza
competere col thread Qt, nell'ordine **compensa → latch → `_sospeso`**.

### B.2 Test Passo 3 ✅ (43)

**B1 attivazione (10)** — soglia 60 s · non sospeso → no · silenzio < 60 s → no ·
≥ 60 s → thread avviato · attesa verdetto · pianificatore prenotato **e** rilasciato ·
`_ripresa_in_corso` azzerato in `finally` · `riprendi` → `_sospeso` giù, latch a 0,
**episodio intatto**
**B2 Emi ricomincia durante il verdetto (3)** → resta sospeso, flag pulito, nessuna ripresa
**B3 abbandona immediato (4)** → `cancel()` anche con chat attiva, `ANNULLATO`, tappo rilasciato, motivo nel cancel
**B4 i quattro esiti (5)** → `None` → riprendi · esito invalido → riprendi · eccezione → riprendi + flags puliti · pianificatore rilasciato · assente → riprendi senza thread
**B5 doppio avvio e R-P5 (5)** → nessun secondo thread · episodio di Emi → nessuna valutazione · terminato → idem · dopo il verdetto la sospensione è sciolta · **nuovo messaggio → nuova sospensione**
**B6 episodio cambiato (2)** → id diverso → **nessun `cancel()` sull'episodio nuovo**, ma il tappo si libera
**B7 integrazione (5)** → `tick()` lo chiama **dopo** il gate di `chat_attiva` · costante 60 s · argomenti: obiettivo dal `goal`, 1 fatto / 1 mancante
**B8 invarianze (5)** → versione `0.6.0` · lock in **3** punti · gate/saluto/resoconti/H24/`_parla_in_chat`/`segnala_riposo_chat` intatti · prompt esterni assenti · `py_compile` 24 file

### B.3 Regressione passi 1 / 2 / 2b ✅ (30)

- **Passo 1** (13): sanitize · ritorno · prompt proprio · argomenti · budget/lock · `None` sui tre modi di fallire · divieto ID/dialoghi · `judge_reply`/`plan_action`/`plan_next_phase` intatti · banner `0.11.4`
- **Passo 2** (12): sospeso al messaggio · `_sospeso_da` invariato · latch · R-P5 · stato non terminale · 5 tick fermi · decisioni progressive libere · compensazione **percorso reale (scarto 60 s)** · **fallback nel tick (30 s)** · episodio di Emi completa e parla
- **Passo 2b** (3): invio bloccato col lock preso → poi prosegue · lock in **3** punti
- **Invarianze** (3): versioni `0.11.4` / `0.6.0` · funzioni intatte · `py_compile` 24 file

### B.4 Un'invariante emersa dai test (importante)

Il primo tentativo di regressione è **fallito**: simulavo la ripresa azzerando
solo `_sospeso`, e l'episodio **risospendeva** subito perché il latch era ancora
acceso.

**Invariante: chi abbassa `_sospeso` deve azzerare anche
`_messaggio_arrivato` — lo fa solo `_libera_sospensione()`.**
Non esiste nessun altro punto nel codice che abbassa `_sospeso` (verificato), quindi
il percorso reale è al sicuro; ma è una regola da rispettare in futuro, e il test
l'addestra (`_libera_sospensione` + fallback nel tick).

### B.5 Limiti residui

1. **Residuo Parte A** — un passo già dentro `complete_current_step()` si concligue (§A.3).
2. **`ATTESA_RIPRESA_S = 60 s`** è un valore iniziale, non misurato: da tarare sui test di PC.
3. **Stato intermedio CHIUSO** — con il passo 3, `_sospeso` viene finalmente abbassato: l'attività riprende o viene abbandonata. **La preview torna utilizzabile per sessioni H24.**
4. **Passo 4 non toccato** — i rumori e l'iniziativa (`CicloPonte`) non guardano ancora `chat_attiva`: durante una conversazione un rumore *potrebbe* ancora avviare un episodio (il motore lo rifiuta se `_episodio_attivo()`, ma il caso limite resta).
5. **Passo 5 non toccato** — `contesto_assenza` non esiste ancora: Isola non racconta ancora ciò che ha fatto durante l'assenza.

### B.6 File modificati in questo giro

**Solo `isola_controllore.py`** — `0.5.1 → 0.6.0` (changelog nel docstring con le due
sezioni `2c` e `3`).
**Non toccati:** `isola_pianificatore.py` (passo 1), motore azioni, UI Qt, prompt
esterni, Fase 1, Fase 3, memoria, resoconti, TAB Azioni, gate, saluto.

### B.7 In attesa

**Passo 4 — shell/CicloPonte:** blocco di rumori e iniziative durante la
conversazione, senza compromettere il ricongiungimento.
**Passo 5 — contesto dell'assenza** (resoconto spontaneo).

**Mi fermo qui.** In attesa della vostra verifica per il passo 4.


---

# PARTE U — Chiusura race sulla ripresa (0.6.2) (16-12-2026)

**Data:** 16-12-2026 · **Parte A completata · Passo 4 di 5 completato**
**Test: 93/93** (45 regressione passi 1/2/2b/3 · 26 Parte A · 22 Passo 4)
`tsc` ✅ · `build` ✅ · **Fermo qui: passo 5 non iniziato.**

> **Archivio.** Risposte precedenti in `docs/VERIFICA_archivio.md`, invariate.

---

# PARTE A — il verdetto «riprendi» non bastava più con `chat_attiva`

### A.1 Il difetto

`_applica_esito_ripresa()` controllava **solo** `cognizione.chat_attiva`. Ma
quello si spegne a **8 s** (`ATTESA_RIPOSO_MS`) anche fra due messaggi
consecutivi: con Emi che scrive ogni 10 s, la valutazione partiva a 61 s di
silenzio, Emi ricominciava, `chat_attiva` si spegneva 8 s dopo — e **l'attività
riattivava a metà conversazione**.

### A.2 Correzione

```python
silenzio = time.monotonic() - self._ultimo_messaggio
if self.cognizione.chat_attiva or silenzio < ATTESA_RIPRESA_S:
    LOGGER.info("ripresa rimandata: silenzio di %.0f s (servono %.0f)", …)
    return                                  # RESTA SOSPESO
self._libera_sospensione()
```

- **Stessa soglia dell'attivazione** (60 s) sia per aprire che per confermare:
  il verdetto deve trovare **60 secondi consecutivi** dall'ultimo messaggio.
- **Nessuna nuova valutazione prima dei 60 s**: il gate c'è già in
  `_valuta_ripresa_autonoma()` (`time.monotonic() - _ultimo_messaggio <
  ATTESA_RIPRESA_S → return`) — verificato che è invariato, quindi **nessun
  ciclo a vuoto**, solo una nuova richiesta quando la soglia è di nuovo
  raggiunta.
- **`abbandona` resta IMMEDIATO** (C-4): il ramo non è stato toccato, si
  applica anche con silenzio corto.

### A.3 Test Parte A ✅ (26)

- **A1** — la valutazione parte a 61 s, poi **Emi scrive durante la
  valutazione** (`chat_attiva` già spenta, silenzio ≈ 0) → `_sospeso` **RESTA
  True**, latch intatto, `_ripresa_in_corso` azzerato, nessun annullamento,
  pianificatore rilasciato
- **A2** — subito dopo: **nessun secondo giro** · a **59 s**: ancora nessun ·
  a **61 s**: secondo giro, e questa volta la sospensione si scioglie
- **A3** — `chat_attiva` ancora vera al verdetto con **120 s** di silenzio →
  resta sospeso (ramo OR)
- **A4** — `abbandona` con **5 s** di silenzio → **annullato subito**, `ANNULLATO`
- **A5** — default `riprendi` invariato su `None` ed esito invalido
- **A6** — invarianze: soglia nel verdetto, `chat_attiva` ancora presente,
  gate di attivazione intatto, gate/saluto/resoconti/H24, `py_compile` 24 file

*Nota sui test:* i primi 8 tentativi sono falliti perché provavo il verdetto con
silenzio < 60 s — **ma a 61 s non ci arriva nemmeno** (è il gate giusto). Ho
riscritto lo scenario sul caso reale: *Emi scrive **durante** la valutazione*.

---

# PARTE B — Passo 4: nessuna attività autonoma durante la conversazione

### B.1 Analisi dei percorsi (prima di toccare nulla)

| percorso | che cosa fa | rischio reale |
|---|---|---|
| `Controllore._iniziativa_autonoma()` → `CicloPonte.richiedi_iniziativa()` | iniziativa H24 | **corsa**: il `tick` controlla `chat_attiva` *prima*, poi 300 s, poi il thread — un messaggio in mezzo apre la porta |
| `CicloPonte._iniziativa()` → `plan_action` → `start_generated` | stesso flusso, ma dopo **decine di secondi** di pianificazione | **corsa lunga**: il messaggio arriva *duranter* `plan_action` |
| `CicloPonte._pianifica_rumore()` → `plan_action` → `start_generated` | rumore → ricongiungimento | **corsa**: lo stimolo viene preso quando le stanze sono diverse, ma alla risposta del pianificatore possono essere **tornate uguali** |
| `CicloPonte._valuta()` → `_applica_esito()` | messaggi di Emi dal ponte, `requester="emi"` | **nessuno** — è il percorso di Emi, fuori da R-P5 |

**Sul sistema dei rumori la conclusione è diversa da quanto mi aspettassi, e la
scrivo perché sia controllabile:**

1. `percezione_sonora()` torna stringa **solo se `stato == DIVERSE`**
   (`isola_posizioni.py:223`). Quindi **durante una conversazione nella stessa
   stanza il rumore non può partire: è strutturalmente inerte.**
2. Mettere `emi_attivo()` sul rumore lo **ritarderebbe di fino a 60 s** nel caso
   in cui i due si separino subito dopo un messaggio — e quello è esattamente
   il **ricongiungimento**, che il vincolo vieta di modificare.
3. **Il buco vero** non è «quando partire» ma «se partire ancora»: lo stimolo
   può essere diventato obsoleto fra l'invio e la risposta del pianificatore.

**Intervento scelto: rivalidare lo stimolo, non temporizzarlo.** Prima di
`start_generated` si richiama `percezione_sonora()`: se le posizioni sono tornate
uguali il rumore non c'è più e non si parte. **Nessuna soglia, nessun ritardo,
ricongiungimento invariato.**

### B.2 Cosa è cambiato

**`isola_controllore.py` — `0.6.0 → 0.6.1`**

| dove | cosa |
|---|---|
| `_applica_esito_ripresa()` | Parte A (soglia 60 s nel verdetto) |
| **nuova** `emi_attivo()` | **punto unico**: `chat_attiva` **oppure** silenzio < `ATTESA_RIPRESA_S` (60 s, **non** 8 s) |

**`isola_customtkinter.pyw` — `1.3.1 → 1.3.2`**

| dove | cosa |
|---|---|
| **nuova** `CicloPonte._emi_attivo()` | delega a `Controllore.emi_attivo()` — **la soglia sta in un solo posto**; fallback sul segnale locale senza Controllore, e in dubbio nessun blocco |
| `richiedi_iniziativa()` | rifiuta se `emi_attivo()` — è la **porta unica** delle iniziative (docstring: «Unica porta dell'iniziativa autonoma»), quindi il controllo non è duplicato altrove |
| `_iniziativa()` | **secondo controllo dopo `plan_action`**, prima di `start_generated`, con `finally` che libera i flag |
| `_pianifica_rumore()` | **rivalidazione dello stimolo** prima di `start_generated` |

**In condizioni normali non cambia nulla:** `_iniziativa_autonoma()` esige già
`INIZIATIVA_RIPOSO_S = 300 s` di silenzio, che implica `emi_attivo() == False`.
I due guard chiudono **solo** le corse.

### B.3 Test Passo 4 ✅ (22)

- **P4.1 `emi_attivo()` (5)** — `chat_attiva` vera → attivo · **10 s → attivo
  (60 s, non 8 s)** · 59 s → attivo · 61 s → non attivo · costante 60 s
- **P4.2 porta unica (4)** — Emi attivo → `richiedi_iniziativa` **rifiuta**
  senza thread né flag · non attivo → la richiesta parte col thread
- **P4.3 corsa lunga (3)** — `plan_action` fa diventare Emi attivo →
  **nessun `start_generated`**, flag rilasciati dal `finally`
- **P4.4 rumore (2)** — stimolo ancora presente → **avvio consentito
  (ricongiungimento intatto)** · stimolo sparito → **nessun avvio**
- **P4.5 R-P5 (3)** — `_emi_attivo()` usato in **esattamente 2 punti**
  (iniziative + rumore) · percorso Emi (`_valuta`/`_applica_esito`) **senza** il
  guard · `requester="emi"` invariato
- **P4.6 invarianze (5)** — versioni `0.6.1`/`1.3.2` · `emi_attivo` dichiarato ·
  **nessun `emi_attivo` in `_percezione_e_movimento`** (conferma che il
  ricongiungimento non è temporizzato) · gate/saluto/resoconti/H24/Fase 1 ·
  `py_compile` 24 file

### B.4 Regressione ✅ (45) — passi 1, 2, 2b, 3

- **Passo 1 (13)** — sanitize, prompt proprio, argomenti, budget/lock, `None`
  sui tre modi di fallire, divieto ID/dialoghi, metodi precedenti, banner
- **Passo 2 (9)** — sospeso al messaggio, `_sospeso_da` invariato, R-P5,
  terminato, 5 tick fermi, stato intatto, decisioni progressive libere,
  **compensazione 60 s**, episodio di Emi completa e parla
- **Passo 2b (4)** — invio bloccato col lock → poi prosegue, lock in 3 punti,
  **500 tick dopo l'arrivo con nessun begin**
- **Passo 3 (14)** — gate 60 s, prenotazione/rilascio, `finally`, `riprendi`,
  `abbandona`, `None`, invalido, eccezione, pianificatore assente, R-P5,
  nessun secondo thread
- **Invarianze (5)** — versioni `0.11.4` / `0.6.1` / `1.3.2`, funzioni intatte,
  `py_compile`

**Totale: 45 + 26 + 22 = 93/93.** `tsc` ✅ · `npm run build` ✅ (1.746 kB) ·
27 sorgenti.

### B.5 Limiti residui

1. **Residuo della Parte A (concorrenza)** — un passo già dentro
   `complete_current_step()` si concligue: non interrompibile senza toccare il
   motore.
2. **`ATTESA_RIPRESA_S = 60 s`** resta un valore iniziale, non misurato.
3. **Rumore:** la rivalidazione copre il caso «tornati insieme». Il caso
   «ancora separati ma Emi ha scritto 10 s fa» **non** viene bloccato: è il
   ricongiungimento, e va così. Se un giorno volete bloccarlo anche lì, basta
   una riga (`self._emi_attivo()` in `_pianifica_rumore`) — **ma cambia il
   comportamento del ricongiungimento**, quindi lo decido solo con voi.
4. **Passo 5 non toccato** — `contesto_assenza` non esiste: Isola non racconta
   ancora ciò che ha fatto durante l'assenza.

### B.6 File modificati in questo giro

| file | versione |
|---|---|
| `isola_controllore.py` | `0.6.0 → 0.6.1` |
| `isola_customtkinter.pyw` | `1.3.1 → 1.3.2` |

**Non toccati:** `isola_pianificatore.py`, motore azioni, `isola_posizioni.py`,
UI Qt, prompt esterni, Fase 1, Fase 3, memoria, resoconti, TAB Azioni,
`isola_conversazione.py`.

### B.7 In attesa

**Passo 5 — contesto dell'assenza**: `contesto_assenza()` + `da_ts` in
`Memoria.messaggi()` + il blocco in `system_prompt()`, perché Isola possa
raccontare spontaneamente (e solo se lo ritiene) ciò che ha fatto mentre Emi
era assente.

**Mi fermo qui.** In attesa della vostra verifica per il passo 5.


---

# PARTE V — H24 Fase 2, passo 5: contesto dell'assenza (16-12-2026)

**Data:** 16-12-2026 · **Correzione applicata · `isola_controllore.py 0.6.1 → 0.6.2`**
**Regressione completa: 64/64** (passi 1, 2, 2b, 3, 4 + race)
`tsc` ✅ · `build` ✅ · **Fermo qui: passo 5 non iniziato.**

> **Archivio.** Risposte precedenti in `docs/VERIFICA_archivio.md`, invariate.

---

### 1. La race: confermata

Avevate ragione. Il controllo stava **fuori** dal lock:

```
thread "isola-ripresa"                     thread invio
─────────────────────                      ────────────
rileva 60 s di silenzio ✓
                                           segnala_attivita_chat()
                                             _ultimo_messaggio = ora
                                             _messaggio_arrivato = ora   ← latch
                                             _sospendi_se_autonomo() → ASPETTA il lock
_libera_sospensione() → PRENDE il lock
  azzera il latch
  _sospeso = False        ← RIATTIVA
                                           …entra, ma è troppo tardi
```

L'episodio ripartiva **nonostante il nuovo messaggio**, e il latch veniva
cancellato.

### 2. Correzione — controllo e rilascio nella stessa sezione critica

`_libera_sospensione()` accetta ora `verifica_messaggio: bool = False`:

```python
with self._mx_avanzamento:
    if verifica_messaggio and (
            self.cognizione.chat_attiva
            or time.monotonic() - self._ultimo_messaggio < ATTESA_RIPRESA_S):
        LOGGER.info("ripresa rimandata: e' arrivato un messaggio di Emi …")
        return                      # ESCA senza toccare nessun campo
    … compensa la scadenza …
    self._messaggio_arrivato = 0.0
    self._sospeso = False
```

- **Atomicità:** il controllo dei 60 s e la liberazione stanno **entrambi**
  dentro `_mx_avanzamento`. Se il messaggio è arrivato, si esce **prima** di
  toccare qualsiasi campo → **resta sospeso, latch intatto**.
- **Perché il controllo vede il messaggio:** `segnala_attivita_chat()`
  aggiorna `chat_attiva` e `_ultimo_messaggio` **prima** di prendere
  `_mx_avanzamento` (il latch è ancora più in anticipo, è lock-free). Chi entra
  nel lock dopo vede tutto.
- **Nessun lock nuovo, nessun ordine nuovo:** solo `_mx_avanzamento`, già usato
  in altri due punti — **sempre 3 occorrenze**, verificato.

**Dove si usa `verifica_messaggio=True`:**
- percorso **`riprendi`** di `_applica_esito_ripresa()` (il controllo esterno è
  stato **rimosso**: un solo arbitro, dentro il lock)
- ramo **«pianificatore assente»** di `_valuta_ripresa_autonoma()` (stesso
  percorso `riprendi`)

**Dove NO, e resta immediato:**
- **`abbandona`** → `_libera_sospensione()` senza verifica: **invariato, C-4**
  (annullato anche con un messaggio appena arrivato)
- i rami degenerati (nessun episodio, `requester != "isola"`, episodio
  terminato): non c'è nulla da tenere sospeso.

### 3. Test — la interleaving esatta, deterministica

**R1 (la race ricostruita):** lock preso dal test → thread che chiama
`_libera_sospensione(verifica_messaggio=True)` **resta in attesa** (evento non
alzato, thread vivo) → **nel frattempo arriva il messaggio** (`chat_attiva`,
 `_ultimo_messaggio`, latch) → rilascio del lock → esito:

- **episodio RESTA SOSPESO** ✅
- **LATCH NON CANCELLATO** ✅
- `_sospeso_da` invariato (la durata della sospensione non si perde) ✅
- thread termina senza errore ✅

**Controlli:**
- **R2** senza nuovo messaggio → liberato, latch a 0, scadenza compensata (30 s
  restanti sul passo) ✅
- **R3** nessun blocco permanente: rifiutato a 0 s → rifiutato a 10 s →
  **liberato a 61 s** ✅
- **R4** `abbandona` **subito**, anche col messaggio appena arrivato →
  `ANNULLATO`, sospensione sciolta ✅
- **R5** il percorso `riprendi` passa davvero dal controllo atomico: con
  messaggio fresco resta sospeso, con 61 s si libera ✅
- **R6** invarianze: `0.6.2` · guard dentro il lock · **3 lock** ·
  `verifica_messaggio=True` in **esattamente 2** chiamate e **0** nella branca
  `abbandona` · gate/saluto/resoconti/H24/Fase 1 · `py_compile` 24 file ✅

**Totale suite race: 27/27.**

### 4. Regressione completa ✅ — 64/64

| blocco | test |
|---|---|
| **Passo 1** (13) | sanitize · ritorno · prompt proprio · argomenti · budget/lock · `None` sui tre modi di fallire · divieto ID/dialoghi · metodi precedenti |
| **Passi 2/2b** (13) | sospeso al messaggio · `_sospeso_da` invariato · R-P5 · terminato · 5 tick fermi · decisioni progressive libere · **compensazione 60 s** · episodio di Emi completa e parla · invio bloccato sul lock · lock in 3 punti · **500 tick dopo l'arrivo senza `begin`** |
| **Passo 3** (14) | gate 60 s · prenotazione/rilascio · `finally` · `riprendi` · `abbandona` · `None` · invalido · eccezione · pianificatore assente · R-P5 |
| **Passo 4** (13) | `emi_attivo` (4) · porta unica (2) · corsa lunga + `finally` (2) · rumore con stimolo presente/assente (2) · `_emi_attivo` in 2 punti · percorso Emi senza guard · nessun `emi_attivo` in `_percezione_e_movimento` |
| **Race** (7) | R1–R3 |
| **Invarianze** (4) | versioni `0.11.4`/`0.6.2`/`1.3.2` · `verifica_messaggio` in 2 punti · funzioni intatte · latch + 3 lock · `py_compile` |

**`tsc --noEmit` ✅ · `npm run build` ✅ (1.749 kB) · 27 sorgenti.**

*Note sui test:* tre tentativi sono falliti per **bug dei test**, non del codice —
e li elenco perché si possano controllare:
(1) l'evento di fine era posizionato **prima** della chiamata, non dopo;
(2) provavo il rifiuto con silenzio vecchio invece che con un messaggio
appena arrivato;
(3) il fake `Azioni` aveva `status="IN_CORSO"` di default, quindi
`_episodio_attivo()` rifiutava la richiesta di iniziativa — **comportamento
corretto del codice**, caso sbagliato nel test.

### 5. Cosa NON è cambiato

- **`abbandona` immediato** (C-4) — non toccato, testato in R4.
- **Motore delle azioni** — nessuna riga.
- **Ricongiungimento** — nessuna modifica (il rumore resta senza soglia).
- **R-P5** — episodi `requester="emi"` fuori da tutto.
- **Fase 1, Fase 3, memoria, resoconti, TAB Azioni, UI Qt, prompt esterni** —
  intatti (testati nelle invarianze).

### 6. Limiti residui

1. **Residuo già documentato (Parte A precedente):** un passo **già dentro**
   `complete_current_step()` quando il messaggio arriva viene concluso — non
   interrompibile senza toccare il motore. La finestra della race qui trattata
   era un'altra (fra controllo e rilascio) ed è **chiusa**.
2. **Finestra residua, dimensionata:** se il thread di invio non ha *ancora*
   cominciato `segnala_attivita_chat()` quando il rilascio avviene, il rilascio è
   legittimo e l'invio **risospende subito** (il lock è lo stesso). Resta solo la
   possibilità che un singolo passo si inserisca fra le due acquisizioni — la
   stessa classe del residuo 1, e **auto-guariente** perché la sospensione
   segue comunque.
3. **`ATTESA_RIPRESA_S = 60 s`** resta un valore iniziale, non misurato.

### 7. In attesa

**Passo 5 — contesto dell'assenza**: `contesto_assenza()` + `da_ts` in
`Memoria.messaggi()` + il blocco in `system_prompt()`, perché Isola possa
raccontare — **se lo ritiene** — ciò che ha fatto durante l'assenza di Emi.

**Mi fermo qui.** In attesa della vostra verifica.


---

# PARTE W — Passo 5: correzioni A e B (16-12-2026)

**Data:** 16-12-2026 · **Passo 5 di 5 — COMPLETATO · Fase 2 chiusa**
**Test: 111/111** (47 passo 5 · 64 regressione passi 1/2/2b/3/4)
`tsc` ✅ · `build` ✅ · **Fermo qui: nessuna Fase 3 iniziata.**

> **Archivio.** Risposte precedenti in `docs/VERIFICA_archivio.md`, invariate.

---

### 1. Il flusso, prima di toccare

```
FinestraQt → invia_in_thread → gate → _inoltra(testo)
  ★ ORA: cattura la FINESTRA dell'assenza
      _finestra_assenza = (_ultimo_messaggio_orologio, _ultimo_messaggio)
  → segnala_attivita_chat()          ← aggiorna orologio e monotonic
  → … gate, interrupt, episodio, pianificatore …
  → _chat(testo)
      → contesto_assenza(*_finestra_assenza)      [solo se nessun contesto_decisione]
      → conversazione.rispondi(testo, contesto_assenza=…)
          → system_prompt(contesto_assenza=…)     ← il blocco entra qui
          → GEMMA GENERA                          ← Isola decide se raccontare
```

**Punto architetturale scelto:** `Controllore.contesto_assenza()` (costruisce il
blocco) → `Conversazione.system_prompt()` (lo riceve). Nessun nuovo modulo, nessun
nuovo motore: si legge la memoria che c'è già.

### 2. Cosa è stato modificato

| file | versione | cosa |
|---|---|---|
| `isola_memoria.py` | `0.2.1 → 0.2.2` | parametro facoltativo **`da_ts`** → clausola `ts > ?` nella `WHERE` esistente. **Solo lettura.** |
| `isola_conversazione.py` | `0.4.9 → 0.5.0` | `rispondi(..., contesto_assenza="")` e `system_prompt(contesto_assenza="")`; il blocco entra dopo il registro delle azioni |
| `isola_controllore.py` | `0.6.2 → 0.7.0` | `_ultimo_messaggio_orologio` · `_finestra_assenza` · **nuova** `contesto_assenza()` · **nuove** `_voce_assenza()`, `_attivita_autonoma_in_corso()`, `_clip_testo()` · `_inoltra` cattura la finestra · `_chat` la passa |

**Non toccati:** motore azioni · sospensione/riprresa (passi 1–2b–3) · soglia
60 s · iniziative H24 · ricongiungimento · UI PySide6/Qt · prompt in `prompts/` ·
`webui.db` · `systemprompt_Isola.txt` · `isola_pensiero.pyw` · `storia()` (**R-D1**) ·
qualsiasi filtro `origine="azione"` sulla cronologia generale.

### 3. La finestra — orologio di parete vs monotonic

Il vincolo «non confondere `time.monotonic()` con i timestamp assoluti» è
gestito tenendo **due campi separati e con un uso ciascuno**:

- `_ultimo_messaggio` (monotonic) → serve solo a `ATTESA_RIPRESA_S`;
- `_ultimo_messaggio_orologio` (`%Y-%m-%d %H:%M:%S`) → è quello che va in
  `Memoria.messaggi(da_ts=…)`, perché **è lo stesso formato di `ts`** usato da
  `_registra_turno` e da `_salva_resoconto` → il confronto stringa è ordinabile.

La finestra viene catturata in `_inoltra` **prima** di `segnala_attivita_chat()`:
se si leggesse dopo, partirebbe da *questo* messaggio e non da quello precedente.

### 4. Il blocco — cosa contiene e cosa no

```
[Cosa hai fatto mentre Emi non scriveva — CONTESTO INTERNO, non un messaggio]
Intervallo: da <ultimo msg> a <adesso>.
Questo è ciò che il motore registra: avanzamento di un'attività narrativa,
NON un riscontro fisico. Non è un avvenimento accertato.
- «Preparare una tazza di te»: completata.
- «Tornare in soggiorno»: annullata, non portata a termine.
- «Esplorare la biblioteca»: ancora in corso.
Se è naturale puoi raccontargliene qualcosa con le tue parole, in prima persona e
brevemente — oppure no: non sei tenuto a raccontare tutto, né a raccontare qualcosa…
Non citare ID, stati tecnici, numeri di passo, log o rapporti, non inventare
dettagli che qui non compaiono e non ripetere questo testo così com'è.
```

Regole implementate:
- **Solo autonomo**: la riga `Origine:` deve dire *iniziativa autonoma*; le
  richieste di Emi e i `NON_AVVIATO` (che riguardano Emi) restano fuori.
- **Solo l'intervallo**: `origine="azione"` + `ts > da_ts` (max 40, con riga di
  troncamento onesta se ce n'erano di più).
- **Non si inventa**: se manca l'obiettivo, la voce **non viene prodotta**.
- **Completata / annullata / ancora in corso** distinte; un episodio terminato
  non viene duplicato (è già nel resoconto).
- **Non è un rapporto**: niente ID, niente `Passi`, niente numeri, niente stato
  tecnico — solo «obiettivo: esito».
- **Facoltativo**: il testo dice esplicitamente che può tacere.
- **Dal motore conversazionale**: il blocco va nel system prompt di
  `Conversazione`; il Pianificatore e il Controllore non scrivono in chat.

### 5. Test ✅ — 47 (passo 5)

**T1 `da_ts` su Memoria reale (6)** — senza `da_ts` → 4 righe (comportamento
precedente **invariato**) · con `da_ts` → solo quelle successive · con `origine`
combinato · struttura dei campi invariata · `ts` nel formato di 19 caratteri
**T2 estrazione voci (6)** — autonomo completato → `«…»: completata.` · annullato
→ **mai** «completata» · richiesta di Emi → **esclusa** · senza `Origine` →
**esclusa** · senza obiettivo → vuoto · **nessun ID / numero di passo / etichetta**
**T3 contesto (12)** — nessuna attività → vuoto · completata presente · passa
`da_ts` = finestra e `origine=azione` · dichiara «NON un riscontro fisico» ·
**non forza** («non sei tenuto… oppure no») · vieta ID/tecnica/ripetizione ·
completata e annullata distinte · nessun ID · **in corso → «ancora in corso»,
mai «completata»** · episodio di Emi in corso escluso · terminato contato una
sola volta · silenzio 10 s / 59 s → **vuoto** · 61 s → presente · finestra
assente → vuoto · 40 resoconti → riga di troncamento
**T4 integrazione (5)** — `_chat` passa il blocco a `rispondi` · generato da
`Conversazione` (pianificatore **non** chiamato) · con `contesto_decisione` il
blocco **non** entra · **la finestra catturata è quella precedente** · orologio
aggiornato dopo il turno
**T5 invarianze (10)** — versioni · **`storia()` intatta** · nessun filtro
`origine` nella cronologia generale · memoria: solo una clausola di lettura ·
nessuno schema toccato · motore/UI/prompt/`isola_pensiero` intatti · 60 s,
sospensione, `verifica_messaggio`, `emi_attivo`, H24 intatti · lock sempre 3 ·
`py_compile` 24 file

### 6. Regressione ✅ — 64 (passi 1, 2, 2b, 3, 4)

Passo 1 (13) · passi 2/2b (13) · passo 3 (14) · passo 4 (13) · race (7) ·
invarianze (4). **Totale 47 + 64 = 111/111.**

*Cinque fallimenti iniziali erano bug dei test, non del codice:* la memoria del
caso «nessuna attività» era piena invece che vuota; il conteggio delle voci di
troncamento era 41 invece di 40; l'attesa dell'episodio terminato non aveva il
suo resoconto; la finestra veniva letta dal campo di *output* invece che dai
campi di *input*; e una condizione di `storia()` aveva gli spazi diversi. Tutti
corretti e rieseguiti.

### 7. Limiti residui

1. **R-D1 resta in piedi (scelta vostra):** il resoconto **tecnico completo**
   continua a entrare in `storia()` come parole di Isola (etichetta `"Isola"`).
   Il nuovo blocco è un invio *aggiuntivo*, non lo sostituisce. Se un giorno
   volete togliere anche quello, è l'Opzione B che avevo scartato — tocca
   `judge_reply` e `_rivaluta_fase`.
2. **Soglia d'assenza = 60 s** (`ATTESA_RIPRESA_S`): assenze più brevi non
   producono contesto, per disegno. Anche questo è tarabile.
3. **`limite=40`**: oltre, una riga di troncamento onesta. Non fa un conteggio
   esatto (servirebbe una `COUNT`), quindi dice «altre attività».
4. **`da_ts` confronta stringhe**: corretto per il formato attuale
   (`%Y-%m-%d %H:%M:%S`, usato da tutti gli scrittori), ma una riga storica con
   un formato diverso escluderebbe silenziosamente. Nessuna di queste righe è
   stata verificata su `isola.db` reale.
5. **`_finestra_assenza` è uno stato per turno** sul Controllore: viene riscritta a
   ogni `_inoltra`. Verificato che **tutte** le chiamate a `_chat` stanno dentro
   `_inoltra` — se un giorno ne venisse aggiunta una fuori, userebbe l'ultima
   finestra.
6. **Da provare su PC:** la formulazione che Gemma produrrà davvero, e che non
   trasformi il blocco in un elenco meccanico nonostante l'istruzione.

### 8. File modificati in questo giro

`isola_memoria.py` (0.2.2) · `isola_conversazione.py` (0.5.0) ·
`isola_controllore.py` (0.7.0). **27 sorgenti, nessun altro file toccato.**

**Fase 2 esaurita (passi 1–5).** In attesa di istruzioni: non inizio la Fase 3
né alcuna altra modifica.


---

# PARTE X — H24 Fase 3, passo 6: spunto cognitivo (16-12-2026)

**Data:** 16-12-2026 · **Correzioni applicate · `isola_controllore.py 0.7.0 → 0.7.1`**
**Test: 133/133** (69 passo 5 + A + B · 64 regressione passi 1/2/2b/3/4)
`tsc` ✅ · `build` ✅ · **Fermo qui.**

> **Archivio.** Risposte precedenti in `docs/VERIFICA_archivio.md`, invariate.

---

### A. Filtro temporale delle attività ancora in corso

**Prima:** `_attivita_autonoma_in_corso()` guardava solo `requester == "isola"`,
stato non terminato e obiettivo presente — quindi poteva includere un'attività
**iniziata prima dell'assenza** di Emi.

**Ora** (`_attivita_autonoma_in_corso(dal_orologio)`):

```python
inizio_assenza = _epoch_da_locale(dal_orologio)   # finestra locale -> epoch
if inizio_assenza is None:        return ""        # finestra illeggibile
…
creato = _epoch_da_iso(episodio.get("created_at"))  # ISO UTC -> epoch
if creato is None:                return ""        # mancante / illeggibile
if creato < inizio_assenza:       return ""        # iniziata PRIMA dell'assenza
```

**Conversione dei timestamp.** Due helper, nessun confronto fra stringhe diverse:

| helper | cosa fa |
|---|---|
| `_epoch_da_iso()` | `created_at` (ISO, `utc_now()` di `isola_azioni.py`) → epoch. Accetta `+00:00`, `Z` e forma *naive* (assunta UTC, come la scrive il motore) |
| `_epoch_da_locale()` | `"%Y-%m-%d %H:%M:%S"` (locale, come `time.strftime`) → epoch. `strptime` restituisce un datetime **naive** e `.timestamp()` lo interpreta come **ora locale** — che è esattamente il formato con cui è stato scritto |

Entrambi finiscono su **epoch**, che non dipende dal fuso: **mai una stringa
UTC confrontata con un orario locale**. `datetime` è stato aggiunto agli import
del Controllore (non c'era).

**Se `created_at` manca o non è interpretabile → l'attività non viene inclusa.**
Meglio un silenzio che un'affermazione non verificata.

### B. Etichetta rigorosa delle iniziative autonome

**Prima** (`_salva_resoconto`, riga 1439):

```python
autonomo = str(episodio.get("requester") or "emi") != "emi"   # troppo permissivo
```

**Ora:** tre casi distinti, non due.

```python
richiedente = str(episodio.get("requester") or "").strip().lower()
autonomo   = richiedente == "isola"          # solo questo entra nel contesto
…
"Origine: iniziativa autonoma di Isola"   se richiedente == "isola"
"Origine: richiesta di Emi"               se richiedente == "emi"
"Origine: richiedente non specificato"    in ogni altro caso
```

Anche la ricerca della «Richiesta di Emi» in cronologia è diventata rigorosa:
prima partiva per `not autonomo` (cioè per *qualsiasi* requester non-emi), ora
solo per `richiedente == "emi"`.

#### Compatibilità verificata

- **Percorsi di avvio:** ho ispezionato **tutte** le chiamate a
  `start_generated` / `start_staged` nei 27 file. I soli valori reali sono
  **`"isola"`** (rumore → `_pianifica_rumore`, iniziativa H24 → `_iniziativa`) e
  **`"emi"`** (`_applica_esito` con `origine="emi"`, `_inoltra` con
  `requester="emi"`). Nessun altro valore esiste nel runtime.
- **Resoconti già registrati:** **non vengono riscritti** (nessuna modifica ai
  dati). Resta valida l'etichetta con cui sono stati salvati. Poiché i percorsi
  reali passavano solo `"isola"`/`"emi"`, i resoconti vecchi con
  «iniziativa autonoma di Isola» sono davvero autonomi.
- **Percorso da percezione:** il rumore passa da `_pianifica_rumore` con
  `requester="isola"` esplicito → continua a essere etichettato correttamente e
  a entrare nel contesto.
- **`_voce_assenza`** legge l'etichetta testuale: con B i nuovi resoconti con
  richiedente sconosciuto portano «richiedente non specificato» e vengono
  **esclusi** dal contesto.

### Test ✅ — 69 (passo 5 + A + B)

**A — filtro temporale (15):** iniziata **durante** l'assenza → inclusa ·
**prima** → esclusa · `requester "emi"` → esclusa · `requester` `rumore`/`noise`/
`""`/`None`/`OWUI` → **esclusi** · `created_at` **mancante** → esclusa ·
`created_at` **non interpretabile** (4 forme) → esclusa · terminato → esclusa ·
senza obiettivo → esclusa · finestra vuota → esclusa · finestra illeggibile →
esclusa · **`Z`/`+00:00`/naive danno lo stesso epoch** · **`12:00+02:00` ==
`10:00 UTC`** · stessa istanza fra finestra locale e `created_at` UTC → inclusa ·
finestra futura → esclusa · `_epoch_da_locale` interpreta come ora locale

**B — etichetta (7):** `isola` → iniziativa autonoma · `emi` → richiesta di Emi ·
`rumore` → **non** è un'iniziativa autonoma · `None` → idem · entrambi etichettati
«richiedente non specificato» · `_voce_assenza` esclude i non-autonomi e include
quelli di Isola

**Passo 5 precedente (47):** `da_ts` su Memoria reale (6) · estrazione voci (6) ·
contesto (12) · integrazione (5) · invarianze (10) — invariati

**Invarianze (9):** versione `0.7.1` · motore azioni intatto (`utc_now` identico) ·
sospensione/riprresa 60 s intatte · **`storia()` e cronologia intatte** ·
gate/saluto/resoconti/lock/H24 intatti · lock sempre 3 · `datetime` importato ·
UI Qt e prompt intatti · `py_compile` 24 file

### Regressione ✅ — 64 (passi 1, 2, 2b, 3, 4)

**Totale 69 + 64 = 133/133.**

### Test diventati permanenti

Gli script erano finiti in `/tmp` e venivano ripuliti a ogni turno. Ora sono nel
progetto, ripetibili a ogni modifica:

| file | contenuto |
|---|---|
| `tools/test_h24.py` | regressione passi 1, 2, 2b, 3, 4 (**64**) |
| `tools/test_p5.py` | passo 5 + correzioni A e B (**69**) |

```
python3 tools/test_h24.py     # 64 OK
python3 tools/test_p5.py      # 69 OK
```

Nessuna dipendenza esterna: le parti grafiche sono stubate, non serve LM Studio.
Non entrano nel bundle (Vite parte da `src/`).

*Sei fallimenti iniziali erano bug dei test, non del codice:* un fixture senza
`created_at` (che la correzione A **giustamente** escludeva) · un `utc_ora()` che
non applicava l'offset · un confronto `12:00+02:00` contro `12:00 UTC` invece che
contro `10:00 UTC` · un'asserzione che cercava l'obiettivo sbagliato · un caso
che controllava il resoconto invece che l'episodio · `_mostra_risposta` mancante
nel fake.

### Versioni e file modificati

| file | versione |
|---|---|
| `isola_controllore.py` | `0.7.0 → 0.7.1` |
| `tools/test_h24.py` | **nuovo** |
| `tools/test_p5.py` | **nuovo** |

**Invariati:** `isola_azioni.py` (motore) · `isola_conversazione.py` (0.5.0) ·
`isola_memoria.py` (0.2.2) · `isola_pianificatore.py` (0.11.4) ·
`isola_customtkinter.pyw` (1.3.2) · UI Qt · prompt esterni · cronologia e `storia()` ·
sospensione/riprresa H24 · ricongiungimento · **nessun dato in SQLite toccato**.

### Limiti residui

1. **`limite=40`** e la riga di troncamento onesta restano (dal passo 5).
2. **Soglia d'assenza = 60 s** invariata.
3. **R-D1** resta in piedi: il resoconto tecnico completo entra ancora in `storia()`.
4. **`created_at` con orologio di sistema stravolto** (orologio indietro) farebbe
   escludere un'attività appena iniziata: nessun controllo di coerenza fra
   `created_at` e l'orologio di parete — sarebbe un altro ordine di grandezza.
5. **Da provare su PC:** un'attività autonoma avviata durante l'assenza e ancora
   in corso al ritorno di Emi, per vedere il blocco con la voce «ancora in corso».

**Fermo qui.** Non inizio altre fasi né altre modifiche.


---

# PARTE Y — Passo 6: correzioni mirate (16-12-2026)

**Data:** 16-12-2026 · **Passo 6 di 6 — COMPLETATO**
**Test: 170/170** (37 passo 6 · 64 regressione passi 1–4 · 69 passo 5 + A + B)
`tsc` ✅ · `build` ✅ · **Nessun test manuale su Windows eseguito.**

> **Archivio.** Risposte precedenti in `docs/VERIFICA_archivio.md`, invariate.
> Anche `isola/ANALISI_riutilizzo_cervello.txt` è stato aggiornato con le
> modifiche effettivamente realizzate.

---

### 1. File modificati e versioni

| file | versione | cosa |
|---|---|---|
| `isola_cognitive_engine.py` | `0.6.3 → 0.7.0` | **+** `_riga_attivita()` · **+** `contesto_iniziativa_autonoma()` |
| `isola_customtkinter.pyw` | `1.3.2 → 1.3.3` | **~** `CicloPonte._iniziativa()`: spunto cognitivo con fallback |
| `isola/ANALISI_riutilizzo_cervello.txt` | — | sezione «H24 Fase 3 — Passo 6» con le modifiche reali |
| `tools/test_p6.py` | **nuovo** | i 37 test del passo 6 |

**Non toccati:** `isola_pianificatore.py`, `isola_controllore.py`,
`isola_azioni.py`, `isola_conversazione.py`, `isola_memoria.py`,
`isola_posizioni.py`, UI PySide6/Qt, prompt esterni.

### 2. Funzioni aggiunte o modificate

| funzione | stato | cosa |
|---|---|---|
| `IsolaCognitiveEngine.contesto_iniziativa_autonoma(max_caratteri=560)` | **nuova** | raccoglie gli spunti, li seleziona, ritorna il blocco (o `""`) |
| `IsolaCognitiveEngine._riga_attivita(testo)` | **nuova** | obiettivo + esito di un resoconto, in una riga |
| `CicloPonte._iniziativa()` | **modificata** | recupera lo spunto e lo passa a `plan_action`; se vuoto, il messaggio di prima |

### 3. Flusso effettivo delle fonti verso il Pianificatore

```
CicloPonte._iniziativa()                       (thread isola-pianificatore)
  ├─ leggi_presenza(...).isola                  → posizione di Isola (invariata)
  ├─ Cognizione.contesto_iniziativa_autonoma()
  │     │  random.Random()  ← INDIPENDENTE, il RNG globale non tocca nulla
  │     ├─ TRACCIA   isola_intuizioni.jsonl (status != ARCHIVED)
  │     │            isola_stato_interiore.txt
  │     ├─ MEMORIA   self.memoria.messaggi(origine="azione")   ← isola.db, sola lettura
  │     │            self.memoria.messaggi(limite=2)            ← ricordi recenti
  │     ├─ VISIONE   get_memoryvision_context()                ← riusata, pura
  │     ├─ AZIONE    isola_actions.jsonl (ultimo)
  │     ├─ TEMA      isola_thoughts.jsonl (temi recenti)
  │     ├─ WEB       isola_web_searches.jsonl (ultimi snippet)
  │     │            isola_webui.ricordi_webui()  ← webui.db, mode=ro, import lazy
  │     ├─ CHAT      get_recent_discussion()                   ← riusata, pura
  │     └─ STABILI   _stato_corporeo()  → [Dove sono]
  │                  load_dna()         → [Chi sono]   (se disponibile)
  │     ↓  priorità 0/1/2 + rumore indipendente → fino a 3 fonti
  │     ↓  totale ≤ 560 caratteri
  └─ IsolaPlanner.plan_action(spunto, origine="iniziativa", posizione=pos)
        └─ prompt: "INIZIATIVA AUTONOMA DI ISOLA…" + ora + fascia
                   + posizione + "Spunto di Isola:\n{spunto}"   (limite 600)
             └─ GEMMA decide: un'attività, quale, oppure "azione": false
```

**Un solo motore decisionale**, lo stesso di sempre: orario, fascia, posizione
e spunti cognitivi entrano nello stesso `plan_action`.

### 4. Isolamento dal ciclo dei Pensieri — verificato

| vincolo | verifica |
|---|---|
| nessun `update_focus()` | `focus_path`, `focus_cycles`, `source_cooldown`, `_source_last_used`, `_keyword_cache`, `last_focus_label` **identici** prima e dopo |
| nessun `get_internal_memory_context()` | `latest_thought`, `latest_thought_emotion` **invariati** |
| nessuna scrittura negli archivi | **mtime + contenuto** identici su tutti gli `.jsonl` e sui `.txt`; nessun file `.tmp` |
| nessun consumo del RNG globale | `random.getstate()` **identico** dopo 3 recuperi consecutivi |

Nessuna di queste garanzie dipende dalla buona volontà del lettore: le letture
riusate sono state scelte perché **pure**, e dove non lo erano (temi, azioni,
ricerche) sono stati fatti adattamenti isolati che riusano gli **stessi** percorsi
di recupero con scelta deterministica.

### 5. Test eseguiti — 170/170 ✅

**`tools/test_p6.py` — 37 OK**
recupero dalle fonti (contesto non vuoto, ≤600 caratteri, ≥2 fonti, `[Dove
sono]`, DNA quando `load_dna` c'è e **assente quando non c'è — nessuna
invenzione**, 7 etichette diverse in 30 prove) · intuizioni/desideri aperti e
traccia da `isola_stato_interiore.txt` (l'ARCHIVIATA non compare) · `isola.db`
interpellato con `origine="azione"` e `recenti` · stato del ciclo pensieri
invariato · `random.getstate()` identico · nessuna scrittura · trasmissione al
Pianificatore (`origine="iniziativa"`, posizione `giardino d'inverno`, spunto
nel messaggio, nessun avvio quando il Pianificatore dice no, flag rilasciati) ·
`"azione": false` nel prompt · un solo `plan_action` · invarianze · `py_compile` 24 file

**`tools/test_h24.py` — 64 OK** (regressione passi 1, 2, 2b, 3, 4)
**`tools/test_p5.py` — 69 OK** (passo 5 + correzioni A e B)

**`tsc --noEmit` ✅ · `npm run build` ✅ (1.773 kB) · 27 sorgenti.**

### 6. Fonti non ancora integrate (o integrate solo in parte)

| fonte | stato | motivazione |
|---|---|---|
| **Chat — cartella `discussione/`** | **parziale** | `get_recent_discussion()` legge `uploads/discussione/*`: è la cartella della vecchia chat OWUI, che nel runtime Qt **potrebbe non esserci**. In quel caso la fonte restituisce `""` e non si inventa nulla. La chat recente è comunque coperta da `isola.db` («Ricordo recente»). |
| **`isola_conversazione_ctk.txt`** | **non usata come fonte** | è la stessa cronologia di `isola.db` (proiezione): leggerla **duplicherebbe** i ricordi già presi dalla memoria. Preferito non duplicare. |
| **`isola_desideri_sintesi.json`** | **non usata** | è lo stato della *sintesi* dei desideri nel Controllore (`carica_sintesi`), non una fonte primaria: usarla introdurrebbe una dipendenza dal Controllore dentro il Motore Cognitivo. |
| **`isola_pensiero.log`** | **non usata** | log diagnostico, non una fonte cognitiva. |
| **`webui.db`** | **integrata, con guard** | solo se il file esiste, `mode=ro`, import lazy. Nessuna scrittura, nessuna fusione con `isola.db`. |

### 7. Vincoli preservati

- ✅ ciclo dei pensieri e pannello **PENSIERI DI ISOLA** intatti
- ✅ regole **H24** (60 s, iniziativa, `emi_attivo`) invariate
- ✅ sospensione/riprresa delle attività e racconto d'assenza invariati
- ✅ motore azioni e resoconti invariati
- ✅ distinzione iniziative di Isola / richieste di Emi invariata
- ✅ memoria e database: **nessuno schema toccato**, nessuna duplicazione
- ✅ prompt esterni e UI PySide6/Qt non toccati
- ✅ iniziative ancora **silenziose in chat**, registrate nel TAB Azioni e in memoria come prima

### 8. Test manuali su Windows

**Nessuno eseguito in questa fase.** Da verificare in produzione:

1. che lo spunto arrivi effettivamente nel prompt di `plan_action` e che Gemma
   proponga attività coerenti con le fonti;
2. che un'iniziativa con contesto vuoto riprenda il messaggio di prima;
3. che il ciclo dei pensieri non mostri variazioni di focus o di cooldown;
4. che un'iniziativa con spunto cognitivo resti **silenziosa in chat** e
   compaia solo nel TAB Azioni e nei resoconti.

**Fermo qui.** Non inizio altri passi dell'autonomia H24.


---

# PARTE Z — Separazione archivio azioni / cronologia (16-12-2026)

**Data:** 16-12-2026 · **Correzioni applicate · `isola_cognitive_engine.py 0.7.0 → 0.7.1`**
**Test: 180/180** (47 passo 6 + correzioni · 64 regressione passi 1–4 · 69 passo 5 + A + B)
`tsc` ✅ · `build` ✅ · **Nessun test manuale su Windows eseguito.**

> **Archivio.** Risposte precedenti in `docs/VERIFICA_archivio.md`, invariate.
> Anche `isola/ANALISI_riutilizzo_cervello.txt` aggiornato.

---

### 1. Difetto 1 — `_riga_attivita()` statico con `self`

**Cosa ho trovato, onestamente.** Nel codice consegnato al passo 6 il metodo
era un **metodo d'istanza senza decoratore**:

```python
def _riga_attivita(self, testo: str) -> str:      # nessun @staticmethod
```

chiamato come `self._riga_attivita(r.get("testo"))` → **funzionava**, quindi il
`TypeError` descritto in revisione **non si era verificato in quella forma**.
Non c'era nessun `@staticmethod` da correggere.

**Correzione comunque applicata**, perché la forma corretta è univoca e il
metodo non usa `self`:

```python
@staticmethod
def _riga_attivita(testo: str) -> str:            # firma senza self
```

La chiamata `self._riga_attivita(r.get("testo"))` resta valida per uno static
method → un solo argomento, nessuna ambiguità in nessuna delle due letture.

**Verifica** (test 9a, con un motore isolato che ha *solo* `isola.db`):

```
[Dove sono] posizione di Isola non registrata: …
[Cosa ho gia' fatto] sistemare la biblioteca — completata
```

obiettivo **ed** esito presenti, e **nessun residuo tecnico**: assenti
`ID episodio`, `Passi completati`, `Esito verificato`.

### 2. Difetto 2 — recupero delle intuizioni (`intuition_desire`)

**Questo era reale, ed è la causa per cui le intuizioni non entravano mai.**

Ho scaricato il formato autentico da `archivi/isola_intuizioni.jsonl` del backup
(**50 record**):

| | valori reali |
|---|---|
| **chiavi** | `id, timestamp, source, category, category_free, **intuition_desire**, status, use_count, score, …` |
| **status** | `RESTING` (49), `AVAILABLE` (1) |
| **category** | `IMMAGINAZIONE` (38), **`DESIDERIO` (7)**, `CURIOSITA` (4), `DUBBIO` (1) |

Il contenuto sta **tutto in `intuition_desire`**. La vecchia lista di chiavi era
`("text", "thought", "intuition", "content", "message")` → **ogni intuizione
aperta veniva recuperata vuota** e poi scartata dal filtro di lunghezza: la fonte
Traccia non ha mai prodotto nulla.

**Correzione:**

```python
def primo(records, chiavi=("intuition_desire", "text", "thought",
                          "intuition", "content", "message")):
```

Più un'affinamento sul criterio di esclusione: oltre a `status == "ARCHIVED"`
(stesso criterio di `Controllore.desideri()`), ora **un record con `archived_at`
valorizzato è considerato archiviato**, anche se lo `status` non lo dice.

**Verifica** (test 9b, con i record reali):

- contenuto dell'intuizione aperta recuperato (`intuition_desire` presente nel blocco)
- **desiderio aperto riconosciuto**: `category=DESIDERIO` → etichetta `Desiderio aperto`
- record con `status=ARCHIVED` **escluso**
- **nessun record o archivio modificato**: `mtime` **e** contenuto identici

### 3. Refuso trovato dal test

`_riga_attivita()` produceva `compleata` invece di `completata`. Corretto, con
un'asserzione che verifica **sia** la forma giusta **sia** l'assenza di quella
sbagliata.

### 4. Test eseguiti — 180/180 ✅

| suite | esiti | contenuto |
|---|---|---|
| `tools/test_p6.py` | **47 OK** | 37 del passo 6 + **10 nuovi** (sez. 9: difetto 1, difetto 2, record reali, nessuna modifica, ciclo pensieri + RNG invariati) |
| `tools/test_h24.py` | **64 OK** | regressione passi 1, 2, 2b, 3, 4 |
| `tools/test_p5.py` | **69 OK** | passo 5 + correzioni A e B |

**`tsc --noEmit` ✅ · `npm run build` ✅ · 27 sorgenti.**

### 5. `tools/test_p6.py` — nel repository

**Non è locale ad ARENA:** i tre file di test sono nel repository, in `tools/`:

```
python3 tools/test_h24.py     # 64 OK
python3 tools/test_p5.py      # 69 OK
python3 tools/test_p6.py      # 47 OK
```

Nessuna dipendenza esterna, nessun LM Studio (parti grafiche stubate). Non
entrano nel bundle: Vite parte da `src/`.

### 6. Non modificato (come richiesto)

`isola_pianificatore.py` · `isola_controllore.py` · `isola_azioni.py` ·
`isola_conversazione.py` · `isola_memoria.py` · `isola_posizioni.py` ·
UI PySide6/Qt · prompt esterni · **regole H24** · resoconti · struttura della memoria.

**Modificato: un solo file sorgente**, `isola_cognitive_engine.py` (0.7.1), più
i file di test e la documentazione.

### 7. Limiti residui

1. **I record usati nei test sono reali nel *formato*** (chiavi, status,
   category, `intuition_desire` presi dall'archivio autentico), ma il testo è
   abbreviato per dimensione e i record vivono nel test, non in un
   `isola_intuizioni.jsonl` di produzione — quel file non è nel repository.
2. **`AVAILABLE` (1 record) e `RESTING` (49)**: entrambi considerati *aperti*.
   Se in produzione lo stato di un desiderio si esprime solo con
   `archived_at`, il criterio copre il caso; non ho potuto verificare altri
   valori di `status`.
3. **Nessun test manuale su Windows**: da verificare in produzione che le
   intuizioni e i desideri compaiano davvero nello spunto di un'iniziativa.
4. La correzione 1, nella forma in cui era nel mio codice, **non correggeva un
   bug reale** (il metodo funzionava): l'ho comunque messa in forma statica
   perché è la forma corretta. Il bug **reale** era il difetto 2.

**Fermo qui.** Nessun altro passo dell'autonomia H24 avviato.


---

# PARTE Q — Isola Pensiero: strumentazione diagnostica (16-12-2026)

**Data:** 16-12-2026 · **SOLA ANALISI — NESSUN FILE MODIFICATO, nessuna correzione applicata.**
**Sintomo:** il pannello «Isola Pensiero» mostra di continuo *«LM Studio ha restituito una risposta non valida. Controlla il log.»* · chat, desideri, intuizioni, memoria, azioni e H24 funzionano.

> **Archivio.** Risposte precedenti in `docs/VERIFICA_archivio.md`, invariate.

---

### 1. Punto esatto in cui nasce il problema

**`isola_cognitive_engine.py` → `generate_thought_via_lm_studio()`**, ramo finale del grande `try`:

```python
except (ValueError, KeyError, TypeError):
    return ("Errore", "#ff4a4a",
            "LM Studio ha restituito una risposta non valida. Controlla il log.",
            None, None)          # ← nessun LOGGER, nessun str(error)
```

**Perché è l'unico punto che può produrre quel testo** (dimostrato leggendo i percorsi):

| dove | cosa succede | il pannello vedrebbe |
|---|---|---|
| `IsolaLLM._lavoratore` (`isola_llm.py`) | `except Exception` → **`LOGGER.exception("Errore non gestito in %s", req)`** → `req.risultato = None` | **nulla** (il worker ignora `None`) |
| `IsolaLLM._esegui` | solo `requests.RequestException` → log + `return None` | **nulla** |
| `Controllore._genera` | `except Exception` → **`LOGGER.exception("Generazione del pensiero fallita")`** | **nulla** |
| `generate_thought_via_lm_studio` | `except (ValueError, KeyError, TypeError)` → **nessun log** | **il messaggio generico** ✅ |

Quindi: **il messaggio che vedi è prodotto esclusivamente dal ramo che non
registra nulla.** Il consiglio «Controlla il log» è inapplicabile **per
costruzione**: in quel ramo non c'è traceback da leggere.

**Seconda conseguenza:** il `return` è **prima** di `_save_thought` → il pensiero
non viene archiviato, il ciclo riprova alla scadenza successiva e ricasca →
per questo «continua ad uscire».

*(Correzione alla mia ipotesi precedente: avevo indicato come primo sospetto
`isola_llm.py:453`, `raise ValueError(f"Errore stream LM Studio: …")`. **È
escluso**: quella eccezione nasce nel thread worker, viene catturata da
`_lavoratore` con log, e l'esito è `None` → silenzio, non questo messaggio.)*

### 2. Percorso della richiesta e della risposta, fase per fase

| # | fase | dove | esito possibili | traccia nel log |
|---|---|---|---|---|
| **1** | costruzione della richiesta | `generate_thought_via_lm_studio` (thread chiamante): `payload` con `model`, system+user prompt, `stream: True` | — | no |
| **2** | coda e worker | `Cognizione._stream_chat_completion` → `IsolaLLM.pensiero` → `esegui` → `PriorityQueue` → `_lavoratore` → `_esegui` → `_post_stream` | `requests.RequestException` → log + `None` | **sì** (`Richiesta a LM Studio fallita`) |
| **3** | HTTP + streaming | `raise_for_status` · `_forza_utf8` · `iter_lines` · `data:` · `[DONE]` | `HTTPError`/`Timeout` → come sopra | **sì** |
| **4** | frame SSE | `json.loads(line)` → **`JSONDecodeError` catturato a parte** (`isola_llm.py:448`) → DEBUG + `continue` | non arriva al chiamante | **sì** (DEBUG) |
| **5** | errore nel frame | `chunk.get("error")` → `raise ValueError` (`:453`) → catturato dal worker | → `None` → silenzio | **sì** (`Errore non gestito in …`) |
| **6** | estrazione contenuto | `choice.get("message")` · `_extract_final_content` (difensivo: str/lista/altro → `""`) · `fix_mojibake` (cattura `UnicodeEncode/DecodeError`) | `AttributeError` se `choice` non è un dict → esce dal ramo → log di `_genera` | **sì** |
| **7** | anti-duplicato | `_read_jsonl` (cattura `JSONDecodeError`/`OSError`) · `_normalized_similarity` | `AttributeError` se un campo non è stringa | sì (altrove) |
| **8** | classificazione | `_classify_emotion`, `_detect_intuition_type` (regex su stringa) | sicuri | — |
| **9** | **interpretazione semantica** | `interpret_thought_semantically` (`isola_cognizione`): **seconda chiamata** a LM Studio (`llm.interprete`, non-stream, priorità bassa) → `_extract_json_object` → campi | qui dentro c'è più codice che altrove; nessun log specifico del ramo | solo «nessun JSON nella risposta» (INFO) |
| **10** | salvataggio | `_save_thought` → `_atomic_write_jsonl` | `TypeError` da `json.dumps` → **nel ramo che non logga** | no |
| **11** | post-salvataggio | `try` interno con `except Exception` → `LOGGER.exception("Finalizzazione pensiero fallita…")` | tutto loggato | **sì** |

**Letture fatte prima del `try`** (quindi, se esplodono, finiscono nel log di
`_genera` e **non** producono il messaggio generico): `load_dna`,
`get_internal_memory_context`, `update_focus`, `get_recent_discussion`,
`get_memoryvision_context`, `perform_web_search`, `get_recent_actions_context`,
`get_websearch_memory`, `get_theme_context`, `_stato_corporeo`,
`build_temporal_directive`, `_budgeti_pensiero`.

**Esclusi con il codice davanti:**

- `random.choices` con pesi a zero → i pesi sono `1.0/(i+1) × recency`
  (recency ∈ 0,8–3,0) e `1.0/count`: **sempre positivi**; i pool vuoti escono prima.
- `int(record.get("use_count"/"reinforcement_count"))` → quelle chiamate stanno
  in `get_internal_memory_context`, **fuori** dal `try`.
- `json.loads` sullo SSE → catturato a parte.
- `json.loads` dell'interprete → dentro `_esegui`, catturato → `None`.
- **modello/URL**: coincidono (motore `gemma4-12b-qat-uncensored-hauhaucs-balanced`
  = default di `IsolaLLM`; la shell non passa né `url` né `modello`).

### 3. Causa dimostrata o ipotesi?

**Non ancora dimostrata — e questa è la risposta onesta.**

Quello che **è dimostrato**:
1. il messaggio nasce solo in un ramo che **non registra l'eccezione**;
2. **nessun altro percorso** può produrre quel testo;
3. quindi **i log attuali non consentono** di risalire alla causa: non per un
   difetto di lettura mio, ma perché l'informazione viene **scartata**.

**Ipostesi ancora da verificare** (in ordine, tutte dentro il `try`):

| # | ipotesi | come si esclude |
|---|---|---|
| **H1** | `_save_thought` → `json.dumps` su un valore non serializzabile (`TypeError`) | log con la nuova strumentazione |
| **H2** | `interpret_thought_semantically` su una risposta dalla forma inattesa (`esito` non-dict → `AttributeError`, o campo mancante) | idem |
| **H3** | un campo non-stringa in un record degli archivi dentro `_normalized_similarity`/`_classify_emotion` (`AttributeError`) | idem |
| **H4** | `choice` con una forma diversa da `{finish_reason, message}` | idem |

Nota: `AttributeError` **non** è fra le tre eccezioni catturate → andrebbe a
`_genera` con traceback. Se quindi il pannello mostra il messaggio generico,
**H3 e H4 sono probabilmente escluse**: restano **H1 e H2**.

### 4. Strumentazione diagnostica minima proposta (nessun cambio di comportamento)

**Punto unico** — lo stesso `except`, che oggi butta via tutto:

```python
except (ValueError, KeyError, TypeError):
    LOGGER.exception(
        "Pensiero non generato | fase=generazione | modalita=%s | "
        "tentativo=%s | trigger=%s | finish=%s | choice=%s",
        modalita, attempt, trigger_source,
        locals().get("finish_reason"), repr(choice)[:200])
    return ("Errore", "#ff4a4a",
            "LM Studio ha restituito una risposta non valida. Controlla il log.",
            None, None)
```

- **fase** e **tipo/messaggio dell'eccezione** → `LOGGER.exception` porta il
  traceback completo;
- **risposta malformata in forma sicura**: `repr(choice)[:200]` — solo la
  struttura di risposta, **mai** il system prompt (contiene il DNA), mai la
  cronologia, mai percorsi o identificativi oltre al `trigger_source` che è già
  nel log;
- **il testo mostrato in pannello non cambia** → nessun cambio di
  comportamento del motore Pensieri.

**Facoltativo, solo se H1/H2 non bastano** — due log di passaggio, sempre INFO,
con lo stesso criterio di sicurezza:

```python
LOGGER.info("Pensiero: risposta ricevuta | finish=%s | len=%d",
            choice.get("finish_reason"), len(thought_text))
LOGGER.info("Pensiero: interpretazione | json=%s | len=%d",
            bool(interpretation), len(thought_text))
```

**Non propongo** di salvare l'intero payload o il prompt: eccederebbe il bisogno
e metterebbe il DNA e la cronologia in chiaro nel log.

### 5. Proposta di correzione circoscritta — **non applicata**

| # | cosa | file | rischio |
|---|---|---|---|
| **1** | `LOGGER.exception` + contesto nel ramo che oggi tace | `isola_cognitive_engine.py` | nessuno: solo log |
| **2** | *(se serve)* i due log di passaggio della sez. 4 | `isola_cognitive_engine.py` | nessuno: solo log |
| **3** | *(dopo la diagnosi)* la correzione funzionale reale, che dipenderà da H1/H2 | da decidere | da decidere |

**Nessuna modifica al ciclo cognitivo, ai prompt, a LM Studio, alla chat, alla
memoria, ai desideri, alle intuizioni, alle azioni o all'autonomia H24.**
Nessun nuovo motore, classificatore o sistema alternativo. Nessun refactoring.

### 6. Vincoli rispettati

- ✅ Solo analisi: **nessun file modificato**
- ✅ comportamento del motore Pensieri invariato
- ✅ ciclo cognitivo, chat, memoria, desideri, intuizioni, azioni, H24 invariati
- ✅ prompt e configurazioni LM Studio non toccati
- ✅ nessun nuovo motore/classificatore/sistema
- ✅ nessun refactoring

### 7. Cosa serve da voi per chiudere la diagnosi

1. **Una riga del log** dopo il prossimo tentativo fallito: se c'è
   `Errore non gestito in …` o `Richiesta a LM Studio fallita: …` → il problema è
   nel worker (silenzio, **non** questo messaggio). Se **non c'è nulla** → è
   confermato che siamo nel ramo che non logga, e serve l'item 1.
2. **`curl http://localhost:1234/v1/models`** → l'id caricato deve essere
   `gemma4-12b-qat-uncensored-hauhaucs-balanced` (coincidenza verificata nel
   codice, ma non sul vostro server).
3. Il log di **LM Studio** per eventuali frame `{"error": …}`.

**In attesa della vostra approvazione per l'item 1** (e dell'esito del punto 1
sopra, che potrebbe bastare da solo).


---

# PARTE R — Isola Pensiero: correzione TypeError in _budgeti_pensiero (16-12-2026)

**Data:** 16-12-2026 · **Modifica diagnostica applicata · `isola_cognitive_engine.py 0.7.1 → 0.7.2`**
**Test: 234/234** (24 diagnostica · 30 separazione · 47 passo 6 · 64 passi 1–4 · 69 passo 5 + A + B)
`tsc` ✅ · `build` ✅ · **La causa NON è stata corretta** (come richiesto).

> **Archivio.** Risposte precedenti in `docs/VERIFICA_archivio.md`, invariate.

---

### 1. Modifica esatta — `isola_cognitive_engine.py`, `generate_thought_via_lm_studio()`

#### 1.1 Inizializzazione sicura **prima** del `try`

```python
        # --- DIAGNOSTICA PENSIERI (Isola Pensiero, 16-12-2026) ---
        fase = "preparazione"
        tentativo: int = 0          # nasce dentro il for: potrebbe non
        finish_reason = None        # essere mai assegnato se l'eccezione
        choice = None               # arriva prima del primo giro
        try:
            choice = None
            …
```

`tentativo` è inizializzato a `0` **prima** del ciclo: se l'eccezione arriva
prima del primo tentativo, nel log compare `tentativo=0` invece di un
`NameError` nella diagnostica stessa.

#### 1.2 Marcatore di fase (5 punti, nessuna modifica di logica)

| fase | dove |
|---|---|
| `preparazione` | inizializzazione |
| `richiesta` | prima del `for` — quindi anche durante la chiamata a LM Studio |
| `stream` | dopo la risposta ricevuta |
| `estrazione` | prima di `choice.get("message")` / `_extract_final_content` |
| `interpretazione` | prima di `interpret_thought_semantically` |
| `salvataggio` | prima di `_save_thought` |

Più `tentativo = attempt` e `finish_reason = choice.get("finish_reason")`
dentro il ciclo (solo se `choice` è un dict).

#### 1.3 Il ramo che taceva

```diff
-        except (ValueError, KeyError, TypeError):
+        except (ValueError, KeyError, TypeError) as errore:
+            try:
+                LOGGER.exception(
+                    "Pensiero non generato | fase=%s | tentativo=%d | "
+                    "trigger=%s | finish=%s | %s: %s",
+                    fase, tentativo, trigger_source,
+                    finish_reason if finish_reason is not None else "-",
+                    type(errore).__name__, errore)
+            except Exception:
+                try:
+                    LOGGER.error("…diagnostica non disponibile (fase=%s, tentativo=%d)", …)
+                except Exception:
+                    pass
             return ( "Errore", "#ff4a4a",
                       "LM Studio ha restituito una risposta non valida. Controlla il log.",
                       None, None )
```

- **`LOGGER.exception` dentro l'`except`** → registra **tipo, messaggio e
  traceback completo** (`exc_info`).
- **Guard annidato**: se anche solo `LOGGER.exception` dovesse fallire, il
  fallback è a sua volta protetto → **la diagnostica non può generare una seconda
  eccezione** né sostituire quella reale.
- **Messaggio UI invariato, letteralmente** (testato).

#### 1.4 Cosa NON viene registrato

Solo `fase`, `tentativo`, `trigger_source`, `finish_reason`, tipo e messaggio
dell'eccezione. **Nessun prompt, nessun DNA, nessuna cronologia della chat,**
nessun `system_prompt`/`user_content` — verificato da test (sez. D4).

**Non toccati:** logica di generazione · `_stream_chat_completion()` ·
`isola_cognizione.py` · `isola_llm.py` · chat · memoria · desideri · intuizioni ·
azioni · autonomia H24 · prompt · configurazioni LM Studio.

### 2. Verifiche richieste ✅

| richiesta | esito |
|---|---|
| **traceback registrato** | ✅ `exc_info` presente nel record, con `ValueError` e il messaggio dell'eccezione |
| **fase e tentativo registrati** | ✅ `fase=richiesta · tentativo=1` (eccezione nel ciclo) e `fase=preparazione · tentativo=0` (eccezione prima del ciclo) |
| **la diagnostica non genera una seconda eccezione** | ✅ con `LOGGER.exception` **e** `LOGGER.error` forzati a esplodere, il metodo **non lancia nulla** e restituisce comunque la tupla UI |
| **messaggio UI invariato** | ✅ identico anche con il log rotto: `("Errore", "#ff4a4a", "LM Studio ha restituito una risposta non valida. Controlla il log.", None, None)` |
| **nessun contenuto personale** | ✅ nel log non compaiono `system_prompt`, `user_content`, `storia`, `Tracce di conversazione`, `Il tuo corpo` |

### 3. Test — 234/234 ✅

| suite | esiti |
|---|---|
| **`tools/test_diag.py`** (nuova) | **24** — D1 traccia completa · D2 eccezione prima del ciclo · D3 nessuna seconda eccezione · D4 nessun contenuto personale · D5 invarianze |
| `tools/test_separazione.py` | 30 |
| `tools/test_p6.py` | 47 |
| `tools/test_h24.py` | 64 |
| `tools/test_p5.py` | 69 |

`tsc --noEmit` ✅ · `npm run build` ✅ (1.794 kB) · **27 sorgenti** · 5 file di
test in `tools/`, tutti eseguibili senza LM Studio.

### 4. ⚠️ Risultato emerso dagli stessi test: la causa è probabilmente individuata

Il test **D2** non applica nessun patch: lascia esplodere il codice reale. Ed esplode qui:

```
TypeError: IsolaCognitiveEngine._budgeti_pensiero() takes 4 positional arguments but 5 were given
```

**Perché:** `def _budgeti_pensiero(modalita, max_pensiero, default, retry)` è
definito **senza `self` e senza `@staticmethod`** (riga 1999), ma viene chiamato
come `self._budgeti_pensiero(modalita, max_pensiero, …)` → Python passa `self` →
**5 argomenti contro 4** → `TypeError`.

**Perché spiega tutto il sintomo:**

- la chiamata è **la prima istruzione dentro il `try`** → l'eccezione viene
  catturata dal ramo che **non loggava** → messaggio generico, log vuoto ✅
- avviene **a ogni tentativo** di pensiero → «continua ad uscire» ✅
- nessun altro percorso la usa → chat, desideri, intuizioni, memoria, azioni e
  H24 **funzionano tutti** ✅
- il `return` è prima di `_save_thought` → **nessun pensiero viene mai salvato** ✅

**Non è una mia regressione:** ho scaricato l'originale da
`github.com/riflettosamente/isola` e il difetto c'è **anche lì**, con la stessa
forma (`def _budgeti_pensiero` senza decoratore, chiamato con `self`, 17
`@staticmethod` in entrambi i file).

**Stato: NON CORRETTO** — come richiesto, in questa fase si ottiene prima
l'errore reale dai log. La strumentazione ora lo renderà visibile **alla prima
esecuzione**: nel log comparirà
`Pensiero non generato | fase=preparazione | tentativo=0 | … | TypeError: …_budgeti_pensiero()…`
con il traceback completo.

### 5. Cosa serve da voi

1. **Un giro su PC** col pannello Pensieri → il log deve contenere la riga di
   cui sopra. Se c'è, la causa è confermata e passiamo alla correzione
   (`@staticmethod`, una riga).
2. Se la riga **non** c'è o riporta un'eccezione diversa, quella è la causa
   reale e la diagnostica l'ha già isolata con `fase`, `tentativo` e traceback.
3. `curl http://localhost:1234/v1/models` per l'id del modello (coincidenza col
   codice verificata, sul server no).

### 6. Vincoli rispettati

- ✅ logica di generazione dei Pensieri **invariata**
- ✅ `_stream_chat_completion()` non toccato
- ✅ `isola_cognizione.py` e `isola_llm.py` non toccati
- ✅ chat, memoria, desideri, intuizioni, azioni, H24 non toccati
- ✅ nessun refactoring né modifica collaterale: **un solo blocco** (`except …`)
  più i marcatori di fase e l'inizializzazione, tutti diagnostici
- ✅ **causa non corretta** in questa fase

### 7. Prossimo passo

In attesa dell'esito del giro su PC per procedere — se confermato, la correzione
di `_budgeti_pensiero` è **una riga** (`@staticmethod`), con test di regressione
sulle cinque suite.


---

# PARTE S — H24: recupero dei ricordi, quattro fonti (16-12-2026)

**Data:** 16-12-2026 · **Correzione applicata · `isola_cognitive_engine.py` (una riga)**
**Test: 247/247** (37 diagnostica · 30 separazione · 47 passo 6 · 64 passi 1–4 · 69 passo 5 + A + B)
`tsc` ✅ · `build` ✅ · **Il problema runtime NON è dichiarato risolto: serve il collaudo su PC.**

> **Archivio.** Risposte precedenti in `docs/VERIFICA_archivio.md`, invariate.

---

### 1. Modifica esatta

**File: `isola_cognitive_engine.py` — una sola riga.**

```diff
+    @staticmethod
     def _budgeti_pensiero(modalita: str, max_pensiero: int,
                           default: int, retry: int) -> tuple:
```

Firma e corpo **invariati**, verificati da test (`D6b`, `D6c`):
`def _budgeti_pensiero(modalita: str, max_pensiero: int, default: int, retry: int) -> tuple:`,
`if modalita == "flash": return (max_pensiero, max_pensiero)`,
`return (default, retry)`.

**Non toccati:** `generate_thought_via_lm_studio()` · la strumentazione
diagnostica · `isola_cognizione.py` · `isola_llm.py` · altri moduli · nessun
refactoring.

#### Nota sul versionario

**La versione è rimasta `0.7.2`.** L'istruzione limitava le modifiche al
decoratore e chiedeva di aggiornare `VERIFICA.md`; quindi non ho toccato né il
`version:` né il changelog del docstring. Se preferite allinearli, è una riga —
dimmelo e la aggiorno (comporterà l'aggiornamento delle aspettative nelle suite).

### 2. Verifiche richieste ✅

| richiesta | esito |
|---|---|
| **invocabile via `self` senza `TypeError`** | ✅ `D6d` — `e._budgeti_pensiero("flash", 120, 1024, 1536)` non lancia più |
| **modalità flash** | ✅ `D6e` → `(120, 120)` |
| **modalità normale** | ✅ `D6f` → `(1024, 1536)` (e `D6g` altre modalità → `(default, retry)`) |
| **diagnostica intatta** | ✅ `D7e` traceback completo · `D7d` messaggio UI letterale · `D7f` nessun contenuto personale · `D5a–D5e` invarianze |

**Il test che conta, D7:** nessun patch sul codice reale — si verifica che il
percorso **superi** il budget e arrivi alla chiamata a LM Studio:

```
Pensiero non generato | fase=richiesta | tentativo=1 | trigger=FLUSSO | finish=-
| ValueError: test-dopo-budget
```

`fase=richiesta` (non `preparazione`), `tentativo=1` (non `0`) e **nessun
`_budgeti_pensiero` nel traceback** → prima della correzione quel punto dava
`TypeError … takes 4 positional arguments but 5 were given` con
`fase=preparazione · tentativo=0`.

### 3. Test eseguiti — 247/247 ✅

#### Suite presenti nel repository (`tools/`) — tutte eseguite

| file | esiti | contiene |
|---|---|---|
| `tools/test_diag.py` | **37** | D1–D5 diagnostica · **D6 correzione `@staticmethod`** · **D7 percorso reale** |
| `tools/test_separazione.py` | 30 | separazione archivio azioni / cronologia |
| `tools/test_p6.py` | 47 | passo 6 (spunto cognitivo) |
| `tools/test_h24.py` | 64 | regression passi 1, 2, 2b, 3, 4 |
| `tools/test_p5.py` | 69 | passo 5 + correzioni A e B |

```
python3 tools/test_diag.py        # 37 OK
python3 tools/test_separazione.py # 30 OK
python3 tools/test_p6.py          # 47 OK
python3 tools/test_h24.py         # 64 OK
python3 tools/test_p5.py          # 69 OK
```

Nessuna dipendenza esterna, nessun LM Studio (parti grafiche stubate), non
entrano nel bundle.

#### Test locali (non nel repository)

**Nessuno.** Gli script appoggianti usati durante lo sviluppo vivevano in
`/tmp` e sono stati **riproposti dentro `tools/`** proprio perché non erano
riproducibili: oggi **tutto ciò che è stato eseguito è nel repository** e
rieseguibile con i cinque comandi sopra. Nessun risultato dichiarato poggia su
un file locale.

**`tsc --noEmit` ✅ · `npm run build` ✅ (1.792 kB) · 27 sorgenti.**

### 4. Anomalie riscontrate

1. **Il test D2 ha dovuto essere riscritto.** Serviva a simulare un'eccezione
   *prima* del ciclo; con la correzione il codice reale non explode più in quel
   punto, quindi ora simula esplicitamente (`_budget_rotto`) e verifica
   l'inizializzazione di `tentativo = 0`. Il caso reale è coperto da **D7**.
2. **Due aspettative di versione** nelle suite (`test_diag` D5f, più le
   aspettative di `test_p6`/`test_h24`/`test_separazione` che guardano
   `0.7.1`) — **nessuna è stata toccata**, perché la versione non è cambiata.
   Se alzerete il `version:`, andranno aggiornate.
3. **Nessuna anomalia sul codice**: `py_compile` su 24 file, `tsc`, build.

### 5. Stato del problema runtime — **NON dichiarato risolto**

La correzione rimuove una **causa sufficiente** a produrre il sintomo
(`TypeError` a ogni tentativo, dentro il `try`, nel ramo che non loggava). Ma:

- **non l'ho osservata in esecuzione reale** con LM Studio — la dimostrazione è
  statica (la chiamata con `self` + 4 argomenti, e il traceback del test D2 prima
  della correzione);
- **potrebbero esserci altre cause** che la diagnostica isolerebbe ora con
  `fase`, `tentativo` e traceback;
- il pannello **potrebbe continuare a mostrare il messaggio** per un motivo diverso.

**Servono quindi i vostri test su PC:**

1. un giro con il pannello Pensieri → **se non compare più**, problema risolto;
2. **se compare**, leggere la riga
   `Pensiero non generato | fase=… | tentativo=… | … | <Tipo>: <messaggio>`
   con il traceback: quella è la causa reale, già isolata;
3. `curl http://localhost:1234/v1/models` → id `gemma4-12b-qat-uncensored-hauhaucs-balanced`.

### 6. Vincoli rispettati

- ✅ modificato **esclusivamente** `isola_cognitive_engine.py`, una riga
- ✅ firma e corpo della funzione invariati (test `D6b`, `D6c`)
- ✅ `generate_thought_via_lm_studio()` e la diagnostica non toccati (`D5`, `D7e`)
- ✅ `isola_cognizione.py`, `isola_llm.py` e gli altri moduli non toccati
- ✅ nessun refactoring
- ✅ versione non modificata (vedi §1)

**Fermo qui.** Nessun'altra modifica.


---

# PARTE T — Recupero dei ricordi: revisione finale (16-12-2026)

**Data:** 16-12-2026 · **Intervento circoscritto · 5 file sorgente + 1 prompt**
**Test: 303/303** (56 nuovi · 37 diagnostica · 30 separazione · 47 passo 6 · 64 passi 1–4 · 69 passo 5 + A + B)
`tsc` ✅ · `build` ✅ · **nessun database alterato o migrato, nessun archivio nuovo.**

> **Archivio.** Risposte precedenti in `docs/VERIFICA_archivio.md`, invariate.

---

### 1. Verifiche preliminari (prima di toccare)

| cosa | esito |
|---|---|
| `ricordi` | **non è un modulo**: è una closure registrata nella shell (`isola_customtkinter.pyw`), legge `memoria.messaggi(limite, data, recenti)` → solo data o ultime N battute |
| `ricordi_webui` | `isola_webui.py`, `mode=ro` + `PRAGMA query_only`, restituisce `[ts] ruolo: testo` + `--- chat: titolo ---` |
| `find_memory_by_keyword` | frammenti con **nome file**, **senza data** esplicita |
| `list_memories` | solo **nomi** file, senza data |
| `read_log_file` | accetta **data o nome completo** → già non obbliga a conoscere il nome |
| `check_visual_memories` | **già registrata** (shell, con `save_visual_note` e `rename_visual_memory`), `VISUAL_DIR` riallineato su `uploads/memoryvision` |
| ciclo tool-calling | `MAX_GIRI_STRUMENTI = 4`, `esegui_strumento` restituisce **sempre** una stringa |

### 2. Modifiche

#### Database — `isola_memoria.py` (`0.2.3 → 0.2.4`) e `isola_webui.py` (`0.1.0 → 0.1.1`)

**`Memoria.messaggi()`** — nuovo parametro facoltativo **`q`**:

```python
if q:
    clausole.append("instr(lower(testo), lower(?)) > 0")
    param.append(str(q))
```

`instr` e **non** `LIKE`: i caratteri jolly dell'utente (`%`, `_`) non alterano
la ricerca. **Solo lettura**, stessa `WHERE` esistente, nessuno schema toccato,
nessuna migrazione. **Comportamento senza `q` identico a prima.**

**`ricordi_webui()`** — nuovo parametro **`query`**: cerca nel testo, nelle
risposte (`m.output`) e nel titolo della chat (`c.title`), sempre con `instr`.
L'intestazione di chat ora riporta **titolo e, se manca, l'id**.

**`ricordi` (shell)** — nuovo parametro **`query`**, con finestra allargata a
300 righe quando c'è (la ricerca è SQL-side, non deve limitarsi alle ultime N).
Ogni riga riporta **data e ruolo** e **marca i record `origine="azione"`** con
un prefisso `[azione]`: restano nel risultato, non si perdono, ma non passano
per battute di chat.

#### Markdown — `isola_strumento_memoria_cognitiva.py` (`0.3.0 → 0.3.1`)

| funzione | cosa |
|---|---|
| **+ `_data_di(nome_file)`** | data dal nome `discussione_DD-MM-YYYY_N.md`, solo parsing |
| **~ `find_memory_by_keyword()`** | ogni frammento riporta **nome file + data** (`In discussione_28-11-2026_1.md (data 28-11-2026):`) · deduplica dei frammenti |
| **~ `list_memories()`** | ogni file riporta **la data** accanto al nome |
| `read_log_file()` | **invariato** — accetta già data o nome completo |

Nessun nuovo archivio, nessuna scrittura, nessun cambio di firma.

#### Prompt — `isola/03_owui_prompt_strumenti_e_percezione.txt`

La **regola prioritaria del RICORDO DEL PASSATO** è stata riscritta:

- **prima** puntava solo a `leggi_conversazione` (proiezione, tetto 400 righe);
- **ora** indica quattro fonti nell'ordine — `ricordi(query=…)` (isola.db),
  `ricordi_webui(query=…)` (webui.db, sola lettura), `find_memory_by_keyword` +
  `read_log_file`/`list_memories` (Markdown), `check_visual_memories` solo se il
  ricordo è **visivo** — con **più chiamate** e confronto dei risultati;
- esplicita il **limite di 4 chiamate a turno** (non si aggira);
- vieta di inventare ricordi o trasformare deduzioni in fatti, e impone di
  dichiarare l'assenza di riscontri;
- limita il percorso **solo quando il contesto richiede un ricordo**.

### 3. Test — 303/303 ✅

**`tools/test_ricordi.py` (nuova) — 56**

| blocco | casi |
|---|---|
| **1 isola.db (10)** | senza query tutti i record · query pertinente · case-insensitive · **jolly inoffensivi** · query+origine · **record `azione` selezionabili** · data e ruolo in ogni riga · **nessuna perdita** · `da_ts`+`q` insieme · **stessi campi (schema invariato)** |
| **2 webui.db (9)** | tutte le battute · data e ruolo · titolo chat · query sul testo · query sul titolo · nessun risultato → messaggio chiaro · file assente → messaggio chiaro · **byte identici dopo le chiamate (sola lettura)** |
| **3 Markdown (10)** | elenco · **data** · frammento con nome file · **data esplicita** · testo utile · nessun ricordo → chiaro · query vuota → chiede la parola · **`read_log_file` con la data senza conoscere il nome** · con il nome · cartella mancante → chiaro |
| **4 memoryvision (5)** | `check_visual_memories` registrata e chiamabile · stringa, nessuna eccezione · trova l'immagine con descrizione · ricerca sul nome · nessun ricordo → chiaro |
| **5 ciclo tool (5)** | `MAX_GIRI_STRUMENTI == 4` **invariato** · `registra_strumento` · `esegui_strumento` sempre stringa · inesistente → stringa · handler che esplode → stringa (il turno non muore) · elenco schemi coerente |
| **6 prompt (9)** | più fonti · isola.db con `query` · webui.db sola lettura · Markdown con data · memoryvision · **limite 4 rispettato** · divieto di inventare · solo quando serve · `leggi_conversazione` declassata ma presente |
| **7 invarianze (7)** | nessuna `DELETE/UPDATE/DROP` · `mode=ro`+`query_only` · **`storia()` invariata** · Pensieri/H24/Pianificatore/Azioni intatti · **resoconti mai cancellati** · versioni · `py_compile` 28 file |

**Regressione:** `test_diag` 37 · `test_separazione` 30 · `test_p6` 47 ·
`test_h24` 64 · `test_p5` 69 → **totale 303**.

`tsc --noEmit` ✅ · `npm run build` ✅ (1.802 kB) · 28 sorgenti · 6 suite in `tools/`, **tutte nel repository**, nessun test locale.

### 4. Non toccato

`storia()` e la cronologia della chat · **webui.db** (nessuna migrazione, byte identici) ·
strutture e schema dei database · `isola_conversazione.py` (ciclo tool-calling) ·
Pensieri · H24 · Pianificatore · Azioni · resoconti · `isola_webui.apri()` ·
**nessun nuovo archivio, nessun motore cognitivo, nessun sistema di memoria**.

### 5. Limiti residui e da verificare su PC

1. **`ricordi` non è testato come strumento vivo** — la closure sta dentro
   `costruisci()`, che richiede LLM e cartelle reali. Ho testato la funzione su
   cui si appoggia (`Memoria.messaggi(q=…)`) e verificato per statica che la
   closure passi `q` e marki i record `[azione]`.
2. **`MAX_GIRI_STRUMENTI = 4`**: la nuova regola del prompt chiede «più
   chiamate» ma ne dichiara il limite — se il modello lo sfora, il ciclo gli
   ritira i tool come prima. Da osservare in prova: con 4 fonti e 4 giri,
   potrebbe non fare tutto in un turno. Se succede, la regola andrà ridotta a
   «due o tre fonte pertinenti».
3. **`webui.db` reale** non è su questa macchina: il test usa un fixture con lo
   schema OWUI (`chat`, `chat_message`). Se il vostro dump ha colonne diverse,
   la query va rivista — il file però **non viene mai scritto**.
4. **Prompt**: la correzione è nel **solo file nel repository**. Il runtime
   carica `uploads/prompts`: per applicarla bisogna copiarla lì (non l'ho fatto:
   non modifico i prompt esterni al repo).
5. **Nessuna prova su PC con LM Studio**: come il comportamento del modello alla
   nuova regola, e se sfrutta davvero `query`.

### 6. Versioni

| file | versione |
|---|---|
| `isola_memoria.py` | `0.2.3 → 0.2.4` |
| `isola_webui.py` | `0.1.0 → 0.1.1` |
| `isola_strumento_memoria_cognitiva.py` | `0.3.0 → 0.3.1` |
| `isola_customtkinter.pyw` | `1.3.3 → 1.3.4` |
| `isola/03_owui_prompt_strumenti_e_percezione.txt` | regola riscritta (intestazione invariata) |
| `tools/test_ricordi.py` | **nuovo** |

**Perimetro rispettato:** nessun altro file, nessun'altra funzione, nessun refactoring.
# ATTIVITA' CONDIVISA — ANALISI E PROPOSTA (16-12-2026, docs/VERIFICA.md precedente)

> **Archivio.** Testo di `docs/VERIFICA.md` COME ERA prima
> dell'implementazione: sola analisi, nessun file modificato, in attesa
> del via. L'implementazione e' in `docs/VERIFICA.md` (versione corrente).

# ATTIVITA' CONDIVISA — IMPLEMENTAZIONE (prima versione, 16-12-2026)

> **Archivio.** Testo di `docs/VERIFICA.md` COME ERA prima del chiarimento
> sul ciclo di vita: in questa versione una NUOVA AZIONE di Emi chiudeva
> l'attività condivisa (regola poi revocata — vedi `docs/VERIFICA.md` corrente,
> sez. 2.4 e 5). Il testo è invariato.

# ATTIVITA' CONDIVISA — CONTINUITA' E CHIUSURA: correzione mirata (16-12-2026)

> **Archivio.** Testo di `docs/VERIFICA.md` COME ERA prima della correzione
> su riconoscimento della prosecuzione e sicurezza della conclusione. Il testo
> è invariato; la versione corrente è in `docs/VERIFICA.md`.

# ATTIVITA' CONDIVISA — FALSI POSITIVI DELLA CONCLUSIONE (16-12-2026)

> **Archivio.** Testo di `docs/VERIFICA.md` COME ERA prima della correzione dei
> falsi positivi di `dichiara_conclusione()` («ci siamo capiti» e compagni).
> Testo invariato; la versione corrente è in `docs/VERIFICA.md`.

# MEMORYVISION FASE 1 — documento precedente (16-12-2026)

> **Archivio.** Testo di `docs/VERIFICA.md` COME ERA prima della Fase 1
> della memoria visiva (osservazione/impressione separate). Testo invariato;
> la versione corrente è in `docs/VERIFICA.md`.

# MEMORYVISION FASE 1 — report iniziale (16-12-2026)

> **Archivio.** Testo di `docs/VERIFICA.md` COME ERA prima della correzione
> finale di Fase 1: contiene l'affermazione ERRATA sul parametro `cancel_check`
> di `interprete()`, corretta nella versione corrente. Testo invariato.

# MEMORYVISION FASE 1 — correzione e verifica finale (16-12-2026)

> **Archivio.** Testo di `docs/VERIFICA.md` COME ERA prima della diagnosi del
> risultato reale (prova pratica con formato DESCRIZIONE). Testo invariato.

# MEMORYVISION — diagnosi del risultato reale (16-12-2026)

> **Archivio.** Testo di `docs/VERIFICA.md` COME ERA prima della correzione dei
> tre problemi emersi nei test reali (schema `save_visual_note`,
> `goal_mismatch`, doppia risposta in chat). Testo invariato.

# TRE PROBLEMI DEI TEST REALI — report precedente (16-12-2026)

> **Archivio.** Testo di `docs/VERIFICA.md` COME ERA prima della
> riorGANIZZAZIONE dell'autonomia AFK. Testo invariato.

# FASE AFK 1.5.0 — report precedente (16-12-2026)

> **Archivio.** Testo di `docs/VERIFICA.md` COME ERA prima delle due correzioni
> mirate (stato di avvio coerente col motore, `sanitize_afk` rigorosa).
> Testo invariato.

# FASE AFK 1.5.0 — due correzioni mirate (16-12-2026)

> **Archivio.** Testo di `docs/VERIFICA.md` COME ERA prima dell'inventario
> dei comandi e delle funzioni legacy. Testo invariato.

# INVENTARIO COMANDI E FUNZIONI LEGACY — Fase 1 (16-12-2026)

> **Archivio.** Testo di `docs/VERIFICA.md` COME ERA prima della pulizia
> controllata Lotto 1 (rimozione di `run_until_blocked`). Testo invariato.

# PULIZIA CONTROLLATA — LOTTO 1 (16-12-2026)

> **Archivio.** Testo di `docs/VERIFICA.md` COME ERA prima dell'analisi dei
> moduli OWUI legacy (Lotto 2). Nessuna cancellazione in quel lotto se non la
> rimozione di `run_until_blocked()`. Testo invariato.

# PULIZIA CONTROLLATA — LOTTO 2: analisi moduli OWUI (16-12-2026)

> **Archivio.** Testo di `docs/VERIFICA.md` COME ERA prima della rimozione
> dei tre moduli OWUI legacy (Lotto 3). Nessuna cancellazione in quel lotto.
> Testo invariato.

# PULIZIA CONTROLLATA — LOTTO 3: moduli OWUI (16-12-2026)

> **Archivio.** Testo di `docs/VERIFICA.md` COME ERA prima della rimozione della
> vecchia finestra Qt (Lotto 4). Testo invariato.

# PULIZIA CONTROLLATA — LOTTO 4: vecchia finestra Qt (16-12-2026)

> **Archivio.** Testo di `docs/VERIFICA.md` COME ERA prima della pulizia del
> Lotto 5 (rimozione di `Memoria.verifica_webui_db_non_toccato()`). Testo invariato.

# PULIZIA CODICE PYTHON — LOTTO 5 (16-12-2026)

> **Archivio.** Testo di `docs/VERIFICA.md` COME ERA prima del Lotto 7
> (rimozione di `Cognizione.motivo_blocco()`). Testo invariato.

# PULIZIA CODICE PYTHON — LOTTO 7 (16-12-2026)

> **Archivio.** Testo di `docs/VERIFICA.md` COME ERA prima dell'intervento
> sulla visualizzazione delle risposte nella chat Qt (0.9.1). Testo invariato.

# CHAT QT — NESSUNA SEPARAZIONE ARTIFICIALE (0.9.1, 16-12-2026)

> **Archivio.** Testo di `docs/VERIFICA.md` COME ERA prima dei due interventi
> su TAB AZIONE («PASSAGGI REGISTRATI») e saluto di ricongiungimento (0.9.2).
> Testo invariato.

# TAB AZIONE + SALUTO DI RICONGIUNGIMENTO (0.9.2, 16-12-2026)

> **Archivio.** Testo di `docs/VERIFICA.md` COME ERA prima della revisione
> architetturale del TAB Azioni (decisione singola). Testo invariato.


---

# IMPORTAZIONE DA github.com/riflettosamente/isola (18-12-2026)

> **Archivio.** Testo di `docs/VERIFICA.md` COME ERA prima dell'importazione
> dei file dal repository `isola` (commit `248b2d3`). Sostituito dal rapporto
> presente nel repository importato.

# VERIFICA — Revisione architetturale TAB Azioni: analisi preliminare (nessuna modifica)

**Data:** 16-12-2026 · **SOLO ANALISI — nessun file sorgente modificato, nessun test eseguito per questa revisione.**
**In attesa del via per procedere alle modifiche** (come richiesto: non si inizia finché questa analisi non è presentata).

> **Archivio.** I report precedenti sono in `docs/VERIFICA_archivio.md`, invariati.

---

## 0. Sistema progressivo attuale — flusso ricostruito dal codice

```
_inoltra()                                    [isola_controllore.py:3049]
  plan_action(..., fase_progressiva=True)     ← chiamata 1 a Gemma
  prepara_ritorno(..., aggiungi=False)        ← rientro RINVIATO a una "fase finale"
  start_staged(goal, requester="emi", posizione_emi, ritorno)
  append_phase(outcome)                       ← prima fase (controllo _phase_matches_goal)
      │
      ▼  passi eseguiti (begin/complete_current_step, durata reale)
PHASE_COMPLETED → _richiedi_decisione_progressiva()      [controllore]
      → controllore.rivalutatore = ciclo_ponte.richiedi_rivalutazione  [shell:1773]
      → thread: plan_next_phase()                         ← chiamata 2, 3, … a Gemma
      → coda _decisioni_progressive
      → _applica_decisioni_progressive()                  [controllore:1438,1529]
            ├─ continua  → append_phase()  (repeated_phase / phase_limit / goal_mismatch → cancel)
            ├─ completato → finish_after_phase → COMPLETATO
            └─ invalido  → retry (max 3) → "attività in sospeso"
      │
      ▼
TAB AZIONI: _aggiorna_azione() ramo progressivo  [finestra Qt:1754-1866]
  phase_number, phase_goal, completed_steps, contatore "x/y", "attesa di decisione"
```

**Conteggio dei richiami (tutto il repository):**

| simbolo | def | chiamate |
|---|---|---|
| `start_staged` | 1 | 7 |
| `append_phase` | 1 | 9 |
| `plan_next_phase` | 1 | 1 |
| `_richiedi_decisione_progressiva` | 1 | 3 |
| `_applica_decisioni_progressive` | 1 | 1 |
| `_phase_matches_goal` / `_phase_similarity` | 1 / 1 | 6 / 2 |
| `wait_staged_for_emi` / `resume_staged_decision` | 1 / 1 | 1 / 1 |
| stato/decisioni nel Controllore (`_decisione*`) | — | **38 occorrenze** |
| stati `IN_ATTESA_DI_DECISIONE` / `WAITING_EMI` / `decision_display` in `isola_azioni` | — | 17 |

---

## 1. Funzioni da SOSTITUIRE (sistema progressivo)

| funzione | file:riga | ruolo oggi | test che la citano |
|---|---|---|---|
| `start_staged()` | `isola_azioni.py:604` | episodio a fasi con `posizione_emi`, `ritorno`, `staged` | `test_afk`, `test_condivisa`, `test_pannelli`, `test_problemi` |
| `append_phase()` | `isola_azioni.py` | aggiunge la fase successiva + gate `_phase_matches_goal`/`_phase_similarity`/`phase_limit` | `test_afk`, `test_condivisa`, `test_pannelli`, `test_problemi` |
| `wait_staged_for_emi()`, `resume_staged_decision()` | `isola_azioni.py` | chiarimento progressivo (attesa di Emi) | nessuno |
| `plan_next_phase()` | `isola_pianificatore.py` | chiamata 2+ a Gemma per la fase seguente | `test_afk`, `test_h24` |
| `_richiedi_decisione_progressiva()` | `isola_controllore.py` | accoda la richiesta di rivalutazione | `test_h24` |
| `_applica_decisioni_progressive()` | `isola_controllore.py:1356` | applica la decisione (cancel su `goal_mismatch`) | `test_pannelli` |
| coda `_decisioni_progressive` + `_decisione_sospesa/_richiesta_id/_fallimenti/_ritenta` | `isola_controllore.py` | stato di attesa fra una fase e l'altra | (statici in `test_h24`, `test_problemi`) |
| ramo progressivo di `_inoltra()` | `isola_controllore.py:3085-3100` | `prepara_ritorno(aggiungi=False)` + `start_staged` + `append_phase` | `test_condivisa` (sez. 1) |
| ramo progressivo di `_aggiorna_azione()` | `isola_finestra_qt_modificato.py:1754-1880` | fasi, numerazione, contatori `x/y`, passaggi completati | `test_fumetti` (6a-6d), `test_pannelli` |
| stati/campi `staged`, `phase_number`, `phase_goal`, `completed_phases`, `finish_after_phase`, `decision_display`, `IN_ATTESA_DI_DECISIONE` | `isola_azioni.py` | ciclo di vita per fasi | — |
| branca «chiarimento progressivo» di `_inoltra()` (`judge_reply`) | `isola_controllore.py:~3020` | domanda di Emi nel mezzo di una fase | `test_afk`, `test_h24` (solo presenza) |

## 2. Funzioni da MANTENERE

| area | funzioni | motivo |
|---|---|---|
| **chat / ingresso unico** | `_inoltra()` (nel suo insieme), `_chat()`, `gate_presenza()`, `_voce_isola()`, `_parla_in_chat()` | flussi di Emi invariati |
| **motore azioni (nucleo)** | `start_generated()`, `begin_current_step()`, `complete_current_step()`, `advance()`, `_complete_episode()`, `_step_from_plan()`, `current_view()`, `_aggiorna_stanza()`, `_aggiorna_matrice()` | esecuzione reale con durate vere; è già «un passo alla volta» |
| **AFK** | `start_afk()` (0.11.0), `_iniziativa()`, `decidi_afk()` | **è già il modello a decisione singola**: va Riusato, non duplicato |
| **posizioni** | `leggi_presenza()`, `componi_stato()`, `scrivi_posizione()`, `percezione_sonora()`, `registra_spostamento_emi()`, `resolve_house_room()` | regole della casa intatte |
| **memoria** | `_salva_resoconto()`, `registro_azioni()`, `contesto_assenza()`, `ORIGINE_AFK` + `registra_decisione_afk()` | resoconti e decisioni AFK |
| **H24 / autonomia** | `richiedi_iniziativa()`, `_emi_attivo()`, `_sospendi_se_autonomo()`, `_avanza_azioni()`, sospensione/riprresa | invariati |
| **attività condivisa** | `leggi_attivita_condivisa()`, `chiudi_attivita_condivisa()`, `segna_passaggio_attivita()`, `dichiara_conclusione()`, `_salva_attivita_condivisa()` | il residuo si scrive **alla fine dell'episodio**: funziona anche con decisione singola |
| **rumore** | `_pianifica_rumore()` + rivalivazione dello stimolo | già autonomo, con doppio controllo |

## 3. Funzioni obsolete ELIMINABILI (dopo la migrazione e l'aggiornamento dei test)

`append_phase()` · `_phase_matches_goal()` · `_phase_similarity()` · `MAX_PROGRESSIVE_PHASES` · `_richiedi_decisione_progressiva()` · `_applica_decisioni_progressive()` · coda `_decisioni_progressive` + i 4 flag `_decisione_*` · `wait_staged_for_emi()` · `resume_staged_decision()` · `plan_next_phase()` · campi `staged/phase_number/phase_goal/completed_phases/finish_after_phase/decision_display` · stato `IN_ATTESA_DI_DECISIONE` · `start_staged()` (se sostituito dal nuovo avvio a decisione singola) · branca «chiarimento progressivo» + `judge_reply()` (se non serve ad altro).

**Impatto sui test (da aggiornare, non da cancellare):** `test_condivisa` (2d-2f, 4h), `test_problemi` (2a-2f), `test_afk` (4h, 4i), `test_h24` (`plan_next_phase`, `_richiedi_decisione_progressiva`, `IN_ATTESA_DI_DECISIONE`), `test_p6` (`plan_next_phase`), `test_pannelli` (molte asserzioni statiche sul ramo progressivo e su `_applica_decisioni_progressive`).

**Non eliminare:** `isola_azioni.py` e `isola_controllore.py` restano **necessari** (nucleo del motore, chat, memoria, H24): si rimuovono solo i metodi della tabella sopra.

## 4. Nuovo flusso proposto

```
richiesta di Emi / rumore / iniziativa AFK
  └─ UNA sola chiamata a Gemma:
        • Emi   → plan_action(fase_progressiva=FALSE)  [o equivalente a decisione unica]
        • rumore→ plan_action(origine="percezione ambientale")
        • AFK   → decidi_afk()                          [già fatto]
     Gemma restituisce: {azione, obiettivo, passi[…], frase?}  oppure {azione:false}
  └─ avvio: start_decisione(goal, descrizione/frase, condivisa, posizione_emi)
            (un solo passo corrente — come start_afk, generalizzato)
  └─ esecuzione: begin/complete_current_step (durata reale) → _complete_episode
  └─ NIENTE fase successiva, NIENTE rivalutazione, NIENTE coda decisioni
  └─ nuova richiesta di Emi: l'episodio corrente viene annullato o messo in
     sospeso (come già avviene per i messaggi durante un'azione) e la NUOVA
     decisione sostituisce quella precedente nel TAB
TAB AZIONI: una sola riga compiuta — attività attuale + frase di Gemma.
            Nessuna numerazione, nessun contatore, nessun passaggio in attesa.
```

## 5. Rischi individuati

**Movimento / posizione (§3 del richiesto)**
1. **`posizione_emi` letta una sola volta**: `isola_controllore.py:2982` la legge **prima** di `plan_action` (decine di secondi) e la usa a `:3086` (`prepara_ritorno`) e `:3091` (`start_staged`). Se Emi si muove durante l'elaborazione, il valore è **superato** → è la causa più probabile del **ritorno automatico a una stanza non più giusta**. *Correzione minima:* rileggere `leggi_presenza()` **dopo** `plan_action`, subito prima di decidere il rientro.
2. **`prepara_ritorno(aggiungi=False)`** (riga 661): in modalità progressiva restituisce la stanza di ritorno **senza inserirla** («ritorno rinviato a fase finale»). Con decisione singola **non esiste più una fase finale**: bisogna scegliere esplicitamente (inserire il rientro nel piano unico **oppure** non prevederlo) — altrimenti il ritorno non avverrebbe mai, oppure resterebbe un `ritorno` orfano nello stato.
3. **Un solo spostamento per richiesta**: oggi il rientro è un passo `muovi` aggiunto; con decisione singola il piano è composto da una volta sola → verificare che **non** parta un secondo movimento (rientro duplicato).
4. **Percezioni obsolete/duplicate**: `_pianifica_rumore` (shell:830) **già rivalida** lo stimolo dopo `plan_action` (`percezione_sonora()` deve ancora dare stimolo) e c'è la finestra `_rumore_ripresa_da`. Rischio residuo: **un solo stimolo per movimento** — va verificato che `ultimo_evento_ambientale()` non riemetta lo stesso evento a ogni tick.

**Percezione sonora / collegamento UI (§4 del richiesto) — VERIFICATO**
- `registra_spostamento_emi()` è chiamato **solo** da `isola_ui.py:1103-1105`, cioè dalla finestra **CustomTkinter RETIRATA**. La **finestra Qt non lo chiama**: scrive la posizione (`scrivi_posizione`, Qt:1443) ma **non registra l'evento di movimento** → `eventi_ambientali()` resta vuoto e `percezione_sonora()` cade sul fallback `p.emi` (stanza **attuale** di Emi) invece della **provenienza**. **Collegamento UI Qt → `registra_spostamento_emi` MANCANTE.**
- Conseguenza: con click di Emi, la provenienza del rumore non è disponibile e ogni movimento può essere percepito due volte (provenienza attuale + evento successivo).
- Classificazione richiesta: **movimento volontario di Emi** = click Qt → `scrivi_posizione` (+ `registra_spostamento_emi`, da aggiungere); **rumore ambientale reale** = `percezione_sonora()` solo se `stato == DIVERSE` e c'è un evento/stimolo valido; **iniziativa autonoma** = `start_generated/requester="isola"` (nessun rumore).

**AFK (§5)** — `start_afk()` + `decidi_afk()` **sono già il modello a decisione singola**: il rischio è solo di **non duplicarli** (riusare lo stesso percorso) e di non rompere la registrazione `ORIGINE_AFK`.

**Attività condivise (§5)** — `_salva_attivita_condivisa()` scrive il residuo **alla fine di ogni episodio** (sia `GENERATA` sia il ramo `fase_finale`): con decisione singola lo scrittorio va **spostato/unificato** su un unico punto di fine episodio, altrimenti il residuo smette di essere aggiornato e `contesto_assenza()`/`registro_azioni()` perdono l'avanzamento. Il `passaggio` e la chiusura esplicita restano invariati.

**Rischi minori:** perdita del gate `_phase_matches_goal` (più nessun controllo di pertinenza fra fasi — non serve più, ma va compensato dal fatto che la decisione è unica); `judge_reply`/chiarimento progressivo diventa orfano; 4 suite di test da aggiornare.

## 6. Test previsti (preparati, NON eseguiti)

| # | scenario | cosa verificherà |
|---|---|---|
| T1 | Emi e Isola in cucina, richiesta «andiamo in soggiorno» | **uno** spostamento, posizione aggiornata una volta, nessun ritorno automatico non richiesto, **una** risposta in chat |
| T2 | Emi cambia stanza **mentre Gemma sta elaborando** | la posizione di Emi riletta **dopo** `plan_action`: nessun rientro su stanza superata |
| T3 | movimento autonomo di Isola dopo un rumore | stimolo rivalidato, **nessun** movimento aggiuntivo da percezione duplicata, saluto spontaneo invariato |
| T4 | attività condivisa fra Emi e Isola | residuo riscritto a fine episodio con decisione singola, H24/`contesto_assenza` invariati |
| T5 | iniziativa autonoma AFK | `decidi_afk` + `start_afk` invariati, registrazione `ORIGINE_AFK` invariata |
| T6 | nuova attività che sostituisce quella precedente nel TAB | il TAB mostra **solo** la decisione corrente, senza numerazione/contatori/cronologia |

## 7. Cosa NON verrà toccato (vincoli confermati)

Nessun nuovo motore cognitivo, nessun livello di pianificazione, nessun prompt
della chat modificato, `isola_llm.py` e le priorità intatti, regole della casa e
aggiornamento reale della posizione conservati, H24/AFK/memoria/desideri/
intuizioni/conversazione preservati. `isola_azioni.py` e `isola_controllore.py`
**non** vengono eliminati: solo i metodi della sez. 1, e **dopo** l'aggiornamento
dei test che li citano.

---

## 8. Stato

**Analisi presentata, nessuna modifica effettuata.** In attesa dell'approvazione
per procedere con: (1) nuovo flusso a decisione singola, (2) correzione del
ritorno automatico e della lettura della posizione di Emi, (3) collegamento
UI Qt → `registra_spostamento_emi()`, (4) rimodellazione del TAB Azioni,
(5) aggiornamento dei test (T1-T6) e delle suite che citano le funzioni
progressive.

**Test eseguiti per questa fase: nessuno** (fase di analisi). Restano valide le
esecuzioni precedenti: 612 verifiche verdi + `test_pannelli` 833/13 preesistenti.

---

# VERIFICA importato da github.com/riflettosamente/isola (18-12-2026)

> **Archivio.** Testo di `docs/VERIFICA.md` come arrivato dal repository
> importato (analisi della revisione architetturale TAB Azioni, con l'aggiunta
> di lavoro successivo). Sostituito dalla valutazione delle modifiche.

# VERIFICA — Revisione architetturale TAB Azioni: analisi preliminare (nessuna modifica)

**Data:** 16-12-2026 · **SOLO ANALISI — nessun file sorgente modificato, nessun test eseguito per questa revisione.**
**In attesa del via per procedere alle modifiche** (come richiesto: non si inizia finché questa analisi non è presentata).

> **Archivio.** I report precedenti sono in `docs/VERIFICA_archivio.md`, invariati.

---

## 0. Sistema progressivo attuale — flusso ricostruito dal codice

```
_inoltra()                                    [isola_controllore.py:3049]
  plan_action(..., fase_progressiva=True)     ← chiamata 1 a Gemma
  prepara_ritorno(..., aggiungi=False)        ← rientro RINVIATO a una "fase finale"
  start_staged(goal, requester="emi", posizione_emi, ritorno)
  append_phase(outcome)                       ← prima fase (controllo _phase_matches_goal)
      │
      ▼  passi eseguiti (begin/complete_current_step, durata reale)
PHASE_COMPLETED → _richiedi_decisione_progressiva()      [controllore]
      → controllore.rivalutatore = ciclo_ponte.richiedi_rivalutazione  [shell:1773]
      → thread: plan_next_phase()                         ← chiamata 2, 3, … a Gemma
      → coda _decisioni_progressive
      → _applica_decisioni_progressive()                  [controllore:1438,1529]
            ├─ continua  → append_phase()  (repeated_phase / phase_limit / goal_mismatch → cancel)
            ├─ completato → finish_after_phase → COMPLETATO
            └─ invalido  → retry (max 3) → "attività in sospeso"
      │
      ▼
TAB AZIONI: _aggiorna_azione() ramo progressivo  [finestra Qt:1754-1866]
  phase_number, phase_goal, completed_steps, contatore "x/y", "attesa di decisione"
```

**Conteggio dei richiami (tutto il repository):**

| simbolo | def | chiamate |
|---|---|---|
| `start_staged` | 1 | 7 |
| `append_phase` | 1 | 9 |
| `plan_next_phase` | 1 | 1 |
| `_richiedi_decisione_progressiva` | 1 | 3 |
| `_applica_decisioni_progressive` | 1 | 1 |
| `_phase_matches_goal` / `_phase_similarity` | 1 / 1 | 6 / 2 |
| `wait_staged_for_emi` / `resume_staged_decision` | 1 / 1 | 1 / 1 |
| stato/decisioni nel Controllore (`_decisione*`) | — | **38 occorrenze** |
| stati `IN_ATTESA_DI_DECISIONE` / `WAITING_EMI` / `decision_display` in `isola_azioni` | — | 17 |

---

## 1. Funzioni da SOSTITUIRE (sistema progressivo)

| funzione | file:riga | ruolo oggi | test che la citano |
|---|---|---|---|
| `start_staged()` | `isola_azioni.py:604` | episodio a fasi con `posizione_emi`, `ritorno`, `staged` | `test_afk`, `test_condivisa`, `test_pannelli`, `test_problemi` |
| `append_phase()` | `isola_azioni.py` | aggiunge la fase successiva + gate `_phase_matches_goal`/`_phase_similarity`/`phase_limit` | `test_afk`, `test_condivisa`, `test_pannelli`, `test_problemi` |
| `wait_staged_for_emi()`, `resume_staged_decision()` | `isola_azioni.py` | chiarimento progressivo (attesa di Emi) | nessuno |
| `plan_next_phase()` | `isola_pianificatore.py` | chiamata 2+ a Gemma per la fase seguente | `test_afk`, `test_h24` |
| `_richiedi_decisione_progressiva()` | `isola_controllore.py` | accoda la richiesta di rivalutazione | `test_h24` |
| `_applica_decisioni_progressive()` | `isola_controllore.py:1356` | applica la decisione (cancel su `goal_mismatch`) | `test_pannelli` |
| coda `_decisioni_progressive` + `_decisione_sospesa/_richiesta_id/_fallimenti/_ritenta` | `isola_controllore.py` | stato di attesa fra una fase e l'altra | (statici in `test_h24`, `test_problemi`) |
| ramo progressivo di `_inoltra()` | `isola_controllore.py:3085-3100` | `prepara_ritorno(aggiungi=False)` + `start_staged` + `append_phase` | `test_condivisa` (sez. 1) |
| ramo progressivo di `_aggiorna_azione()` | `isola_finestra_qt_modificato.py:1754-1880` | fasi, numerazione, contatori `x/y`, passaggi completati | `test_fumetti` (6a-6d), `test_pannelli` |
| stati/campi `staged`, `phase_number`, `phase_goal`, `completed_phases`, `finish_after_phase`, `decision_display`, `IN_ATTESA_DI_DECISIONE` | `isola_azioni.py` | ciclo di vita per fasi | — |
| branca «chiarimento progressivo» di `_inoltra()` (`judge_reply`) | `isola_controllore.py:~3020` | domanda di Emi nel mezzo di una fase | `test_afk`, `test_h24` (solo presenza) |

## 2. Funzioni da MANTENERE

| area | funzioni | motivo |
|---|---|---|
| **chat / ingresso unico** | `_inoltra()` (nel suo insieme), `_chat()`, `gate_presenza()`, `_voce_isola()`, `_parla_in_chat()` | flussi di Emi invariati |
| **motore azioni (nucleo)** | `start_generated()`, `begin_current_step()`, `complete_current_step()`, `advance()`, `_complete_episode()`, `_step_from_plan()`, `current_view()`, `_aggiorna_stanza()`, `_aggiorna_matrice()` | esecuzione reale con durate vere; è già «un passo alla volta» |
| **AFK** | `start_afk()` (0.11.0), `_iniziativa()`, `decidi_afk()` | **è già il modello a decisione singola**: va Riusato, non duplicato |
| **posizioni** | `leggi_presenza()`, `componi_stato()`, `scrivi_posizione()`, `percezione_sonora()`, `registra_spostamento_emi()`, `resolve_house_room()` | regole della casa intatte |
| **memoria** | `_salva_resoconto()`, `registro_azioni()`, `contesto_assenza()`, `ORIGINE_AFK` + `registra_decisione_afk()` | resoconti e decisioni AFK |
| **H24 / autonomia** | `richiedi_iniziativa()`, `_emi_attivo()`, `_sospendi_se_autonomo()`, `_avanza_azioni()`, sospensione/riprresa | invariati |
| **attività condivisa** | `leggi_attivita_condivisa()`, `chiudi_attivita_condivisa()`, `segna_passaggio_attivita()`, `dichiara_conclusione()`, `_salva_attivita_condivisa()` | il residuo si scrive **alla fine dell'episodio**: funziona anche con decisione singola |
| **rumore** | `_pianifica_rumore()` + rivalivazione dello stimolo | già autonomo, con doppio controllo |

## 3. Funzioni obsolete ELIMINABILI (dopo la migrazione e l'aggiornamento dei test)

`append_phase()` · `_phase_matches_goal()` · `_phase_similarity()` · `MAX_PROGRESSIVE_PHASES` · `_richiedi_decisione_progressiva()` · `_applica_decisioni_progressive()` · coda `_decisioni_progressive` + i 4 flag `_decisione_*` · `wait_staged_for_emi()` · `resume_staged_decision()` · `plan_next_phase()` · campi `staged/phase_number/phase_goal/completed_phases/finish_after_phase/decision_display` · stato `IN_ATTESA_DI_DECISIONE` · `start_staged()` (se sostituito dal nuovo avvio a decisione singola) · branca «chiarimento progressivo» + `judge_reply()` (se non serve ad altro).

**Impatto sui test (da aggiornare, non da cancellare):** `test_condivisa` (2d-2f, 4h), `test_problemi` (2a-2f), `test_afk` (4h, 4i), `test_h24` (`plan_next_phase`, `_richiedi_decisione_progressiva`, `IN_ATTESA_DI_DECISIONE`), `test_p6` (`plan_next_phase`), `test_pannelli` (molte asserzioni statiche sul ramo progressivo e su `_applica_decisioni_progressive`).

**Non eliminare:** `isola_azioni.py` e `isola_controllore.py` restano **necessari** (nucleo del motore, chat, memoria, H24): si rimuovono solo i metodi della tabella sopra.

## 4. Nuovo flusso proposto

```
richiesta di Emi / rumore / iniziativa AFK
  └─ UNA sola chiamata a Gemma:
        • Emi   → plan_action(fase_progressiva=FALSE)  [o equivalente a decisione unica]
        • rumore→ plan_action(origine="percezione ambientale")
        • AFK   → decidi_afk()                          [già fatto]
     Gemma restituisce: {azione, obiettivo, passi[…], frase?}  oppure {azione:false}
  └─ avvio: start_decisione(goal, descrizione/frase, condivisa, posizione_emi)
            (un solo passo corrente — come start_afk, generalizzato)
  └─ esecuzione: begin/complete_current_step (durata reale) → _complete_episode
  └─ NIENTE fase successiva, NIENTE rivalutazione, NIENTE coda decisioni
  └─ nuova richiesta di Emi: l'episodio corrente viene annullato o messo in
     sospeso (come già avviene per i messaggi durante un'azione) e la NUOVA
     decisione sostituisce quella precedente nel TAB
TAB AZIONI: una sola riga compiuta — attività attuale + frase di Gemma.
            Nessuna numerazione, nessun contatore, nessun passaggio in attesa.
```

## 5. Rischi individuati

**Movimento / posizione (§3 del richiesto)**
1. **`posizione_emi` letta una sola volta**: `isola_controllore.py:2982` la legge **prima** di `plan_action` (decine di secondi) e la usa a `:3086` (`prepara_ritorno`) e `:3091` (`start_staged`). Se Emi si muove durante l'elaborazione, il valore è **superato** → è la causa più probabile del **ritorno automatico a una stanza non più giusta**. *Correzione minima:* rileggere `leggi_presenza()` **dopo** `plan_action`, subito prima di decidere il rientro.
2. **`prepara_ritorno(aggiungi=False)`** (riga 661): in modalità progressiva restituisce la stanza di ritorno **senza inserirla** («ritorno rinviato a fase finale»). Con decisione singola **non esiste più una fase finale**: bisogna scegliere esplicitamente (inserire il rientro nel piano unico **oppure** non prevederlo) — altrimenti il ritorno non avverrebbe mai, oppure resterebbe un `ritorno` orfano nello stato.
3. **Un solo spostamento per richiesta**: oggi il rientro è un passo `muovi` aggiunto; con decisione singola il piano è composto da una volta sola → verificare che **non** parta un secondo movimento (rientro duplicato).
4. **Percezioni obsolete/duplicate**: `_pianifica_rumore` (shell:830) **già rivalida** lo stimolo dopo `plan_action` (`percezione_sonora()` deve ancora dare stimolo) e c'è la finestra `_rumore_ripresa_da`. Rischio residuo: **un solo stimolo per movimento** — va verificato che `ultimo_evento_ambientale()` non riemetta lo stesso evento a ogni tick.

**Percezione sonora / collegamento UI (§4 del richiesto) — VERIFICATO**
- `registra_spostamento_emi()` è chiamato **solo** da `isola_ui.py:1103-1105`, cioè dalla finestra **CustomTkinter RETIRATA**. La **finestra Qt non lo chiama**: scrive la posizione (`scrivi_posizione`, Qt:1443) ma **non registra l'evento di movimento** → `eventi_ambientali()` resta vuoto e `percezione_sonora()` cade sul fallback `p.emi` (stanza **attuale** di Emi) invece della **provenienza**. **Collegamento UI Qt → `registra_spostamento_emi` MANCANTE.**
- Conseguenza: con click di Emi, la provenienza del rumore non è disponibile e ogni movimento può essere percepito due volte (provenienza attuale + evento successivo).
- Classificazione richiesta: **movimento volontario di Emi** = click Qt → `scrivi_posizione` (+ `registra_spostamento_emi`, da aggiungere); **rumore ambientale reale** = `percezione_sonora()` solo se `stato == DIVERSE` e c'è un evento/stimolo valido; **iniziativa autonoma** = `start_generated/requester="isola"` (nessun rumore).

**AFK (§5)** — `start_afk()` + `decidi_afk()` **sono già il modello a decisione singola**: il rischio è solo di **non duplicarli** (riusare lo stesso percorso) e di non rompere la registrazione `ORIGINE_AFK`.

**Attività condivise (§5)** — `_salva_attivita_condivisa()` scrive il residuo **alla fine di ogni episodio** (sia `GENERATA` sia il ramo `fase_finale`): con decisione singola lo scrittorio va **spostato/unificato** su un unico punto di fine episodio, altrimenti il residuo smette di essere aggiornato e `contesto_assenza()`/`registro_azioni()` perdono l'avanzamento. Il `passaggio` e la chiusura esplicita restano invariati.

**Rischi minori:** perdita del gate `_phase_matches_goal` (più nessun controllo di pertinenza fra fasi — non serve più, ma va compensato dal fatto che la decisione è unica); `judge_reply`/chiarimento progressivo diventa orfano; 4 suite di test da aggiornare.

## 6. Test previsti (preparati, NON eseguiti)

| # | scenario | cosa verificherà |
|---|---|---|
| T1 | Emi e Isola in cucina, richiesta «andiamo in soggiorno» | **uno** spostamento, posizione aggiornata una volta, nessun ritorno automatico non richiesto, **una** risposta in chat |
| T2 | Emi cambia stanza **mentre Gemma sta elaborando** | la posizione di Emi riletta **dopo** `plan_action`: nessun rientro su stanza superata |
| T3 | movimento autonomo di Isola dopo un rumore | stimolo rivalidato, **nessun** movimento aggiuntivo da percezione duplicata, saluto spontaneo invariato |
| T4 | attività condivisa fra Emi e Isola | residuo riscritto a fine episodio con decisione singola, H24/`contesto_assenza` invariati |
| T5 | iniziativa autonoma AFK | `decidi_afk` + `start_afk` invariati, registrazione `ORIGINE_AFK` invariata |
| T6 | nuova attività che sostituisce quella precedente nel TAB | il TAB mostra **solo** la decisione corrente, senza numerazione/contatori/cronologia |

## 7. Cosa NON verrà toccato (vincoli confermati)

Nessun nuovo motore cognitivo, nessun livello di pianificazione, nessun prompt
della chat modificato, `isola_llm.py` e le priorità intatti, regole della casa e
aggiornamento reale della posizione conservati, H24/AFK/memoria/desideri/
intuizioni/conversazione preservati. `isola_azioni.py` e `isola_controllore.py`
**non** vengono eliminati: solo i metodi della sez. 1, e **dopo** l'aggiornamento
dei test che li citano.

---

## 8. Stato dell'implementazione

**Implementazione preparata sul ramo `fix/tab-azioni-decisione-unica`.**
Non è stata modificata `main`. Il flusso standard delle richieste di Emi
usa ora una sola decisione di `plan_action()` e avvia il piano completo con
`start_generated()`. I passi restano nel motore soltanto per l'esecuzione
fisica simulata; il TAB Azioni mostra la frase completa di Gemma e l'attività,
senza fasi, liste o contatori.

### File modificati

- `isola_pianificatore.py` — versione 0.14.0: campo `frase` nel piano,
  validazione con minimo di un passo e frase destinata al TAB Azioni.
- `isola_azioni.py` — versione 0.12.0: conserva `frase` nell'episodio;
  `cancel()` salva prima il residuo dell'attività condivisa.
- `isola_controllore.py` — versione 1.0.0: non avvia più episodi staged
  per le richieste normali; rilegge le posizioni dopo Gemma; una nuova
  richiesta operativa sostituisce l'episodio precedente sotto il lock
  di avanzamento. La posizione di Isola viene riletta dopo Gemma; nessun
  rientro automatico viene aggiunto al piano. I messaggi conversazionali
  lasciano proseguire l'attività.
- `isola_finestra_qt_modificato.py` — versione 1.0.0: TAB Azioni compatto,
  con una sola attività e la frase di Gemma; registra i cambi stanza di Emi.
- `isola_posizioni.py` — versione 0.5.0: un solo evento di movimento
  pendente; evento superato o consumato non viene riproposto; lo stimolo
  sonoro è localizzato nella stanza di arrivo.
- `isola_customtkinter.pyw` — versione 1.6.0: rivalida e consuma l'evento
  sonoro una sola volta; se esiste già un episodio attivo, il rumore non
  avvia un secondo movimento.

### Codice progressivo legacy

Le funzioni `start_staged()`, `append_phase()`, `plan_next_phase()`,
`_applica_decisioni_progressive()` e i relativi campi sono ancora presenti
per compatibilità con i vecchi episodi e con le suite statiche. Il nuovo
percorso standard non li invoca. La rimozione definitiva è rinviata a una
pulizia successiva, dopo aver aggiornato e verificato le suite che li
riferiscono. Gli episodi staged legacy in stato `IN_ATTESA_DI_DECISIONE`
non vengono più rivalutati automaticamente.

### Verifiche e limiti

- Verificata staticamente la presenza del nuovo avvio `start_generated()`
  e l'assenza di `start_staged()` nel ramo standard di `_inoltra()`.
- Verificata la rilettura della posizione dopo la chiamata a Gemma.
- Un episodio richiesto da Emi viene sospeso durante la classificazione di
  un nuovo messaggio; se Gemma riconosce conversazione, viene ripreso con
  compensazione del tempo. Se riconosce una nuova azione, viene sostituito.
- Verificato il collegamento Qt → `registra_spostamento_emi()`.
- Verificato il consumo dell'evento sonoro dopo decisione, stimolo scaduto
  o presenza di un episodio già attivo.
- Verificato che il residuo condiviso venga aggiornato prima di passare
  il contesto della nuova decisione a Gemma e conservato anche alla
  cancellazione dell'episodio precedente.
- Il Pianificatore imposta `imprevisto: null`: nessun episodio operativo
  apre un secondo ciclo di decisione o resta sospeso in attesa di una fase.
- Quando una nuova richiesta sostituisce un'iniziativa AFK, il Controllore
  azzera il latch di sospensione precedente: la nuova azione di Emi può
  iniziare subito e non eredita il blocco dell'attività autonoma.
- L'ID dell'episodio viene marcato come già risposto prima della chiamata
  chat, così il tick non può anticipare una seconda battuta mentre Gemma
  sta ancora formulando la risposta.
- Nessun workflow GitHub Actions è configurato per questo commit.
- **Non eseguiti** `py_compile`, test automatici locali o prove con LM Studio.
  I numeri delle suite precedenti (612 verifiche verdi e 833/13 in
  `test_pannelli`) non sono attribuibili a questa implementazione.

### Prove PC ancora necessarie

| # | scenario | risultato atteso |
|---|---|---|
| T1 | Emi e Isola in cucina, richiesta «andiamo in soggiorno» | un solo episodio, nessun ritorno automatico |
| T2 | Emi cambia stanza mentre Gemma elabora | nessun uso della posizione precedente |
| T3 | click stanza durante un'attività già avviata | evento consumato, nessun secondo movimento |
| T4 | Emi si sposta senza chiedere un'azione | un solo stimolo verso la stanza di arrivo, se Isola è altrove |
| T5 | attività condivisa interrotta da una nuova richiesta | residuo precedente conservato |
| T6 | messaggio conversazionale durante un'attività | chat normale, attività invariata |
| T7 | nuova richiesta operativa durante un'attività | episodio precedente annullato e sostituito |
| T8 | iniziativa AFK | decisione AFK, memoria e silenzio in chat invariati |

**Stato:** implementazione sul ramo dedicato, in attesa di revisione e prove
automatiche/runtime. Nessuna dichiarazione di test superati per questa fase.

---

# CONTROLLO MODIFICHE E VALUTAZIONE (18-12-2026)

> **Archivio.** Testo di `docs/VERIFICA.md` COME ERA prima della diagnosi del
> tool calling (Isola, vai in Cucina). Testo invariato.

# VERIFICA — Controllo delle modifiche dall'ultimo aggiornamento e valutazione

**Data:** 18-12-2026 · **solo analisi e verifica: nessun sorgente modificato in questo giro · nessuna prova runtime con LM Studio.**

> **Archivio.** I report precedenti (analisi TAB Azioni inclusa) sono in
> `docs/VERIFICA_archivio.md`, invariati.

---

## 0. Perimetro del controllo

| cosa | esito |
|---|---|
| Nuovi commit upstream rispetto all'import (`248b2d3`) | **nessuno** — HEAD invariato |
| Fedeltà dell'import: albero del repo vs `isola/` | **identico** per tutti i 22 moduli (`diff -rq`: differiscono solo `VERIFICA.md`, `ROADMAP_ISOLA.md`, `docs/`, `tests/`, che ho mappato nei percorsi del progetto) |
| Storia disponibile | 30 commit, da `a0a06b6` a `248b2d3` |
| Fonti usate per la valutazione | `docs/ROADMAP_ISOLA.md` (registro operativo), `docs/VERIFICA_MENTE_CORPO_CHAT.md`, `VERIFICA_MEMORYVISION_JFIF.md`, `VERIFICA_MEMORYVISION_ROUTING.md`, lettura diretta dei sorgenti, `git log` |

---

## 1. Cosa è cambiato rispetto al mio ultimo report

### 1.1 Migrazione «mente-corpo» (tema dominante, 9 commit)

- **Il Controllore è il decisore; il Pianificatore è solo fallback.** `isola_controllore.py:44` — *«Il normale messaggio di Emi non passa più da `plan_action()` prima della…»*; `:55` — *«Le richieste di Emi usano una sola `plan_action()` e `start_generated()`»*; `isola_pianificatore.py:10` — *«…del CicloPonte non intercettati dal Controllore»*. Coerente con la ROADMAP §3: *«Nel runtime Qt il Pianificatore non è il decisore di Isola»*.
- **Le decisioni AFK/H24 sono uscite dalla shell.** Non esistono più `def richiedi_iniziativa`, `def decidi_afk`, `def _iniziativa` **nessuna** in `isola_customtkinter.pyw` (0 def). Nuove porte nel Controllore: `_avvia_turno_iniziativa()` (`:1843`), `decidi_iniziativa_autonoma()` (`:1993`), `_iniziativa_autonoma()` (`:2936`). La decisione avviene **nel turno cognitivo interno di `Conversazione`** (ora locale, fascia, posizione, contesto), come da ROADMAP §1.
- **Le fasi progressive non passano più dal Pianificatore.** `plan_next_phase()` **non è più chiamato** (solo 2 occorrenze, entrambe in commenti: `isola_controllore.py:25`, shell `:26`). Al suo posto: **strumento `decidi_prossima_fase`** registrato in shell `:1504` → `controllore.decidi_prossima_fase` (`:3426`). **`_applica_decisioni_progressive` è sparito del tutto** (0 def, 0 chiamate); `_richiedi_decisione_progressiva()` **resta** (`:1462`, chiamato `:1796` e `:2878`).

### 1.2 Due miei rilievi risolti (quelli della mia analisi)

| mio rilievo | correzione trovata | evidenza |
|---|---|---|
| **UI Qt non registrava i movimenti di Emi** → `percezione_sonora()` cadeva sul fallback | la finestra Qt ora chiama `registra_spostamento_emi()` | `isola_finestra_qt_modificato.py:1455-1456` |
| **Percezioni duplicate/obsolete** (un evento riemesso a ogni tick) | **un solo evento pendente**, con lock | `isola_posizioni.py:201` *«un solo movimento reale ancora percepibile»*, `:224-225` `_EVENTI[:] = [evento]` + `_EVENTI_LOCK`, versione `0.5.0` |

### 1.3 Altre modifiche

- **Nuovo modulo** `isola/isola_validazione_piano.py` (`validate_plan`, `sanitize_step`, `sanitize_ripresa`, `sanitize_judgement`) estratto da Pianificatore/Controllore, con test dedicato `tests/test_isola_validazione_piano.py` (unittest).
- **Pulizia legacy**: `1bdf35b` rimuove le decisioni legacy dal Pianificatore · `ebc5439` pulisce il fallback del CicloPonte · `e0deff3` completa la rimozione del vecchio corpo di ripresa · `e79446c` chiarisce i metodi legacy non più usati.
- **Ripresa AFK**: `3cf7651` backoff fra tentativi ravvicinati · `7bf7ec2`/`4e78966`/`19093c0` decisione di ripresa trasferita a Isola e registrata come strumento · `d298e6b` correzione di una decisione AFK non valida · `4e7a399` tool delle decisioni autonome monouso.
- **Turni interni serializzati**: `087c7b8`/`6fbd11f` serializzazione del Ponte e dei turni cognitivi · `fa72128` stato dei turni esposto al runtime · `6b9f248` contesto completo preservato nei turni interni · `fc3794a`/`e26e376` messaggi Ponte non consumati durante i turni autonomi.
- **Escaping**: `248b2d3` (ultimo commit) corregge l'escaping delle istruzioni sulle azioni fisiche in `isola_conversazione.py` (2 righe).
- **Documenti nuovi**: `docs/ROADMAP_ISOLA.md` (registro operativo con legenda che distingue test automatici / verifica statica / LM Studio / PC di Emi), `docs/VERIFICA_MENTE_CORPO_CHAT.md`, `docs/VERIFICA_MEMORYVISION_JFIF.md`, `docs/VERIFICA_MEMORYVISION_ROUTING.md`.
- **Reintegrità**: `isola_finestra_qt.py` è di nuovo presente; `motivo_blocco()` è tornato in `isola_cognizione.py`; restano assenti `run_until_blocked()` e i tre `owui_tool_*` (pulizie confermate).

### 1.4 Cosa è sopravvissuto del mio lavoro (verificato)

| mio intervento | stato |
|---|---|
| doppia risposta in chat (`_risposte_chat`, gate in `_avanza_azioni`) | **presente** (4 occorrenze in `isola_controllore.py`) |
| attività condivisa (`leggi_attivita_condivisa`, `chiudi_attivita_condivisa`, `segna_passaggio_attivita`, `dichiara_conclusione`) | **presente** |
| memoria AFK (`ORIGINE_AFK`, `registra_decisione_afk`) | **presente** |
| `start_afk()` (decisione singola AFK) | **presente** (2 occorrenze in `isola_azioni.py`) |
| rimozioni (`run_until_blocked`, 3 `owui_tool_*`) | **confermate assenti** |

---

## 2. Valutazioni

### 2.1 Punti di forza

1. **La direzione è esattamente quella dell'analisi**: un solo decisore (Controllore + turno cognitivo), Pianificatore ridotto a fallback, decisioni AFK/H24 fuori dalla shell. Riduce i due problemi che avevo segnalato (doppio decisore, chiamate ripetute a Gemma per fase).
2. **I miei due rilievi su movimento e rumore sono stati risolti** (registrazione movimenti dalla Qt, unico evento pendente) — erano i punti che avevo classificati come «collegamento mancante» e «percezioni duplicate».
3. **Modulo di validazione estratto e testato** (`isola_validazione_piano.py` + `tests/`): separazione dei vincoli di piano dal decisore, con test unitari propri.
4. **La ROADMAP adotta la disciplina richiesta**: legenda che distingue test automatici / verifica statica / LM Studio / PC, divieto di segnare «completato» solo perché i test stub sono verdi, regola «aggiornare questo stesso documento» — coerente col metodo che avevo ereditato.
5. **Le pulizie confermate** (nessun ritorno di codice morto) e i miei interventi sopravvissuti senza conflitti.

### 2.2 Criticità e rischi

| # | criticità | evidenza | gravità |
|---|---|---|---|
| C1 | **Documentazione stantia nella shell**: lo changelog `1.5.0`/`1.5.1` (testo mio) descrive `_iniziativa()` + `decidi_afk()`, funzioni **non più presenti** (0 `def` in tutta la shell). Chi legge la testata della shell descrive un flusso che non esiste più. | `isola_customtkinter.pyw` (5 occorrenze di `decidi_afk`/`richiedi_iniziativa`, tutte in commenti) | **alta** (inganna chi legge il codice) |
| C2 | **Le nostre 7 suite su 11 non sono allineate**: 4 crash (`AttributeError: 'CicloPonte' object has no attribute 'richiedi_iniziativa'`), 6 falli su stringhe di versione, 2 falli comportamentali (`test_problemi 3a/3b`, `test_p5 T4c`) | esecuzione di `tools/test_*.py` | **alta** (verifica automatica parzialmente cieca) |
| C3 | **1 test del repo fallito**: `test_isola_validazione_piano.test_refusal_is_normalized_and_category_is_allowlisted` si aspetta `condizioni: ['una','due','tre']`, il codice restituisce `['una','due']` | `tests/test_isola_validazione_piano.py:53` | **media** (difetto del repo importato, non dell'import) |
| C4 | **`public/files/` non sincronizzato**: il registro stampa `isola_strumento_memoria_visiva v0.1.0` mentre il codice è `0.3.0`; i download servono i byte vecchi | `tools/registro.py` legge `public/files/`, l'indice sorgenti legge `isola/` | **media** (preview incoerente) |
| C5 | **4 criticità aperte dichiarate nella ROADMAP** e non risolte: C1 gate di presenza senza via di ritorno, C2 gate non uniforme Qt/Ponte OWUI, A1 posizione iniziale di Isola, C3 risposta a episodio in attesa | `docs/ROADMAP_ISOLA.md` §8 | **alta** (bloccanti dichiarati) |
| C6 | **Nessuna prova con LM Studio o sul PC** su nessuno dei cambi di questa serie | ROADMAP §1-§3: tutte le voci restano in «Da verificare sul PC» | **da dichiarare sempre** |

### 2.3 Stato dei test (distinzione esplicita)

**Automatici (eseguiti qui, stub):**

| gruppo | esito |
|---|---|
| `tools/test_ricordi.py` · `tools/test_diag.py` | **79/0 · 37/0** |
| `tools/test_pannelli.py` | **833 OK, 13 FAIL — identici al repository di partenza** |
| `tools/test_fumetti` · `test_memvisiva` · `test_p5` · `test_problemi` · `test_separazione` | falli su **stringhe di versione** (6) + **2 comportamentali** (`test_problemi 3a/3b` sull'avvio in chat, `test_p5 T4c`) |
| `tools/test_afk` · `test_condivisa` · `test_h24` · `test_p6` | **crash**: `richiedi_iniziativa()` non esiste più in `CicloPonte` |
| `tests/test_isola_validazione_piano.py` (repo) | **11 eseguiti, 1 fallito** (C3) |

**Prove reali con LM Studio / finestra / PC di Emi: NON ESEGUITE in questa sessione**
(e la ROADMAP le dichiara tutte ancora aperte). **Non dichiaro quindi verificato
nessun comportamento reale** dei cambi importati.

---

## 3. Raccomandazioni (nessuna eseguita in questo giro)

1. **Riallineare le 7 suite** ai nuovi API: versioni (controllore `1.5.0`, shell `2.3.0`, azioni `0.12.0`, finestra `1.0.0`, posizioni `0.5.0`, pianificatore `0.15.0`), porta H24 nel Controllore (`_avvia_turno_iniziativa`/`decidi_iniziativa_autonoma`), doppia risposta. È il lavoro che rende di nuovo verde la verifica automatica.
2. **Aggiornare il changelog della shell** (C1): le voci `1.5.0`/`1.5.1` vanno riscritte o spostate in archivio, perché descrivono funzioni rimosse.
3. **Sincronizzare `public/files/`** con `isola/` (C4) — attenzione: una copia indiscriminata creerebbe `public/files/isola_finestra_qt.py`, che `test_pannelli:4225` pretende **assente**; serve una sincronizzazione mirata.
4. **Chiudere il test fallito** del modulo di validazione (C3): decidere se `MAX_CONDIZIONI` debba essere 3 (codice) o 2 (test).
5. **Riprendere le 4 criticità della ROADMAP** (C5), in particolare il gate di presenza senza via di ritorno, che blocca la comunicazione quando le stanze differiscono.

---

## 4. Stato

**Controllo completato: nessun nuovo commit upstream; import fedele al 100% sui 22
moduli; analisi delle modifiche fatta sul codice e sulla ROADMAP; miei due rilievi
su movimento/rumore risolti; miei interventi sopravvissuti senza conflitti.
Nessun sorgente modificato in questo giro.**

**Limiti:** valutazione basata su lettura statica, `git log` e test con stub;
**nessuna prova con LM Studio, finestra reale o PC di Emi** — quindi nessun
comportamento dei cambi importati è dichiarato verificato in esecuzione.

---

# COMPATIBILITÀ GEMMA 4 / LM STUDIO (18-12-2026)

> **Archivio.** Testo di `docs/VERIFICA.md` COME ERA prima della diagnosi di
> regressione degli strumenti dopo le modifiche al Controllore. Testo invariato.

# VERIFICA — Diagnosi tool calling: «Isola, vai in Cucina a fare un giro»

**Data:** 18-12-2026 · **sola analisi: nessun file sorgente modificato · nessuna chiamata a Gemma · nessun test runtime con LM Studio.**

> **Archivio.** I report precedenti sono in `docs/VERIFICA_archivio.md`, invariati.

---

## 0. Perimetro

Codice aggiornato (`isola_conversazione.py v0.6.2`, `isola_customtkinter.pyw v2.3.0`).
Verifiche: **statiche** (lettura di ogni passaggio della catena) + **dinamiche su
oggetti finti** (payload ricostruito davvero, con `Conversazione` reale e un LLM
finto). **Nessuna prova su LM Studio reale**: ciò che richiede il PC è segnalato
come tale in sez. 4.

---

## 1. La catena, punto per punto

| tappa | dove | esito |
|---|---|---|
| **① Registrazione** | `isola_customtkinter.pyw:1434-1478` → `conversazione.registra_strumento("avvia_azione_fisica", …, controllore.avvia_azione_fisica)` | **OK** — non dentro un `try` (il `try` di `:1326` chiude a `:1354`); `self.strumenti` **non viene mai riassegnato** → nessuna sovrascritta/filtro a valle |
| **Schema JSON** | `isola_conversazione.registra_strumento()` costruisce `{"type":"function","function":{name, description, parameters:{type:"object", properties:…}}}` | **OK, formato OpenAI tools** · nota: **nessun array `required`** (valido ma permissivo: `obiettivo`/`passi` non obbligatori per il modello) |
| **② System prompt condizionale** | `isola_conversazione.py:316` `if "avvia_azione_fisica" in self.strumenti:` → blocco *«[Decisione ed esecuzione delle azioni fisiche]… non sostituire la chiamata con una descrizione narrativa»` | **OK — verificato dinamicamente nel payload ricostruito** |
| **③ Payload** | `rispondi()` righe 653-678 | **OK — vedi sez. 2** |
| **Filtro `strumenti_consentiti`** | usato **solo** in 4 turni interni (`decidi_prossima_fase` `:1568`, `decidi_iniziativa_autonoma` `:1968`, `decidi_reazione_percezione` `:2115`, `decidi_ripresa_attivita` `:2693`) | **OK** — la chat normale passa `None` → **il tool non viene filtrato** |
| **④ LM Studio / Gemma4** | endpoint `http://localhost:1234/v1`, modello `gemma4-12b-qat-uncensored-hauhaucs-balanced`, `stream=False` con tools → percorso `_post_json` | **non verificabile qui** (sez. 4) |
| **⑤ Risposta** | `isola_llm._post_json():398` `tool_calls: messaggio.get("tool_calls") or None` | **parziale** — vedi sez. 3, rischio R2 |
| **⑥ Dispatch + audit** | `esegui_strumento()` `:491` → `MISSING`/`SUCCESS`/`ERROR` sempre registrati in `_registra_audit()` `:534` | **OK** — nessun errore silenzioso; ma **l'audit registra solo ciò che arriva**: nessuna riga = nessuna tool_call |
| **⑦ Handler** | `controllore.avvia_azione_fisica` (`isola_controllore.py:3240`) — valida il piano e consegna al motore | **OK** (non raggiunto nel caso segnalato) |

---

## 2. Payload ricostruito (dinamico, `Conversazione` reale + LLM finto)

Turno: *«Isola, vai in Cucina a fare un giro. Quando sei arrivata, guardati un po' intorno.»*
(LLM finto che risponde in narrazione **senza** `tool_calls`, cioè il caso segnalato):

```
turno eseguito: True | motivo: "" | chiamate LLM: 1
tools:            ['avvia_azione_fisica']          ← il tool È nel payload
stream:           False                            ← corretto: con tools si risponde senza streaming
tool_choice:      ASSENTE in tutto il codice       ← default del server = "auto"
parametri:        model=gemma4-12b-qat-uncensored-hauhaucs-balanced
                  temperature=0.8  top_k=40  top_p=0.92  min_p=0.08  max_tokens=1024
system prompt:    blocco condizionale presente ✓ («avvia_azione_fisica», «non sostituire la chiamata»)
messaggi:         [('system', 1077)]               (storia vuota nel finto)
audit:            NON creato                       ← nessuna tool_call: nessuna riga
risposta:         salvata in memoria (narrativa)
```

**Il payload è corretto e completo.** Nota critica: **questo test riproduce esattamente
il sintomo** — turno concluso, risposta narrativa salvata, **nessun audit, nessun TAB**.

---

## 3. Punti di rottura, in ordine di probabilità

| # | punto | perché è credibile | prova necessaria |
|---|---|---|---|
| **R1** | **Il modello non produce `tool_calls`** (scelta `tool_choice` assente → server in modalità *auto*; oppure il server **non espone `tools`** per quel modello, cosa che LM Studio fa **senza errore**) | coerente con: narrativa, audit vuoto, TAB spento, corpo fermo | **PC**: una risposta grezza (`/v1/chat/completions` con `tools`) + stato del server |
| **R2** | **`tool_calls` in posizione non letta**: `_post_json` legge **solo** `choices[0].message.tool_calls` (`isola_llm.py:398`). Se il server li mette in `choices[0].tool_calls` (formato usato da alcuni server compatibili) → `None` → il ciclo lo tratta come risposta narrativa finale | silenzioso, stesso identico sintomo | **PC**: ispezionare il JSON grezzo della risposta |
| **R3** | **Argomenti troncati**: `max_tokens=1024` con `passi` lunghi (fino a 24) → `arguments` non validi → `json.loads` fallisce → `argomenti = {}` → handler rifiuta | in questo caso l'audit **avrebbe** una riga `ERROR` | **PC**: righe di audit con esito ERROR |
| **R4** | **Limite giri**: dopo `MAX_GIRI_STRUMENTI = 4` il turno **rimuove** `tools` (`:736`) e costringe una risposta narrativa | solo se ci sono state chiamate prima | conteggio `out["strumenti"]` |

**Percorsi che terminano SENZA passare da `esegui_strumento()` (tutti intenzionali):**
1. `if not richieste: contenuto = …; break` (`:701`) — il modello risponde in narrazione → **è il caso segnalato**;
2. `giri_strumenti >= 4` → `payload.pop("tools")` (`:736`);
3. `esito` falsy → `out["motivo"] = "nessuna risposta dal modello"`;
4. `strumenti_consentiti` che esclude il tool (solo turni interni).

**Collegamento nome → handler:** `registra_strumento` usa lo stesso `nome` per la
chiave e per `function.name` → nessuna possibilità di disallineamento. **Errori di
dispatch registrati**: `MISSING` (strumento non registrato), `ERROR` (eccezione),
`SUCCESS` — sempre, con argomenti sanificati, in append, mai bloccanti.

---

## 4. Esito delle verifiche obbligatorie

| verifica | esito | tipo |
|---|---|---|
| `avvia_azione_fisica` registrato all'avvio | **OK** (`shell:1434`, fuori da `try`, `self.strumenti` mai riscritto) | statico |
| schema JSON valido e compatibile OpenAI | **OK** (`type:function` + `function{name,description,parameters}`; **mancano `required`**) | statico + dinamico |
| registro non sovrascritto/filtrato | **OK** (unico filtro `strumenti_consentiti`, non usato in chat) | statico + dinamico |
| payload ricostruito, `tools` contiene il tool | **OK** (`['avvia_azione_fisica']`) | **dinamico** |
| parametri, opzioni, `stream` | **OK** (`stream=False`, `temperature .8`, `top_k 40`, `top_p .92`, `min_p .08`, `max_tokens 1024`) | **dinamico** |
| assenza di `tool_choice` | **confermata assente in tutto il codice** → default server (*auto*): il modello **può** rifiutarsi di chiamare | statico |
| system prompt condizionale incluso | **OK** (blocco presente nel payload) | **dinamico** |
| compatibilità formato LM Studio / limiti del modello | **NON VERIFICABILE QUI** — richiede il PC (esposizione `tools`, eventuale settaggio che li disabilita, `max_tokens` sufficiente) | **da PC** |
| `tool_calls` conservato integralmente (id, nome, argomenti) | **OK solo se** il server lo mette in `choices[0].message.tool_calls`; il parser **non** legge `choices[0].tool_calls` (R2) | statico + **da PC** |
| parser su risposte malformate | **OK sugli argomenti** (`json.loads` → `{}` + audit `ERROR`); **NON robusto** su posizioni alternative del campo (R2) | statico |
| ciclo può terminare narrativamente senza strumenti | **SÌ, 4 percorsi** (sez. 3) — è ciò che è successo | statico + **dinamico** |
| nome→handler e errori di dispatch | **OK** (`MISSING`/`ERROR`/`SUCCESS`, mai eccezioni fuori) | statico |

---

## 5. Vincoli architetturali rispettati

Nessun file modificato in questa fase · nessun secondo sistema decisionale ·
nessuna chiamata LLM aggiunta (il test usa un LLM **finto**) · nessuna azione forzata ·
Pianificatore, movimento, Controllore, memoria **intatti**.

## 6. Limiti

1. **Nessuna prova con LM Studio reale**: R1, R2 e R3 **non sono confermati né
   esclusi** — sono ipotesi ordinate per probabilità, ognuna con la prova che la
   discrimina sul PC.
2. Il payload è stato ricostruito con **storia vuota** (cronologia finta) e con lo
   **schema del solo tool** (non tutti i 24): la forma è identica, ma non è il
   turno reale.
3. Non ho potuto ispezionare `isola_tool_audit.jsonl` della sessione reale (non
   presente in questo ambiente): la diagnosi su «audit vuoto» si fonda sul meccanismo
   del codice, non sul file della prova di Emi.
4. `required` assente nello schema: non è un guasto, ma riduce la pressione sul
   modello per produrre `obiettivo`/`passi`.

---

## 7. Stato della diagnosi

**Diagnosi completata: la catena è integra fino al payload (verificato in
dinamica); la rottura è a valle — nella risposta del modello o nel suo parsing
(R1/R2/R3). Nessun file sorgente modificato, nessuna chiamata a Gemma.**

**Non eseguito e quindi non dichiarato verificato:** qualsiasi prova su LM Studio
o sul PC di Emi.

---

## 8. Proposta di riparazione — **NON APPLICATA** (solo proposta)

Ordine deliberato: **prima si misura, poi si tocca il codice.** Ogni passo
dichiara file, motivo, rischio e cosa NON fa.

### Fase A — Diagnosi sul PC (prima di qualsiasi modifica, nessun codice)

| # | prova | cosa risponde |
|---|---|---|
| A1 | **JSON grezzo** della risposta a quel messaggio (POST `/v1/chat/completions` con `tools`, log del body) | se `tool_calls` **c'è** ma in `choices[0].tool_calls` → **R2**; se **non c'è** → **R1** |
| A2 | `GET /v1/models` + impostazioni del server/modello (voce *Tools* di LM Studio, flag del modello GGUF) | se i tool non sono esposti → **R1 lato server**, nessuna modifica di codice può risolverlo |
| A3 | `isola_tool_audit.jsonl` della sessione reale | **riga assente** → R1/R2 (nessuna chiamata è arrivata) · **riga `ERROR`** → R3 (argomenti troncati) |
| A4 | `max_tokens` effettivi della risposta (`finish_reason`) | `length` → R3 confermato |

**Perché prima:** R1, R2 e R3 hanno la **stessa firma osservata** (narrativa, audit
vuoto, TAB spento) e rimedi diversi. Senza A1-A3 si rischia di curare il sintomo.

### Fase B — Correzioni di codice (solo dopo A, una alla volta)

| passo | file:funzione | cosa | rischio | NON fa |
|---|---|---|---|---|
| **B1** (se R2) | `isola_llm.py` → `_post_json()` `:398` | leggere `tool_calls` da **entrambe** le posizioni: `messaggio.get("tool_calls") or scelta.get("tool_calls") or None` | **basso**, additivo e retrocompatibile | non cambia priorità, worker, streaming, contratto di ritorno |
| **B2** (se R3) | `isola_conversazione.py` → `rispondi()` `:670` | quando `usa_strumenti` è vero, `max_tokens` dedicato (es. 2048) invece di `MAX_TOKENS=1024` | **basso**, tocca solo i turni **con** tool (i turni normali restano in streaming, identici) | non aggiunge chiamate, non tocca i prompt |
| **B3** (se R1, **solo dopo A2**) | **nessun codice**: impostazione server/modello sul PC | abilitare l'esposizione dei tool per `gemma4-12b-qat-…` | — | — |
| **B4** (opzionale, diagnosi) | `isola_conversazione.py` → `_registra_audit()` | una riga `NOCALL` quando il payload conteneva `tools` e nessuna `tool_calls` è arrivata | basso, **solo osservazione**: non esegue nulla | non esegue, non forza, non riprova |

**Se A1 mostra che il modello non produce mai `tool_calls`** (R1 puro), l'unica
leva accettabile è **B3** (impostazioni) oppure una **revisione del blocco
condizionale del system prompt** (`isola_conversazione.py:316`) — quest'ultima va
**approvata esplicitamente**, perché tocca il comportamento conversazionale.

### Fase C — Verifiche

1. **Automatiche (nuove, in `tools/`)**: `_post_json` con `tool_calls` in
   **entrambe** le posizioni (finto server) · payload con `tools` → `max_tokens`
   dedicato · turno senza `tool_calls` → narrativa invariata · audit `NOCALL`
   (se B4 approvato) · regressione completa (`test_pannelli` 833/13 invariato).
2. **PC (dichiarare esplicitamente):** stesso messaggio due volte → (i) body grezzo,
   (ii) TAB AZIONE che si attiva, (iii) righe in `isola_tool_audit.jsonl`
   (`avvia_azione_fisica`, esito), (iv) **un solo** spostamento e posizione
   aggiornata una volta, (v) **caso di rifiuto**: se Isola rifiuta, **nessuna**
   azione deve partire (B1-B4 non devono mai forzarla).

### Cosa NON fare (vincoli)

- ❌ `tool_choice: "required"` o chiamata forzata a `avvia_azione_fisica`:
  **forzerebbe l'esecuzione di azioni che Isola ha deciso di rifiutare**.
- ❌ un fallback che «esegue comunque» quando il modello non chiama: romperebbe
  *Isola è l'unica decisore*.
- ❌ una seconda chiamata a Gemma per chiedere «perché non hai chiamato il tool»:
  vieta l'aggiunta di chiamate LLM.
- ❌ modificare `plan_action`, la logica di movimento, la memoria o gli audit
  esistenti; riscrivere `isola_tool_audit.jsonl`.
- ❌ toccare i prompt della conversazione senza approvazione esplicita.

### Decisioni aperte (servono a Emi)

1. **A2**: se il server non espone i tool, la riparazione è un'impostazione, non
   del codice — serve conferma di chi accende LM Studio.
2. **B4**: aggiungere o meno la riga `NOCALL` in audit (è diagnostica, non
   funzione).
3. **Revisione del blocco condizionale** (solo se R1 puro): approvazione esplicita.
4. **`required` nello schema** di `avvia_azione_fisica`: valutare se aggiungere
   `["obiettivo"]` (aumenta la pressione sul modello a produrre argomenti validi;
   non costringe a eseguire).

**Stato: nessuna fase applicata.** In attesa di A1-A3 (o del via per B1/B2).

---

## 9. Approfondimento: compatibilità Gemma 4 / LM Studio 0.4.28 Build 2

**Dati reali forniti:** modello `gemma4-12b-qat-uncensored-hauhaucs-balanced` ·
architettura `gemma4` · stato `loaded` · **API nativa LM Studio:
`capabilities: {tool_use}`**.

**Metodo:** lettura del codice (`isola_llm.py`, `isola_conversazione.py`) e della
documentazione tecnica del repo (`ROADMAP_ISOLA.md`, archivio `VERIFICA`,
`ANALISI_riutilizzo_cervello.txt`). **Nessuna modifica** a codice, prompt,
template o impostazioni; nessuna proposta di chiamata forzata.

### 9.1 FATTI (dimostrati dal codice o dai dati forniti)

| # | fatto | evidenza |
|---|---|---|
| **F1** | **Il parser non conosce il formato nativo Gemma**: legge esclusivamente la forma OpenAI — `choices[0].finish_reason` e `choices[0].message.{content, reasoning_content, tool_calls, role}` | `isola_llm.py:381-401` |
| **F2** | **`tool_calls` viene conservato per intero** (id, nome funzione, argomenti come stringa): l'oggetto passa **in blocco**, non è ricostruito | `isola_llm.py:398` `messaggio.get("tool_calls") or None` |
| **F3** | **Il repo non contiene alcun template** (`chat_template`, `jinja`, `tool_use`, `capabilities`: **0 occorrenze** in `isola/` e `docs/`) → il template è di LM Studio/GGUF, **non ispezionabile da qui** | grep su tutto il repository |
| **F4** | **`tool_choice` è assente in tutto il codice** → la chiamata usa il default del server (modalità *auto*) | grep `tool_choice` → 0 |
| **F5** | **La dichiarazione `capabilities: {tool_use}` è del SERVER**, non del codice: LM Studio dichiara che il modello supporta l'uso degli strumenti | dato fornito |
| **F6** | **Il conteggio documentato (24) non corrisponde al registro effettivo** | vedi 9.4 |
| **F7** | **La documentazione tecnica non contiene alcuna affermazione di compatibilità** su LM Studio/Gemma: ogni voce è in «Da verificare sul PC» | `ROADMAP_ISOLA.md:15, 47, 222` |

### 9.2 IPOTESI (non dimostrate, ordinare per probabilità)

| # | ipotesi | perché è compatibile con i sintomi | la discrimina |
|---|---|---|---|
| **H1** | LM Studio 0.4.28 restituisce `tool_calls` in una posizione che il parser non legge (es. `choices[0].tool_calls` invece di `choices[0].message.tool_calls`) | il campo viene **perso silenziosamente** → il ciclo vede una risposta narrativa finale: audit vuoto, TAB spento | **P1** |
| **H2** | Il template Gemma 4 produce una chiamata che LM Studio **non riesce a mappare** in `tool_calls` (marcatore non riconosciuto) → la risposta torna come **testo** con `finish_reason=stop` | stessi sintomi; `capabilities:{tool_use}` dichiara la *capacità*, non la correttezza del template per ogni richiesta | **P2** |
| **H3** | Il modello, in modalità *auto*, **sceglie di non chiamare** lo strumento (o la chiamata viene troncata da `max_tokens=1024`) | narrativa + audit vuoto; in alternativa audit con riga `ERROR` | **P3** |

### 9.3 `_post_json()`: cosa può PERDERE della risposta originale

**Conservato:** `finish_reason`, `message.content`, `message.reasoning_content`,
`message.tool_calls` (oggetti interi), `message.role`, con `fix_mojibake` applicato.

**Perso (mai propagato a valle):**

| dato | impatto |
|---|---|
| `choices[0].tool_calls` (**posizione alternativa**) | **CRITICO** — è H1: senza quel campo il ciclo finisce in narrativa |
| `usage` (token), `id`, `model`, `created`, `system_fingerprint` | nessuno li usa nel repo |
| `choices[0].logprobs`, `message.refusal`, `message.annotations` | nessuno li usa |
| `message.content` che **non** è `str` né lista di blocchi `type:"text"` | **`_coerce` restituisce `""`** → contenuto silenziosamente vuoto (es. dict, o parti non-testuali) |
| parti di `content` con `type != "text"` | scartate da `_coerce` |

→ **Risposta: SÌ, può perdere informazioni.** Per il tool-calling l'unica perdita
che conta è la posizione alternativa (H1); le altre sono campi non utilizzati.

### 9.4 Il conteggio degli strumenti: **24 documentato ≠ 29 effettivi**

| sorgente | conteggio |
|---|---|
| `docs/VERIFICA_archivio.md:192` — *«4.2 Registrazione nella shell: 24 tool»* (report del **09-12-2026**) | **24** |
| **Registro effettivo attuale** (conteggio statico dei siti di registrazione della shell) | **29** |

Scomposizione attuale: `_strumenti_mc` **11** + `_strumenti_vw` **7** +
`_elenco` **3** + 8 chiamate dirette (`ricordi`, `ricordi_webui`,
`avvia_azione_fisica`, `gestisci_chiarimento_attivita`, `decidi_prossima_fase`,
`decidi_iniziativa_autonoma`, `decidi_ripresa_attivita`,
`decidi_reazione_percezione`) = **29** (nessun doppione).

**Delta = 6 strumenti decisionali** introdotti dopo il 09-12; la cifra «24» del
documento storico **non descrive più il registro corrente**. Per riconciliare
esattamente servirebbe lo snapshot del 09-12 (non presente nel repo): è probabile
che un nome sia stato rimosso/ridenominato nel frattempo, oppure che il conteggio
di allora contenesse un falso positivo — la stessa sezione dell'archivio infatti
elenca tre falsi positivi già noti.
**Nessun test dipende da 24** (verificato: nessun `== 24` in `tools/`), quindi
non è una rottura: è un **documento da aggiornare**.

### 9.5 Verifiche che richiedono il PC (nessuna eseguita)

| # | verifica | cosa risponde |
|---|---|---|
| **P1** | JSON **grezzo** di una risposta a messaggio con `tools` (log del body di LM Studio) | `tool_calls` in `message` → H1 **esclusa**; in `choices[0]` → H1 **confermata** (corrisponde a B1) |
| **P2** | Log/errore di LM Studio durante la chiamata + prova con `tools` disabilitati/riabilitati | se la stessa richiesta con `tool_use` dichiarato produce testo → H2 |
| **P3** | `finish_reason` della risposta + righe di `isola_tool_audit.jsonl` | `length` o `ERROR` → H3 (corrisponde a B2); righe **assenti** → H1/H2 |
| **P4** | `GET /v1/models` e impostazioni del modello in LM Studio 0.4.28 Build 2 | conferma che `capabilities:{tool_use}` sia attivo per **quel** modello e che nessuna impostazione disattivi i tool |

**Distinzione:** F1-F7 sono **fatti** (codice/dati forniti); H1-H3 sono
**ipotesi**; P1-P4 sono **verifiche non eseguite**. **Nessun comportamento di
Gemma 4 con LM Studio è dichiarato verificato in questa sessione.**

### 9.6 Impatto sulle fasi precedenti

- **A1** (JSON grezzo) = **P1** → resta il passo decisivo prima di qualsiasi modifica.
- **B1** (leggere `tool_calls` in entrambe le posizioni) resta la correzione
  difensiva più economica per H1: **additiva, retrocompatibile, non forza nulla**.
- **B2** (`max_tokens` dedicato con i tool) copre la parte «troncamento» di H3.
- Nessuna proposta cambia: **nessuna chiamata forzata, nessun secondo sistema
  decisionale, nessuna chiamata LLM aggiunta.**

---

# DIAGNOSI REGRESSIONE STRUMENTI (18-12-2026)

> **Archivio.** Testo di `docs/VERIFICA.md` COME ERA prima dell'esecuzione dei
> test T2-T5/C1/C2 e del confronto con il commit precedente. Testo invariato.

# VERIFICA — Regressione degli strumenti dopo le modifiche al Controllore

**Data:** 18-12-2026 · **sola diagnosi: nessun codice, prompt, schema o configurazione modificato · nessun tool_choice forzato · nessuna chiamata LLM aggiunta.**

> **Archivio.** I report precedenti sono in `docs/VERIFICA_archivio.md`, invariati.

---

## 0. Confronto versioni (Git)

| riferimento | valore |
|---|---|
| **prima** | `be2434b` *«Portare la decisione delle azioni nel turno di Isola (#6)»* — è il commit che introduce `_azione_chat_abilitata`/`_richiesta_corrente` |
| **dopo (corrente)** | `248b2d3` *«Correggi escaping delle istruzioni sulle azioni fisiche»* (= HEAD, identico a `isola/`) |
| metodo | `git show be2434b:isola_controllore.py` / `:isola_conversazione.py` confrontati con i file attuali, più `git log -S` su ogni simbolo |

**Commit intermedi rilevanti:** `f5e0dae` (chiarimenti progressivi nel turno) ·
`07f0e2a` (**+`strumenti_consentiti`**) · `4dc800f` (**+blocco di system prompt
sulle azioni fisiche**) · `6b9f248` (contesto completo nei turni interni) ·
`2aa1986` (+370 righe: iniziativa H24 e reazioni sensoriali nel turno) ·
`c849c41` (+295: decisioni progressive nel turno) · `571c00d`, `131e81c`
(gate fra decisioni progressive e chat) · `087c7b8`, `6fbd11f` (**serializzazione
Ponte/turni interni**) · `7bf7ec2`, `4e78966`, `3cf7651` (riprresa AFK).

**Contatori prima/dopo (isola_controllore.py / isola_conversazione.py):**

| simbolo | prima | dopo |
|---|---|---|
| `_azione_chat_abilitata` | 3 | 4 |
| `_richiesta_corrente` | 3 | 4 |
| `contesto_operativo` | 5 | 6 |
| `_voce_isola` (chiamate) | 15 | 9 |
| `threading.Thread` | 8 | **11** |
| `_mx_avanzamento` | 15 | 17 |
| `strumenti_consentiti` (conv.) | **0** | **4** |
| `Decisione ed esecuzione` (conv.) | **0** | **1** |
| `contesto_decisione` (conv.) | 3 | 4 |
| `usa_strumenti`, `MAX_GIRI_STRUMENTI`, `payload.pop`, `tool_calls` | 3/3/1/3 | **3/3/1/3 — invariati** |

---

## 1. Ordine effettivo delle chiamate (ricostruito)

```
finestra Qt  _invia()
  └─ Controllore.invia_in_thread()                      isola_controllore.py:3811
       └─ _inoltra(testo)                               :3670
            ├─ gate/annullamento/episodio (nessun lock intorno a _chat)
            ├─ self._richiesta_corrente = testo         :3759
            ├─ costruzione contesto_operativo[]         :3761-3797
            ├─ self._azione_chat_abilitata = True       :3799
            ├─ self._chat(...)                          :3802 / :3805   ← UNA USCITA
            │    └─ Conversazione.rispondi()            :3580
            │         ├─ strumenti = _elenco_strumenti()  (29 registrati, NESSUN filtro)
            │         ├─ payload["tools"], stream=False
            │         ├─ ciclo: llm.esegui(PRIORITA_CHAT) → _post_json → tool_calls
            │         │        → esegui_strumento() → handler → isola_tool_audit.jsonl
            │         └─ nessuna tool_calls → contenuto narrativo → break
            └─ finally: _azione_chat_abilitata=False; _richiesta_corrente=""  :3807-3808

handler fisici: avvia_azione_fisica → gate a :3258   |   gestisci_chiarimento_attivita → gate a :3354
```

**Verificato:** le **due sole** chiamate `self._chat()` di tutto il modulo stanno
**dopo** il set del flag (`3802, 3805 > 3799`) → nella risposta ordinaria a Emi
il flag è **True**.

---

## 2. Regressioni DIMOSTRATE (dal codice del repo)

| # | regressione | prova |
|---|---|---|
| **D1** | **Durante le narrazioni interne `_voce_isola()` il flag è `False`, ma il payload contiene comunque `avvia_azione_fisica`**: se il modello lo chiama lì, il handler lo **rifiuta** («disponibile solo durante una richiesta chat di Emi») e il modello continua **narrando** | `_voce_isola` (`:3599`) chiama `rispondi(..., solo_isola=True)` **senza** `strumenti_consentiti` → tutti i29 tool; gate a `:3258` con `getattr(..., False)`. Siti: `EPISODE_COMPLETED:1756`, `WAITING_EMI:1774`, `STEP_COMPLETED:1785`, saluto `:2857` |
| **D2** | **Filtraggio incoerente**: i turni interni hanno **1 solo** tool, le narrazioni interne **tutti i29** pur avendo lo stesso flag=False | `strumenti_consentiti` solo a `:1568, :1968, :2115, :2693`; `_voce_isola` non lo passa |
| **D3** | **System prompt cambiato dopo `be2434b`**: + blocco *«[Decisione ed esecuzione delle azioni fisiche]… non sostituire la chiamata con una descrizione narrativa»* (`4dc800f`) e + blocchi `contesto_operativo` («ATTIVITÀ FISICA IN CORSO…», «CHIARIMENTO…», «attività condivisa…») → il contesto visto dal modello non è più quello di prima | `git diff be2434b → HEAD` su `isola_conversazione.py` e `isola_controllore.py:3761-3797` |
| **D4** | **`_richiesta_corrente` è un campo singolo sovrascrivibile** (nessun lock): due turni concorrenti (interno + chat) si sovrappongono e il gate può leggere la richiesta di un altro turno | `:3759` set, `:3807` clear, nessuna sezione critica |
| **D5** | **+3 thread** (`8 → 11`) e 4 nuovi turni interni a **priorità chat** (`2aa1986`, `c849c41`, `087c7b8`, `6fbd11f`): non cancellano la chat (si annullano solo le priorità > CHAT) ma **possono ritardarla in coda** | `threading.Thread` 8→11; `esegui()` annulla solo `priorita > PRIORITA_CHAT` |

**Nota:** D1-D2 spiegano «chiamate narrate ma non eseguite» **per le azioni
fisiche**. Per **`save_visual_note`** il gate non c'è (il suo handler non legge
`_azione_chat_abilitata`) → la causa di quel tool resta **fuori** da D1/D2: vedi §4.

---

## 3. Possibili, ma NON dimostrati

| # | ipotesi | perché non è dimostrata qui |
|---|---|---|
| **P1** | Il modello **non produce `tool_calls`** (o li produce in una posizione non letta da `_post_json:398`) | serve il JSON grezzo della risposta (PC) |
| **P2** | Il **system prompt cambiato (D3)** ha alterato il comportamento del modello, spingendolo a narrare | serve un A/B con lo stesso messaggio (PC) |
| **P3** | I **nuovi thread/turni** (D5) ritardano o interrompono un turno chat in coda | serve il log della coda (PC) |
| **P4** | `max_tokens=1024` **tronca** gli argomenti della chiamata → `json.loads` fallisce → `argomenti={}` → rifiuto | serve `finish_reason` + righe `ERROR` in audit (PC) |
| **P5** | Il turno di `_voce_isola` in cui il tool viene rifiutato si verifica davvero in esecuzione | serve una prova con LM Studio |

---

## 4. Problemi ESCLUSI

| # | escluso | prova |
|---|---|---|
| **E1** | strumento non registrato / schema invalido | payload dinamico: `tools = [avvia_azione_fisica, …]` · 29 registrazioni contate |
| **E2** | `strumenti_consentiti` che toglie i tool dalla chat ordinaria | `_chat()` **non lo passa**; i 4 filtri stanno solo in turni interni (`:1568, :1968, :2115, :2693`) |
| **E3** | flag `False` nella risposta ordinaria a Emi | entrambe le `self._chat()` di `_inoltra` sono **dopo** il set (`3802/3805 > 3799`) |
| **E4** | `_post_json` perde `tool_calls` nel formato standard | `:398` passa l'oggetto **intero** (id, nome, argomenti) |
| **E5** | `save_visual_note` bloccata dal flag | il suo handler è nel modulo del tool: **non legge** `_azione_chat_abilitata` |
| **E6** | flag/lock non rilasciati | `try/finally` a `:3807-3808` |
| **E7** | annullamento reciproco fra chat e turni interni | `esegui()` annulla solo `priorita > PRIORITA_CHAT`; i turni interni sono a priorità chat → **si accodano, non si annullano** |
| **E8** | il ciclo dei tool strutturalmente cambiato | `usa_strumenti`, `MAX_GIRI_STRUMENTI`, `payload.pop`, `tool_calls`: conteggi **identici** prima/dopo |

---

## 5. Test minimi necessari per confermare la causa

| # | test | dove | discrimina |
|---|---|---|---|
| **T1** | JSON **grezzo** della risposta al messaggio «Isola, vai in Cucina…» | **PC** | `tool_calls` assente → **P1**; in `choices[0].tool_calls` → P1 (posizione) |
| **T2** | handler `avvia_azione_fisica` con `_azione_chat_abilitata=False` → atteso `{"avviata": false, "motivo": "…solo durante una richiesta chat…"}`; con `True` → prosegue nella validazione | unit, eseguibile **ora** | **conferma D1** |
| **T3** | `_inoltra` imposta e azzera il flag attorno a **entrambe** le `_chat` | unit, ora | integrità di E3 |
| **T4** | payload di un turno chat → contiene **tutti e 29** gli strumenti | unit, ora (già fatto in parte) | conferma E1/E2 |
| **T5** | turno `_voce_isola` con il flag False + tool fisico nel payload → il handler rifiuta | unit, ora | **conferma D1/D2** |
| **T6** | `isola_tool_audit.jsonl` della sessione reale: righe per `avvia_azione_fisica` e `save_visual_note` | **PC** | assente → P1 · `ERROR` → P4 |

---

## 6. Proposta (solo perché esiste una causa plausibile documentata)

**Causa plausibile per le azioni fisiche:** D1 + D2 (il tool viene **offerto** in
turni dove il gate lo **rifiuta**) affiancata da D3 (prompt cambiato).
**Causa plausibile per `save_visual_note`:** resta P1/P2 (modello o parser), non
toccata da D1-D5.

Soluzione proposta, **in ordine, da approvare prima di applicarla**:

1. **Allineare l'offerta allo stato del flag** (1 riga per chiamata): nei turni
   con flag `False` (`_voce_isola`) passare `strumenti_consentiti` **senza** i
   tool fisici — così il modello non riceve più uno strumento che verrà rifiutato.
   Alternativa equivalente: nei due gate restituire un motivo **leggibile dal
   modello** (oggi è una frase chiusa) e registrarlo in audit.
2. Per P1/P2: procedere con **B1** (leggere `tool_calls` in entrambe le
   posizioni) e **B2** (`max_tokens` dedicato con i tool) della sez. 8 precedente.
3. Per P4: verificare `finish_reason` e le righe `ERROR` dell'audit.

**Non proposto:** `tool_choice` forzato, un secondo decisore, chiamate LLM
aggiuntive, modifiche a `plan_action`, al movore del movimento o alla memoria.

---

## 7. Limiti

1. Diagnosi **statica + confronto Git + payload dinamico**: **nessuna** prova con
   LM Studio, finestra o PC di Emi → P1-P5 restano aperti.
2. Il confronto usa `be2434b` come «prima»: se le modifiche al Controllore che
   intendi sono **precedenti** a quel commit, i commit da riesaminare sono
   `2aa1986`, `c849c41`, `f5e0dae` (tutti elencati in sez. 0).
3. Nessun file sorgente, prompt, schema o configurazione modificato in questa fase.

---

## 8. Stato

**Diagnosi consegnata: 5 regressioni dimostrate (D1-D5), 5 ipotesi aperte
(P1-P5), 8 problemi esclusi (E1-E8), 6 test minimi (T1-T6). Nessuna soluzione
applicata: si procede solo dopo la conferma di T1/T5.**

---

# T2-T5, CONCORRENZA E CONFRONTO GIT (18-12-2026)

> **Archivio.** Testo di `docs/VERIFICA.md` COME ERA prima delle due correzioni
> richieste (hash del commit storico e stato reale della suite di test).
> Testo invariato.

# VERIFICA — Regressione strumenti: test T2-T5, concorrenza e confronto Git

**Data:** 18-12-2026 · **21 verifiche eseguite, 0 FAIL · nessun codice, prompt, schema o configurazione modificato · nessuna soluzione applicata.**

> **Archivio.** I report precedenti sono in `docs/VERIFICA_archivio.md`, invariati.
> Nuova suite: `tools/test_diagnosi_tool.py`.

---

## 0. Confronto Git — nota preliminare sul commit richiesto

**`7e08b9` NON ESISTE.** Ricerca effettuata su:

| dove | esito |
|---|---|
| `isola` — tutti i commit (`git log --all`, **259 commit**, 7 branch: `main`, `architettura/mente-corpo-ingresso-chat`, `fix/memoryvision-jfif`, `fix/memoryvision-routing`, `fix/tab-azioni-decisione-unica`, `refactor/decisione-azioni-nella-chat`, `refactor/validazione-piani-pura`) | **non trovato** |
| `git cat-file -t 7e08b9` (anche per prefisso parziale) | `Not a valid object name` |
| `BACKUP_ISOLA` (tutti i rami) | **non trovato** |

**Sostituto usato (il più vicino disponibile):** `9590128` *«Estrarre la
validazione pura dei piani (#5)»* = **`be2434b~1`**, cioè letteralmente la
versione precedente a `be2434b`. Da `9590128` a HEAD ci sono **61 commit**.

| riferimento | valore |
|---|---|
| prima | `9590128` (= `be2434b~1`) |
| modifica chiave | **`be2434b`** *«Portare la decisione delle azioni nel turno di Isola (#6)»*: `isola_controllore.py` **481 righe riscritte** (269+ / 322−), `isola_customtkinter.pyw` +58, nuovo `docs/VERIFICA_MENTE_CORPO_CHAT.md` |
| dopo (corrente) | `248b2d3` = HEAD = `isola/` |

---

## 1. Test eseguiti — `tools/test_diagnosi_tool.py`: **21 OK, 0 FAIL**

| blocco | verifica | esito |
|---|---|---|
| **T2a** | `avvia_azione_fisica` con `_azione_chat_abilitata=False` | **rifiuto**: `{"avviata": false, "motivo": "Lo strumento è disponibile solo durante una richiesta chat di Emi."}` |
| **T2b** | con flag `True` il gate **non scatta** (si entra nel corpo del metodo) | **OK** |
| **T3a** | `_inoltra` → **entrambe** le `self._chat()` con flag `True` e `_richiesta_corrente` corretta | **OK** |
| **T3b** | due turni concorrenti sullo stesso Controllore → `_richiesta_corrente` **sovrascritto** durante il turno | **OK** — osservato: da `("messaggio lungo di Emi", True, "messaggio lungo di Emi")` a `("dopo", False, "ALTRO_TURNO")` |
| **T3c** | il flag diventa `False` mentre il primo turno è ancora in corso | **OK** |
| **T4a** | payload di un turno chat → **tutti** gli strumenti (`avvia_azione_fisica`, `save_visual_note`, `check_visual_memories`) | **OK** |
| **T4b** | nessun filtro (`strumenti_consentiti` assente) e turno eseguito | **OK** |
| **T4c** | system prompt con il blocco sulle azioni fisiche | **OK** |
| **T5a-c** | `_voce_isola` **non** imposta il flag, **non** passa `strumenti_consentiti`, chiama `rispondi(..., solo_isola=True)` | **OK** |
| **T5d** | con flag `False` il handler fisico viene rifiutato (la scena di `_voce_isola`) | **OK** |
| **T5e** | i siti di `_voce_isola` sono narrativi | **OK** |
| **C1a-c** | **stessa istanza di `Conversazione` su 2 thread**: nessuna eccezione, ogni risposta alla propria richiesta, strumenti intatti | **OK** |
| **C2a-e** | **coda `IsolaLLM`**: 6 thread · **mai 2 richieste in parallelo (max=1)** · payload **invariati** (confronto profondo) · 6 risposte = gli echi delle 6 richieste · messaggi dei payload non riscritti | **OK** |

---

## 2. Risposte alle quattro domande

### 2.1 `_voce_isola()` può ricevere e tentare di usare `avvia_azione_fisica` con il flag `False`?

**SÌ (dimostrato).**
- `_voce_isola` (`isola_controllore.py:3599`) chiama `Conversazione.rispondi(..., solo_isola=True)` **senza** `strumenti_consentiti` → **tutti gli strumenti registrati finiscono nel payload** (T5b/T5c).
- Nel suo corpo **non compare mai** `_azione_chat_abilitata = True` (T5a) → il flag resta `False`.
- Con flag `False` il handler restituisce **rifiuto** (T2a/T5d): la chiamata *viene tentata* e *respinta*, non eseguita.
- Siti narrativi: `EPISODE_COMPLETED` (`:1756`), `WAITING_EMI` (`:1774`), `STEP_COMPLETED` (`:1785`), saluto di ricongiungimento (`:2857`).

→ **Conseguenza:** in quei turni il modello **può** chiamare uno strumento fisico che verrà rifiutato: è il meccanismo di **D1/D2**.

### 2.2 Due turni concorrenti possono sovrascrivere `_richiesta_corrente` o interferire con il flag?

**SÌ (dimostrato, T3b/T3c).** `_richiesta_corrente` (`:3759`) e `_azione_chat_abilitata` (`:3799`) sono **campi singoli senza lock**; il `finally` (`:3807-3808`) li azzera alla **fine** del proprio turno. Nella prova, mentre il primo turno era dentro `_chat`, un secondo turno ha scritto `ALTRO_TURNO` e ha azzerato il flag: il primo ha osservato `("dopo", False, "ALTRO_TURNO")`. Il gate (`:3258`, `:3354`) legge quindi un valore che **può appartenere a un altro turno**.

### 2.3 La stessa istanza di `Conversazione` può essere usata da più thread?

**SÌ, senza errori e senza incrocio nelle prove (C1a-C1c).** Due thread sullo stesso oggetto: nessuna eccezione; ogni `rispondi()` restituisce esito vero; i payload sono distinti; `self.strumenti` resta invariato. Perché regge: `rispondi()` costruisce `messaggi`/`payload` **locali**, `self.strumenti` è in lettura, la scrittura passa da `memoria` (lock rientrante su SQLite). **Limite:** il test copre 2 thread × 1 turno con LLM finto — non prova l'intera catena (storia + proiezione + prompt cache) sotto carico reale.

### 2.4 La coda di `IsolaLLM` serializza senza alterare nulla?

**SÌ (C2a-C2e).** 6 thread, `stream=False` (il percorso dei tool):
- **mai due richieste in parallelo** (`max parallelo = 1`, contatore nel fake);
- **payload identici** al confronto profondo pre/post;
- **6 risposte = gli echi delle 6 richieste**, nessun incrocio;
- **messaggi dei payload non riscritti** durante il giro.

**Limite:** coperto solo il percorso **non-streaming** (`_post_json`); `_post_stream` (chat senza tool) non è stato esercitato in questa prova.

---

## 3. Attribuzione delle regressioni ai commit

Poiché `7e08b9` non esiste, il confronto è su `9590128` (= `be2434b~1`).

| regressione | commit introduttivo | righe/simboli |
|---|---|---|
| **D1** — gate che rifiuta lo strumento fisico nei turni con flag `False` | **`be2434b`** (diff: `+if not getattr(self, "_azione_chat_abilitata", False):` nel handler; riscrittura di 481 righe in `isola_controllore.py`) | gate `:3258`, `:3354`; flag `:3799`, `:3807` |
| **D2** — offerta incoerente (`_voce_isola` offre tutti i tool con flag `False`) | **`be2434b`** (nato il flag) + **assenza** di un filtro in `_voce_isola`, mai introdotto dai commit successivi | `_voce_isola:3599`, nessun `strumenti_consentiti` |
| **D3** — system prompt cambiato (blocco «[Decisione ed esecuzione delle azioni fisiche]») | **`4dc800f`** *«Rendi esplicito il passaggio dalla decisione fisica al tool»* — **dopo** `be2434b` (`git log -S` lo indica come unico commit che lo introduce) | `isola_conversazione.py:316` |
| **D4** — `_richiesta_corrente` campo singolo sovrascrivibile | **`be2434b`** (`+self._richiesta_corrente = testo`, `+self._azione_chat_abilitata = True`, nessun lock) | `:3759`, `:3799`, `:3807` |
| **D5** — +3 thread e 4 turni interni a priorità chat | **`c849c41`/`0481594`** (decisioni progressive nel turno), **`2aa1986`** (iniziativa H24 + percezioni nel turno), **`087c7b8`/`6fbd11f`** (serializzazione), **`07f0e2a`** (+`strumenti_consentiti`), **`71b413d`** (rimuove l'ingresso H24 legacy `richiedi_iniziativa`) | `threading.Thread` 8→11; filtri `:1568, :1968, :2115, :2693` |
| (nota) | **`71b413d`** spiega il crash delle nostre suite (`CicloPonte` senza `richiedi_iniziativa`) | — |

**Se `7e08b9` è un commit di un branch non pubblicato**, va fornito (clone o
hash completo): finché non esiste, l'attribuzione resta quella sopra.

---

## 4. Sintesi: dimostrato vs ipotesi

**Dimostrato (eseguito qui):** D1 (rifiuto del gate con flag `False`) · D2
(offerta senza filtro in `_voce_isola`) · D4 (sovrascrizione del campo fra turni
concorrenti) · T4 (nessun filtro nella chat ordinaria) · C1 (istanza
`Conversazione` condivisa sicura) · C2 (coda `IsolaLLM` serializzata e non
alterata). **D3 e D5** sono **fatti di codice** (commit e conteggi), ma il loro
**effetto sul comportamento del modello** resta un'ipotesi.

**Ipotesi aperte (non provate):** P1 il modello non produce `tool_calls` · P2 il
prompt cambiato (D3) altera il comportamento · P3 i nuovi thread ritardano la coda
(chat) · P4 `max_tokens=1024` tronca gli argomenti · P5 il rifiuto di D1 si
verifica in esecuzione reale. Tutte richiedono il PC.

**Esclusi:** registrazione strumenti · filtro `strumenti_consentiti` sulla chat
ordinaria · flag `False` nella risposta ordinaria a Emi · perdita di `tool_calls`
nel formato standard · blocco di `save_visual_note` (non legge il flag) ·
rilascio del flag (`try/finally`) · annullamento reciproco chat/turni interni ·
struttura del ciclo dei tool.

**Per `save_visual_note`:** D1-D5 **non** lo spiegano (il suo handler non legge
il flag). La causa resta **P1/P2** (modello o posizione dei `tool_calls`).

---

## 5. Soluzioni

**Nessuna applicata**, come richiesto. Le proposte della sezione precedente (B1
`tool_calls` in entrambe le posizioni, B2 `max_tokens` dedicato, allineamento
dell'offerta al flag) restano **in attesa** della conferma di **P1/P5** (JSON
grezzo + audit della sessione reale su PC).

---

## 6. Limiti

1. Tutte le prove sono con **oggetti finto/LLM finto**: **nessuna** con LM Studio,
   finestra o PC di Emi → P1-P5 aperti.
2. `7e08b9` **irreperibile**: confronto fatto su `9590128` (`be2434b~1`).
3. La concorrenza è stata esercitata con 2 thread (Controllore) e 6 thread
   (`IsolaLLM`): copre l'interleaving, non il carico reale.
4. `tools/test_condivisa`, `test_afk`, `test_problemi`, `test_h24`, `test_p6`
   restano **non allineati** al codice importato (crash su `richiedi_iniziativa` /
   `AFK_SYSTEM_PROMPT`, asserzioni di versione): è la lacuna già documentata,
   **non una nuova regressione**.

---

## 7. Stato

**Diagnosi completata: 21/21 verifiche eseguite (T2, T3, T4, T5, C1, C2), 4
risposte fornite con riferimenti a file e righe, attribuzione delle regressioni a
`be2434b` / `4dc800f` / `c849c41`-`2aa1986`-`087c7b8`-`6fbd11f`-`07f0e2a`-`71b413d`,
distinzione fra dimostrato e ipotesi. Nessuna soluzione applicata, nessun codice
modificato.**

---

# CORREZIONI SU COMMIT E SUITE DI TEST (18-12-2026)

> **Archivio.** Testo di `docs/VERIFICA.md` COME ERA prima dell'analisi della
> soluzione alla concorrenza T3b/T3c. Testo invariato.

# VERIFICA — Regressione strumenti: due correzioni (commit storico e stato reale dei test)

**Data:** 18-12-2026 · **nessun codice applicativo modificato · nessuna soluzione applicata · 21 verifiche eseguite localmente, 0 FAIL.**

> **Archivio.** I report precedenti sono in `docs/VERIFICA_archivio.md`, invariati.

---

## 1. Correzione 1 — confronto Git sul commit corretto

### 1.1 Il commit

| | |
|---|---|
| **hash completo** | **`da7e08b9eb037546a0f96d04fff26a62c884187c`** |
| soggetto | *«Correggere il routing tra MemoryVision e azioni fisiche»* |
| data | 2026-12-18 16:58:57 +0100 |
| esiste? | **SÌ** — verificato con `git log -1 <hash>` (clone completo, 260 commit) |
| relazione con HEAD | **ancestro diretto** (`git merge-base --is-ancestor` → vero) |
| distanza | **63 commit** fino a HEAD (`248b2d3`) |

**Correzione della correzione:** nella versione precedente avevo usato `9590128`
(«Estrarre la validazione pura dei piani (#5)») come sostituto. Quel commit è in
realtà **il figlio immediato di `da7e08b9`** (è il primo della lista
`da7e08b9..HEAD`): il mio confronto partiva quindi **un commit dopo** quello
richiesto e ne saltava uno solo. Ora il confronto parte da `da7e08b9`.

### 1.2 `git diff --stat da7e08b9…HEAD`

```
ROADMAP_ISOLA.md                      |   21 +-
VERIFICA.md                           |  329 +++---
docs/VERIFICA_MENTE_CORPO_CHAT.md     |  163 ++   (nuovo)
isola_controllore.py                  | 1979 ++++++++++------------------
isola_conversazione.py                |   66 +-
isola_customtkinter.pyw               |  664 ++++--------
isola_pianificatore.py                |  616 +------
isola_validazione_piano.py            |  149 ++   (nuovo)
tests/test_isola_validazione_piano.py |  123 ++   (nuovo)
9 files changed, 2197 insertions(+), 1913 deletions(-)
```

**Il Controllore è il file più toccato (1979 righe cambiate)**: la finestra
temporale della regressione coincide con la migrazione «mente-corpo».

### 1.3 Attribuzione delle regressioni — baseline corretta (`da7e08b9…HEAD`)

| regressione | commit introduttivo (verificato con `git log -S`) | riferimenti |
|---|---|---|
| **D1** — gate che rifiuta il tool fisico con flag `False` | **`be2434b`** *«Portare la decisione delle azioni nel turno di Isola (#6)»*, raffinato da **`f5e0dae`** | `isola_controllore.py:3258`, `:3354`, `:3799`, `:3807` |
| **D2** — `_voce_isola` offre tutti i tool con flag `False` | **`be2434b`** (nasce il flag) + filtro **mai introdotto** nel resto della finestra | `:3599` |
| **D3** — system prompt cambiato (blocco «[Decisione ed esecuzione delle azioni fisiche]») | **`4dc800f`** *«Rendi esplicito il passaggio dalla decisione fisica al tool»* (unico commit che lo introduce, dentro la finestra) | `isola_conversazione.py:316` |
| **D4** — `_richiesta_corrente` campo singolo, senza lock | **`be2434b`** (`+self._richiesta_corrente = testo`, `+flag = True`) | `:3759`, `:3799`, `:3807` |
| **D5** — +3 thread e 4 turni interni a priorità chat (`threading.Thread` **8 → 11**) | **`07f0e2a`**, **`131e81c`**, **`d5ac76a`**, **`2aa1986`**, **`7bf7ec2`** (tutti con `strumenti_consentiti`) · **`c849c41`/`0481594`** (decisioni progressive nel turno) · **`087c7b8`/`6fbd11f`** (serializzazione) | filtri `:1568, :1968, :2115, :2693` |
| (nota) | **`71b413d`** *«Rimuove l'ingresso H24 legacy del CicloPonte»* → causa il crash delle nostre suite (`CicloPonte` senza `richiedi_iniziativa`) | — |
| (nota) | **`9590128`** estrae `isola_validazione_piano.py` (−616 righe dal Pianificatore) | — |

---

## 2. Correzione 2 — stato reale della suite dei 21 test

**La suite NON è disponibile su GitHub.** Fatti verificati:

| verifica | esito |
|---|---|
| `tools/test_diagnosi_tool.py` esiste **nel workspace** | **SÌ** — 419 righe, 15.013 byte, Python 3.11.2 |
| il workspace è un repository git? | **NO** — `git rev-parse --show-toplevel` → *fatal: not a git repository*; **nessun remote** configurato |
| cosa è tracciato su GitHub | **32 file**; l'unico test è `tests/test_isola_validazione_piano.py` — **la cartella `tools/` non esiste affatto nel repository** |
| è stato committato? | **NO** — e **non è committabile da qui** (niente `.git`, niente remote, niente credenziali) |

**Dichiarazione esplicita:** `tools/test_diagnosi_tool.py` **non è riproducibile
dal repository GitHub**. Chi clona `riflettosamente/isola` **non la trova**.

### 2.1 Come sono stati eseguiti i 21 test (riproducibili solo in questo workspace)

```bash
# ambiente: Python 3.11.2, dipendenze esterne STUBATE nel test
# (pydantic, requests, PySide6, bs4, duckduckgo_search) — nessuna rete, nessun LM Studio
python3 tools/test_diagnosi_tool.py
# atteso:  DIAGNOSI TOOL — RISULTATO: 21 OK, 0 FAIL
```

Il file (419 righe) fa, in ordine: **T2** gate di `avvia_azione_fisica` con
flag `False`/`True` su un `Controllore` costruito con `__new__` + attributi finti ·
**T3** `_inoltra()` con `_chat` intercettato (turno singolo e **due thread** sullo
stesso Controllore, per la sovrascrizione di `_richiesta_corrente`) · **T4**
`Conversazione.rispondi()` reale con LLM finto e 3 strumenti registrati ·
**T5** corpo di `_voce_isola` (statico) + rifiuto del handler con flag `False` ·
**C1** due thread sulla **stessa** `Conversazione` · **C2** coda `IsolaLLM` reale
con `requests.post` finto e 6 thread (serializzazione, payload, echi).

**Per renderla riproducibile da GitHub** serve committare e pushare il file —
operazione che **non posso eseguire da questo workspace** (nessun repository git).
Finché non avviene, i risultati dei 21 test vanno letti come **eseguiti qui, non
verificabili da chi clona**. *(Da decidere: aggiungere `tools/` al repository, o
spostare la suite in `tests/` accanto a `test_isola_validazione_piano.py`.)*

---

## 3. Risultati (eseguiti in questo workspace)

**`python3 tools/test_diagnosi_tool.py` → 21 OK, 0 FAIL**

| blocco | esito |
|---|---|
| **T2a** flag `False` → `{"avviata": false, "motivo": "Lo strumento è disponibile solo durante una richiesta chat di Emi."}` · **T2b** flag `True` → gate non scatta | **OK** |
| **T3a** entrambe le `_chat()` con flag `True` e richiesta corretta · **T3b sovrascrizione di `_richiesta_corrente` fra due turni concorrenti** · **T3c flag azzerato da un altro turno** | **OK** |
| **T4a-c** payload con tutti i tool, nessun filtro, blocco prompt presente | **OK** |
| **T5a-e** `_voce_isola`: no flag, no filtro, `rispondi(solo_isola=True)`, handler rifiutato | **OK** |
| **C1a-c** stessa `Conversazione` su 2 thread: 0 eccezioni, nessun incrocio | **OK** |
| **C2a-e** coda `IsolaLLM` con 6 thread: max parallelo **1**, payload invariati, 6 echi = 6 richieste | **OK** |

**T3b/T3c restano confermati tra i problemi dimostrati** (come richiesto): campi
singoli senza lock, `_richiesta_corrente` (`:3759`) e `_azione_chat_abilitata`
(`:3799`) azzerati dal `finally` (`:3807`) alla fine del turno altrui; i gate
(`:3258`, `:3354`) possono leggere il valore di un altro turno.

**Altre suite locali (allineate al workspace):** `test_condivisa 111` ·
`test_afk 62` · `test_problemi 35` · `test_memvisiva 44` · `test_ricordi 79` ·
`test_h24 64` · `test_p5 69` · `test_p6 47` · `test_separazione 30` ·
`test_diag 37` · `test_pannelli 833 OK / 13 FAIL` (identici al baseline).
**Anche queste suite vivono solo nel workspace**: su GitHub esiste solo
`tests/test_isola_validazione_piano.py`.

---

## 4. Sintesi: dimostrato vs ipotesi

**Dimostrato:** D1 (gate con flag `False`) · D2 (offerta senza filtro in
`_voce_isola`) · **D4/T3b-T3c (concorrenza sui campi di stato)** · T4 (nessun
filtro nella chat ordinaria) · C1 (istanza `Conversazione` condivisa sicura) ·
C2 (coda `IsolaLLM` serializzata e non alterata).
**D3 e D5** sono fatti di codice (commit e conteggi), il loro **effetto sul
modello** resta un'ipotesi.

**Ipotesi aperte (richiedono il PC):** P1 nessun `tool_calls` · P2 il prompt
(`4dc800f`) altera il comportamento · P3 i nuovi thread ritardano la coda ·
P4 `max_tokens=1024` tronca gli argomenti · P5 il rifiuto di D1 si verifica in
esecuzione reale.

**Esclusi:** registrazione strumenti · filtro `strumenti_consentiti` sulla chat
ordinaria · flag `False` nella risposta a Emi · perdita di `tool_calls` nel
formato standard · blocco di `save_visual_note` (non legge il flag) · rilascio
del flag (`try/finally`) · annullamento reciproco chat/turni interni · struttura
del ciclo dei tool.

**Per `save_visual_note`:** D1-D5 **non** lo spiegano → causa resta P1/P2.

---

## 5. Soluzioni e limiti

**Nessuna soluzione applicata**, come richiesto (nessun codice applicativo
modificato in questo giro). Restano in attesa della conferma di **P1/P5**:
B1 (`tool_calls` in entrambe le posizioni), B2 (`max_tokens` dedicato con i
tool), allineamento offerta/flag.

**Limiti:** prove con oggetti/LLM finto, **nessuna con LM Studio o finestra
reale**; suite **non disponibili su GitHub** (vedi sez. 2); concorrenza esercitata
con 2 e 6 thread; le suite `test_condivisa/afk/problemi/h24/p6` restano non
allineate al codice importato (lacuna già documentata).

---

## 6. Stato

**Due correzioni applicate: confronto Git rifatto su `da7e08b9eb037546a0f96d04fff26a62c884187c`
(63 commit fino a HEAD) con attribuzione aggiornata; stato reale della suite
documentato (locale, non su GitHub, non riproducibile da chi clona). 21/21 verifiche
eseguite localmente. T3b/T3c confermati come problema dimostrato. Nessun codice
modificato, nessuna soluzione applicata.**

---

# ANALISI SOLUZIONE B (18-12-2026)

> **Archivio.** Testo di `docs/VERIFICA.md` COME ERA prima dell'implementazione
> della soluzione B (contesto per richiesta con threading.local). Testo invariato.

# VERIFICA — Soluzione alla concorrenza T3b/T3c: analisi delle alternative

**Data:** 18-12-2026 · **sola analisi: nessun codice, prompt o configurazione modificato · nessuna soluzione applicata.**
**`save_visual_note` resta un problema SEPARATO e NON è risolto da questa analisi.**

> **Archivio.** I report precedenti sono in `docs/VERIFICA_archivio.md`, invariati.

---

## 1. Anatomia del problema (fatti, dal codice)

### 1.1 Chi scrive e chi legge

| campo | scrittori | lettori |
|---|---|---|
| `_richiesta_corrente` | **solo `_inoltra()`** (`:3759`, azzerato `:3808`) | `avvia_azione_fisica:3264`, `gestisci_chiarimento_attivita:3372` |
| `_azione_chat_abilitata` | **solo `_inoltra()`** (`:3799`, azzerato `:3807`) | `avvia_azione_fisica:3258`, `gestisci_chiarimento_attivita:3354` |

Sono **stato di turno** (nascono e muoiono con un turno) conservato su un
**oggetto singleton** (il Controllore), letto da handler che possono girare in un
turno diverso da quello che li ha scritti.

### 1.2 Thread effettivi

| thread | cosa esegue |
|---|---|
| `_thread_invio` (`:3823`) | `_invia_sotto()` → `_inoltra()` — **unico percorso di produzione** (`invia()` **non ha chiamanti**: verificato) |
| thread della finestra | `tick()` (`isola_finestra_qt_modificato:1622`) → `_avanza_azioni` → `_voce_isola` |
| thread dedicati | `_esegui_turno_ripresa` (`:2570`), iniziativa (`:1988`), percezioni (`:2136`), decisione progressiva (`:1612`) |
| worker LLM | `isola_llm` (unico) |

### 1.3 Raggiungibilità: cosa chiude oggi la corsa

- **`invia_in_thread:3821`** → `if self._thread_invio and self._thread_invio.is_alive(): return` → un secondo messaggio durante un turno **viene SCARTATO** (non accodato): i due `_inoltra` **non si sovrappongono** per questa via.
- I turni interni e `_voce_isola` girano su thread **diversi** e **non scrivono** questi due campi: condividono solo `Conversazione` (test C1: sicuro).
- **Conclusione:** T3b/T3c sono **difetti reali del disegno dello stato**, ma con gli ingressi attuali la sovrascrizione **non è raggiungibile dalla finestra** — lo è solo se: (a) si wiresse `invia()`, (b) un percorso futuro chiamasse `_inoltra` direttamente, (c) il test sintetico che l'ha dimostrata.
- **Nota collaterale:** il guard **perde** i messaggi concorrenti: è una serializzazione accidentale con un effetto collaterale (messaggio di Emi perso), non una coda.

---

## 2. Alternative a confronto

| | **A — Serializzare i turni** | **B — Contesto per richiesta (stato non condiviso)** | **C — Richiesta come parametro del tool** | **D — Rimuovere il gate** |
|---|---|---|---|---|
| **idea** | un lock/coda attorno al turno (`_inoltra` → `rispondi`) | i due campi diventano **per-thread** (`threading.local()`): ogni turno ha il suo slot, impostato e azzerato in `try/finally` | la richiesta passa nello **schema** del tool e torna nei parametri | niente gate |
| **garanzia 1 (nessuna sovrascrizione)** | ✅ | ✅ (slot separati per costruzione) | ✅ | ❌ |
| **garanzia 2 (richiesta giusta per `avvia_azione_fisica`)** | ✅ (turno unico) | ✅ (letta dallo stesso thread che ha eseguito `rispondi`) | ⚠️ dipende dal modello (può ometterla o sbagliarla) | ❌ |
| **garanzia 3 (chat vs turni interni)** | ✅ ma **accodandoli** | ✅ per costruzione: i turni interni hanno un thread e slot vuoto → gate rifiuta come oggi | ⚠️ serve un altro criterio | ❌ |
| **rischio principale** | il lock avvolge `rispondi()` (LLM, decine di secondi) → **tick/UI in attesa**, iniziativa H24 e percezioni in coda, rischio di stallo con la preemzione della chat | se un giorno un turno girasse su un thread riusato, lo slot andrebbe azzerato comunque dal `finally` (mitigato); stato meno ispezionabile da `self` | cambia **schema e prompt** (vincolo: non toccare), il modello potrebbe non restituirlo, e il vincolo «solo in chat» andrebbe riformulato | perde il vincolo «solo durante una richiesta chat di Emi» |
| **impatto sui moduli** | `isola_controllore.py` (+lock/attesa), probabili test più fragili, possibile interazione con H24 | **solo `isola_controllore.py`** (definizione slot + 2 gate + `_inoltra`) | shell (schema) + handler | shell + handler |
| **impatto su H24/AFK/percezioni/memoria** | **alto** (ritardi e code) | **nessuno** | nessuno | nessuno |
| **secondo sistema decisionale** | no | no | no | no |

**Perché A è meno adatta di quanto sembri:** la serializzazione **esiste già**
(guard `:3821`) e il suo effetto collaterale è che i messaggi concorrenti
**vengono persi**. Formalizzarla significherebbe scegliere tra: (i) tenere lo
scarto (nessun guadagno per T3b/T3c, che restano coperti solo se un nuovo
ingresso chiama `_inoltra`) o (ii) mettere una coda vera, cambiando il
comportamento di H24 (i messaggi non verrebbero più persi) — una modifica
comportamentale **fuori perimetro**. Inoltre il lock su `rispondi()` rischia di
bloccare il tick mentre aspetta l'LLM.

---

## 3. Soluzione raccomandata: **B — contesto per richiesta (slot per thread)**

### 3.1 Disegno

```python
# isola_controllore.py, __init__
self._turno = threading.local()          # slot per-thread, nessun lock

# _inoltra()  (unico scrittore, come oggi)
self._turno.richiesta = testo
self._turno.chat = True
try:
    ...                                   # _chat → rispondi → ciclo tool
finally:
    self._turno.richiesta = ""
    self._turno.chat = False              # azzeramento SEMPRE, come oggi

# gate nei due handler (sostituisce getattr(self, "_azione_chat_abilitata", False))
if not getattr(self._turno, "chat", False):  → rifiuto
richiesta = str(getattr(self._turno, "richiesta", "") or "")
```

### 3.2 Perché soddisfa i quattro obiettivi

1. **Nessuna sovrascrizione**: lo slot è del thread, non dell'istanza → due
   turni concorrenti non possono più leggersi l'un l'altro (la prova T3b diventa
   impossibile per costruzione).
2. **Richiesta giusta**: `avvia_azione_fisica` legge la richiesta **del thread
   in cui sta girando il ciclo tool**, che è lo stesso thread di `_inoltra` che
   l'ha scritta → associazione garantita, non sperata.
3. **Chat vs turni interni**: i turni interni girano su thread propri → il loro
   slot è vuoto → il gate rifiuta **esattamente come oggi**; nessuna coda, nessun
   lock, nessun ritardo per iniziativa autonoma, percezioni o ripresa.
4. **Nessun secondo decisore**: la decisione resta di Isola in `Conversazione`;
   non si aggiunge logica, solo la **sede** dello stato.

### 3.3 Cosa NON cambia

`invia_in_thread` (guard `:3821`, scarto dei messaggi concorrenti) · priorità e
worker `isola_llm` · `plan_action`, movimento, posizioni · iniziativa AFK
(`start_afk`, `decidi_afk` remoto), percezioni, memoria, attività condivisa ·
prompt e schema degli strumenti · `_voce_isola` e i turni interni.

### 3.4 Rischi residui della scelta B

1. Stato **meno ispezionabile**: i test che leggono `self._azione_chat_abilitata`
   vanno aggiornati (oggi: solo `tools/test_diagnosi_tool.py`).
2. Se un handler venisse invocato **fuori** da un turno (test, percorso futuro),
   lo slot è vuoto → rifiuto, come il default attuale: **comportamento sicuro**.
3. Se in futuro i turni girassero su un **pool di thread riusati**, il `finally`
   resta l'unica garanzia: va mantenuto (come già oggi).
4. Non risolve ciò che il guard **nasconde**: il messaggio concorrente viene
   comunque **scartato** da `:3821` — è una questione separata (H24), non toccata.

---

## 4. Test necessari PRIMA dell'implementazione

| # | test | verifica |
|---|---|---|
| **B1** | due thread, ciascuno con il proprio turno, handler intercettato | ogni handler legge la **propria** richiesta → T3b diventa impossibile |
| **B2** | `avvia_azione_fisica` dentro il turno A e dentro il turno B | richiesta di A rispettivamente di B, **mai incrociata** (garanzia 2) |
| **B3** | chiamata **fuori** da un turno (slot vuoto) | rifiuto identico all'attuale («solo durante una richiesta chat») |
| **B4** | turno interno con `strumenti_consentiti=[...]` | slot vuoto → tool fisico **rifiutato**, come oggi |
| **B5** | `_voce_isola` (flag assente) | rifiuto invariato |
| **B6** | invariati: iniziativa AFK, percezioni sonore, memoria/`ORIGINE_AFK`, attività condivisa, priorità chat, guard `:3821` | nessun cambi di comportamento |
| **B7** | regressione completa (`test_diagnosi_tool` con asserzioni aggiornate, `test_condivisa`, `test_afk`, `test_problemi`, `test_h24`, `test_p6`, `test_pannelli` 833/13) | 0 FAIL |
| **B8** | **PC (da dichiarare)**: messaggio vero → tool eseguito, riga in `isola_tool_audit.jsonl` con la richiesta corretta | prova reale |

---

## 5. Fuori perimetro

- **`save_visual_note`**: problema **separato**, **non risolto** da questa
  analisi (le cause restano P1/P2 del report precedente: modello o posizione dei
  `tool_calls`).
- Nessuna modifica a prompt, schema degli strumenti, `isola_llm.py`, H24, AFK,
  percezioni, memoria, attività condivise.
- Nessuna coda, nessun lock, nessun secondo sistema decisionale introdotti.

---

## 6. Stato

**Analisi conclusa: alternative A/B/C/D confrontate con garanzie, rischi e
impatto sui moduli; raccomandata la soluzione B (stato per richiesta, slot per
thread) con i suoi 4 rischi residui; 8 test (B1-B8) definiti per prima
dell'implementazione. Nessuna modifica applicata.**

---

# SOLUZIONE B IMPLEMENTATA (controllore 1.5.1, 18-12-2026)

> **Archivio.** Testo di `docs/VERIFICA.md` COME ERA prima della correzione
> 1.5.2 (slot nato nel costruttore). Testo invariato.

# VERIFICA — Soluzione B implementata: contesto per richiesta con `threading.local()`

**Data:** 18-12-2026 · **1 sorgente modificato · `test_diagnosi_tool` 27/27 · B7: nessun fallimento introdotto.**
**`save_visual_note` resta un problema SEPARATO, non toccato.**

> **Archivio.** I report precedenti sono in `docs/VERIFICA_archivio.md`, invariati.

---

## 1. File modificati e versioni

| file | da → a | cosa |
|---|---|---|
| `isola/isola_controllore.py` | `1.5.0` → **`1.5.1`** | rimossi `_richiesta_corrente` e `_azione_chat_abilitata`; + **`_slot_turno()`** (slot `threading.local`, creato pigramente) · `_inoltra()` diventa wrapper che imposta/azzera lo slot in `finally`, corpo spostato in **`_inoltra_turno()`** · i **2 handler** leggono solo lo slot |
| `tools/test_diagnosi_tool.py` | 21 → **27 verifiche** | T3 riscritto come **due `_inoltra` reali concorrenti**; nuova sezione **B2**; T5a/T5a2 sul wrapper |
| `tools/test_afk · test_condivisa · test_h24 · test_p5 · test_problemi` | asserzioni | solo allineamento `version: 1.5.1` del Controllore |

**Non modificati:** prompt, schema degli strumenti, `isola_llm.py`, `isola_conversazione.py`, `isola_azioni.py`, `isola_pianificatore.py`, `isola_memoria.py`, `isola_customtkinter.pyw`, `isola_finestra_qt_modificato.py`, `isola_cognitive_engine.py`, `save_visual_note`, **guard `invia_in_thread():3821` (scarto invariato)**, H24, AFK, percezioni, attività condivise.

---

## 2. Soluzione applicata

```python
# __init__ (pigro, come _risposte()) — NESSUN lock, NESSUNA coda
def _slot_turno(self) -> threading.local: ...

# _inoltra(): ingresso/uscita del turno
slot = self._slot_turno(); slot.richiesta = testo; slot.chat = True
try:    return self._inoltra_turno(testo)      # corpo invariato
finally: slot.richiesta = ""; slot.chat = False

# i due handler: lettura SOLO dal proprio thread
if not getattr(self._slot_turno(), "chat", False):  → rifiuto
richiesta = str(getattr(self._slot_turno(), "richiesta", "") or "")
```

- **Inizializzazione all'inizio del percorso e azzeramento sempre nel `finally`**, vale anche per le uscite anticipate (gate, rifiuti, episodio attivo).
- **Ogni handler legge esclusivamente il contesto del proprio turno chat**: lo slot è del thread che esegue `rispondi()`, lo stesso di `_inoltra()` che lo ha scritto.
- **Nessun lock, nessuna coda, nessun secondo decisore**: la decisione resta di Isola in `Conversazione`; è cambiata solo la *sede* dello stato.
- **Invariati per costruzione:** turni interni su thread propri → slot vuoto → entrambi gli handler rifiutano; `_voce_isola` idem; H24, AFK, percezioni, memoria, attività condivise, priorità worker senza cambi.

---

## 3. Test eseguiti — risultati effettivi

### 3.1 `tools/test_diagnosi_tool.py` → **27 OK, 0 FAIL**

| blocco | verifica | esito |
|---|---|---|
| **B1** (T3b/T3c riscritti) | **due chiamate CONCORRENTI reali a `_inoltra()`**, richieste diverse, stesso Controllore: ciascuno ha visto `chat=True` e **la propria** richiesta, all'ingresso e dopo la finestra di concorrenza | **OK — 0 contaminazioni** |
| **B2a** | `avvia_azione_fisica` nel turno A → memoria: `Richiesta di Emi: richiesta A di Emi` | **OK** |
| **B2b** | turno B → `richiesta B di Emi`, **nessuna traccia della A** | **OK** |
| **B2c** | `gestisci_chiarimento_attivita` nel turno C → `resume_staged_decision("chiarimento per la C")` | **OK** |
| **B2d** | slot vuoto → **entrambi gli handler rifiutano** | **OK** |
| **B2e** | entrambi leggono **solo** `_slot_turno()`, nessun vecchio campo | **OK** |
| T2a-b | gate con slot attivo/inattivo | **OK** |
| T4a-c | payload con tutti i tool, nessun filtro, blocco prompt | **OK** |
| T5a/T5a2 | `_voce_isola` non imposta il contesto · `_inoltra` imposta e azzera lo slot nel `finally` | **OK** |
| T5b-e | senza filtro, `rispondi(solo_isola=True)`, handler rifiutato | **OK** |
| C1a-c | stessa `Conversazione` su 2 thread: 0 eccezioni, nessun incrocio | **OK** |
| C2a-e | coda `IsolaLLM` (6 thread): max parallelo **1**, payload invariati, 6 echi = 6 richieste | **OK** |

### 3.2 Regressione B7 — fallimenti preesistenti vs introdotti

| suite | esito | classe |
|---|---|---|
| `test_pannelli.py` | **833 OK, 13 FAIL — identici al repository di partenza** | **preesistenti, invariati** |
| `test_diagnosi_tool.py` | **27 OK, 0 FAIL** | verdi |
| `test_problemi.py` | **31 OK, 4 FAIL** (`3a`, `3b` su avvio in chat, `4a`, `4b` versioni) | **preesistenti** (registrati dopo l'import) |
| `test_condivisa.py` | crash: `'CicloPonte' object has no attribute 'richiedi_iniziativa'` | **preesistente** (`71b413d` ha rimosso la porta dalla shell) |
| `test_afk.py` | crash: `cannot import name 'AFK_SYSTEM_PROMPT'` | **preesistente** (simbolo rimosso dal Pianificatore upstream) |
| `test_h24.py` | crash: `cannot import name 'RIPRESA_SYSTEM_PROMPT'` | **preesistente** (idem) |
| `test_p6.py` | crash: `'CicloPonte' object has no attribute '_iniziativa'` | **preesistente** (`_iniziativa` è passata al Controllore) |
| `test_ricordi.py` · `test_diag.py` | **79/0 · 37/0** | verdi |
| `test_memvisiva.py` | **42 OK, 2 FAIL** (`6a` aspetta memoria_visiva `0.2.0`, realtà `0.3.0`; `6c` aspetta conversazione `0.5.2`/shell `1.5.1`, realtà `0.6.2`/`2.3.0`) | **preesistenti** (versioni cambiate dall'import) |
| `test_separazione.py` | **29 OK, 1 FAIL** (`8 versioni`, stesso motivo: `0.6.2`/`2.3.0`) | **preesistente** (idem) |

**Nessun fallimento è stato introdotto da questa modifica.** Le uniche
asserzioni toccate in questo lotto sono le **versioni del Controllore**
(`1.5.1`) in 5 file di test; i 9 problemi sopra derivano dall'import del
repository upstream (simboli rimossi: `richiedi_iniziativa`, `AFK_SYSTEM_PROMPT`,
`RIPRESA_SYSTEM_PROMPT`, `_iniziativa` nella shell) e da versioni non
rallineate (`0.3.0`, `0.6.2`, `2.3.0`).

### 3.3 Verifica finale sui vecchi campi condivisi

| verifica | esito |
|---|---|
| assegnazioni/letture di `_azione_chat_abilitata` / `_richiesta_corrente` come stato | **0** |
| residui nei sorgenti | **2**, nel **changelog** che documenta la rimozione (`isola_controllore.py:69-70`) — documentazione, non codice |
| residui nei test | **1**: `test_diagnosi_tool.py:375`, l'**asserzione di assenza** |
| `py_compile` su `isola/*.py isola/*.pyw` | **OK** (20 file) |

---

## 4. Limiti delle verifiche

1. **Nessuna prova con LM Studio o finestra reale**: tutto eseguito con oggetti finto/LLM finto → **non è verificato** il comportamento reale con Gemma (B8 aperto: messaggio vero → riga in `isola_tool_audit.jsonl` con la richiesta corretta).
2. **Concorrenza esercitata con 2 thread** e finestra di 250 ms: prova l'interleaving, non il carico reale.
3. **Le suite non allineate al repository importato restano tali** (9 problemi in §3.2): il riallineamento è fuori perimetro di questo lotto.
4. **`save_visual_note` non è toccato e non è risolto** (cause P1/P2).
5. Il **guard `invia_in_thread():3821`** continua a **scartare** i messaggi concorrenti: la soluzione B elimina la contaminazione dello stato, **non** la perdita dei messaggi (questione H24, non toccata).

---

## 5. Stato

**Soluzione B implementata: slot thread-local per richiesta, wrapper `_inoltra` con `finally`, 2 handler aggiornati. `test_diagnosi_tool` 27/27 (B1, B2a-e, T2-T5, C1, C2); regressione B7 con **0 fallimento introdotto**; residui ai vecchi campi **0 nel codice**. Nessun lock, coda, prompt, schema o `isola_llm.py` toccato; guard `invia_in_thread` invariato; `save_visual_note` fuori perimetro.**

**Non eseguito e quindi non dichiarato superato:** qualsiasi prova runtime con LM Studio o finestra reale.

---

# CORREZIONE 1.5.2 — SLOT NATO NEL COSTRUTTORE (18-12-2026)

> **Archivio.** Testo di `docs/VERIFICA.md` COME ERA prima della diagnosi
> lettura-only del tool calling (chiamate narrate, audit vuoto). Testo invariato.

# VERIFICA — `threading.local()` pigro: rischio confermato e correzione 1.5.2

**Data:** 18-12-2026 · **1 sorgente modificato (`isola_controllore.py 1.5.1 → 1.5.2`) · `test_diagnosi_tool` 35/35 · nessun fallimento introdotto.**
**Nessun test con LM Studio: rimandato, come richiesto, a una sessione separata sul PC.**

> **Archivio.** I report precedenti sono in `docs/VERIFICA_archivio.md`, invariati.

---

## 1. La domanda di Emi e la conclusione

> Due thread che accedono contemporaneamente per la prima volta a `_slot_turno()`
> potrebbero creare due oggetti distinti e sovrascrivere il riferimento `_turno`?

**SÌ: il rischio è concreto.** Misurato, non ipotizzato.

Il ramo pigro era un check-then-set su `self.__dict__`:

```python
slot = self.__dict__.get("_turno")
if slot is None:
    slot = threading.local()
    self.__dict__["_turno"] = slot   # <-- l'ultimo scrive, il primo perde il riferimento
return slot
```

Tra il `get` (entrambi vedono `None`) e i due `set` il GIL può passare il
controllo: l'ultimo `set` **vince**, e il thread che ha creato l'altro oggetto
continua a scrivere in uno `threading.local()` **orfano**, mentre gli handler —
che richiamano `_slot_turno()` — leggono il **vincitore**. Conseguenza: la
richiesta scritta dal turno perdente **non è visibile**, e il gate si comporta
come se non ci fosse un turno di chat (rifiuto o valore vuoto).

**Misura (600 round × 8 thread, `sys.setswitchinterval(1e-6)` per forzare
l'interleaving):**

| pattern | round con oggetti distinti |
|---|---|
| pigro `get → set` (il precedente) | **25 / 600** |
| in quei 25 round, scrittura non raggiungibile tramite il riferimento finale | **25 / 25** |
| corretto (`setdefault`) | **0 / 600** |

---

## 2. Correzione minima applicata

1. **`__init__`**: il riferimento nasce lì, come proposto —
   `self._turno = threading.local()`. Il percorso di produzione **non tocca mai**
   il ramo pigro.
2. **Ramo di compatibilità** (necessario perché i test costruiscono il
   `Controllore` con `__new__`, senza `__init__`): la creazione passa da
   `get → set` a **`dict.setdefault`**, che per una dict ordinaria è un'unica
   operazione in C **senza rilascio del GIL** → due thread che arrivano insieme
   ricevono **lo stesso oggetto**.

```python
slot = self.__dict__.get("_turno")
if slot is not None:
    return slot
return self.__dict__.setdefault("_turno", threading.local())
```

**Nessun lock, nessuna coda, nessun nuovo decisore.** Tutto il resto della
soluzione B è **invariato** (`_inoltra` wrapper + `finally`, `_inoltra_turno`,
i due handler che leggono dallo slot).

---

## 3. File modificati e versioni

| file | da → a | delta |
|---|---|---|
| `isola/isola_controllore.py` | `1.5.1` → **`1.5.2`** | **+29 / −7 righe** vs upstream HEAD: una riga in `__init__`, 3 nel ramo pigro, 2 docstring, resto changelog + versione |
| `tools/test_diagnosi_tool.py` | 27 → **35 verifiche** | nuova sezione **R** (R0a-R0c, R1-R3) |
| `tools/test_afk · test_condivisa · test_h24 · test_p5 · test_problemi` | asserzioni | solo `version: 1.5.2` del Controllore |

**Non toccati:** prompt, schema degli strumenti, `isola_llm.py`, altri moduli,
`save_visual_note`, guard `invia_in_thread()` (che continua a scartare i messaggi
concorrenti).

**Verifica di perimetro:** diff contro upstream HEAD (`a36fddd`) → le uniche righe
di codice cambiate sono `self._turno = threading.local()` in `__init__` e il
`return self.__dict__.setdefault(...)`; **nessuna `Lock()` aggiunta**;
`_chat`, `contesto_assenza`, `registra_decisione_afk`, `registro_azioni`,
`invia_in_thread`, `_avanza_azioni` sono **identiche** a upstream (confronto
md5 dei corpi). `py_compile` su 20 file: **OK**.

> Nota: upstream HEAD (`a36fddd` *Add files via upload*) contiene già la
> soluzione B 1.5.1 — quindi il delta locale di questo giro è **solo** la
> correzione 1.5.2.

---

## 4. Test eseguiti

### 4.1 Suite `tools/test_diagnosi_tool.py` → **35 OK, 0 FAIL**

| # | verifica | esito |
|---|---|---|
| **R0a** | replica del pattern pigro `get → set`, 8 thread × 600 round | **OK** — **25/600** round con oggetti distinti (rischio confermato) |
| **R0b** | in quei round, la scrittura del thread perdente non è raggiungibile dal riferimento finale | **OK** — **25/25** |
| **R0c** | `_slot_turno()` corrente, ramo di compatibilità forzato (`__dict__.pop("_turno")`) | **OK** — **0/600** divergenze |
| **R1** | `__init__` contiene `self._turno = threading.local()` | **OK** |
| **R1b** | nessun `self.__dict__["_turno"] =` residuo; presente il `setdefault` | **OK** |
| **R1c** | nessun lock introdotto per lo slot | **OK** |
| **R2** | oggetti costruiti **senza** `__init__`: stesso slot, nessuna eccezione | **OK** |
| **R3** | due turni sovrapposti (barriera + 50 ms) sullo stesso Controllore: ognuno rilegge **la propria** richiesta con `chat=True` | **OK** — `{'A': ('richiesta A', True), 'B': ('richiesta B', True)}` |
| B1 | due `_inoltra()` reali concorrenti: nessuna contaminazione | **OK** |
| B2a-c | `avvia_azione_fisica` e `gestisci_chiarimento_attivita` ricevono la richiesta del proprio turno | **OK** |
| B2d-e | fuori turno entrambi rifiutano; leggono solo lo slot | **OK** |
| T2 · T4 · T5a-e | gate, payload con tutti i tool, wrapper con `finally`, `_voce_isola` | **OK** |
| C1a-c | stessa `Conversazione` su 2 thread | **OK** |
| C2a-e | coda `IsolaLLM` (6 thread): max parallelo **1**, payload invariati, 6 echi | **OK** |

### 4.2 Regressione — fallimenti preesistenti vs introdotti

| suite | esito | classe |
|---|---|---|
| `test_diagnosi_tool` | **35 OK, 0 FAIL** | verdi |
| `test_pannelli` (statica) | **833 OK, 13 FAIL — identici al repository di partenza** | preesistenti |
| `test_ricordi` · `test_diag` | **79/0 · 37/0** | verdi |
| `test_p5` | **67 OK, 2 FAIL** — `T4c` (contesto in `_chat`), `V6 lock sempre 3` | **preesistenti**: `with self._mx_avanzamento` è **7** sia in upstream sia nel mio file; il test si aspetta 3 → asserzione non allineata all'import |
| `test_problemi` | **31 OK, 4 FAIL** — `3a`, `3b`, `4a`, `4b` | preesistenti (post-import) |
| `test_memvisiva` | **42 OK, 2 FAIL** — `6a` (`0.2.0` vs reale `0.3.0`), `6c` (`0.5.2`/`1.5.1` vs `0.6.2`/`2.3.0`) | preesistenti (versioni dell'import) |
| `test_separazione` | **29 OK, 1 FAIL** — `8 versioni` (stesso motivo) | preesistente |
| `test_condivisa` · `test_afk` · `test_h24` · `test_p6` | crash su simboli rimossi upstream (`richiedi_iniziativa`, `AFK_SYSTEM_PROMPT`, `RIPRESA_SYSTEM_PROMPT`, `_iniziativa` nella shell) | preesistenti |

**0 fallimenti introdotti da questa modifica**, provato in tre modi: delta di 29+/7−
righe confinato a `__init__`/`_slot_turno`/changelog; nessuna `Lock()` aggiunta e
conteggio `with self._mx_avanzamento` invariato (7 = 7); le 6 funzioni vicine
sono **bit-identiche** a upstream. Le asserzioni di versione toccate riguardano
solo il Controllore.

---

## 5. Limiti

1. **Nessun test runtime con LM Studio o finestra reale** — rimandato alla
   sessione separata sul PC, come richiesto.
2. **R0a/R0c sono misure probabilistiche**: l'interleaving è forzato con
   `sys.setswitchinterval(1e-6)`, quindi la frequenza reale in produzione è più
   bassa, non nulla. **R0c** (0/600) è un'osservazione, non una prova formale di
   atomicità: la garanzia poggia su `__init__` (che elimina il ramo pigro in
   produzione) e sulla natura di `dict.setdefault` su dict ordinarie.
3. R3 usa un Controllore senza `__init__` (ramo di compatibilità) e due thread:
   copre l'interleaving, non il carico reale.
4. Le suite non allineate all'import restano tali (9 problemi in §4.2): il
   riallineamento è fuori perimetro.
5. **`save_visual_note` non è toccato né risolto** (cause P1/P2 del report
   precedente).

---

## 6. Stato

**Correzione 1.5.2 applicata e verificata: il rischio segnalato da Emi era
concreto (25/600 round divergenti con il pattern precedente) ed è eliminato —
lo slot nasce in `__init__` e il ramo di compatibilità usa `dict.setdefault`
(0/600 divergenze). `test_diagnosi_tool` 35/35, regressione senza fallimenti
introdotti, delta confinato a 29+/7− righe nel solo `isola_controllore.py`.**

**Non eseguito e quindi non dichiarato superato:** il test reale con LM Studio.

---

# DIAGNOSI STRUMENTI — CHIAMATE NARRATE (19-12-2026)

> **Archivio.** Testo di `docs/VERIFICA.md` COME ERA prima dell'analisi dei log
> 00:51-00:56 (iniziativa AFK muta, pensieri trattenuti, richiamo associativo).
> Testo invariato.

# VERIFICA — Chiamate narrate ma non eseguite: percorso effettivo e punto di rottura

**Data:** 18-12-2026 · **diagnosi esclusivamente in lettura: nessun file modificato** (nessun prompt, nessuno schema, nessun handler, nessun `isola_llm.py`/`isola_conversazione.py` toccato).
**Nessuna implementazione: si aspetta approvazione.**

> **Archivio.** I report precedenti sono in `docs/VERIFICA_archivio.md`, invariati.

---

## 0. Sintomi da spiegare

| sintomo | osservato sul PC |
|---|---|
| richiesta di spostamento in soggiorno | Isola **narra** `avvia_azione_fisica`, posizione invariata, **TAB Azioni vuoto** |
| richiesta di consultare la memoria visiva | Isola **narra** `check_visual_memories`, **`isola_tool_audit.jsonl` non aggiornato** |
| storicamente | `identify_image` e `list_memory_images` hanno prodotto **chiamate reali registrate** in audit |
| soluzione B (`threading.local()`) | implementata, **il problema persiste** → non era la causa |

**Deduzione strutturale immediata.** L'audit è scritto **solo** dentro
`Conversazione.esegui_strumento()` (`isola_conversazione.py:534`, chiamata a
`:723`). Audit vuoto ⇒ **il dispatch non è mai avvenuto** ⇒ la catena si rompe
**prima o ad `:701`**, non nel Controllore e non negli handler. Questo scarta
anche la soluzione B come causa del sintomo (coerente con quanto osservato).

---

## 1. Percorso effettivo, con file e righe

```
Conversazione.rispondi()                       isola_conversazione.py
  661  usa_strumenti = bool(strumenti)          ← strumenti = _elenco_strumenti() (:485)
  675  "stream": not usa_strumenti              ← con tool: NON in streaming
  678  payload["tools"] = strumenti
  686  self.llm.esegui(payload, PRIORITA_CHAT, stream=payload["stream"], cancel_check=…)
       │
IsolaLLM                                       isola_llm.py
  177  esegui()      → coda a priorità
  299  _lavoratore() → 309 if req.annulla.is_set(): risultato=None
  328  _esegui()     → 333 stream → _post_stream | 335 → _post_json
  ---
  371  requests.post(chat_url, json=req.payload, stream=False, timeout=…)
  378  response.raise_for_status()
  379  dati = response.json()                   ← ULTIMO punto con il JSON INTEGRO
  381  scelta    = (dati.get("choices") or [{}])[0]
  382  messaggio = scelta.get("message") or {}
  384  "finish_reason": scelta.get("finish_reason")
  386  "content":  fix_mojibake(_coerce(messaggio.get("content")))
  390  "reasoning_content": _coerce(messaggio.get("reasoning_content"))
  398  "tool_calls": messaggio.get("tool_calls") or None      ← UNICA posizione letta
       │
  701  richieste = messaggio.get("tool_calls") or []
  703  if not richieste:                        → contenuto = message.content → BREAK
  709  # solo qui il modello "ha chiamato"
  720      argomenti = json.loads(funzione.get("arguments") or "{}")  # TypeError → {}
  723      risultato = self.esegui_strumento(nome, argomenti)
  534      → _registra_audit(...)               ← qui nasce isola_tool_audit.jsonl
```

---

## 2. Dove può interrompersi — prove eseguite sul parser

Simulazioni di risposta (nessun file toccato, `requests.post` intercettato in
memoria) su `_post_json()`:

| # | forma della risposta | `content` restituito | `tool_calls` restituito | `finish_reason` | esito del ciclo |
|---|---|---|---|---|---|
| A | `message.tool_calls` **(formato atteso)** | `""` | **conservato integralmente** (id, nome, argomenti) | `tool_calls` | dispatch + audit ✅ |
| B | **`choices[0].tool_calls`** (posizione alternativa) | `"narrando"` | **`None` — PERSO** | `tool_calls` | **narrazione, nessun audit** ⚠️ |
| C | `message.tool_calls = []` (lista vuota) | `"uso check_visual_memories"` | `None` | `stop` | narrazione, nessun audit (comportamento corretto ma silenzioso) |
| D | `content` come lista di parti | `"ciao mondo"` (`_coerce` ricuce) | `None` | `stop` | ok |
| E | `content = None` | `""` | `None` | `stop` | ok |
| F | `choices = []` (malformato) | `""` | `None` | `None` | `"risposta vuota"` (il turno non esplode) |
| G | corpo senza `choices` | `""` | `None` | `None` | `"risposta vuota"` |
| H | `finish_reason="length"` + `tool_calls` parziali | testo | **conservato**, argomenti troncati | `length` | `json.loads` fallisce → `{}` → handler **richiamato** → **l'audit avrebbe una riga** |

**Stream (caso limite).** `_post_stream()` legge solo `delta.content` e
`delta.reasoning_content` (`:462-469`): nella prova con chunk
`delta.tool_calls` frazionati ha restituito `content="Uso "`,
**`tool_calls=None`**, `finish_reason="tool_calls"` → **una chiamata in streaming
è persa per intero**. Oggi non accade perché `:675` forza `stream=False` quando
ci sono tool — ma è il motivo per cui **B non può essere curata "a caso"**: se un
domani un percorso manda tool in streaming, la chiamata sparisce senza errori.

**Tre letture corrette, una fragile.** `finish_reason` (`:384`) e `content`
(`:386`) sono letti bene; **`tool_calls` è letto in un solo posto (`:398`)**.

---

## 3. Evidenze aggiuntive nel codice (non di parsing)

### 3.1 Registrazione: i due strumenti non sono nella stessa condizione

| blocco | righe shell | strumenti | protezione |
|---|---|---|---|
| memoria_visiva | `_elenco` **938 → 1034** | `check_visual_memories`, `save_visual_note`, `rename_visual_memory` | **un solo `try` ampio**: `except Exception: LOGGER.exception("Strumento memoria_visiva non disponibile")` (`:1033-1034`) |
| visione_web | **1159 → 1231** | 7, tra cui `identify_image`, `list_memory_images` | altro `try` (→ `:1231`) |
| memoria_cognitiva | **1061 → 1143** | 11 | altro `try` (→ `:1143`) |
| **`avvia_azione_fisica`** | **1434** (registro **fuori** da ogni `try`, verificato) | — | sempre registrato |
| totale | | **29** | |

**Conseguenza per `check_visual_memories`:** se il blocco 938-1034 solleva
eccezione (import, Valves, `_memoria_visiva.llm = llm`, o una delle 3
registrazioni), i **3 tool spariscono in silenzio** dal payload → il modello, che
li conosce perché nominati nel DNA, **li narra** → audit vuoto → TAB vuoto.
**Questo sintomo è identico a "il modello non chiama"**: senza il JSON grezzo non
si distinguono.

**Conseguenza per `avvia_azione_fisica`:** è registrato fuori da ogni `try` ed è
**presente nel payload** (verificato in dinamica nelle suite di diagnosi:
`tools = ['avvia_azione_fisica', …]`). Quindi la sua rottura **non è di
registrazione**: resta parsing (caso B) o scelta del modello (caso C).

**Asimmetria utile:** gli strumenti che hanno funzionato in passato stanno nel
blocco **visione_web (1159-1231)**, quello che oggi falla nel blocco
**memoria_visiva (938-1034)** → blocchi diversi, `try` diversi.

### 3.2 Forma dello schema

`avvia_azione_fisica` è l'unico strumento con **`passi`: array di oggetti**
(5 proprietà annidate) e **senza `required`** (shell 1435-1478).
`identify_image`/`list_memory_images`/`check_visual_memories` hanno solo
parametri `string`/`integer` semplici. Se il collo di bottiglia fosse la
**difficoltà del formato nativo Gemma 4 con parametri annidati**, il sintomo
colpirebbe per primo `avvia_azione_fisica` — che infatti è tra i due rotture.
**Non è una prova**: è una differenza oggettiva fra ciò che funziona e ciò che falla.

---

## 4. Diagnosi

**Catena integra fino a `isola_llm.py:379`.** La rottura è tra la riga **379** e
la riga **701** di `isola_conversazione.py`, cioè nella **scelta di quali campi
del JSON leggere**, oppure **nella risposta stessa** (che non contiene chiamate).
Non è nel Controllore, non negli handler, non nello slot thread-local, non nel
`validate_plan`: **nessuno di questi viene raggiunto**, perché l'audit — che è
l'unica prova di raggiungimento — è vuoto.

Due famiglie di cause, **non distinguibili dal solo codice**:

| # | causa | meccanismo nel codice | plausibilità |
|---|---|---|---|
| **H1** | La chiamata **c'è**, ma il server la mette dove `:398` non guarda | provato in laboratorio: caso **B** → `tool_calls=None`, `content="narrando"` | alta per il meccanismo (perdita silenziosa certa), ignota per i fatti |
| **H2** | La chiamata **non c'è**: il modello ha scritto testo (`finish_reason="stop"`, nessun o vuoto `tool_calls`) | caso **C** — comportamento corretto ma muto | alta; è ciò che il testo di Isola sembra dire |
| **H3** | `check_visual_memories` **non era nel payload** (blocco 938-1034 fallito in silenzio) | `try/except` con sola log-line | **specificità forte**: il sintomo memoria_visiva non richiede H1/H2 |
| **H4** | LM Studio scarta i `tools` per questo modello (richiesta accettata, risposta senza chiamate) | identico a H2 lato nostro | media; serve il log del server |

**Ipotizzabili ed escluse:**
- **troncamento `max_tokens=1024` (caso H)**: **escluso** — l'handler sarebbe
  comunque invocato con `{}` e **l'audit avrebbe una riga**;
- **dispatch rotto / nome non corrispondente**: **escluso** — caso **A** dimostra
  che quando il campo è nella posizione attesa, `id`/nome/argomenti passano
  intatti e `esegui_strumento` registrerebbe `MISSING` anche per un nome errato;
- **soluzione B / `threading.local()`**: **esclusa** (il gate non viene raggiunto).

---

## 5. Punto consigliato per la diagnostica temporanea

### 5.1 Raccomandazione primaria — zero codice (da fare subito sul PC)

**Catturare la risposta grezza fuori dal progetto**: log interno di LM Studio o
proxy locale sulla porta `1234`. Il JSON grezzo di **una** di quelle due risposte
chiude H1 vs H2 vs H4 senza toccare il repository. È l'unico passo che rispetta integralmente tutti i vincoli di questa fase.

### 5.2 Punto in-app, se serve una prova dentro Isola (da approvare)

**Punto esatto: `isola_llm.py`, tra la riga 379 e la 381** — cioè dopo
`dati = response.json()` e **prima** di `scelta = …`: è l'ultimo istante in cui il
corpo della risposta esiste integro; tutto ciò che viene dopo ha già scelto cosa
leggere.

```python
379            dati = response.json()
      >>>  # DIAGNOSTICA TEMPORANEA (ISOLA_RAW_LLM=1): dump grezzo pre-parsing
381        scelta = (dati.get("choices") or [{}])[0]
```

Secondario, se il primario mostra che il caso passa dallo streaming:
`_post_stream`, prima del `return` (`:471`), accumulando anche i frammenti di
`delta.tool_calls`.

**Condizioni di sicurezza della diagnostica** (da rispettare quando verrà implementata):
- accesa **solo da variabile d'ambiente** (`ISOLA_RAW_LLM=1`), spenta di default;
- file dedicato (`uploads/diagnostica/isola_llm_raw.jsonl`), **mai** dentro gli
  archivi `.jsonl` del motore;
- campi minimi: `finish_reason`, chiavi di `choices[0]`, chiavi di `message`,
  `tool_calls` grezzo, `len(content)` + prime N caratteri, `usage`;
- **cappello dimensionale** (numero righe e byte) e rotazione, scrittura
  `try/except: pass` per non toccare mai il turno;
- **inerte**: nessun ramo del programma legge quel file, nessun comportamento
  cambia; destinata a essere rimossa dopo la diagnosi.

**Fuori perimetro, come richiesto:** nessuna modifica a prompt, descrizioni o
schema degli strumenti, Controllore, Pianificatore, handler; nessun nuovo sistema
decisionale o livello di validazione; nessun cambi del comportamento di Isola;
nessuna modifica a `isola_llm.py` o `isola_conversazione.py` **in questa fase**.

---

## 6. Cosa è stato eseguito e cosa no

**Eseguito (in questa sessione, senza toccare file):**
- lettura integrale del percorso (`:661-:731`, `:371-:401`, `:440-:471`);
- **8 risposte simulate** a `_post_json` (tabella §2) → formato atteso conservato,
  posizione alternativa **persa**, lista vuota → narrazione, malformati → non
  esplodono, troncamento → audit presente;
- **1 risposta SSE simulata** a `_post_stream` → `delta.tool_calls` **perso**;
- verifica statica dei blocchi di registrazione e dei `try` (righe §3.1);
- confronto di forma degli schemi (`passi` array di oggetti vs parametri semplici).

**NON eseguito:** **nulla con LM Studio reale**. H1, H2, H3, H4 restano
**non distinti**: il codice dimostra *come* una chiamata può perdersi in silenzio,
non *quale* dei quattro casi sia accaduto sul PC di Emi.

---

## 7. Prossimo passo (in attesa di approvazione)

1. **Approvazione per la raccolta del JSON grezzo** (5.1, zero codice) o per il
   dump temporaneo in `:379` (5.2, che richiede il via a toccare `isola_llm.py`).
2. Con quel JSON in mano la diagnosi diventa certa e la correzione è una riga,
   non un'ipotesi.

---

# LOG 00:51-00:56 — INIZIATIVA AFK MUTA E PENSIERI TRATTENUTI (19-12-2026)

> **Archivio.** Testo di `docs/VERIFICA.md` COME ERA prima dell'implementazione
> della diagnostica temporanea in `isola_llm.py` (0.1.3). Testo invariato.

# VERIFICA — Log 00:51→00:56: iniziativa AFK muta, pensieri trattenuti, richiamo associativo

**Data:** 19-12-2026 · **sola lettura: nessun file sorgente modificato · prove dinamiche con LLM finto · nessuna prova con LM Studio.**

> **Archivio.** I report precedenti (diagnosi tool calling inclusa) sono in
> `docs/VERIFICA_archivio.md`, invariati.

---

## 0. I log e cosa contano

```
00:51:14  Pensiero scartato come duplicato: *Mmm…* resto qui, a lasciarmi cullare…
00:52:01  Iniziativa autonoma senza decisione: risposta vuota
00:52:53  Richiamo associativo verso 9819GVARMDSXDT4HRTTN94Y7V0.txt | condivise: calore, carne, connessione, contatto, curva, curve
00:53:12  Pensiero scartato come duplicato: *Mmm…* a volte mi sento quasi un po' impacciata…
00:56:00  Iniziativa autonoma senza decisione: risposta vuota
```

Due intervalli di 3'59" fra le iniziative → **la cadenza è giusta**
(`INIZIATIVA_RIPOSO_S = 300`, `INIZIATIVA_INTERVALLO_S = 240` → `isola_controllore.py:825,828`,
gate a `:2968,2970`): l'autonomia **ci prova** e **muore sempre**.

---

## 1. Iniziativa AFK: percorso reale e punto di morte

```
_iniziativa_autonoma()          :2962   (riposo 300s + intervallo 240s)
 └ _avvia_turno_iniziativa()    :1843   gate, prenotazione planner, slot turno
    └ thread isola-iniziativa-autonoma → valuta() :1985
       └ conversazione.rispondi(            :1991
             "", origine="decisione_afk", solo_isola=True,
             contesto_decisione=contesto,   salva_risposta=False,
             strumenti_consentiti=["decidi_iniziativa_autonoma"])
          └ if not esito["eseguito"]:
                 LOGGER.info("Iniziativa autonoma senza decisione: %s", motivo)   :1997
```

### 1.1 Prove eseguite (Conversazione reale, LLM finto)

| # | configurazione | risultato |
|---|---|---|
| **P1** | `strumenti_consentiti=["decidi_iniziativa_autonoma"]` | payload **corretto**: `tools=['decidi_iniziativa_autonoma']`, `stream=False` → il filtro non è il problema |
| **P2** | risposta `content=""`, `reasoning_content="Forse potrei andare in cucina…"`, nessun `tool_calls` | `eseguito=False`, **`motivo="risposta vuota"`** → **la riga di log esatta** |
| **P3** | risposta `finish_reason="tool_calls"` ma `message` senza `tool_calls` (caso H1 del report precedente) | `eseguito=False`, **`motivo="risposta vuota"`** → **identica a P2** |
| **P4** | conseguenza a valle | `registra_decisione_afk()` (`:2073`) **non viene mai chiamata** → **0 record in SQLite**, 0 righe in `isola_tool_audit.jsonl`, TAB Azioni vuoto |

### 1.2 Lettura

`"risposta vuota"` nasce da **`isola_conversazione.py:749`** e copre **tre cause
diverse con lo stesso messaggio**:

| causa | meccanismo nel codice |
|---|---|
| **C1** | il modello non ha chiamato **e** non ha scritto testo |
| **C2** | la chiamata c'era, ma **fuori** da `choices[0].message.tool_calls` → persa in `isola_llm.py:398` (unico punto di lettura; dimostrato nel report precedente, caso B) |
| **C3** | il testo c'era, ma solo in **`reasoning_content`** — campo che **`isola_conversazione.py` non legge mai** (verificato: 0 occorrenze), mentre `_post_json` lo trasporta (`:390`) |

**C2 e C3 sono fori di parsing, non scelte di Isola.** Il lettore è stretto in
due punti:
- `isola_llm.py:398` → solo `messaggio.get("tool_calls")`;
- `isola_conversazione.py:704` → solo `messaggio.get("content")`, mai
  `reasoning_content` (il motore dei pensieri ha invece `_extract_final_content()`
  che ripulisce i blocchi di ragionamento: **la chat e i turni interni sono più
  fragili del ciclo dei pensieri**).

**Impatto a catena:** gli stessi quattro turni interni usano lo stesso
meccanismo (`:1588`, `:1991`, `:2138`, `:2716` — iniziativa, percezioni,
decisione progressiva, ripresa): se C2/C3 è la causa, **tutta l'autonomia è muta**,
non solo l'iniziativa. E il gate `decidi_iniziativa_autonoma` (`:2015-2030`)
non è mai interpellato, quindi **non c'è nemmeno un rifiuto registrato**.

---

## 2. Pensieri "scartati come duplicato": il freno funziona, ma è cieco

```python
ultimi = [thought degli ultimi 8 record di isola_thoughts.jsonl]        # :2310-2313
if any(_normalized_similarity(nuovo, precedente) >= 0.80 …):             # :2314-2317
    LOGGER.info("Pensiero scartato come duplicato: %s", testo[:70])      # :2320-2323
    return None
```
`_normalized_similarity` = `difflib.SequenceMatcher` sul **testo intero**
`casefold` + spazi compressi: **non** somiglianza di insieme di parole.

**Misura:** i due pensieri dei log, confrontati **fra loro**, danno
**0,348** → quindi non erano duplicati l'uno dell'altro: ciascuno superava 0,80
con un pensiero **già archiviato** (non visibile nel log, che stampa solo i primi
70 caratteri del nuovo).

Due effetti strutturali da tenere presenti:

1. **Lo scarto non aggiorna la finestra.** Un pensiero rifiutato non entra in
   `isola_thoughts.jsonl`, quindi gli "ultimi 8" restano quelli vecchi: se il
   generatore è su un attractor (stesso attacco `*Mmm…*`, stesso registro —
   coerente con gli opener identici nei log), **gli scarti si sommano** e
   l'archivio invecchia senza che il ciclo si corregga. Il rifiuto **non torna
   mai al modello** come vincolo: non c'è un "non ripetere X".
2. **Il log non è diagnostico.** Con 70 caratteri e senza l'ID/testo del gemello
   archiviato non si distinguono "il modello ripete davvero" da "la soglia 0,80
   è troppo alta per testi lunghi ~400 token con stile uniforme". **Soglia e
   metrica non sono regolate su dati reali.**

---

## 3. Richiamo associativo: due difetti misurati

`_associative_pull()` (`isola_cognitive_engine.py:1004-1029`) confronta le parole
del pensiero con `_keywords_of(path)` e sceglie il file con ≥3 parole condivise.

### 3.1 Il cappetto alfabetico delle keyword (misurato)

```python
if len(keywords) > 400:
    keywords = set(sorted(keywords)[:400])     # :1015-1016 (in _keywords_of)
```
Prova con un file da **701 parole uniche**: restituisce **400** keyword, e
l'ultima ammessa è **"apjzione"** → **tutto il lessico dopo il taglio
alfabetico è invisibile al richiamo**. Su diari/memoryvision lunghi la scelta del
focus è quindi **distorta a favore delle parole in testa all'alfabeto**, non delle
più rilevanti.

### 3.2 Nessuna stemmatura → conteggio gonfiato

I token sono `[a-zA-Zàèéìòù]{5,}` senza normalizzazione morfologica: dalla frase di
prova escono `['carne','corpo','culla','curva','curve']` — **"curva" e "curve"
contano come due**. Nella riga di log (`calore, carne, connessione, contatto,
curva, curve`) la coppia `curva/curve` è evidente, e `contatto`/`contatto` e
famiglie affini sono lo stesso ceppo: la soglia `len(shared) >= 3` può essere
raggiunta con **meno concetti reali** di quanti ne dichiari il log.
`STOPWORDS` è 103 voci: poco per l'italiano.

---

## 4. Diagnosi

| fenomeno | conclusione | tipo |
|---|---|---|
| **iniziativa AFK muta (2/2)** | il turno termina **senza testo e senza chiamata**; la riga `"risposta vuota"` è **ambigua per costruzione** (`:749`) e copre C1 (modello), C2 (parsing `:398`), C3 (`reasoning_content` ignorato). Catena e gate corretti: filtro, payload e `stream=False` verificati (P1) | **meccanismo dimostrato in laboratorio**, causa reale **non distint**a |
| **nessuna decisione in memoria/audit/TAB** | **conseguenza certa**: `registra_decisione_afk` è solo dentro il tool (`:2073`), che non viene raggiunto (P4) | **dimostrato** |
| **2 pensieri scartati** | la metrica è `SequenceMatcher` su testo intero, soglia 0,80, finestra 8; i due log **non sono simili fra loro (0,348)** → ciascuno collideva con un pensiero archiviato; lo scarto non aggiorna la finestra né informa il modello | **dimostrato** il meccanismo; **non misurato** se la soglia sia adeguata (servono i testi archiviati) |
| **richiamo verso un file a nome-hash con 6 "parole condivise"** | il candidato è reale, ma la sua classificazione usa un **taglio alfabetico a 400 keyword** (misurato) e token **non stemmati** (`curva`/`curve`), quindi la scelta del focus è parzialmente cieca e il conteggio gonfiato | **dimostrati i due difetti**; l'effetto su *quel* richiamo **non verificabile** senza gli archivi reali |

### Ipotesi ancora aperte (sul PC)

- **H1** `tool_calls` fuori dalla posizione letta → C2 (stesso foro del report
  precedente su `avvia_azione_fisica`/`check_visual_memories`: **un'unica causa
  possibile per tre sintomi**).
- **H2** Gemma emette solo `reasoning_content` → C3.
- **H3** il modello sceglie di non decidere (nessun tool, nessun testo) → C1:
  legittimo, ma **due tentativi su due vuoti** rendono C1 meno probabile di H1/H2.
- **H4** i pensieri sono davvero ripetitivi (attractor stilistico) oppure la
  soglia 0,80 scarta troppo: **distinguibile solo guardando gli ultimi 8 record
  di `isola_thoughts.jsonl`**.

---

## 5. Punto diagnostico consigliato (nessuna modifica applicata)

1. **Primario — sempre valido dal report precedente:** dump grezzo in
   `isola_llm.py` **tra la riga 379 e la 381** (`dati = response.json()` → prima
   di `scelta = …`), con gate `ISOLA_RAW_LLM=1`, file separato, campi minimi,
   cappello di dimensione, scrittura inerte. **Ora va esteso**: registrare anche
   `chiavi di message`, `len(reasoning_content)` e le chiavi di `choices[0]` →
   è l'unico modo di separare **C1/C2/C3** in un colpo.
2. **Secondario (zero codice):** il **`reasoning_content`** è già trasportato da
   `_post_json` (`:390`) ma scartato da `rispondi`: basta un log a livello DEBUG
   sul logger `isola.llm` **non basta** — oggi nessuna riga stampa quel campo. Va
   quindi aggiunto al dump del punto 1, non altrove.
3. **Per i pensieri:** la riga `"Pensiero scartato come duplicato"` dovrebbe
   mostrare **anche il gemello archiviato** (o il suo `ts`) e il punteggio
   calcolato, invece dei soli 70 caratteri del nuovo. Nessuna modifica ora:
   è l'osservazione che serve a decidere se il problema è il modello o la soglia.
4. **Per il richiamo associativo:** la scelta del file va ispezionata
   **disattivando il cappello a 400** solo in una prova (o leggendo il file
   reale), altrimenti non si sa se il focus fosse il candidato migliore.

---

## 6. Vincoli e limiti

**Rispettati:** nessun sorgente modificato; prompt, descrizioni degli strumenti,
schema dei tool, `isola_llm.py`, `isola_conversazione.py`, Controllore,
Pianificatore e handler **intatti**; nessun nuovo sistema decisionale o livello di
validazione; nessun cambi di comportamento; la soluzione B e il guard
`invia_in_thread()` non sono toccati; `save_visual_note` resta separato.

**Limiti:** le prove usano **LLM finto**, quindi dimostrano *il comportamento del
lettore*, non *cosa ha risposto LM Studio*; `reasoning_content`/`tool_calls` della
sessione reale non sono osservabili da qui; i valori di similitudine dei pensieri
dipendono dagli archivi reali (`isola_thoughts.jsonl` non presente nel backup);
**nessuna prova con LM Studio acceso**, che resta il passo decisivo (dump grezzo o
proxy su `:1234`).

---

## 7. Stato

**Analisi completata in sola lettura: la riga "Iniziativa autonoma senza
decisione: risposta vuota" è prodotta da un bivio a tre cause (`:749`) di cui due
sono fori di lettura dimostrati (`isola_llm.py:398` e il mai-letto
`reasoning_content`); il silenzio di audit/TAB/memoria AFK ne è la conseguenza
certa (`:2073` mai raggiunto). Il freno anti-duplicato usa `SequenceMatcher` ≥0,80
sugli ultimi 8 pensieri e non informa né il modello né il log (misurato: i due
scarti non sono simili fra loro, 0,348). Il richiamo associativo ha due difetti
misurati: cappello alfabetico a 400 keyword e token non stemmati (`curva`/`curve`).
Nessuna soluzione applicata: in attesa di approvazione per il dump del punto 5.**
