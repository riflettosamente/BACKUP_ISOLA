# VERIFICA — Diagnostica temporanea implementata (`isola_llm.py 0.1.3`)

**Data:** 19-12-2026 · **1 file sorgente modificato + 1 suite nuova · 40/40 verifiche · regressione senza nuovi fallimenti.**
**Nessuna correzione funzionale applicata: si aspettano i risultati dal PC.**

> **Archivio.** Il report della diagnosi (iniziativa AFK muta, pensieri
> trattenuti, richiamo associativo) è in `docs/VERIFICA_archivio.md`, invariato.

---

## 1. Cosa è stato implementato (solo ciò che era autorizzato)

**File:** `isola/isola_llm.py` — `version: 0.1.2` → **`0.1.3`**

| pezzo | righe | ruolo |
|---|---|---|
| imports aggiunti: `os`, `Path`, `datetime` | 38-45 | nessun peso nuovo |
| blocco `DIAGNOSTICA TEMPORANEA` (costanti) | 103-111 | gate, nome file, cappelli |
| `_raw_attiva()` | 114 | **solo** `ISOLA_RAW_LLM` = `1/true/on/si/sì` |
| `_raw_taglio()` | 120 | ogni campo testuale ≤ **2000** caratteri, con marcatore `…[N car omessi]` |
| `_raw_struttura()` | 135 | tiene `tool_calls`/`usage` come **struttura JSON** se entrano nel cappello |
| `_raw_percorso()` | 148 | `ISOLA_RAW_LLM_PATH` → altrimenti `<uploads>/diagnostica/` (import **pigro** di `DEFAULT_UPLOADS`) → altrimenti `isola/diagnostica/` |
| `_raw_ruota()` | 162 | rotazione: `.1`, `.2` |
| `_raw_registra()` | 171 | compone e scrive la riga; **`try/except` totale** |
| **gancio** | **558-563** | `dati = response.json()` → **`_raw_registra(...)`** → *poi* `scelta = …` |

Il gancio è nell'unico punto richiesto: **dopo `response.json()`, prima di ogni
elaborazione di `choices[0]`**, dentro il `with` (per registrare anche
`status_code`). **Solo nel percorso non-streaming** (`_post_json`) — lo streaming
non è stato toccato.

### 1.1 Contenuto del JSONL

Per ogni risposta: `ts`, `thread`, `priorita`, `stato_http`,
`model_richiesto`, `chiavi_risposta`, `n_choices`, **`finish_reason`**,
**`chiavi_choice`**, **`chiavi_message`**, `message_presente`, `delta_presente`,
**`content`**, **`reasoning_content`**, **`tool_calls_message`**,
**`tool_calls_choice`**, **`tool_calls_radice`**, `ruolo`, **`usage`**, `error`,
`stream_richiesto`, `n_messages`, `n_tools`, `tools` (solo **nomi**).

**Non viene mai registrato:** alcun `message` della richiesta, prompt, conversazione,
chiave API → **nessun dato sensibile o testo di Emi su disco**, solo contatori.

### 1.2 Cappelli e igiene

| controllo | valore |
|---|---|
| caratteri per campo | 2000 |
| righe prima della rotazione | 400 |
| dimensione massima del file attivo | 2 MB |
| archivi | 2 (`.1`, `.2`) |
| file | **separato**, cartella `diagnostica`, **mai** negli archivi `.jsonl` del motore |
| lettura | **assente**: nessuna parte del programma legge quel file |

### 1.3 Inerzia (dimostrata, non dichiarata)

`tools/test_diag_raw.py` confronta il risultato di `_post_json()` **con il flag
spento e con il flag acceso** sullo stesso corpo di risposta: **identici**
(verifica 2a su tre forme). Il payload è confrontato prima/dopo (7a: immutato), e
il parser non è stato cambiato (8e: si legge ancora **solo** `message.tool_calls`).

---

## 2. Come attivarla su Windows

Il valore va messo **nell'ambiente del processo che avvia Isola**.

