# VERIFICA — Attività condivise: ciclo di vita (chiarimento) e test

**Data:** 16-12-2026 · **2 file sorgente modificati in questo giro · 60/60 verdi nella suite dedicata · 386/386 nelle suite eseguite.**

> **Archivio.** In `docs/VERIFICA_archivio.md`: la proposta iniziale (sola
> analisi) e la **prima** versione dell'implementazione — quella in cui una nuova
> azione di Emi chiudeva l'attività. **Quella regola è revocata** (chiarimento di
> Emi): vedi sez. 2.4 e 5. Il resto dell'archivio è invariato.

---

## 1. File modificati e versioni

| file | da | a | cosa |
|---|---|---|---|
| `isola_pianificatore.py` | `0.11.4-ripresa` | **`0.12.0-condivisa`** | campo `condivisa` nel prompt in-codice e in `sanitize_plan()` *(invariato in questo giro)* |
| `isola_azioni.py` | `0.10.0` | **`0.10.1`** | + `segna_passaggio_attivita()`; changelog del ciclo di vita |
| `isola_controllore.py` | `0.8.0` | **`0.8.1`** | **revocata** la chiusura per nuova azione; + `_segna_passaggio_attivita()`, caso (2) e nota in chat; riga di contesto col passaggio |
| `isola_customtkinter.pyw` | `1.3.4` | **`1.4.0`** | H24 rifiuta con un'attività aperta *(invariato in questo giro)* |
| `tools/test_condivisa.py` | — | **nuovo** | **60 verifiche**, 7 scenari + invarianze |
| `tools/test_h24.py`, `test_p5.py` | asserzioni di versione | allineate a `0.8.1` | erano le uniche che leggono `version:` dei due file |

Modificati in totale da questa verifica: **4 file sorgente** (pianificatore, azioni, controllore, shell) **+ 3 file di test**. Nessun altro file toccato: prompt esterni, UI, memoria, archivi, `src/` (la preview) **intatti**.

---

## 2. Comportamento introdotto

**In una riga:** il Pianificatore può dire che un'attività la fanno **insieme**
(`condivisa`), il motore la fa **sopravvivere** alla fine dell'episodio scrivendone
lo stato residuo in `isola_azione_stato.json` (file **già esistente**), H24
**non avvia un'iniziativa estranea** finché è aperta, e il Controllore passa a Emi
**il contesto** di quell'attività. **La chiusura ha una sola via: la dichiarazione
esplicita di Emi.**

Residuo (stesso file, stessa chiave `attivita_condivisa`, nessun sistema nuovo):

```json
"attivita_condivisa": {
  "obiettivo": "…", "passi_fatti": [...], "passi_rimanenti": [...],
  "intent": ["guarda", …], "inizio": "…", "ultimo": "…",
  "passaggio": {"nuova": "…", "dal": "…"}
}
```

`passaggio` è **facoltativo**: compare solo nel caso (2) qui sotto.

Punti di intervento: `PLAN_SYSTEM_PROMPT` + `sanitize_plan()` (esprimere «insieme») ·
`start_generated()` / `start_staged(condivisa=…)` / `append_phase()` (copiare il
campo sull'episodio) · `_salva_attivita_condivisa()` (scrivere il residuo **prima**
di chiudere, da entrambi i percorsi: `GENERATA` e progressivo, che è quello di Emi) ·
`richiedi_iniziativa()` + `_iniziativa()` (H24 rispettosa) · `_inoltra()` (contesto,
passaggio, conclusione) · `registro_azioni()` e `contesto_assenza()` (al ritorno Emi
ritrova il filo).

---

## 3. Gestione dei tre casi (chiarimento di Emi)

**Regola assente: la presenza di una nuova azione nel messaggio NON chiude più
l'attività.** La vecchia regola («nuova azione non condivisa → chiusura») è stata
**rimossa** da `_inoltra()` e revocata in archivio.

| caso | come è riconosciuto | cosa succede |
|---|---|---|
| **(1) Prosecuzione / ampliamento** | il piano di Emi arriva con `condivisa: true` (prosegue, aggiunge una fase, riprende) | l'attività **resta aperta**, **nessun** segnale, **nessun** campo `passaggio`; al completamento il motore riscrive il residuo. In chat **nessun** avvertimento di passaggio |
| **(2) Cambio di attività** | il piano arriva con `condivisa: false` ed esiste un'attività aperta | **non si chiude**: `_segna_passaggio_attivita()` aggiunge `passaggio {nuova, dal}` **conservando per intero** il contesto precedente (obiettivo, passi fatti, intent, date). La riga di contesto lo dice **al Pianificatore** («Emi ha nel frattempo avviato un'ATTIVITA' DIVERSA …: quello NON è una conclusione, questa attività resta APERTA») e **in chat** Isola riceve l'istruzione di **non** dare per conclusa quella precedente. H24 resta bloccata |
| **(3) Conclusione** | **solo** dichiarazione esplicita di Emi (`dichiara_conclusione()`, lista conservativa di frasi) rilevata in `_inoltra()` quando **nessun episodio è aperto** | **solo allora** la chiave viene rimossa: H24 torna libera |

