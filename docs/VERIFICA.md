# VERIFICA — Attività condivise fra Emi e Isola: analisi e modifica minima proposta

**Data:** 16-12-2026 · **SOLA ANALISI — NESSUN FILE MODIFICATO, nessun test eseguito per questa modifica.**
**Procedura seguita:** «prima di modificare, verificare il flusso effettivo e proporre la modifica minima necessaria» → **in attesa del vostro via.**

> **Archivio.** Risposte precedenti in `docs/VERIFICA_archivio.md`, invariate.

---

## 1. Flusso effettivo, verificato

### 1.1 Non esiste alcuna nozione di «attività condivisa»

Ricerca su tutti i 27 file: **zero occorrenze pertinenti** (le uniche sono
«parole condivise», «lock condiviso», «funzioni condivise con la UI»).

| punto | fatto verificato |
|---|---|
| **Pianificatore** | `plan_action()` restituisce solo `{azione, obiettivo, passi[], rifiuto, ragione}` — **nessun campo** dica «insieme» (`isola_pianificatore.py:281-295`) |
| **Motore azioni** | l'episodio nasce in `start_generated()` (`:309`) e muore in `_complete_episode()` (`:860`) → `COMPLETATO`. **Nulla di ciò che scrive sopravvive all'episodio** |
| **Stato persistente** | l'unico che sopravvive è `isola_azione_stato.json`, con oggi solo `room` e `emi_room`, scritto da `scrivi_posizione` (finestra) e `_aggiorna_stanza` (azioni) |
| **Ciclo H24** | `_iniziativa_autonoma` (300 s) → `richiedi_iniziativa()` (**porta unica**) → `_iniziativa()` → `plan_action(origine="iniziativa")` |
| **Chat** | `_parla_in_chat()` fa parlare **solo** `requester=="emi"`; le attività autonome restano silenziose e finiscono in TAB Azioni + SQLite |
| **Resoconti** | `_salva_resoconto()` etichetta `Origine: iniziativa autonoma` **solo** per `requester=="isola"` |

### 1.2 I cinque buchi

- **G1** — il Pianificatore **non può esprimere** che l'attività è condivisa.
- **G2** — quando l'episodio finisce, **lo stato sparisce**: nessun residuo.
- **G3** — H24 **non sa** che un'attività condivisa è ancora aperta → può avviare
  un'iniziativa estranea (il problema segnalato).
- **G4** — al ritorno di Emi **non c'è un contesto da ritrovare**: solo il
  resoconto tecnico, non il filo dell'attività.
- **G5** — **nessun riconoscimento di conclusione**: l'attività non può chiudersi
  esplicitamente, quindi H24 resta bloccata o si libera senza criterio.

---

## 2. Modifica minima proposta — 4 file, nessun sistema nuovo

### 2.1 `isola_pianificatore.py` — esprimere «insieme»

Campo **opzionale** nell'output di `plan_action()`:

```json
{"azione": true, "obiettivo": "...", "condivisa": false, "passi": [...]}
```

Nel `PLAN_SYSTEM_PROMPT` (costante **in codice**, non un prompt esterno):
`condivisa: true` **solo** se il messaggio di Emi dice esplicitamente che lo
fanno **insieme** («insieme», «tu e io», «a due», «per entrambi», «continuiamo
la nostra …»). **Da una richiesta ordinaria → `false`.** Default `false` se
assente: **nessuna classificazione automatica**.

### 2.2 `isola_azioni.py` — sopravvivere alla fine dell'episodio

- `start_started`/`start_generated`: copiano `condivisa` e `obiettivo` sull'episodio.
- **`_complete_episode()`**: se `condivisa`, **prima** di chiudere scrive lo stato
  residuo in **`isola_azione_stato.json`** (file **già esistente**):

```json
"attivita_condivisa": {
  "obiettivo": "…", "passi_fatti": [...], "passi_rimanenti": [...],
  "intent": ["lettura", …], "inizio": "…", "ultimo": "…"
}
```

**La conclusione di un episodio operativo non chiude l'attività condivisa**: la
chiude solo la rimozione di questa chiave. **Nessun file nuovo, nessuna tabella,
nessun worker.**