**Prompt dei comandi (cmd):**
```bat
cd /d F:\OPEN WebUI
set ISOLA_RAW_LLM=1
python isola\isola_customtkinter.pyw
```
**PowerShell:**
```powershell
cd "F:\OPEN WebUI"
$env:ISOLA_RAW_LLM = "1"
python .\isola\isola_customtkinter.pyw
```
**Doppio clic / `pythonw` (ambiente non ereditato dal terminale):** impostare la
variabile nelle *Variabili d'ambiente di sistema* (`ISOLA_RAW_LLM` = `1`), poi
riavviare Isola; oppure creare un `.bat`:
```bat
@echo off
set ISOLA_RAW_LLM=1
start "" /d "F:\OPEN WebUI" pythonw "isola\isola_customtkinter.pyw"
```
**Percorso del log** (in ordine di priorità):
1. `ISOLA_RAW_LLM_PATH` se impostato — es. `set ISOLA_RAW_LLM_PATH=D:\diag\raw.jsonl`
2. `F:\OPEN WebUI\data\uploads\diagnostica\isola_llm_raw.jsonl` (via `DEFAULT_UPLOADS`)
3. `F:\OPEN WebUI\isola\diagnostica\isola_llm_raw.jsonl` (fallback, se 2 non risolvibile)

**Spengo:** `set ISOLA_RAW_LLM=` / `Remove-Item Env:ISOLA_RAW_LLM` (o rimuevo la
variabile di sistema) e riavvio. **Rimozione definitiva del codice:** cancellare
il blocco `DIAGNOSTICA TEMPORANEA` (righe 103-~230) e la chiamata (righe 561-566).

**Lettura rapida:**
```powershell
Get-Content "F:\OPEN WebUI\data\uploads\diagnostica\isola_llm_raw.jsonl" |
  ConvertFrom-Json |
  Select-Object ts, finish_reason, n_tools,
                @{n='tool_msg';e={$_.tool_calls_message}},
                @{n='tool_choice';e={$_.tool_calls_choice}},
                @{n='len_reason';e={($_.reasoning_content | Measure-Object -Character).Characters}} |
  Format-Table -Wrap
```

---

## 3. Come si legge il file (guida alla diagnosi)

| cosa mostra una riga | causa |
|---|---|
| `tool_calls_message` **presente** | la chiamata arriva **e** viene gestita: se il TAB/memoria non si muovono, il problema è **dopo** il worker (Controllore/handler) |
| `tool_calls_choice` o `tool_calls_radice` presenti, `tool_calls_message` **`null`** | **C2** — la chiamata arriva in una posizione che `:398` non legge → **buco di parsing** |
| `content` vuoto/nullo + `reasoning_content` pieno + nessun tool | **C3** — il testo è solo nel ragionamento, che `rispondi()` non legge |
| `content` narrativo, `finish_reason="stop"`, nessun tool da nessuna parte | **C1** — il modello ha scelto di narrare (o **H4**: il server ha ignorato i `tools`) |
| `finish_reason="length"` + `tool_calls` parziali | troncamento da `max_tokens=1024` |
| `error` valorizzato, o `n_tools=0`, o `chiavi_risposta` insolite | il server **non accetta/ignora** i `tools` per questo modello |
| `n_tools` piccolo (1) nella riga di un turno interno | conferma che il filtro `strumenti_consentiti` agisce come previsto |

Bastano **due risposte** catturate: un messaggio a Isola («vai in soggiorno») e un
`00:5x` di iniziativa AFK.

---

## 4. Test eseguiti

### 4.1 Suite nuova `tools/test_diag_raw.py` → **40 OK, 0 FAIL**

| gruppo | cosa verifica | esito |
|---|---|---|
| **1a-1f** | **flag spento**: nessun file creato (nemmeno la cartella); contratto `{finish_reason, message}` invariato; `tool_calls` in `message` conservato; in `choices[0]` **non** letto; `reasoning_content` trasportato; corpo malformato non esplode | **OK** |
| **2a-2n** | **flag acceso**: risultato **identico** a flag spento (inerzia); 1 riga per risposta; campi richiesti tutti presenti; `ts`/`finish_reason`; chiavi di `choices[0]`/`message`; **`tool_calls_choice` registrato anche se il parser lo ignora**; `tool_calls_message` integrale (id, nome, argomenti); `reasoning_content`; `usage`; **nessuna conversazione su disco**; contatori `n_messages`/`n_tools`/`tools`; metadati | **OK** |
| **3a-3d** | campi lunghi **troncati a 2000** con marcatore; `tool_calls` enormi troncati; `finish_reason="length"` registrato | **OK** |
| **4a-4c** | **rotazione** al cappello di righe e al cappello di byte; il file attivo riparte | **OK** |
| **5a-5c** | **errori di scrittura assorbiti**: percorso inesistente, `open()` che solleva `OSError`, `mkdir()` che solleva `PermissionError` → **il turno completa comunque con la risposta corretta** | **OK** |
| **6a** | parsing del flag (`1/true/on/si/sì` accendono; `0/""/no` spengono) | **OK** |
| **7a-7d** | payload **immutato**; risposta originale non mutata; gancio **solo** in `_post_json` (2 occorrenze: `def` + chiamata), **nessun intervento sullo streaming** | **OK** |
| **8a-8g** | versione `0.1.3`; gate ambiente presente; priorità e worker invariati; nessun import pesante; parser invariato; altri moduli presenti e non toccati; `py_compile` OK | **OK** |

