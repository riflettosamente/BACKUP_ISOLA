# VERIFICA DEL PROGETTO ISOLA

**Data:** 09-12-2026 · **Scope:** tutti i file di `public/files/`, `tools/`, `archivi/`, `src/`
**Metodo:** analisi statica (`ast`, regex su tutto l'albero) + esecuzione di `tools/test_pannelli.py`
**Stato:** nessuna modifica al codice durante questa verifica

> Questo file raccoglie l'analisi completa. In chat vanno solo le conclusioni.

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
