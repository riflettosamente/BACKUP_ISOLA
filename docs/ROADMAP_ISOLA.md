# ROADMAP ISOLA

**Aggiornata:** 18-12-2026 (migrazione mente-corpo e pulizia Pianificatore)  
**Repository:** [riflettosamente/isola](https://github.com/riflettosamente/isola)

Questo documento è il registro operativo condiviso del progetto. Serve a distinguere il codice presente, le verifiche pratiche ancora necessarie e le funzioni concordate ma non ancora realizzate.

## Legenda

- [x] Implementato e verificato nel contesto indicato.
- [ ] Da verificare: codice presente, ma manca una prova pratica completa o sul PC di Emi.
- [ ] Da implementare: funzione concordata, non ancora realizzata.
- **Idea futura:** possibilità discussa, non ancora approvata come lavoro.

> Un test automatico con stub non equivale a una verifica con LM Studio e la finestra reale. Ogni voce deve indicare chiaramente quale tipo di verifica è stata eseguita.

---

## 1. Autonomia H24

### Implementato

- [x] FASE 1: iniziativa autonoma di Isola dopo un periodo di inattività di Emi.
- [x] Il Controllore decide quando tentare un'iniziativa, usando il proprio tick e i cancelli di attività esistenti.
- [x] Intervallo minimo di riposo e intervallo tra i tentativi configurati nel Controllore.
- [x] Isola decide l'iniziativa H24 nel turno cognitivo interno di Conversazione, usando ora locale, fascia della giornata, posizione e contesto; può scegliere di non intraprendere alcuna attività.
- [x] Le iniziative usano il motore azioni esistente con `requester="isola"`.
- [x] Le attività autonome non generano messaggi in chat: restano visibili nel TAB AZIONE e vengono registrate.
- [x] La distinzione tra iniziativa di Isola e richiesta di Emi è mantenuta nel flusso delle azioni.

### Da verificare sul PC

- [ ] Verificare che l'iniziativa parta dopo il silenzio di Emi e rispetti gli intervalli previsti.
- [ ] Verificare che le attività autonome siano visibili nel TAB AZIONE e non compaiano in chat.
- [ ] Verificare che Isola non avvii iniziative concorrenti mentre sta già svolgendo un'azione.
- [ ] Verificare che la giornata simulata e le fasce orarie producano attività coerenti e non ripetitive.
- [ ] Verificare sul PC il comportamento effettivo dei cancelli di attività e dell'inattività.
- [ ] Il collegamento del focus alla finestra Qt non è attivo nel build analizzato: `pubblica_stato_finestra()` è chiamato solo dalla UI legacy non istanziata. Non collegarlo senza prima rivedere la logica OR di `is_locked_by_webui()`: così com'è, un focus perso potrebbe sbloccare il pensiero anche mentre Emi scrive da OWUI, i cui messaggi non aggiornano `_chat_attiva`.

### Da implementare

- [x] FASE 2: sospensione dell'attività autonoma al ritorno di Emi e decisione di ripresa/abbandono nel turno cognitivo di Isola, senza perdere lo stato dell'episodio.
- [x] Il Controllore conserva timer, gate e stato corporeo; Isola decide se l'attività conserva senso e il runtime applica l'esito.

### Da verificare sul PC

- [ ] Verificare con LM Studio reale la sospensione, la decisione di Isola e la ripresa dal passo residuo.
- [ ] Verificare che un nuovo messaggio arrivato durante la valutazione lasci l'attività sospesa.

---

## 2. Azioni di Isola

### Implementato

- [x] Le richieste di Emi sono interpretate da Isola nel turno conversazionale; il Controllore applica l'eventuale decisione fisica al motore azioni. Il Pianificatore resta solo come fallback del CicloPonte.
- [x] Azioni progressive: Isola decide obiettivo, prima fase e prosecuzione nel turno cognitivo; il Controllore valida i vincoli operativi e applica le transizioni.
- [x] TAB AZIONE con obiettivo, passaggi decisi e stato dell'episodio.
- [x] Le iniziative autonome sono distinte dalle richieste di Emi.
- [x] Le attività con `requester="isola"` non producono messaggi automatici in chat.
- [x] Rientro verso la stanza di partenza previsto come passo dell'episodio quando applicabile.
- [x] Registro delle azioni utilizzato per evitare che la conversazione dichiari completate azioni mai eseguite.
- [x] Controlli di coerenza e limiti contro sequenze progressive ripetitive o non pertinenti.

### Da verificare sul PC

- [ ] Eseguire richieste reali composte da più fasi e controllare che ogni fase venga rivalutata correttamente.
- [ ] Verificare spostamenti, destinazioni e aggiornamento della posizione di Isola.
- [ ] Verificare il rientro nella stanza corretta e il comportamento quando Emi si sposta durante l'azione.
- [ ] Verificare che TAB AZIONE, posizione, memoria e conversazione raccontino gli stessi eventi.
- [ ] Verificare che Isola non dichiari completata un'azione non eseguita.
- [ ] Verificare la gestione di `muovi` quando la destinazione è assente, vuota o non valida.
- [ ] Verificare che le azioni autonome restino silenziose in chat anche durante i passaggi intermedi e al completamento.
- [ ] Verificare che Isola sappia fermarsi o chiedere chiarimenti quando non può proseguire.

### Da verificare dopo le ultime modifiche alla voce

- [ ] Controllare che nessun testo del Pianificatore venga mostrato direttamente a Emi.
- [ ] Controllare che rifiuti, chiarimenti, avvio, avanzamento e conclusione delle azioni siano formulati da Isola attraverso il motore conversazionale.
- [ ] Verificare che le risposte generate da Isola non affermino azioni non ancora compiute e non contraddicano lo stato operativo.
- [ ] Verificare che le risposte assistant-only non inseriscano messaggi fittizi di Emi nella cronologia.
- [ ] Verificare che le generazioni in background non si sovrappongano o blocchino la chat.

---

## 3. Voce, identità e naturalezza della conversazione

### Implementato nel codice

- [x] Nel runtime Qt il Pianificatore non è il decisore di Isola: resta soltanto nel fallback del CicloPonte per messaggi non intercettati dal Controllore.
- [x] Le frasi di rifiuto del Pianificatore vengono trattate come marcatori tecnici, non come messaggi da mostrare.
- [x] Le battute, i chiarimenti e le spiegazioni rivolte a Emi devono essere generate da Isola attraverso il motore conversazionale.
- [x] Il Controllore passa alla conversazione il contesto operativo necessario, senza esporre dettagli interni.
- [x] È disponibile la modalità assistant-only per generare un messaggio di Isola senza aggiungere un nuovo messaggio utente alla cronologia.

### Da verificare sul PC

- [ ] Provare una conversazione ordinaria e una richiesta d'azione.
- [ ] Provare un rifiuto e un chiarimento.
- [ ] Provare un'azione con più passaggi e la relativa conclusione.
- [ ] Ripetere il caso del contatto della mano con il viso: la risposta deve risultare naturale e coerente con la voce di Isola, non una spiegazione tecnica del Pianificatore.
- [ ] Controllare che la conversazione resti spontanea e non diventi una sequenza meccanica di conferme e resoconti.

---

## 4. Studio: scrittura autonoma di Isola

**Stato: da implementare.**

- [ ] Creare un TAB Studio in cui Isola possa scrivere racconti, appunti o testi brevi durante i periodi in cui Emi non conversa.
- [ ] La scrittura deve appartenere a Isola e alla sua identità: non deve apparire come un testo prodotto da un motore separato che parla al posto suo.
- [ ] Isola deve poter iniziare, continuare, concludere o abbandonare un testo di propria iniziativa.
- [ ] Conservare i testi e lo stato del lavoro tra sessioni.
- [ ] Sospendere la scrittura quando Emi torna a interagire e consentire di riprenderla in seguito.
- [ ] Integrare Studio con le priorità e i meccanismi di coordinamento già esistenti, evitando un secondo ciclo cognitivo indipendente.

**Vincolo:** non introdurre un nuovo motore cognitivo. Studio dovrà riutilizzare l'architettura e i servizi già presenti.

---

## 5. Ricerca web autonoma e continuativa

### Già disponibile

- [x] Strumento di ricerca web testuale.
- [x] Strumento di lettura delle pagine web.
- [x] Strumenti per ricerca e memoria visiva.
- [x] Gestione delle richieste al modello tramite il worker unico di `isola_llm.py`.

### Da implementare

- [ ] Consentire a Isola di avviare una ricerca web per propria iniziativa, senza che Emi debba chiederla.
- [ ] Consentire alla ricerca di proseguire attraverso più passaggi e più richieste al modello, oltre una singola risposta.
- [ ] Conservare stato, fonti e risultati intermedi, così da poter riprendere una ricerca sospesa.
- [ ] Sospendere o mettere in pausa la ricerca quando Emi torna a scrivere, dando priorità alla conversazione.
- [ ] Riprendere la ricerca quando possibile e permettere a Isola di riferire spontaneamente a Emi ciò che ha trovato.
- [ ] Definire limiti ragionevoli di tempo, pagine e passaggi, evitando cicli senza fine.
- [ ] Riutilizzare gli strumenti web esistenti e il worker LLM unico.

**Nota progettuale:** era stata valutata l'idea di un coordinatore dedicato, ad esempio `isola_ricercatore.py`. Non è ancora una decisione definitiva sull'implementazione.

---

## 6. Percezione del mondo: i cinque sensi

### Già presente, almeno in parte

- [x] Posizione di Emi e Isola gestita dal sistema e non inventata dal modello.
- [x] Percezione sonora collegata a movimenti/eventi registrati dalla UI.
- [x] Percezione visiva subordinata alla presenza nella stessa stanza.
- [x] Strumenti di memoria visiva e ricerca immagini disponibili.

### Da sviluppare o approfondire

- [ ] Verificare la percezione uditiva nella finestra reale e la corretta provenienza dei suoni.
- [ ] Verificare il flusso con cui Isola raggiunge Emi quando si trova in un'altra stanza.
- [ ] Approfondire il senso del tatto e la coerenza tra contatto descritto e azioni rappresentate.
- [ ] Valutare una simulazione coerente di olfatto e gusto.
- [ ] Definire come le percezioni vengono ricordate e utilizzate nella conversazione senza inventare eventi.

**Vincoli:** in casa ci sono solo Emi e Isola. Non creare una seconda entità simulata per Emi e non attribuire a Isola percezioni che il sistema non ha effettivamente ricevuto.

---

## 7. Memoria e continuità

### Regole da preservare

- [x] SQLite è la fonte autorevole della memoria; i file di proiezione sono derivati.
- [x] La cronologia delle discussioni e le registrazioni delle azioni devono restare coerenti.
- [x] Le iniziative autonome devono essere registrate come iniziative di Isola, non attribuite a richieste di Emi.
- [x] Gli archivi JSONL del motore sono archivi in sola scrittura: non modificarli o cancellarli manualmente.

### Da verificare

- [ ] Controllare che azioni, iniziative, pensieri e conversazioni siano recuperabili in modo coerente.
- [ ] Controllare che i resoconti delle azioni non attribuiscano a Emi richieste mai fatte.
- [ ] Verificare la continuità della memoria dopo chiusura e riapertura dell'applicazione.

### Recupero dei ricordi e memoria conversazionale

**Problema segnalato da Emi:** quando gli vengono chiesti ricordi di conversazioni o avvenimenti passati (per esempio «ti ricordi?», «hai memoria di...?», «quella volta che abbiamo parlato...»), Isola sembra talvolta non recuperare ciò che è già conservato e tende a ricostruire o inventare una memoria.

**Comportamento desiderato:**
- [ ] Prima di rispondere a domande che richiamano il passato, Isola deve cercare nelle fonti di memoria disponibili, invece di affidarsi soltanto al contesto della conversazione corrente o alla generazione del modello.
- [ ] Verificare e utilizzare, secondo le rispettive responsabilità e i permessi effettivi, tutte le fonti indicate: `isola.db`, `webui.db`, `memoryvision` e i file Markdown delle discussioni.
- [ ] Recuperare i passaggi pertinenti e usarli come base della risposta, mantenendo quando possibile il riferimento alla discussione, alla data o all'episodio.
- [ ] Non presentare come ricordo un dettaglio che non compare nelle fonti consultate. Se la ricerca non trova riscontri, Isola deve dirlo chiaramente e può chiedere a Emi un indizio, senza inventare.
- [ ] Distinguere ciò che è realmente registrato, ciò che Isola ricava per inferenza e ciò che non è ricordato.
- [ ] Evitare ricerche indiscriminate a ogni messaggio: attivare il recupero mirato quando la domanda riguarda esplicitamente un ricordo, una conversazione o un evento passato.
- [ ] Verificare con esempi reali che i ricordi recuperati siano corretti e che Isola non confonda persone, date, discussioni o avvenimenti.

**Da analizzare prima di implementare:** quali di queste fonti sono già interrogabili dal flusso conversazionale, quali richiedono uno strumento dedicato e come unire i risultati senza duplicazioni. Non presumere che il semplice accesso a un database significhi che il modello lo stia effettivamente consultando.

---

## 8. Verifica statica ARENA del 16-12-2026

**Ambito:** lettura statica di 27 sorgenti del repository. Nessun file sorgente modificato e nessuna prova runtime, con LM Studio o sulla macchina di Emi. Questi risultati identificano punti da correggere o verificare, non confermano il comportamento pratico.

### Criticità prioritarie

- [ ] **Bloccante, gate di presenza senza via di ritorno (C1).** Se Emi e Isola sono in stanze diverse, `Controllore.invia()` rifiuta il messaggio prima che `_inoltra()` possa preparare il ritorno di Isola. Emi quindi non può chiedere a Isola di raggiungerlo tramite la finestra Qt. Il movimento provocato da un rumore, inoltre, non prepara il rientro. Definire un percorso coerente per riaprire la comunicazione e gestire il ritorno.
- [ ] **Bloccante, gate non uniforme tra Qt e Ponte OWUI (C2).** Il percorso del Ponte OWUI può avviare un episodio senza passare da `_gate_presenza`, mentre la finestra Qt applica il gate. Decidere se il comportamento sia intenzionale; in caso contrario, rendere il controllo coerente nei due ingressi.
- [ ] **Alta, posizione iniziale di Isola (A1/C4/C5).** Al primo avvio, se il file posizione contiene solo la stanza di Emi, la posizione di Isola resta sconosciuta. La finestra Qt può registrare la stanza di Emi ma non quella di Isola; il gate può quindi impedire ogni messaggio. La posizione di Isola viene scritta dal flusso `muovi` quando il Pianificatore sceglie una destinazione valida. Decidere esplicitamente come inizializzare la posizione senza introdurre una posizione inventata o implicita.
- [ ] **Media, risposta a episodio in attesa (C3).** Se `prenota_pianificatore()` restituisce `False` perché il Pianificatore è occupato, una risposta valida di Emi può non essere rivalutata: l'episodio resta `IN_ATTESA_DI_EMI` e il messaggio prosegue nella chat normale. Verificare il caso in esecuzione e decidere se serve un ritentativo.
- [ ] **Media, focus Qt e inattività.** Il focus non è cablato alla finestra Qt nel build analizzato. Prima di collegarlo, separare chiaramente il criterio di inattività di Emi dal criterio di focus e considerare anche i messaggi provenienti da OWUI. Non modificare alla cieca `is_locked_by_webui()`.

### Altri rilievi

- [ ] **Messaggio di blocco (A2).** L'avviso spiega perché la comunicazione non passa, ma non indica un modo pratico per sbloccarla. Migliorarlo dopo aver deciso il comportamento del gate.
- [ ] **Prompt esterni (C6).** I file `.txt` presenti in `F:\OPEN WebUI\data\uploads\prompts` vengono caricati senza filtro per nome né ordine dichiarato. Sono fuori dal repository e non vanno creati, spostati o modificati in questa attività. È un vincolo di riproducibilità da documentare, non un intervento da fare ora.
- [x] **Callback CicloPonte ↔ Controllore.** La verifica statica conferma l'iniezione delle callback dopo la costruzione del Controllore; mantenerla com'è.
- [x] **`judge_reply`.** La verifica ha individuato il suo uso nel flusso di chiarimento progressivo del Controllore. La domanda precedente su questo punto è ritirata.

**Ordine consigliato:** affrontare prima il gate di presenza e la coerenza tra Qt e OWUI; poi definire l'inizializzazione della posizione di Isola. Solo dopo, riprendere le verifiche H24 e delle azioni. Nessuno dei rilievi statici va segnato come risolto senza una modifica e una verifica adeguata.

## 9. Regole di lavoro e aggiornamento della roadmap

1. Aggiornare questa roadmap quando una funzione viene implementata, corretta o verificata.
2. Non spostare una voce in "completato" solo perché il codice è stato modificato o i test con stub sono verdi.
3. Distinguere sempre test automatici, verifica statica, prova con LM Studio e prova pratica sul PC di Emi.
4. Le modifiche non ancora provate sul PC restano nella sezione "Da verificare".
5. Prima di introdurre nuovi moduli o motori, verificare se la funzione può essere realizzata riutilizzando quelli esistenti.
6. Le idee future non diventano attività da implementare senza una decisione esplicita di Emi.
7. Arena e assistente devono aggiornare questo stesso documento, evitando roadmap parallele e stati discordanti.

## 10. Nota sullo stato delle versioni

La documentazione tecnica `ANALISI_riutilizzo_cervello.txt` presente nel repository riporta la versione 2.26.0 del 15-12-2026. Questa roadmap registra anche le modifiche successive discusse il 16-12-2026, in particolare la separazione tra decisioni del Pianificatore e voce conversazionale di Isola.

Prima di considerare allineata tutta la documentazione, verificare con Arena le versioni effettivamente presenti nei file e aggiornare l'analisi tecnica senza sovrascrivere informazioni ancora valide.

---

**Principio guida:** Isola deve poter agire, pensare, ricordare, scrivere e cercare in autonomia, ma deve restare sempre Isola a parlare con Emi. Isola decide attraverso la propria mente estesa; il Controllore coordina il tempo e il corpo, i motori eseguono. Il Pianificatore resta soltanto come fallback di compatibilità.