### 4.2 Regressione — **nessun fallimento introdotto**

| suite | esito | classe |
|---|---|---|
| `test_diag_raw` (nuova) | **40 OK, 0 FAIL** | verdi |
| `test_diagnosi_tool` | **35 OK, 0 FAIL** | verdi |
| `test_ricordi` | **79 OK, 0 FAIL** | verdi |
| `test_diag` | **37 OK, 0 FAIL** | verdi |
| `test_pannelli` (statica) | **833 OK, 13 FAIL** — **stesse 13 etichette** del repository di partenza | preesistenti |
| `test_problemi` | **31 OK, 4 FAIL** — `3a`, `3b`, `4a`, `4b` | preesistenti (post-import) |
| `test_memvisiva` | **42 OK, 2 FAIL** — `6a`, `6c` | preesistenti (post-import) |
| `test_separazione` | **29 OK, 1 FAIL** — `8 versioni` | preesistenti (post-import) |
| `test_p5` | **67 OK, 2 FAIL** — `T4c`, `V6 lock sempre 3` (atteso 3, reale 7: invariato da prima di questa modifica) | preesistenti |
| `test_condivisa` · `test_afk` · `test_h24` · `test_p6` | crash su simboli rimossi dall'import (`richiedi_iniziativa`, `AFK_SYSTEM_PROMPT`, `RIPRESA_SYSTEM_PROMPT`, `_iniziativa`) | preesistenti |

**Le etichette dei fallimenti sono identiche a prima di questa modifica**: nessun
nuovo errore. `py_compile` sull'intero `isola/`: **OK**.

### 4.3 Asserzioni allineate (solo numeri di versione)

`tools/test_afk.py`, `tools/test_memvisiva.py`, `tools/test_problemi.py`:
`version: 0.1.2` → **`0.1.3`** (3 punti, nessun cambi di logica).

---

## 5. Vincoli rispettati

- ✅ **nessuna alterazione funzionale**: parser, payload, priorità, code, prompt, schema
  degli strumenti, Controllore, Pianificatore, `isola_conversazione.py`,
  sistema dei pensieri, richiamo associativo, `save_visual_note` → **intatti**
- ✅ **nessun secondo sistema decisionale, nessuna nuova logica decisionale**
- ✅ diagnostica **spenta di default**, accesa **solo** da variabile d'ambiente
- ✅ **nessun intervento sullo streaming**
- ✅ errori di scrittura **impossibili da propagare** al turno (misurato in 5a-5c)
- ✅ file **separato**, con cappelli e rotazione, **senza conversazioni**

**Disponibilità dei file:** `tools/test_diag_raw.py` vive **solo in questo
workspace** — come le altre suite in `tools/`, **non è nel repository GitHub**
(che traccia soltanto `tests/test_isola_validazione_piano.py`). Chi clona il repo
non la trova: va committata insieme a `tools/` se serve riproducibile.

---

## 6. Prossimo passo (dopo di che mi fermo)

1. **Sul PC:** attivare `ISOLA_RAW_LLM=1`, fare **una** richiesta d'azione
   («Isola, vai in soggiorno…») e **una** di memoria visiva, e **lasciare** che
   scatti un'iniziativa AFK.
2. **Inviare** le righe di `isola_llm_raw.jsonl` relative a quei tre momenti.
3. Con quelle righe la causa diventa **certa** (§3) e solo allora proporrò la
   correzione minima — **che ora non applico**.

---

## 7. Stato

**Diagnostica temporanea implementata in `isola_llm.py 0.1.3`: gancio tra
`response.json()` e `choices[0]` nel solo `_post_json`, gate `ISOLA_RAW_LLM=1`,
JSONL separato con cappelli e rotazione, scritture protette, payload e parser
intatti. `test_diag_raw` 40/40, `test_diagnosi_tool` 35/35, `test_ricordi` 79/79,
`test_diag` 37/37; `test_pannelli` 833/13 invariato; 0 fallimenti introdotti.
Nessuna correzione funzionale applicata: in attesa dei log del PC.**