Distingue (1) e (2) il campo `condivisa` prodotto dal Pianificatore — che a sua
volta dipende dalla regola del prompt («insieme» dichiarato esplicitamente), con
default `false`. **Nessuna classificazione automatica, nessun confronto di obiettivi
fatto qui**: invece di chiudere male, nel dubbio si **segna** il passaggio (caso 2),
che è l'opzione che conserva il contesto.

---

## 4. Test effettivamente eseguiti e risultati

Eseguiti in questa sessione, con `python3` dalla radice del progetto, **stub, nessun
LM Studio, nessuna finestra reale**:

| suite | esito |
|---|---|
| `tools/test_condivisa.py` (nuova) | **60 OK, 0 FAIL** |
| `tools/test_h24.py` | **64 OK, 0 FAIL** |
| `tools/test_p5.py` | **69 OK, 0 FAIL** |
| `tools/test_p6.py` | **47 OK, 0 FAIL** |
| `tools/test_separazione.py` | **30 OK, 0 FAIL** |
| `tools/test_diag.py` | **37 OK, 0 FAIL** |
| `tools/test_ricordi.py` | **79 OK, 0 FAIL** |
| **totale suite** | **386 OK, 0 FAIL** |
| `tools/test_pannelli.py` (statica, da radice) | **833 OK, 13 FAIL — gli stessi 13 del repository di partenza** |
| `python3 -m py_compile` sui 4 file toccati | **OK** |

**`test_condivisa.py` — i 7 scenari:**

| # | scenario | esito |
|---|---|---|
| 1 | lettura condivisa + assenza + prosecuzione coerente | **OK** — residuo scritto e non chiuso · contesto in `conversation` · fase riparte con `condivisa=True` · filo in `contesto_assenza()` |
| 2 | visione condivisa, nessuna iniziativa estranea | **OK** — con chiave aperta `richiedi_iniziativa()` → `False`, zero chiamate a `plan_action` · **cambio di attività: la chiave resta, `passaggio` registrato, contesto conservato, chat avvertita** · **prosecuzione: nessun `passaggio`** |
| 3 | scacchi, nessuna mossa di Emi inventata | **OK** — chiavi del residuo solo quelle del motore · `passi_fatti` = display reali · riga di contesto senza passi inventati |
| 4 | attività di entrambi, nessuna sostituzione | **OK** — `_iniziativa()` non arriva a `plan_action` · flag rilasciati · firma vecchia di `start_staged` valida |
| 5 | conclusione esplicita → H24 libera | **OK** — dichiarazione → chiave rimossa · senza chiave la porta unica riparte e chiama `plan_action` |
| 6 | conversazione normale + assenza → H24 invariata | **OK** — senza chiave: nessun contesto, `contesto_assenza()` → `""`, `registro_azioni()` senza la riga |
| 7 | richiesta individuale di Emi → **non** condivisa | **OK** — senza campo → `false` · `false` esplicito → `false` · rifiuto senza campo · default `false` nel codice |

Più le invarianze: versioni · `py_compile` · **archivi `.jsonl` intatti** (mtime +
dimensione) · nessun file nuovo in `uploads` · nessuna tabella, worker o archivio ·
chiusura **solo** per rimozione della chiave.

**Aggiornamenti ai test esistenti:** 6 asserzioni di versione (`test_h24`,
`test_p5`, `test_p6`, `test_separazione`) allinate ai numeri veri — nello stesso
colpo le etichette di h24/p6/separazione, che continuavano a dire `1.3.3 / 0.2.3`
mentre controllavano `1.3.4 / 0.2.4`.

**Nota di onestà su `test_p6` 9b** («desiderio aperto riconosciuto come tale»): in
questa esecuzione **47/0**, ma l'asserzione è **aleatoria** —
`contesto_iniziativa_autonoma()` scegge le fonti con un `random.Random()`
indipendente — ed è **fallita sul repository di partenza** (baseline: 46 OK, 1 FAIL).
Non la dichiaro stabile.

---

## 5. Deviazioni dalla proposta (dichiarate)

**5.1 — Revocata la chiusura per nuova azione.** La proposta (sez. 2.4) chiudeva
l'attività «su dichiarazione esplicita di Emi *o* su una nuova azione esplicita di
Emi». Il chiarimento di Emi toglie la seconda via: ora c'è **una sola** via di
chiusura. Al suo posto il **passaggio esplicito** (caso 2), che conserva il contesto.

**5.2 — Lo stato residuo si scrive anche nel percorso progressivo.** La proposta
indicava `_complete_episode()`, che le richieste di Emi **non attraversano mai**
(passano da `start_staged` + `append_phase`). Senza il secondo punto (ramo
`fase_finale`) la proposta non avrebbe mai scritto lo stato nel caso reale.

