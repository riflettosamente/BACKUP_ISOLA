# Verifica routing tra strumenti digitali e azioni fisiche

**Intervento:** separazione tra richieste percettive/cognitive digitali e azioni fisiche del mondo simulato.

## Modifiche

- `isola_pianificatore.py` 0.14.1: il prompt del Pianificatore chiarisce che osservare immagini in MemoryVision, consultare ricordi/archivi, leggere file digitali e usare strumenti software o web non sono azioni fisiche. La distinzione è semantica e contestuale, non basata su intercettori di parole chiave.
- `isola_customtkinter.pyw` 1.6.1: le descrizioni degli strumenti `list_memory_images` e `identify_image` spiegano quando usarli e richiedono un'osservazione effettiva dei pixel, senza sostituirla con ricordi o supposizioni.

## Comportamento atteso

| Messaggio di Emi | Percorso atteso | TAB Attività |
|---|---|---|
| «Osserva l'immagine delle conchiglie in MemoryVision e descrivimela» | Conversazione → tool-calling → `identify_image` | Nessun episodio |
| «Usa identify_image sull'immagine delle conchiglie» | Conversazione → tool-calling → `identify_image` | Nessun episodio |
| «Quali immagini hai in MemoryVision?» | Conversazione → tool-calling → `list_memory_images` | Nessun episodio |
| «Guarda cosa c'è sul tavolo» | Pianificatore, se richiede ispezione fisica | Attività fisica |
| «Andiamo in soggiorno» | Pianificatore → motore azioni | Attività fisica |
| «Cerca informazioni su ... sul web» | Conversazione → tool-calling web | Nessun episodio |

## Prove da eseguire sul PC

1. Riavviare Isola per caricare le nuove versioni.
2. Chiedere: «Osserva l'immagine delle conchiglie in MemoryVision e descrivimela in dettaglio».
3. Verificare che non compaia un episodio nel TAB Attività.
4. Verificare in `isola_tool_audit.jsonl` una nuova riga `identify_image` con esito `SUCCESS` oppure `ERROR`. Entrambi provano che lo strumento è stato invocato; `SUCCESS` prova che l'handler è terminato senza eccezioni.
5. Verificare che la risposta descriva dettagli realmente presenti nell'immagine, non soltanto sensazioni o contenuti ricordati.
6. Ripetere con «Quali immagini hai in MemoryVision?» e verificare `list_memory_images`.
7. Controllo di non regressione: chiedere «Andiamo in soggiorno» e verificare che il Pianificatore continui ad avviare una normale attività fisica.

## Limiti della verifica

Le modifiche sono istruzioni al modello e descrizioni degli strumenti. Non è stato eseguito un test runtime con LM Studio/Gemma: la classificazione effettiva del Pianificatore e la scelta del tool devono essere confermate con le prove sopra. L'audit registra soltanto l'esecuzione effettiva di uno strumento, non la sua selezione o intenzione.