### 2.3 `isola_customtkinter.pyw` — H24 rispettosa

In **`richiedi_iniziativa()`** (la porta unica) e in `_iniziativa()`: se esiste
un'**attività condivisa aperta** → rifiuta l'iniziativa estranea. Le normali
attività individuali e il rumore restano invariati.

### 2.4 `isola_controllore.py` — contesto e conclusione

- **`_inoltra()`**: se c'è un'attività condivisa aperta, il messaggio di Emi viene
  passato a `plan_action` **con il contesto dell'attività** (obiettivo +
  avanzamento): il Pianificatore **prosegue quella** invece di aprirne un'altra.
- **Riconoscimento di conclusione**: chiude l'attività condivisa solo su
  dichiarazione esplicita di Emi *o* su una nuova azione esplicita di Emi.
  **Solo allora** H24 torna libera.
- **`contesto_assenza()` / `registro_azioni()`** menzionano l'attività condivisa
  aperta → al ritorno Emi ritrova il filo.
- **Mai attribuire passi o decisioni a Emi**: i passi restano quelli del motore;
  le mosse/decisioni di Emi **non vengono inventate**.

**Natura rispettata tramite `intent`** già presente nei passi: la ripresa
riprende **solo** passi con `intent` compatibili con la natura (lettura → proseguire;
scacchi → conservare la partita **senza** mosse di Emi; presenza richiesta →
mantenere la situazione, **non** sostituirla con un'altra attività).

---

## 3. Test previsti — **NON ESEGUITI**

Non ho modificato nulla, quindi **non ci sono test da eseguire ora**. Quelli da
fare **dopo** l'approvazione e l'implementazione:

| # | scenario |
|---|---|
| 1 | **lettura condivisa + assenza di Emi + prosecuzione coerente** |
| 2 | **visione condivisa di un film**, nessuna iniziativa estranea |
| 3 | **partita a scacchi**, nessuna mossa di Emi inventata |
| 4 | **attività che richiede entrambi**, nessuna sostituzione arbitraria |
| 5 | **conclusione esplicita** → successiva ripresa dell'autonomia H24 |
| 6 | **normale conversazione + assenza** → autonomia H24 **invariata** |
| 7 | **normale richiesta individuale di Emi** → **non** classificata come condivisa |

Più le regressioni delle sei suite esistenti (326 test).

## 4. Vincoli — come li rispetta la proposta

- ✅ riusa motore azioni e ciclo H24 (nessun secondo motore, nessun worker permanente)
- ✅ nessun nuovo sistema di memoria: stato in `isola_azione_stato.json`, **file già esistente**
- ✅ **struttura grafica del TAB Azioni non toccata** (legge già il motore)
- ✅ Pensieri, Intuizioni, Desideri, Memoria, recupero ricordi **intatti**
- ✅ sospensione/riprresa delle iniziative normali **invariate** (il nuovo rifiuto riguarda **solo** quando un'attività condivisa è aperta)
- ✅ nessuna azione attribuita a Emi

## 5. Rischi

1. **Il campo `condivisa` cambia un prompt in-codice** (`PLAN_SYSTEM_PROMPT`): Gemma potrebbe classificare troppo o troppo poco. Va tarato su PC; default `false` limita il danno.
2. **Persistenza in `isola_azione_stato.json`**: se il file viene cancellato a mano, l'attività condivisa si perde (come già succede per `room`/`emi_room`).
3. **Conclusione**: il riconoscimento da testo è fragile — meglio affiancarlo alla regola «nuova azione esplicita di Emi», che è deterministica.
4. **`_complete_episode`**: aggiungervi scrittura significa toccare il motore delle azioni — consentito dai vincoli, ma è il punto più delicato (da testare con i 7 scenari).

## 6. Stato

**Nessun file modificato. Nessun test eseguito per questa modifica** (non c'è
nulla da testare). Le 326 verifiche automatiche delle sei suite restano verdi
sul codice precedente, che non ho toccato.

**In attesa del vostro ok** per procedere con l'implementazione sui 4 file.