**5.3 — La chiusura per dichiarazione scatta solo con nessun episodio aperto.**
Se Emi dichiara conclusa l'attività mentre un episodio è in corso, la chiusura
aspetta il primo messaggio successivo alla fine dell'episodio: chiudere subito
farebbe riscrivere il residuo dall'episodio in corso e la chiave tornerebbe viva.

**5.4 — Il contesto passa in `conversation`**, non con un parametro nuovo di
`plan_action` (firma intatta, verificata con `inspect.signature`).

---

## 6. Limiti ancora presenti

1. **Chiusura solo testuale, e fragile** (rischio 3 della proposta, confermato):
   se Emi non dichiara mai con parole esplicite di aver concluso, **H24 resta
   bloccata per sempre**. È la scelta della proposta (G5), ma è il limite più
   duro: va verificato in provini che Emi abbia modo di chiuderla.
2. **Dichiarazione fatta a metà episodio**: non chiude in quel momento (5.3);
   se Emi poi non scrive più, l'attività resta aperta.
3. **Il passaggio si registra DOPO `plan_action` e `start_staged`** (è
   l'accettazione del motore a confermarlo): quindi il Pianificatore lo legge dal
   **turno successivo**, non da quello in cui avvia la nuova attività. Nello stesso
   turno il contesto è quello di prima — corretto, ma non è ancora informato del
   passaggio.
4. **Il caso (2) è riconosciuto solo come «piano non condivisa»**: non c'è
   confronto fra obiettivi. Una richiesta breve e incidentale («passami il sale»)
   viene comunque segnata come passaggio. Preferibile a chiudere male, ma è rumoroso.
5. **`condivisa` dipende da Gemma su un prompt in-codice**: può classificare troppo
   o troppo poco. Default `false` → un falso negativo è solo un'attività che non
   sopravvive; un falso positivo tiene H24 bloccata fino a una dichiarazione.
   **Da tarare su PC.**
6. **`isola_azione_stato.json` cancellato a mano** → l'attività si perde (come
   già `room`/`emi_room`). Nessuna copia, nessuna ricostruzione.
7. **Tutto qui eseguito è con stub**: nessuna prova con Gemma reale, nessuna
   finestra, nessun LM Studio. Restano aperte **tutte** le prove pratiche di
   `ANALISI` sez. 4 (chat end-to-end, finestra Qt, iniziativa autonoma a video),
   a cui si aggiungono: i 7 scenari **dal vivo**, il tarocco del campo `condivisa`
   e il comportamento di H24 dopo 5 minuti con un'attività aperta.
8. **`ANALISI_riutilizzo_cervello.txt` non aggiornato**: la sua tabella delle
   versioni era già arretrata prima di questo intervento (vi diceva controllore
   `0.4.2`, il file è `0.8.1`) e va riscritta al prossimo aggiornamento del
   documento, non in corsa.

---

## 7. Vincoli rispettati

- ✅ **nessun secondo motore, nessun worker, nessun thread, nessun file nuovo**: il residuo vive in `isola_azione_stato.json`, che esisteva già; `room` e gli altri campi **non vengono toccati**
- ✅ nessuna tabella, nessuna migrazione, nessun archivio `.jsonl` scritto o letto
- ✅ **nessuna chiusura silenziosa**: la chiave la toglie solo `dichiara_conclusione()`
- ✅ **nessuna azione, mossa o decisione attribuita a Emi** (il residuo contiene solo passi del motore; il passaggio registra l'**obiettivo** dichiarato dal Pianificatore, non mosse di Emi)
- ✅ **TAB Azioni, Pensieri, Intuizioni, Desideri, Memoria, recupero dei ricordi, Statuto, prompt esterni, cronologia, `webui.db`, UI Qt** intatti
- ✅ sospensione/riprresa, rumore, ricongiungimento **invariati**: il rifiuto di H24 scatta **solo** con un'attività condivisa aperta
- ✅ riuso dei moduli esistenti: le due nuove funzioni stanno in `isola_azioni.py` (dove vive già il formato del file), il Controllore le importa, la shell le legge

---

## 8. Stato

**Chiarimento sul ciclo di vita implementato: 2 file sorgente (`isola_azioni.py`
`0.10.1`, `isola_controllore.py` `0.8.1`), regola revocata e archiviata, 6 suite
eseguite verdi (386/386) + `test_condivisa` 60/60 + pannelli invariato.**

**Non eseguito e quindi non dichiarato superato:** i 7 scenari **con LM Studio
acceso**, il comportamento reale di Gemma sul campo `condivisa`, la finestra reale,
e tutte le prove pratiche di `ANALISI` sez. 4. Qui è provato solo che il
meccanismo, da solo, non rompe nulla — e che **una nuova azione di Emi non chiude
più niente**.
