"""
isola_controllore.py — il Controllore di Isola (separato dalla UI)
version: 1.5.2

1.5.0 — LA RIPRESA DELLE ATTIVITÀ È DECISA DA ISOLA
  Il Controllore conserva soglia di silenzio, sospensione e serializzazione
  del worker. Quando Emi torna e termina di scrivere, raccoglie fatti
  dell'episodio e della conversazione e apre un turno interno silenzioso
  di Conversazione. Isola sceglie riprendi o abbandona tramite
  decidi_ripresa_attivita; il Controllore applica la transizione al motore.
  Il Pianificatore non decide più la ripresa AFK. Errori o turni senza tool
  mantengono il fallback prudente di ripresa, con verifica atomica del
  messaggio di Emi prima di riattivare il corpo.


1.4.0 — INIZIATIVA H24 E PERCEZIONI NEL TURNO DI ISOLA
  Il Controllore conserva soglie, timer, presenza e validazione degli
  stimoli. Le decisioni autonome H24 e la reazione ai rumori vengono
  prese da Isola in Conversazione tramite strumenti interni dedicati.
  Il corpo operativo applica soltanto la decisione, registra lo stato e
  verifica che lo stimolo sia ancora valido. Nessuna risposta interna
  entra nella cronologia o nella chat.

1.3.0 — LE FASI PROGRESSIVE TORNANO NEL TURNO DI ISOLA
  Rimossa la chiamata a IsolaPlanner.plan_next_phase() dal percorso
  delle attività progressive. Dopo una fase completata, il Controllore
  fornisce a Conversazione obiettivo, richiesta originaria, passi
  completati, posizione e contesto pertinente. Isola sceglie continua,
  chiarimento o completato tramite decidi_prossima_fase. Il tool applica
  soltanto la transizione al motore; i limiti di fase, coerenza e
  ripetizione restano controlli del corpo operativo. Anche le decisioni
  silenziose usano il turno cognitivo di Isola senza aggiungere battute
  alla cronologia o alla chat.

1.2.0 — I CHIARIMENTI TORNANO NEL TURNO DI ISOLA
  Rimossa la chiamata a IsolaPlanner.judge_reply() dal percorso chat.
  Quando un'attività progressiva attende Emi, la domanda, l'obiettivo
  e lo stato vengono forniti come contesto a Conversazione. Isola può
  usare gestisci_chiarimento_attivita per risolvere o annullare l'attesa;
  un messaggio non pertinente resta una normale battuta e non sblocca
  l'attività. Il Controllore conserva soltanto le transizioni del motore.

1.1.0 — LA DECISIONE FISICA ENTRA NEL TURNO DI ISOLA
  Il normale messaggio di Emi non passa più da plan_action() prima della
  chat. Gemma interpreta la richiesta una sola volta nel turno DNA +
  cronologia + strumenti. Se Isola decide di agire, invoca
  avvia_azione_fisica: il Controllore valida il piano, coordina la
  sostituzione atomica dell'episodio e lo consegna al motore.
  Il tool è abilitato solo durante un turno chat originato da Emi.
  Gate di presenza, annullamento, memoria, TAB Azioni e motore restano
  nel runtime. Le decisioni di chiarimento progressivo, H24, percezioni
  e CicloPonte restano ancora sul Pianificatore: migrazione successiva.

1.0.0 — AZIONI A DECISIONE SINGOLA
  Le richieste di Emi usano una sola plan_action() e start_generated().
  Una nuova richiesta operativa sostituisce l'episodio attivo; una battuta
  conversazionale lascia proseguire l'attività. Durante la classificazione
  il passo corrente viene sospeso, così la posizione di Isola non cambia
  mentre Gemma prepara il nuovo piano. Se è conversazione, il passo riprende.
  Nessuna nuova fase o rivalutazione automatica; la posizione di Isola
  viene riletta dopo Gemma, senza calcolare un rientro automatico.

0.9.1 — STATO DELLA DECISIONE: MAI ANTICIPATO
  registra_decisione_afk(..., avviata, motivo): la riga 'Avvio:'
  dice 'si' SOLO dopo event.ok, 'non partita (motivo)' se il motore
  ha rifiutato, 'nessuna attivita' se Gemma non ha scelto nulla.
  Formato della memoria INVARIATO (stesse quattro etichette).
1.5.2 — SLOT NATO NEL COSTRUTTORE (osservazione di Emi)
  Il riferimento thread-local nasceva pigramente alla prima chiamata:
  due thread che arrivavano insieme sul ramo pigro potevano creare due
  threading.local() distinti e sovrascrivere self._turno (misurato:
  25/600 round divergenti con il pattern get->set). Correzione minima:
  self._turno = threading.local() in __init__ (percorso di produzione)
  + ramo di compatibilita' per i test costruito con dict.setdefault,
  che per una dict ordinaria e' un'unica operazione in C senza rilascio
  del GIL -> sempre lo stesso oggetto (0/600 round divergenti). Nessun
  lock, nessuna coda, nessun cambi al resto della soluzione B.

0.9.1 — CONTESTO PER RICHIESTA (SOLUZIONE B, T3b/T3c)
  Eliminati i campi condivisi _richiesta_corrente e
  _azione_chat_abilitata: lo stato del turno vive in uno slot
  thread-local (self._slot_turno()), impostato all'ingresso di
  _inoltra() e azzerato SEMPRE nel finally, anche sulle uscite
  anticipate. I due handler leggono SOLO lo slot del proprio thread:
  due turni concorrenti non possono piu' contaminarsi, e un turno
  interno o _voce_isola (slot vuoto) continuano a essere rifiutati.
  Nessun lock, nessuna coda, nessun cambi ad H24/AFK/percezioni.

0.9.0 — MEMORIA DELLE DECISIONI AFK
  ORIGINE_AFK = "decisione_afk" + registra_decisione_afk():
  decisione, attivita', frase di Gemma, data e ora. Stato corrente
  per il TAB AZIONI in self.afk (ogni decisione sostituisce la
  precedente). contesto_assenza() ricorda anche le DECISIONI, non
  solo i resoconti eseguiti. Nessun cambi ad H24, Pensieri, chat.
0.8.4 — DOPPIA RISPOSTA IN CHAT (tre problemi reali, test 3)
  _inoltra registra l'episodio in _risposte_chat quando la chat
  risponde all'avvio; _avanza_azioni NON invia piu' l'eco di
  STEP_COMPLETED/EPISODE_COMPLETED per quegli episodi: una sola
  risposta a Emi, il TAB AZIONE resta la fonte di stato/esito.
  WAITING_EMI resta parlando (e' una domanda). _salva_resoconto
  svuota la memoria in un solo punto. Nessun cambi ad H24,
  ai Pensieri, alla memoria o al worker.


0.8.3 — FALSI POSITIVI DELLA CONCLUSIONE (correzione mirata)
  dichiara_conclusione() perdeva frasi che NON dichiarano conclusa
  l'attivita'. FRASI_CONCLUSIONE e' diventata una tupla (pattern, tipo)
  con tre guardie nuove, nessuna regola in piu':
    - "intera"       «ci siamo» vale SOLO come frase intera:
                     «ci siamo capiti», «ci siamo intesi» non chiudono,
                     «Ci siamo.» chiude;
    - "con_oggetto"  «abbiamo chiuso / abbiamo finito» seguiti da un
                     oggetto estraneo (finestra, porta, gas, gelato,
                     cena, ...) non chiudono: «abbiamo chiuso il libro»
                     e «abbiamo finito» restano conclusioni;
    - "con_soggetto" «è finita» vale solo con un soggetto d'attivita'
                     (partita, lettura, serata, ...) o in principio di
                     frase: «la partita è finita» chiude,
                     «la batteria è finita» no.
  In caso di dubbio l'attivita' resta aperta. Nessun altro modulo e'
  toccato.

0.8.2 — CONTINUITA' E CHIUSURA SICURA (correzione mirata)
  (1) PROSECUZIONE: istruzione_proseguimento() viene aggiunta al
      contesto del Pianificatore quando un'attivita' condivisa e' gia'
      aperta: il messaggio di Emi va interpretato IN QUEL CONTESTO e una
      prosecuzione/ampliamento («continuiamo a leggere», «andiamo avanti
      con la partita», «guardiamo il film fino alla fine») va segnalato
      con condivisa=true ANCHE SENZA ripetere «insieme».
      Rete di sicurezza: coerente_con_attivita_aperta() confronta
      obiettivo + intent del residuo con l'obiettivo nuovo (prefissi di
      4 caratteri, parole comuni escluse). Se il messaggio e' coerente
      il piano viene promosso a condivisa anche quando il modello ha
      omesso il campo: NON viene marcato come cambio di attivita'.
      Restano distinti: prosecuzione (stesso obiettivo), ampliamento
      (obiettivo esteso, condivisa=true) e cambio effettivo (nessuna
      corrispondenza -> passaggio marcato).
  (2) CONCLUSIONE SICURA: dichiara_conclusione() non e' piu' una
      corrispondenza di sottostringa. Un match vale SOLO se cade in una
      frase dichiarativa (nessun "?"), non e' negato nelle 4 parole
      precedenti e non e' accompagnato da un'intenzione di continuare.
      «Non abbiamo finito», «Hai finito?», «Non credo che abbiamo
      finito», «Possiamo continuare?» NON chiudono. In caso di dubbio
      l'attivita' resta aperta.
  (3) La chiusura resta UNA sola via: dichiarazione esplicita. Nessuna
      nuova via, nessun nuovo stato, nessun file.

0.8.1 — CICLO DI VITA: TRE CASI, LA CHIUSURA SOLO ESPLICITA
  Chiarimento di Emi sul ciclo di vita: una NUOVA AZIONE nel suo
  messaggio NON chiude piu' l'attivita' condivisa. Distinzione in
  _inoltra():
    (1) PROSECUZIONE/AMPLIAMENTO — il piano arriva con condivisa=true:
        l'attivita' resta aperta, nessun segnale; il residuo lo
        riscrive il motore al completamento;
    (2) CAMBIO DI ATTIVITA' — il piano arriva con condivisa=false:
        _segna_passaggio_attivita() aggiunge "passaggio" al residuo
        CONSERVANDO tutto il contesto precedente (segna_passaggio_
        attivita in isola_azioni). L'attivita' resta aperta e la riga
        di contesto lo dice a Emi, in chat e al Pianificatore;
    (3) CONCLUSIONE — solo dichiarazione esplicita di Emi
        (dichiara_conclusione, all'inizio di _inoltra): li' e solo li'
        la chiave viene rimossa e H24 torna libera.
  Rimossa la regola precedente "nuova azione non condivisa -> chiusura":
  era una chiusura silenziosa. Nessun altro cambi: contesto in
  `conversation`, registro_azioni(), contesto_assenza(), H24.

0.8.0 — ATTIVITA' CONDIVISA: CONTESTO E CONCLUSIONE (docs/VERIFICA.md, sez. 2.4)
  Legge (sola lettura) la chiave "attivita_condivisa" di
  isola_azione_stato.json — scritta dal motore alla fine di un episodio
  condiviso — tramite isola_azioni.leggi_attivita_condivisa().
  - _inoltra(): se un'attivita' condivisa e' aperta, il messaggio di Emi
    arriva a plan_action CON IL CONTESTO dell'attivita' (obiettivo +
    avanzamento): il Pianificatore prosegue quella invece di aprirne un
   'altra. Contesto passato in `conversation`, nessun nuovo parametro.
  - Chiusura (l'UNICA via: chiave rimossa, nessun altro stato toccato):
    (a) Emi dichiara esplicitamente la conclusione (frasi conservative,
    nessun tentativo di interpretazione), oppure (b) Emi avvia una NUOVA
    azione esplicita che NON e' a sua volta condivisa: quella vecchia e'
    superata. Un'attivita' condivisa che prosegue (condivisa=true) non si
    chiude — la riscrive il motore al prossimo completamento.
  - registro_azioni() e contesto_assenza() menzionano l'attivita' aperta
    -> al ritorno Emi ritrova il filo.
  NESSUNA azione o mossa viene attribuita a Emi: il residuo contiene
  soltanto passi realmente eseguiti dal motore.

0.7.1 — PASSO 5: due correzioni (A e B)
  A — _attivita_autonoma_in_corso(dal_orologio) verifica ORA che
    l'episodio sia INIZIATO DURANTE l'assenza: legge created_at (ISO
    UTC, scritto da utc_now() sia in start_generated sia in
    start_staged), lo converte su epoch (mai stringa UTC contro orario
    locale) e lo confronta con la finestra locale. Prima di inizio
    assenza -> fuori; created_at mancante o illeggibile -> fuori.
  B — _salva_resoconto(): "autonoma" non e' piu' requester != "emi" ma
    requester == "isola". Tre etichette distinte: iniziativa autonoma di
    Isola / richiesta di Emi / richiedente non specificato. Un requester
    sconosciuto non entra piu' nel contesto dell'assenza.
  Compatibilita': i percorsi reali passano SOLO "isola" (rumore,
  iniziativa) o "emi" (ponte, staged) — verificato su tutti i
  start_generated/start_staged. I resoconti gia' registrati non vengono
  riscritti: resta valida l'etichetta con cui sono stati salvati.
  Invariati: motore azioni, sospensione/riprresa, cronologia e storia(),
  UI Qt, prompt esterni, H24, ricongiungimento.

0.7.0 — CONTESTO DELL'ASSENZA (H24 Fase 2, passo 5)
  - NUOVO contesto_assenza(dal_orologio, dal_monotonic): costruisce un
    BLOCCO di contesto con le attivita' AUTONOME (requester="isola")
    registrate fra l'ultimo messaggio di Emi e adesso. Esclude le
    richieste di Emi e le righe senza origine dichiarata, distingue
    completata / annullata / ancora in corso, e dichiara che si tratta
    di avanzamento narrativo, non di un riscontro fisico.
  - _inoltra() cattura la FINESTRA PRIMA di segnala_attivita_chat():
    orologio di parete (stesso formato di ts in SQLite) piu' il
    contatore di monotonia per il confronto con ATTESA_RIPRESA_S. I
    due non si mescolano mai.
  - Nessuna attivita' autonoma -> contesto VUOTO: il turno e' identico
    a prima. Nessun silenzio >= ATTESA_RIPRESA_S -> contesto VUOTO
    (piu' messaggi consecutivi non confondono la finestra).
  - _chat() lo passa a Conversazione.rispondi(contesto_assenza=...) SOLO
    per il turno normale (mai con contesto_decisione).
  INVARIAIT: storia() (R-D1), filtri origine="azione", memoria salvo il
  nuovo da_ts di lettura, motore azioni, sospensione/riprresa, 60 s,
  H24, ricongiungimento, UI Qt, prompt esterni.

0.6.2 — CONTROLLO FINALE ATOMICO SULLA RIPRESA (Parte A, chiusura race)
  _libera_sospensione() accetta ora verifica_messaggio. Il controllo dei
  60 s (e di chat_attiva) stava FUORI dal lock, prima dell'acquisizione:
  fra i 60 s rilevati e l'acquisizione poteva arrivare un messaggio di
  Emi, che aggiornava _ultimo_messaggio e _messaggio_arrivato, e
  _libera_sospensione() azzerava comunque il latch, riattivando
  l'attivita' a meta' conversazione.
  Ora il controllo e la liberazione stanno ENTRAMBI dentro
  _mx_avanzamento, nella stessa sezione critica: se il messaggio e'
  arrivato si esce senza toccare nessun campo (resta sospeso, latch
  intatto) e si rivaluta al prossimo riposo.
  Usato dal percorso "riprendi" di _applica_esito_ripresa() e dal ramo
  "pianificatore assente" di _valuta_ripresa_autonoma().
  "abbandona" resta IMMEDIATO (verifica_messaggio=False, invariato).
  Nessun nuovo lock, nessun nuovo ordine: solo _mx_avanzamento, gia'
  usato in altri tre punti.

0.6.1 — PARTE A (verdetto) + PARTE B (punto unico dell'attivita' di Emi)
  A — _applica_esito_ripresa(): con "ripendi" NON basta piu'
    chat_attiva (che si spegne a 8 s anche fra due messaggi): servono
    ATTESA_RIPRESA_S secondi CONSECUTIVI dall'ultimo messaggio. Se Emi
    ha scritto durante la valutazione, l'episodio RESTA SOSPESO e si
    rivaluta solo a 60 s nuovi. Nessuna nuova valutazione parte prima
    (lo stesso gate c'e' in _valuta_ripresa_autonoma): niente cicli a
    vuoto. "abbandona" resta IMMEDIATO (C-4), anche con silenzio corto.
  B — nuova emi_attivo(): PUNTO UNICO per "Emi sta (o ha appena finito
    di) scrivere", soglia 60 s. La usano solo le iniziative autonome
    del CicloPonte. Non tocca rumori, ricongiungimento, R-P5.

0.6.0 — H24 Fase 2: CONCORRENZA (2c) + RIPRESA (3)
  2c — Finestra rimasta aperta dal passo 2b: se il thread Qt aveva gia'
    il lock quando Emi scriveva, l'invio aspettava la fine di
    complete_current_step() e il passo finiva DOPO l'arrivo del
    messaggio. Ora:
      * segnala_attivita_chat() scrive _messaggio_arrivato PRIMA di
        prendere qualsiasi lock (latch lock-free, visibile subito);
      * _avanza_azioni() controlla il latch PRIMA di ogni
        begin/complete_current_step, a filo, dentro la sezione critica;
      * se non c'e' un'attivita' autonoma viva e la conversazione e'
        finita, il latch viene azzerato (non resta appeso per ore).
    Residuo, non eliminabile senza toccare il motore: un passo GIA'
    dentro complete_current_step() quando il messaggio arriva viene
    concluso (interromperlo a meta' corromperebbe current_index e la
    posizione). La finestra scende da "tutta la sezione critica" a
    qualche bytecode.
  3 — RIPRESA: dopo ATTESA_RIPRESA_S (60 s) di silenzio continuo, il
    thread "isola-ripresa" chiede al Pianificatore valuta_ripresa().
      * "riprendi"    -> si riparte da current_index, scadenza
                        compensata, nessun passo ripetuto;
      * "abbandona"   -> azioni.cancel() SUBITO (C-4), resoconto
                        ANNULLATO, mai COMPLETATO;
      * errore/None   -> default "riprendi" (R-P1);
      * Emi ricomincia durante il verdetto con "riprendi" ->
                        RESTA SOSPESO, si rivaluta al prossimo riposo;
      * _ripresa_in_corso azzerato in finally: nessun blocco permanente.
    Solo requester == "isola" (R-P5). Episodi di Emi intatti.
  Invariati: motore azioni, UI Qt, prompt esterni, Fase 1, Fase 3,
  resoconti, TAB Azioni, saluto di ricongiungimento, gate.

0.5.1 — SEZIONE CRITICA TRA INVIO E AVANZAMENTO (H24 Fase 2, passo 2b)
  Race corretta: il thread di invio (segnala_attivita_chat) e il thread
  Qt (_avanza_azioni) leggevano/scrivevano _sospeso senza sincronia, con
  la finestra fra "if self._sospeso" e begin/complete_current_step().
  In quel varco un passo poteva cominciare o finire DOCHE il messaggio
  di Emi era gia' arrivato.
  - NUOVO _mx_avanzamento (threading.Lock), condiviso fra
    _sospendi_se_autonomo() e la sezione di _avanza_azioni() che
    contiene il controllo del flag PIU' begin/complete_current_step.
  - Sezione critica (dentro il lock): controllo di _sospeso, compenso
    della scadenza, lettura di episodio/plan/indice, begin e complete.
  - FUORI il lock, prima: current_view() e
    _richiedi_decisione_progressiva(). FUORI, dopo: gestione degli
    eventi, _salva_resoconto (SQLite + proiezione) e _voce_isola.
  - Nessun lock preso WHILE se ne tiene un altro: dentro
    _mx_avanzamento si chiama solo il motore azioni, che non richiama
    indietro il Controllore. E _mx_avanzamento viene preso solo da
    _sospendi_se_autonomo (nessun lock gia' in mano) e da
    _avanza_azioni (chiamato dal tick, nessun lock in mano). Lock non
    rientrante, due soli punti: niente deadlock, niente inversione.
  - Durate: dall'invio microseconds (solo letture dict + un bool),
    dal tick al massimo il tempo di un complete_current_step (scrittura
    atomica con fsync) piu' un _salva_resoconto, una volta per episodio.
  Invariati: R-P5 (requester=="isola"), decisioni progressive,
  conservazione dei progressi, motore azioni, UI, prompt, H24.

0.5.0 — SOSPENSIONE IMMEDIATA DELLE ATTIVITA' AUTONOME (H24 Fase 2, passo 2)
  - segnala_attivita_chat() alza _sospeso AL ARRIVO del messaggio di Emi,
    non al riposo: e' il messaggio a fermare l'attivita', e la resta
    ferma per TUTTA la conversazione, anche quando chat_attiva si spegne
    dopo 8 s fra due messaggi consecutivi.
  - Solo requester == "isola" (vincolo R-P5): gli episodi richiesti da
    Emi avanzano esattamente come prima.
  - _avanza_azioni() tiene conto di _sospeso DOPO il ramo
    IN_ATTESA_DI_DECISIONE (le decisioni progressive continuano) e
    PRIMA di IN_CORSO: begin_current_step/complete_current_step non
    partono piu'. Il motore NON viene toccato: plan e current_index
    restano dov'erano, quindi nessun progresso perduto e nessun passo
    ripetuto.
  - Alla prima ripresa _azione_scadenza viene spostato in avanti della
    durata della sospensione: altrimenti il passo in corso si
    completerebbe al primo tick senza aver durato.
  - ATTENZIONE (stato intermedio, risolto dal passo 3): finche' non
    esiste la valutazione di ripresa, un'attivita' sospesa resta
    sospesa. Il passo 3 la fa riprendere o la abbandona.
  - Invariati: segnala_riposo_chat, pensieri, iniziativa H24, saluto di
    ricongiungimento, resoconti, TAB Azioni.

0.4.9 — REGISTRO AZIONI: RIEPILOGO SINTETICO (docs/VERIFICA.md)
  registro_azioni() inserisce nel prompt solo ID, stato e numero di
  passi di ogni resoconto archiviato. Prima incolava il testo completo
  (fino a 900 caratteri, con i display narrativi dei passi): quel
  blocco finiva nel system prompt e Isola lo riscriveva in chat come
  se fosse una sua battuta.
  INVARIATI: _salva_resoconto (resoconti completi in SQLite con label
  "Isola"), _parla_in_chat, TAB Azione, autonomia H24.

0.4.8 — SALUTO DI RICONGIUNGIMENTO (docs/VERIFICA.md)
  Isola parla quando entra nella stanza di Emi dopo un movimento.
  - _saluta_ricongiungimento(): fronte (stato != CONSENTITA) ->
    CONSENTITA con la STANZA DI ISOLA cambiata, quindi e' lei che e'
    arrivata. Letto in tick() DOPO _avanza_azioni(), cioe' dopo che
    complete_current_step() ha scritto la posizione: nessun saluto
    prematuro. Prima lettura della sessione inizializza e tace.
  - Il testo lo scrive Gemma via _voce_isola -> Conversazione (DNA):
    qui passa solo un contesto fattuale. Il Pianificatore non c'e'.
  - _voce_in_corso: una voce alla volta. Se una e' gia' in corso il
    fronte NON viene consumato e si riprova al tick successivo.
  - Invariati: _parla_in_chat, memoria, autonomia H24, azioni, prompt.

0.4.7 — GATE DI PRESENZA ESPONIBILE + RICONGIUNGIMENTO
  (docs/VERIFICA.md, intervento approvato P1 + P3 + P4 + P2')
  - gate_presenza() pubblico: ritorna (bloccato, avviso, stato) con
    stato in {consentita, stanze_diverse, posizione_sconosciuta}.
    _gate_presenza() ora lo riusa: stessa semantica di prima.
  - invia() E invia_in_thread(): con il gate chiuso su stanze_diverse
    chiamano l'hook rinnova_percipione (iniettato dalla shell, stesso
    schema di rivalutatore/prenota_pianificatore). ENTRAMBI, perche' la
    finestra Qt passa da invia_in_thread() e invia() non ha chiamanti
    nel runtime attuale: un solo ramo avrebbe lasciato P4 spento.
    IL MESSAGGIO NON PASSA:
    il gate resta esattamente dov'era. L'unico fatto utilizzabile e'
    "Emi ha cercato di parlare", e serve a riaprire la finestra del
    rumore, che e' l'unica via di ricongiungimento.
  - Nessun cambi a memoria, azioni, H24 o prompt.

Contiene SOLO la logica di coordinazione: ciclo di pensieri, gate di
presenza, sintesi in cache, avanzamento delle azioni. Nessun widget,
nessun import di Tk/CustomTkinter: e' la parte che deve poter girare
sotto un altro toolkit (preparazione alla migrazione PySide6).

La Finestra resta in isola_ui.py, che importa da QUI (senza cicli). I
nomi condivisi (costanti, STATI_INTUIZIONE, _leggi_jsonl) vivono qui e
vengono reimportati da isola_ui.

COMPATIBILITA': isola_ui.Controllore continua a esistere (re-export),
quindi `from isola_ui import Controllore` e `isola_ui.Controllore(...)`
funzionano come prima.
"""

from __future__ import annotations

import json
import logging
import queue
import random
import re
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Optional

from isola_cognitive_engine import (
    HOUSE_ROOM_NAMES,
    resolve_house_room,
    room_chat_label,
)
from isola_cognizione import Cognizione
from isola_conversazione import Conversazione
from isola_llm import PRIORITA_INTERPRETE
from isola_memoria import Memoria
from isola_validazione_piano import validate_plan
from isola_posizioni import (
    CONSENTITA,
    DIVERSE,
    avviso_blocco,
    leggi_presenza,
)
# 0.8.0 — stato residuo dell'attivita' condivisa: il file e' scritto dal
# motore azioni, qui si legge e si toglie la chiave. Un solo
# implementatore del formato (isola_azioni), nessuna duplicazione.
from isola_azioni import (
    chiudi_attivita_condivisa,
    leggi_attivita_condivisa,
    segna_passaggio_attivita,
)

LOGGER = logging.getLogger(__name__)

# ---------------------------------------------------------------------
# ATTIVITA' CONDIVISA (docs/VERIFICA.md sez. 2.4)
# ---------------------------------------------------------------------
# RICONOSCIMENTO DELLA CONCLUSIONE — conservativo (0.8.2).
# Prima era una semplice corrispondenza di sottostringa: «Non abbiamo
# finito», «Hai finito?» e «Non credo che abbiamo finito» chiudevano
# l'attivita' per FALSO POSITIVO. Ora un match vale SOLO se:
#   (a) cade in una frase DICHIARATIVA (nessun "?" nella frase);
#   (b) non e' negato nelle 4 parole precedenti della stessa frase;
#   (c) non e' seguito da un incerto («ci siamo quasi»);
#   (d) il messaggio non esprime intenzione di continuare
#       («continuiamo», «possiamo continuare», «andiamo avanti», …).
# L'unica via di chiusura resta QUESTA: la regola "nuova azione
# esplicita di Emi" e' stata REVOCATA (0.8.1). In caso di dubbio
# l'attivita' RESTA APERTA, che e' la scelta prudente.
# (pattern, tipo) — i TIPI servono a togliere i FALSI POSITIVI effettivi
# senza rendere piu' severa la regola generale (0.8.3):
#   "semplice"    nessun controllo aggiuntivo;
#   "intera"      la frase DEVE essere l'espressione e nient'altro
#                 («ci siamo capiti» non chiude, «Ci siamo.» sì);
#   "con_oggetto" se subito dopo c'e' un oggetto estraneo all'attivita'
#                 («abbiamo chiuso la finestra», «abbiamo finito il
#                 gelato») la frase non vale come conclusione;
#   "con_soggetto" il soggetto prima del verbo deve essere un'attivita'
#                 o una parola piccola («la partita è finita» sì,
#                 «la batteria è finita» no).
FRASI_CONCLUSIONE = (
    (r"abbiamo finit[oa]", "con_oggetto"),
    (r"l'abbiamo finit[oa]", "con_oggetto"),
    (r"abbiamo chiuso", "con_oggetto"),
    (r"ci siamo", "intera"),
    (r"\be finita\b", "con_soggetto"),
    (r"basta cosi", "semplice"),
    (r"chiusa cosi", "semplice"),
    (r"possiamo chiuderla", "semplice"),
    (r"puoi chiuderla", "semplice"),
    (r"chiudila", "semplice"),
    (r"lascia perdere", "semplice"),
    (r"puoi lasciar perdere", "semplice"),
    (r"giochiamo dopo", "semplice"),
    (r"ci torniamo dopo", "semplice"),
    (r"fine dell'attivita", "semplice"),
    (r"attivita conclusa", "semplice"),
    (r"non serve piu", "semplice"),
    (r"non serve continuare", "semplice"),
)
# Oggetti che rendono la frase un'azione diversa dall'attivita' aperta.
_OGGETTI_ESTRANEI = {
    "finestra", "finestre", "porta", "porte", "gas", "luce", "luci",
    "frigo", "gelato", "cena", "pranzo", "colazione", "caffe", "birra",
    "acqua", "doccia", "piatti", "macchina", "auto", "serranda",
    "cancelli", "piastra", "forno", "scaldabagno", "tappo",
}
# Soggetti che, davanti a «è finita», parlano DELL'ATTIVITA'.
_SOGGETTI_OK = {
    "partita", "attivita", "storia", "film", "episodio", "capitolo",
    "lettura", "giornata", "serata", "sessione", "puntata", "scena",
    "video", "traccia", "canzone", "discussione", "conversazione",
    "chat", "gara", "pagina", "raccolta", "prova", "esercizio",
    "visita", "passeggiata", "lezione", "riunione",
}
# Parole piccole ammesse prima di «è finita» (principio di frase: nessuna).
_PAROLE_PICCOLE = {
    "ci", "siamo", "e", "ora", "ormai", "proprio", "davvero",
    "finalmente", "tutto", "tutti", "tutta", "si", "quasi",
    "qui", "li", "poi", "già", "gia", "adesso", "solo", "proprio",
}
_NEGAZIONI = (
    "non", "mai", "niente", "nessun", "nessuna", "nessuno",
    "nemmeno", "neppure", "mica", "senza",
)
_NON_CONTINUA = (
    "continuiamo", "continua", "continuare", "proseguiamo", "prosegui",
    "andiamo avanti", "ancora", "un altro", "un'altra", "di nuovo",
    "ripetiamo", "ripeti", "proseguire",
)
_INCERTI = ("quasi", "manca", "poco", "potevamo", "stiamo per")


ACCENTI = {
    "à": "a", "è": "e", "é": "e", "ì": "i", "ò": "o", "ù": "u", "ï": "i",
}


def _normalizza(testo: str) -> str:
    """Minuscole, apostrofi uniti, accenti tolti: le frasi sono ASCII."""
    t = str(testo or "").lower().replace("’", "'")
    for chiave, valore in ACCENTI.items():
        t = t.replace(chiave, valore)
    return t


# Origine dei record AFK: DISTINTA dalle battute della chat e dalle
# iniziative "azione". storia() e rigenera_proiezione() la escludono,
# quindi una decisione autonoma non compare mai come battuta.
ORIGINE_AFK = "decisione_afk"

_ARTICOLI = {"la", "il", "lo", "i", "le", "gli", "un", "una", "uno"}


def _soggetto_dopo(dopo: list) -> bool:
    """True se dopo il verbo non c'e' un soggetto estraneo all'attivita'."""
    for token in dopo[:3]:
        if token in _ARTICOLI:
            continue
        return token in _SOGGETTI_OK or token in _PAROLE_PICCOLE
    return True                          # nessun sostantivo: frase nuda


def dichiara_conclusione(testo: str) -> bool:
    """True SOLO su una dichiarazione esplicita, dichiarativa, non negata.

    0.8.2 — nessuna corrispondenza di sottostringa grezza: ogni guardia
    che non passa tiene l'attivita' APERTA. «Non abbiamo finito»,
    «Hai finito?», «Non credo che abbiamo finito» e «Possiamo
    continuare?» restano tutti False.
    """
    t = _normalizza(testo).strip()
    if not t:
        return False
    # (d) nessuna intenzione di continuare, in tutto il messaggio
    if any(segnale in t for segnale in _NON_CONTINUA):
        return False
    # (a) si guardano SOLO le frasi dichiarative: il delimitatore tiene
    # l'informazione, per questo non lo si butta via con un split secco.
    parti = re.split(r"([.!?\n;]+)", t)
    # indici pari = frasi, dispari = delimitatori; l'ULTIMA frase puo'
    # non avere delimitatore ("basta così" non finisce per punto).
    for i in range(0, len(parti), 2):
        frase = parti[i].strip()
        delimitatore = parti[i + 1] if i + 1 < len(parti) else ""
        if not frase or "?" in delimitatore:
            continue                       # domanda: non chiude
        for pattern, tipo in FRASI_CONCLUSIONE:
            m = re.search(pattern, frase)
            if not m:
                continue
            prima = re.findall(r"[a-z']+", frase[:m.start()])
            dopo = re.findall(r"[a-z']+", frase[m.end():])
            # (e) FALSI POSITIVI effettivi: la forma della frase deve
            # davvero dichiarare la conclusione (0.8.3).
            if tipo == "intera":
                if frase != m.group(0):
                    continue               # «ci siamo capiti» no
            elif tipo == "con_oggetto":
                if any(o in _OGGETTI_ESTRANEI for o in dopo[:3]):
                    continue               # «abbiamo chiuso la finestra»
            elif tipo == "con_soggetto":
                # Soggetto prima («la partita è finita»), in principio di
                # frase («È finita.») o inverso dopo («è finita la
                # serata»): tutto il resto non parla dell'attivita'.
                if prima and prima[-1] not in _SOGGETTI_OK \
                        and prima[-1] not in _PAROLE_PICCOLE:
                    continue               # «la batteria è finita»
                if not _soggetto_dopo(dopo):
                    continue               # «è finita la batteria»
            if any(p in _NEGAZIONI for p in prima[-4:]):
                break                      # (b) negato nella stessa frase
            if any(c in dopo[:2] for c in _INCERTI):
                break                      # (c) incerto dopo il match
            return True
    return False


# ---------------------------------------------------------------------
# PROSECUZIONE vs CAMBIO (0.8.2) — due ausili, nessun classificatore
# ---------------------------------------------------------------------
# Parole comuni escluse dal confronto (prefissi di 4 caratteri, come
# li produce _prefissi): se contassero, due obiettivi qualsiasi
# sembrerebbero coerenti.
_PAROLE_ARRESTATE = {
    "atti", "inse", "insi", "ques", "quel", "dell", "dall", "nell",
    "degl", "esse", "stat", "star", "stess", "cosa", "fare", "fatt",
    "esser", "stato", "avant", "insi",
}


def _prefissi(*pezzi: str) -> set:
    """Prefissi di 4 caratteri delle parole contenuto (desinenze tolte)."""
    out = set()
    for pezzo in pezzi:
        for token in re.findall(r"[a-z0-9']+", _normalizza(str(pezzo or ""))):
            if len(token) < 4:
                continue
            prefisso = token[:4]
            if prefisso in _PAROLE_ARRESTATE:
                continue
            out.add(prefisso)
    return out


def coerente_con_attivita_aperta(residuo: dict, obiettivo: str) -> bool:
    """True se il nuovo obiettivo e' coerente con l'attivita' aperta.

    Rete di SICUREZZA, non un classificatore: serve solo a non marc come
    «cambio di attivita» una prosecuzione semanticamente coerente.
    Confronta obiettivo + intent del residuo contro il nuovo obiettivo
    (prefissi di 4 caratteri: leggere/leggiamo, guardare/guardiamo si
    riconoscono). Conservativo in entrambe le direzioni: senza
    corrispondenza si segna il passaggio, che NON chiude nulla.
    """
    if not isinstance(residuo, dict) or not residuo:
        return False
    intenti = [str(i) for i in (residuo.get("intent") or [])
               if str(i or "").strip()]
    vecchi = _prefissi(residuo.get("obiettivo"), *intenti)
    nuovi = _prefissi(obiettivo)
    if not vecchi or not nuovi:
        return False
    return bool(vecchi & nuovi)


def istruzione_proseguimento(residuo: dict) -> str:
    """Istruzione al Pianificatore quando un'attivita' e' gia' aperta.

    Va SOLO nel `conversation` di plan_action: non entra in
    registro_azioni() ne' in contesto_assenza(), che sono prompt della
    chat e non del Pianificatore.
    """
    if not isinstance(residuo, dict) or not residuo:
        return ""
    obiettivo = str(residuo.get("obiettivo") or "").strip()
    return (
        "\nATTIVITA' CONDIVISA APERTA (obiettivo: "
        + (obiettivo or "non dichiarato")
        + "). Interpreta questo messaggio IN QUESTO CONTESTO: se lo fa "
          "proseguire, riprendere o ampliare QUESTA attività — anche "
          "SENZA ripetere la parola «insieme», per esempio «continuiamo "
          "a leggere il prossimo capitolo», «andiamo avanti con la "
          "partita», «guardiamo il film fino alla fine» — rispondi con "
          '"condivisa": true. Cambio effettivo di attività (altro '
          "argomento, altro obiettivo) → "
          '"condivisa": false. Se il messaggio è anche solo in parte '
          "una ripresa di questa attività, scegli true: tenerla aperta "
          "è la scelta prudente."
    )


def riga_attivita_condivisa(residuo: dict) -> str:
    """Riga di contesto (per il system prompt) sull'attivita' aperta.

    Contiene SOLO cio' che e' scritto nel residuo: nessun passo, nessuna
    mossa e nessuna decisione vengono attribuiti a Emi qui.
    """
    if not isinstance(residuo, dict) or not residuo:
        return ""
    obiettivo = str(residuo.get("obiettivo") or "").strip()
    fatti = [str(x) for x in (residuo.get("passi_fatti") or [])
             if str(x or "").strip()]
    rimanenti = [str(x) for x in (residuo.get("passi_rimanenti") or [])
                 if str(x or "").strip()]
    riga = ("ATTIVITA' CONDIVISA CON EMI, APERTA (non conclusa): "
            + (obiettivo or "obiettivo non dichiarato"))
    if fatti:
        riga += f"; gia' fatti {len(fatti)} passi"
    if rimanenti:
        riga += f"; ne restano {len(rimanenti)}"
    elif fatti:
        riga += "; nessun passo residuo registrato"
    if residuo.get("ultimo"):
        riga += f"; ultimo aggiornamento {residuo.get('ultimo')}"
    passaggio = residuo.get("passaggio")
    if isinstance(passaggio, dict) and str(passaggio.get("nuova") or "").strip():
        # Caso (2): Emi ha proposto un'attivita' diversa, ma NON ha
        # concluso questa. Il contesto precedente resta, e va detto.
        riga += (". Emi ha nel frattempo avviato un'ATTIVITA' DIVERSA ("
                 + str(passaggio.get("nuova"))[:160]
                 + f", da {passaggio.get('dal') or 'momento non indicato'})"
                 + ": quello NON e' una conclusione, questa attivita' "
                 "resta APERTA. Non confondere le due, non dare per "
                 "conclusa questa attivita' e non attribuire a Emi la "
                 "decisione di chiuderla.")
    riga += (". Se il messaggio di Emi riguarda questa attivita', "
             "prosegui QUELLA: non aprirne un'altra. Non inventare passi "
             "o decisioni di Emi: i passi sono quelli del motore.")
    return riga

# ---------------------------------------------------------------------
# RITORNO AL PUNTO DI PARTENZA (solo azioni chieste da Emi)
# ---------------------------------------------------------------------
# Se Emi le chiede di restare dove arriva, o se lo scopo stesso E'
# raggiungerlo, il ritorno non va aggiunto.
_RESTARE = re.compile(
    r"(?:resta|rimani|fermati|lascia)\s+(?:l[eì]|l[i']|dove\s+sei|in\s+quella\s+stanza|li\b)"
    r"|non\s+(?:tornare|torni|riporta)", re.IGNORECASE)
_RAGGIUNGERE = re.compile(
    r"raggiungimi|raggiungermi|mi\s+raggiungi|raggiungerla|vieni\s+(?:qui|da\s+me)"
    r"|unisciti|raggiungi\s+(?:emi|me)", re.IGNORECASE)
_RAGGIUNGERE_OBIETTIVO = re.compile(r"raggiunger\w*\s+(?:emi\b|me\b)|raggiungerla",
                                    re.IGNORECASE)


def _id_da_etichetta(etichetta: str) -> str:
    """Etichetta canonica ('camera da letto') -> id ('camera')."""
    cerca = str(etichetta or "").strip().lower()
    if not cerca:
        return ""
    return {str(v).lower(): k for k, v in HOUSE_ROOM_NAMES.items()}.get(cerca, "")


def _destinazione_piano(passi: list) -> str:
    """ID della stanza in cui il piano lascia Isola.

    Guarda SOLO i passi intent="muovi" con meta["luogo"]: sono gli unici
    che muovono Isola (regola FASE 5). Nessuna deduzione dal testo.
    """
    ultima = ""
    for passo in passi or []:
        if not isinstance(passo, dict):
            continue
        if str(passo.get("intent") or "").strip().lower() != "muovi":
            continue
        stanza = resolve_house_room(str(passo.get("luogo") or ""), "")
        if stanza:
            ultima = stanza
    return ultima


def prepara_ritorno(testo: str, outcome: dict, partenza: str,
                    posizione_emi: str = "", *, aggiungi: bool = True) -> str:
    """Aggiunge all'episodio il passo di ritorno al punto di partenza.

    Vale SOLO per le azioni nate da una richiesta di Emi: le iniziative
    autonome (rumori) non passano di qui. Il ritorno e' un vero passo
    intent="muovi" nello STESSO episodio, quindi la posizione si
    aggiorna con le regole normali del motore azioni.

    Non si aggiunge quando:
      - Emi chiede esplicitamente di restare dove arriva;
      - lo scopo dell'azione E' raggiungere (Emi o la destinazione);
      - la destinazione finale coincide con la posizione attuale di Emi;
      - il piano non lascia la stanza di partenza (o ci torna gia' da se').
    Se la posizione di Emi non e' disponibile, mantiene la regola precedente.
    Restituisce l'etichetta della stanza di ritorno, o "" se niente.
    """
    if not isinstance(outcome, dict) or not outcome.get("azione"):
        return ""
    id_partenza = _id_da_etichetta(partenza)
    if not id_partenza:
        return ""                       # posizione di partenza ignota
    richiesta = str(testo or "")
    if _RESTARE.search(richiesta):
        return ""
    if _RAGGIUNGERE.search(richiesta) or _RAGGIUNGERE_OBIETTIVO.search(
            str(outcome.get("obiettivo") or "")):
        return ""
    passi = outcome.get("passi")
    if not isinstance(passi, list) or not passi:
        return ""
    destinazione = _destinazione_piano(passi)
    if not destinazione:
        # In modalità progressiva la prima fase può essere locale e una
        # fase successiva può spostare Isola. Conserviamo l'intenzione di
        # rientro: al termine verrà verificata la posizione effettiva.
        return room_chat_label(id_partenza) if not aggiungi else ""
    id_emi = resolve_house_room(str(posizione_emi or ""), "")
    if id_emi and destinazione == id_emi:
        LOGGER.info(
            "ritorno non pianificato: destinazione %s coincide con la "
            "posizione attuale di Emi", room_chat_label(id_emi))
        return ""
    if destinazione == id_partenza:
        return ""                       # non si allontana, o gia' torna
    etichetta = room_chat_label(id_partenza)
    if not aggiungi:
        # In modalità progressiva il ritorno è una fase finale futura:
        # restituiamo la destinazione senza inserirla nel piano iniziale.
        LOGGER.info("ritorno rinviato a fase finale: %s", etichetta)
        return etichetta
    passo = {"testo": f"Torno in {etichetta}.", "durata": 3.0,
             "intent": "muovi", "oggetto": "", "luogo": etichetta}
    passi.append(dict(passo))
    # se c'e' un imprevisto, i suoi passi sostituiscono la coda del
    # piano: il ritorno va aggiunto anche li', altrimenti si perde
    imprevisto = outcome.get("imprevisto")
    if isinstance(imprevisto, dict) and isinstance(
            imprevisto.get("passi_dopo"), list) and imprevisto["passi_dopo"]:
        imprevisto["passi_dopo"].append(dict(passo))
    LOGGER.info("ritorno pianificato: %s", etichetta)
    return etichetta


def json_loads(testo: str) -> dict:
    import json

    return json.loads(testo)


# Stati che il motore scrive davvero nelle intuizioni.
STATI_INTUIZIONE = ("AVAILABLE", "RESTING", "ARCHIVED")

# Stessa finestra del motore originale (_schedule_next_thought).
PAUSA_PENSIERO_MS = (90_000, 180_000)

ATTESA_RIPOSO_MS = 8_000

# ---------------------------------------------------------------------
# FASE H24-1 — INIZIATIVA AUTONOMA (il "quando", non il "come")
# ---------------------------------------------------------------------
# Quanto deve stare ferma Emi prima che Isola possa pensare a qualcosa
# di proprio. Molto piu' lunga dell'attesa del riposo della chat (8 s):
# qui si aspetta che la conversazione sia davvero finita.
INIZIATIVA_RIPOSO_S = 300
# Minimo fra due richieste: evita di interpellare il pianificatore a
# ogni tick (il tick gira ogni 500 ms).
INIZIATIVA_INTERVALLO_S = 240

# H24 Fase 2, passo 3 — silenzio continuo di Emi prima di valutare la
# ripresa di un'attivita' autonoma sospesa. 60 s e' un valore INIZIALE,
# da tarare sui test di PC: deve restare maggiore del gap tipico fra due
# messaggi, altrimenti l'attivita' riattiverebbe in mezzo alla chat.
ATTESA_RIPRESA_S = 60.0

# --- SINTESI DEI DESIDERI (opzione B, provata a v1.19.0) ---
# Il modello esprime in PRIMA PERSONA cio' che Isola vuole, non cio' che
# ha capito: la nota di progresso (traccia_nota) descrive il lavoro
# cognitivo, non il desiderio. Una chiamata per traccia, poi cache.
SINTESI_FILE = "isola_desideri_sintesi.json"   # {id: {sintesi, data}}

SINTESI_TEMPERATURE = 0.2

SINTESI_MAX_TOKEN = 80

SINTESI_TENTATIVI = 3                          # max prove per traccia, a sessione

SINTESI_PROMPT = """Sei un editor fedele. Ricevi un pensiero scritto in prima persona da Isola ed estrarre UNA SOLA frase che esprima cio' che Isola DESIDERA in quel momento.
REGOLE
- Prima persona, come Isola: "Vorrei...", "Voglio...", "Mi piacerebbe..."
- Esprimi il DESIDERIO, non cio' che ha capito, non il progresso cognitivo, non una descrizione della scena.
- Massimo 30 parole. Niente virgolette, niente markdown, niente spiegazioni.
- Se nel testo non emerge un desiderio identificabile, rispondi esattamente: NESSUN DESIDERIO
Rispondi solo con la frase."""

def _leggi_jsonl(percorso: Path) -> list[dict]:
    """Lettura in sola di un JSONL del motore. Nessuna scrittura."""
    try:
        if not percorso.exists():
            return []
        out = []
        for riga in percorso.read_text(
            encoding="utf-8", errors="replace"
        ).splitlines():
            riga = riga.strip()
            if riga:
                try:
                    out.append(json_loads(riga))
                except Exception:  # noqa: BLE001
                    continue
        return out
    except OSError:
        return []

# ---------------------------------------------------------------------
# RIEPILOGO DEI RESOCONTI per il prompt (docs/VERIFICA.md)
# Il resoconto COMPLETO resta in SQLite con label "Isola" ed e' letto
# da _salva_resoconto(). Qui non deve mai entrare il testo narrativo:
# finiva nel system prompt e Isola lo riscriveva in chat come battuta.
# ---------------------------------------------------------------------
def _epoch_da_iso(valore: Any) -> Optional[float]:
    """created_at (ISO, UTC) -> secondi epoch assoluti. None se illeggibile.

    NON si confronta mai una stringa UTC con un orario locale: qui si
    converte tutto su epoch, che non dipende dal fuso. Se il motore non
    ha dichiarato il fuso (naive), si assume UTC: e' quello che scrive
    utc_now() in isola_azioni.py.
    """
    testo = str(valore or "").strip()
    if not testo:
        return None
    try:
        momento = datetime.fromisoformat(testo.replace("Z", "+00:00"))
    except ValueError:
        return None
    if momento.tzinfo is None:
        momento = momento.replace(tzinfo=timezone.utc)
    try:
        return momento.timestamp()
    except (OverflowError, OSError, ValueError):
        return None


def _epoch_da_locale(testo: Any) -> Optional[float]:
    """"%Y-%m-%d %H:%M:%S" (locale, come time.strftime) -> epoch.

    datetime.strptime restituisce un datetime NAIVE, e .timestamp() lo
    interpreta come ora LOCALE: e' esattamente il formato con cui
    _ultimo_messaggio_orologio viene scritto, quindi il confronto e'
    corretto.
    """
    try:
        return datetime.strptime(
            str(testo or "").strip(), "%Y-%m-%d %H:%M:%S").timestamp()
    except (ValueError, TypeError):
        return None


def _clip_testo(valore: Any, limite: int = 160) -> str:
    """Una riga compatta, spazi compattati. Nessuna inventione."""
    return " ".join(str(valore or "").split())[:limite].strip()


def _voce_assenza(testo: str) -> str:
    """Riga narrativa per un resoconto, oppure "" se non e' pertinente.

    Legge SOLO cio' che il resoconto contiene: obiettivo ed esito. Non
    copia i passi, gli ID o le etichette tecniche — il blocco dell'assenza
    non deve diventare un rapporto.
    Ritorna "" per le richieste di Emi e per le righe senza "Origine:"
    (sono i NON_AVVIATO, che riguardano Emi): mai mescolare.
    """
    if not testo:
        return ""
    righe = [r.strip() for r in testo.replace("\r\n", "\n").split("\n")]
    origine = next((r for r in righe if r.startswith("Origine:")), "")
    if "iniziativa autonoma" not in origine.lower():
        return ""                            # richiesta di Emi / ignoto
    obiettivo = next((r.split(":", 1)[1].strip()
                      for r in righe if r.startswith("Obiettivo:")), "")
    if not obiettivo:
        return ""                            # niente da dire, niente inventato
    esito = next((r.split(":", 1)[1].strip()
                  for r in righe if r.startswith("Esito verificato")), "")
    if "ANNULLATO" in esito.upper():
        stato = "annullata, non portata a termine"
    elif "COMPLETATO" in esito.upper():
        stato = "completata"
    else:
        stato = "registrata, esito non concluso"
    return f"«{_clip_testo(obiettivo, 160)}»: {stato}."


def _riepilogo_resoconto(testo: str) -> str:
    """ID, stato e numero di passi — mai il contenuto dei passi.

    Conserva cio' che serve alla regola anti-illusionismo (stato
    COMPLETATO / ANNULLATO / NON_AVVIATO) senza lasciare un blocco
    pronto da rileggere in chat.

    Si legge RIGA PER RIGA sul testo ORIGINALE: registro_azioni()
    normalizza gli spazi in una riga sola, e con le ancore ^...$ su
    quella riga il campo "ID episodio" avrebbe inghiottito tutto il
    resto (errore trovato in prova). Se il formato non e' riconosciuto
    restituisce "": meglio non esporre che esporre mezzo testo.
    """
    if not testo:
        return ""
    id_ep = esito = None
    n_p = n_c = None
    for riga in testo.replace("\r\n", "\n").split("\n"):
        r = riga.strip()
        if r.startswith("ID episodio:"):
            valore = r.split(":", 1)[1].strip()
            # difesa: se il testo e' arrivato normalizzato in una riga
            # sola, il campo finisce al campo successivo
            for fine in (" Origine:", " Richiesta", " Obiettivo:", " Passi "):
                if fine in valore:
                    valore = valore.split(fine, 1)[0].strip()
                    break
            id_ep = valore or id_ep
        elif r.startswith("Esito verificato dal motore:"):
            for stato in ("COMPLETATO", "ANNULLATO", "NON_AVVIATO"):
                if stato in r:
                    esito = stato
                    break
        elif r.startswith("Passi pianificati ("):
            m = re.match(r"Passi pianificati \((\d+)\)", r)
            if m:
                n_p = m.group(1)
        elif r.startswith("Passi completati ("):
            m = re.match(r"Passi completati \((\d+)\)", r)
            if m:
                n_c = m.group(1)
    if not id_ep and not esito:
        return ""
    parti: list[str] = []
    if id_ep:
        parti.append(f"id={id_ep}")
    if esito:
        parti.append(f"stato={esito}")
    if n_p or n_c:
        parti.append(
            "passi completati=" + (n_c if n_c else "0") + "/" + (n_p or "?")
        )
    return "; ".join(parti)


class Controllore:
    """Coordinazione dei motori + lettura degli archivi. Nessun widget."""

    def __init__(
        self,
        cognizione: Cognizione,
        conversazione: Conversazione,
        memoria: Memoria,
        *,
        azioni: Optional[Any] = None,
        mostra_pensiero: Optional[Callable[..., None]] = None,
        mostra_risposta: Optional[Callable[..., None]] = None,
        mostra_stato: Optional[Callable[[str], None]] = None,
        pausa_ms: tuple[int, int] = PAUSA_PENSIERO_MS,
        attesa_riposo_ms: int = ATTESA_RIPOSO_MS,
        rand: Optional[random.Random] = None,
    ) -> None:
        self.cognizione = cognizione
        self.conversazione = conversazione
        self.memoria = memoria
        # Il motore delle azioni (fase 6). Opzionale: se manca, SEZ-07
        # mostra "modulo assente" invece di esplodere (isola_azioni.py
        # e' un componente opzionale anche nello shell).
        self.azioni = azioni
        # La chat riceve il registro direttamente dalla fonte autorevole:
        # Controllore + episodio del motore + resoconti SQLite.
        self.conversazione.fonte_azioni = self.registro_azioni

        self._mostra_pensiero = mostra_pensiero or (lambda *a, **k: None)
        self._mostra_risposta = mostra_risposta or (lambda *a, **k: None)
        self._mostra_stato = mostra_stato or (lambda *a: None)

        self._pausa = pausa_ms
        self._attesa_riposo = attesa_riposo_ms / 1000.0
        self._rand = rand or random.Random()

        self._chiuso = threading.Event()
        self._in_corso = threading.Event()
        self._coda_pensieri: "queue.Queue[tuple]" = queue.Queue()

        self._ultimo_messaggio = 0.0
        # H24 Fase 2, passo 5 — FINESTRA DELL'ASSENZA.
        # _ultimo_messaggio e' monotonic (serve per ATTESA_RIPRESA_S);
        # _ultimo_messaggio_orologio e' l'OROLOGIO DI PARETE, formato
        # "%Y-%m-%d %H:%M:%S", cioe' lo stesso di ts in SQLite: e' lui
        # che va in Memoria.messaggi(da_ts=...). Non si mescolano.
        self._ultimo_messaggio_orologio = time.strftime("%Y-%m-%d %H:%M:%S")
        self._finestra_assenza: tuple[str, float] = ("", 0.0)
        self._prossimo_pensiero = 0.0
        # --- FASE H24-1: iniziativa autonoma ---
        # Il Controllore gestisce solo soglie e cadenza; la scelta è
        # generata da Isola in Conversazione e applicata dal tool interno.
        self._ultima_iniziativa = 0.0
        self._riposo_da = 0.0
        self._thread: Optional[threading.Thread] = None
        self._thread_invio: Optional[threading.Thread] = None

        # --- da dove parte il prossimo pensiero (vedi _prossimo_trigger) ---
        self._primo_pensiero = True      # primo della sessione -> CONTESTO CORPOREO
        self._ripresa_dopo_chat = False  # dopo che Emi ha finito -> CONTESTO CORPOREO

        # --- avanzamento azioni (PARTE AC sez.89): scadenza del passo ---
        self._azione_scadenza = 0.0

        # --- H24 Fase 2: sospensione immediata di un'attivita' autonoma ---
        # _sospeso si alza al ARRIVO del messaggio di Emi (vedi
        # segnala_attivita_chat) e si abbassa SOLO con il verdetto di
        # ripresa (passo 3): mai in mezzo alla conversazione.
        # _sospeso_da e' l'istante della sospensione, usato unicamente
        # per compensare _azione_scadenza alla ripresa.
        self._sospeso = False
        self._sospeso_da = 0.0
        # 2c — latch dell'ARRIVO del messaggio: scritto SENZA lock in
        # segnala_attivita_chat(), cosi' e' visibile al thread Qt anche
        # quando il thread Qt ha gia' _mx_avanzamento in mano. Azzerato
        # alla fine della conversazione e alla ripresa.
        self._messaggio_arrivato = 0.0
        # 3 — un solo verdetto di ripresa alla volta; azzerato in finally.
        self._ripresa_in_corso = False
        # Turno cognitivo silenzioso: Isola decide riprendi/abbandona.
        self._ripresa_abilitata = False
        self._ripresa_thread_id: Optional[int] = None
        self._ripresa_episode_id = ""
        self._ripresa_tool_applicata = False
        self._ripresa_ritenta = 0.0
        # Sezione critica condivisa fra il thread di invio (che alza
        # _sospeso) e il thread Qt (che legge il flag e fa begin/complete).
        # NON rientrante: va presa solo da questi due punti, e _avanza_azioni
        # non la richiama mai mentre la possiede.
        self._mx_avanzamento = threading.Lock()

        # --- SALUTO DI RICONGIUNGIMENTO ---
        # Ultima lettura di presenza AGITA (stato, stanza di Isola).
        # Il fronte scatta solo passando a CONSENTITA con la stanza di
        # ISOLA cambiata: se e' Emi a entrare, la sua stanza non cambia
        # e nessun saluto parte. None = prima lettura della sessione:
        # si inizializza senza salutare all'avvio.
        self._ricongiungimento_prev: Optional[tuple[str, str]] = None
        # Una sola voce alla volta (vedi _voce_isola).
        self._voce_in_corso = threading.Event()
        # Turni decisionali interni: il tool è abilitato soltanto nel
        # thread che ha avviato la specifica valutazione.
        self._iniziativa_in_corso = False
        self._iniziativa_abilitata = False
        self._iniziativa_thread_id: Optional[int] = None
        self._iniziativa_tool_applicata = False
        self._percezione_abilitata = False
        self._percezione_thread_id: Optional[int] = None
        self._percezione_tool_applicata = False
        self._percezione_evento: Optional[dict] = None
        self._percezione_stimolo = ""
        # Le fasi progressive vengono decise da Isola in un turno
        # conversazionale interno; il Controllore raccoglie fatti e applica.
        self.prenota_pianificatore: Optional[Callable[[], bool]] = None
        self.rilascia_pianificatore: Optional[Callable[[], None]] = None
        self._decisione_progressiva_abilitata = False
        self._decisione_progressiva_episode_id = ""
        self._decisione_progressiva_thread_id: Optional[int] = None
        self._decisione_richiesta_id = ""
        self._decisione_ritenta = 0.0
        self._decisione_fallimenti: dict[str, int] = {}
        self._decisione_sospesa = False
        # DOPPIA RISPOSTA (0.8.4): episodi per cui la chat ha GIA'
        # risposto all'avvio (ramo azione di _inoltra). L'avanzamento e
        # l'esito restano nel TAB AZIONE: nessun secondo messaggio.
        # Svuotato in _salva_resoconto (episodio terminale).
        self._risposte_chat: set[str] = set()
        # CONTESTO PER RICHIESTA (1.5.2, soluzione B): lo slot del turno
        # nasce QUI, non pigramente: due thread che chiamano
        # _slot_turno() per la prima volta nello stesso istante non
        # possono piu' creare due threading.local() distinti.
        self._turno = threading.local()

        # --- sintesi dei desideri (opzione B): cache + coda in background ---
        self._mx_sintesi = threading.Lock()
        self._sintesi: Optional[dict] = None          # {id: {sintesi, data}}
        self._sintesi_fila: list[tuple[str, str]] = []  # [(id, testo)]
        self._thread_sintesi: Optional[threading.Thread] = None
        self._tentativi: dict[str, int] = {}     # id -> prove fatte (max3)

    # ------------------------------------------------------------------
    # Stato della chat — chat_attiva e' l'unica fonte di verita'
    # ------------------------------------------------------------------
    @property
    def chat_attiva(self) -> bool:
        return self.cognizione.chat_attiva

    @property
    def decisione_interna_in_corso(self) -> bool:
        """True mentre Conversazione sta eseguendo una voce/decisione interna."""
        return self._voce_in_corso.is_set()

    @property
    def sta_scrivendo(self) -> bool:
        """True finche' la risposta di Isola e' in produzione.

        E' la condizione dell'indicatore "Isola sta scrivendo" in chat:
        mentre e' vera, il flusso dei PENSIERI resta fermo (generazione
        e animazione). Thread-safe: is_alive() non tocca la UI.
        """
        thread = self._thread_invio
        return bool(thread and thread.is_alive())

    # ------------------------------------------------------------------
    # SINTESI DEI DESIDERI — una chiamata per traccia, poi cache.
    # Tutta la logica sta qui (Controllore = coordinazione): il modulo
    # non tocca il motore, non tocca i JSONL originali e non blocca mai
    # il thread della UI.
    # ------------------------------------------------------------------
    def _percorso_sintesi(self) -> Path:
        return Path(self.memoria.uploads) / SINTESI_FILE

    def carica_sintesi(self) -> dict:
        """Cache {id -> {sintesi, data}}. Letta una volta, poi in memoria."""
        if self._sintesi is None:
            try:
                dati = json.loads(self._percorso_sintesi().read_text(encoding="utf-8"))
                self._sintesi = dati if isinstance(dati, dict) else {}
            except (OSError, ValueError):
                self._sintesi = {}
        return self._sintesi

    def sintesi_di(self, traccia_id: str) -> str:
        """La sintesi gia' calcolata, oppure '' (nessuna).

        Un record {"nessuno": True} (il modello ha dichiarato NESSUN
        DESIDERIO) NON e' una sintesi: qui ritorna '' e la traccia viene
        esclusa dal pannello con desiderio_escluso().
        """
        voce = self.carica_sintesi().get(str(traccia_id))
        if not isinstance(voce, dict):
            return ""
        return str(voce.get("sintesi") or "")

    def desiderio_escluso(self, traccia_id: str) -> bool:
        """True se il modello ha dichiarato NESSUN DESIDERIO per questa
        traccia: non la si mostra e non la si riprova (il testo non
        cambia)."""
        voce = self.carica_sintesi().get(str(traccia_id))
        return bool(isinstance(voce, dict) and voce.get("nessuno"))

    def _salva_sintesi(self) -> None:
        try:
            percorso = self._percorso_sintesi()
            percorso.parent.mkdir(parents=True, exist_ok=True)
            tmp = percorso.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(self.carica_sintesi(), ensure_ascii=False,
                                      indent=2), encoding="utf-8")
            tmp.replace(percorso)
        except OSError:
            LOGGER.exception("Cache sintesi non scritta")

    def chiedi_sintesi(self, coppie: list[tuple[str, str]]) -> None:
        """Accoda le sintesi mancanti e le calcola in background.

        Mai bloccante: e' chiamata dal tick della finestra. Un id gia'
        nella cache o gia' in fila non viene riaccodato (anche se il
        tentativo e' fallito: una sola prova per traccia, per non
        martellare il modello).
        """
        if not coppie:
            return
        cache = self.carica_sintesi()
        with self._mx_sintesi:
            in_fila = {i for i, _ in self._sintesi_fila}
            for tid, testo in coppie:
                if (not tid or not testo or tid in cache or tid in in_fila
                        or self._tentativi.get(tid, 0) >= SINTESI_TENTATIVI):
                    continue
                in_fila.add(tid)
                self._sintesi_fila.append((tid, testo))
            if not self._sintesi_fila:
                return
            if self._thread_sintesi and self._thread_sintesi.is_alive():
                return
            self._thread_sintesi = threading.Thread(
                target=self._lavora_sintesi, daemon=True, name="isola-sintesi")
            self._thread_sintesi.start()

    def _lavora_sintesi(self) -> None:
        """Worker: una richiesta alla volta, priorita' la piu' bassa.

        PRIORITA_INTERPRETE: se Emi scrive, la chat la annulla da sola.
        """
        while True:
            with self._mx_sintesi:
                if not self._sintesi_fila:
                    self._thread_sintesi = None
                    return
                tid, testo = self._sintesi_fila.pop(0)
            try:
                payload = {
                    "model": self.cognizione.llm.model,
                    "temperature": SINTESI_TEMPERATURE,
                    "max_tokens": SINTESI_MAX_TOKEN,
                    "stream": False,
                    "messages": [
                        {"role": "system", "content": SINTESI_PROMPT},
                        {"role": "user", "content": testo},
                    ],
                }
                esito = self.cognizione.llm.esegui(
                    payload, PRIORITA_INTERPRETE, stream=False)
                contenuto = str(
                    ((esito or {}).get("message") or {}).get("content") or ""
                ).strip()
                if not contenuto:
                    # nessuna risposta: si riprova, ma al massimo
                    # SINTESI_TENTATIVI volte per non martellare il modello
                    with self._mx_sintesi:
                        self._tentativi[tid] = self._tentativi.get(tid, 0) + 1
                    continue
                risposta = " ".join(contenuto.split())
                # NESSUN DESIDERIO: il modello dichiara che nel testo non
                # c'e' un desiderio identificabile. NON si salva come
                # sintesi, NON si mostra nel pannello, e non si riprova
                # (intuition_desire non cambia): si registra la decisione.
                if risposta.strip(".!? ").upper() == "NESSUN DESIDERIO":
                    with self._mx_sintesi:
                        self.carica_sintesi()[tid] = {
                            "nessuno": True,
                            "data": time.strftime("%Y-%m-%d %H:%M:%S"),
                        }
                        self._salva_sintesi()
                        self._tentativi[tid] = SINTESI_TENTATIVI
                    LOGGER.info("Desiderio %s: NESSUN DESIDERIO dichiarato",
                                tid[:12])
                    continue
                with self._mx_sintesi:
                    self.carica_sintesi()[tid] = {
                        "sintesi": risposta,
                        "data": time.strftime("%Y-%m-%d %H:%M:%S"),
                    }
                    self._salva_sintesi()
                LOGGER.info("Sintesi desiderio %s: %s", tid[:12],
                            risposta[:70])
            except Exception:      # noqa: BLE001 — il ciclo non muore
                with self._mx_sintesi:
                    self._tentativi[tid] = self._tentativi.get(tid, 0) + 1
                LOGGER.exception("Sintesi desiderio %s fallita", tid[:12])

    def segnala_attivita_chat(self, motivo: str = "chat in corso") -> None:
        self.cognizione.segnala_attivita(motivo)
        self._ultimo_messaggio = time.monotonic()
        # H24 Fase 2, passo 5: l'orologio di parete va aggiornato qui,
        # ma la FINESTRA dell'assenza si legge prima (vedi _inoltra).
        self._ultimo_messaggio_orologio = time.strftime("%Y-%m-%d %H:%M:%S")
        self._mostra_stato(f"Chat attiva — {motivo}")
        # H24 Fase 2, passo 2: il SOSPENSIONE avviene QUI, al messaggio,
        # non al riposo. Ogni messaggio successivo rinfresca solo
        # _ultimo_messaggio (il contatore del silenzio): _sospeso resta
        # gia' True e _sospeso_da NON viene azzerato, cosi' la durata
        # della sospensione conta dall'INIZIO della conversazione.
        #
        # 2c — LATCH PRIMA DI OGNI LOCK: _sospendi_se_autonomo() deve
        # attendere _mx_avanzamento, e se il thread Qt sta gia'
        # completando un passo l'attesa farebbe finire il passo DOPO
        # l'arrivo del messaggio. Il latch e' un float: scrittura
        # atomica, visibile subito, senza attendere nessuno.
        self._messaggio_arrivato = time.monotonic()
        self._sospendi_se_autonomo()

    def _sospendi_se_autonomo(self) -> None:
        """Ferma un'attivita' autonoma quando Emi torna a scrivere.

        Vale SOLO per requester == "isola" (vincolo R-P5): gli episodi
        richiesti da Emi mantengono il comportamento di sempre e non
        vengono toccati. Nessuna modifica al motore: si alza solo un
        flag, e l'episodio resta IN_CORSO con i passi dov'erano.
        """
        # Sezione critica (passo 2b): la lettura dell'episodio e la
        # scrittura del flag devono stare nella stessa sezione di
        # _avanza_azioni, altrimenti il thread Qt potrebbe iniziare o
        # completare un passo fra le due.
        with self._mx_avanzamento:
            if self._sospeso:
                return                  # gia' sospeso: nessun cambi
            azioni = getattr(self, "azioni", None)
            if azioni is None:
                return
            try:
                episodio = getattr(azioni, "episode", None)
            except Exception:  # noqa: BLE001 — meglio non sospendere che indovinare
                return
            if not isinstance(episodio, dict):
                return
            if str(episodio.get("requester") or "emi") != "isola":
                return                  # R-P5: richieste di Emi, intatte
            # Si sospende ogni stato NON terminale: se l'episodio esce da
            # un'attesa (imprevisto, decisione) e torna IN_CORSO mentre Emi
            # sta ancora scrivendo, il hold deve gia' essere al posto giusto.
            # Gli episodi terminali non hanno nulla da fermare.
            if str(episodio.get("status") or "") in ("COMPLETATO", "ANNULLATO"):
                return
            self._sospeso = True
            self._sospeso_da = time.monotonic()
        LOGGER.info("attivita' autonoma sospesa (%s)",
                    str(episodio.get("id") or "?")[:12])

    def emi_attivo(self) -> bool:
        """True se Emi è (ancora) in conversazione — PUNTO UNICO.

        chat_attiva (un messaggio è passato dal gate da <= ATTESA_RIPOSO)
        OPPURE silenzio < ATTESA_RIPRESA_S dall'ultimo messaggio.

        60 s è il riferimento della Fase 2 e NON il timer di 8 s: con un
        messaggio ogni 10 s la conversazione resta aperta per tutto il
        blocco, invece di aprirsi e richiudersi a ogni pausa.

        Chi la usa: il Controllore, per iniziative autonome e
        rivalutazioni dopo una pausa. Nessun secondo calcolo altrove:
        la soglia sta qui, una volta sola.

        Le percezioni sonore non usano questa soglia: vedi docs/VERIFICA.md
        (Passo 4) — il loro
        stimolo va riconvalidato, non temporizzato, per non ritardare il
        ricongiungimento.
        """
        if self.cognizione.chat_attiva:
            return True
        return (time.monotonic() - self._ultimo_messaggio) < ATTESA_RIPRESA_S

    def segnala_riposo_chat(self) -> None:
        if not self.cognizione.chat_attiva:
            return
        self.cognizione.segnala_riposo()
        # il pensiero che seguira' riparte dal corpo, come nel motore
        # originale ("RIPRESA DOPO ATTIVITA")
        self._ripresa_dopo_chat = True
        self._mostra_stato("A riposo — il flusso di pensiero riprende")

    # ------------------------------------------------------------------
    # LETTURA DEGLI ARCHIVI (sola lettura, nessuna scrittura)
    # ------------------------------------------------------------------
    def pensieri(self, limite: int = 40) -> list[dict]:
        """Ultimi pensieri da isola_thoughts.jsonl, dal piu' recente."""
        try:
            records = _leggi_jsonl(Path(self.cognizione.thoughts_file))
        except Exception:  # noqa: BLE001
            return []
        return records[-limite:][::-1] if limite else records[::-1]

    def ultima_modalita(self) -> str:
        """La modalita' (flash | normale | profondo) dell'ultimo pensiero.

        NON e' nel tuple di generate_thought_via_lm_studio: sta solo
        nel record JSONL, quindi si legge dal file.
        """
        records = self.pensieri(limite=1)
        return str(records[0].get("modalita") or "") if records else ""

    def intuizioni(self) -> list[dict]:
        """Tutte le intuizioni con il loro STATO REALE."""
        try:
            return _leggi_jsonl(Path(self.cognizione.intuitions_file))
        except Exception:  # noqa: BLE001
            return []

    def stato_interiore(self) -> list[str]:
        """Le tracce aperte che il motore scrive in isola_stato_interiore.txt.

        Formato: "[CATEGORIA] testo" — una riga per traccia.
        """
        try:
            percorso = Path(self.cognizione.interior_state_file)
            if not percorso.exists():
                return []
            return [
                riga.strip()
                for riga in percorso.read_text(
                    encoding="utf-8", errors="replace"
                ).splitlines()
                if riga.strip()
            ]
        except OSError:
            return []

    def desideri(self) -> list[dict]:
        """Desideri e impulsi: tracce con categoria DESIDERIO.

        Le lette da isola_stato_interiore.txt sono gia' pronte; qui si
        integrano con le tracce archiviate di categoria DESIDERIO, che
        sono la fonte completa.
        """
        fuori = []
        for record in self.intuizioni():
            if record.get("status") == "ARCHIVED":
                continue
            categoria = str(record.get("category") or "")
            libero = str(record.get("category_free") or "")
            if categoria == "DESIDERIO" or libero.upper() == "DESIDERIO":
                fuori.append(record)
        return fuori

    def statistiche_memoria(self) -> dict:
        """Conteggi per il pannello MEMORIA. Nessun contenuto."""
        try:
            rapporto = self.memoria.rapporto()
            messaggi = rapporto.get("messaggi", {})
        except Exception:  # noqa: BLE001
            messaggi = {}
        pensieri = len(_leggi_jsonl(Path(self.cognizione.thoughts_file)))
        intuizioni = self.intuizioni()
        per_stato = {s: 0 for s in STATI_INTUIZIONE}
        for record in intuizioni:
            stato = str(record.get("status") or "AVAILABLE")
            per_stato[stato] = per_stato.get(stato, 0) + 1
        return {
            "messaggi": int(messaggi.get("totale", 0)),
            "pensieri": pensieri,
            "intuizioni": len(intuizioni),
            "per_stato": per_stato,
            "desideri": len(self.desideri()),
            "tracce_aperte": len(self.stato_interiore()),
        }

    # ------------------------------------------------------------------
    # Ciclo
    # ------------------------------------------------------------------
    def _richiedi_decisione_progressiva(self) -> None:
        """Chiede a Isola di rivalutare la fase nel proprio turno cognitivo.

        Il Controllore raccoglie fatti e coordina il worker; non formula
        l'esito. La scelta arriva tramite il tool decidi_prossima_fase,
        che applica una transizione già validata dal motore.
        """
        episodio = getattr(self.azioni, "episode", None) if self.azioni else None
        if (
            not isinstance(episodio, dict)
            or not episodio.get("staged")
            or episodio.get("status") != "IN_ATTESA_DI_DECISIONE"
        ):
            return
        episode_id = str(episodio.get("id") or "")
        if (
            not episode_id
            or self._decisione_richiesta_id == episode_id
            or self._decisione_sospesa
            or time.monotonic() < self._decisione_ritenta
            or self.sta_scrivendo
            or self.cognizione.chat_attiva
            or self._iniziativa_in_corso
            or self._voce_in_corso.is_set()
        ):
            return

        # Snapshot fattuale: il worker non interpreta questi dati.
        snapshot = dict(episodio)
        try:
            from isola_posizioni import leggi_presenza
            posizione = leggi_presenza(
                getattr(self.cognizione, "uploads_dir", None)
            ).isola or ""
        except Exception:  # noqa: BLE001
            posizione = ""
        completati = [
            str(p.get("display") or "")
            for p in (snapshot.get("completed_steps") or [])
            if isinstance(p, dict) and str(p.get("display") or "").strip()
        ]
        conversazione = ""
        try:
            righe = list(self.conversazione.storia() or [])[-12:]
            conversazione = "\n".join(
                ("Emi: " if m.get("role") == "user" else "Isola: ")
                + str(m.get("content") or "")
                for m in righe if isinstance(m, dict)
            )
        except Exception:  # noqa: BLE001
            LOGGER.debug("Cronologia non disponibile per fase progressiva",
                         exc_info=True)
        memoria_azioni = ""
        try:
            records = self.memoria.messaggi(
                origine="azione", limite=5, recenti=True
            )
            memoria_azioni = "\n".join(
                str(item.get("testo") or "")
                for item in records if isinstance(item, dict)
            )
        except Exception:  # noqa: BLE001
            LOGGER.debug("Memoria azioni non disponibile", exc_info=True)

        contesto = (
            "DECISIONE SU UN'ATTIVITÀ PROGRESSIVA GIÀ ACCETTATA. "
            "Non è una nuova richiesta di Emi. Devi decidere TU, Isola, "
            "come proseguire usando decidi_prossima_fase.\n"
            + "OBIETTIVO COMPLESSIVO: "
            + str(snapshot.get("goal") or "")[:300]
            + "\nRICHIESTA ORIGINALE: "
            + str(snapshot.get("richiesta") or "")[:600]
            + "\nPOSIZIONE ATTUALE DI ISOLA: "
            + (posizione or "non disponibile")
            + "\nPASSI GIÀ COMPLETATI (fatti della simulazione):\n- "
            + ("\n- ".join(completati[-30:]) if completati else "nessuno registrato")
            + "\nCHIARIMENTO SUCCESSIVO DI EMI: "
            + str(snapshot.get("decision_note") or "nessuno")
            + "\nCONVERSAZIONE RECENTE:\n"
            + (conversazione[-1600:] or "non disponibile")
            + "\nMEMORIA DELLE AZIONI:\n"
            + (memoria_azioni[-1200:] or "non disponibile")
            + "\nScegli una sola opzione: continua con una fase di 1-3 passi "
              "necessari all'obiettivo; chiarimento se manca un'informazione "
              "indispensabile; completato solo se l'obiettivo è davvero "
              "raggiunto nei fatti registrati. Non inventare passi, oggetti, "
              "destinazioni o verifiche. La richiesta e l'obiettivo originali "
              "sono il confine del compito. Dopo il tool, racconta l'esito "
              "solo se il turno è rivolto a Emi."
        )
        parla = self._parla_in_chat(snapshot)
        self._decisione_richiesta_id = episode_id
        self._voce_in_corso.set()

        def valuta() -> None:
            esito = None
            try:
                self._decisione_progressiva_abilitata = True
                self._decisione_progressiva_episode_id = episode_id
                self._decisione_progressiva_thread_id = threading.get_ident()
                esito = self.conversazione.rispondi(
                    "",
                    origine="decisione_progressiva",
                    contesto_decisione=contesto,
                    solo_isola=True,
                    salva_risposta=False,
                    strumenti_consentiti=["decidi_prossima_fase"],
                )
                corrente = getattr(self.azioni, "episode", None)
                applicata = (
                    isinstance(corrente, dict)
                    and corrente.get("id") == episode_id
                    and corrente.get("status") != "IN_ATTESA_DI_DECISIONE"
                )
                if applicata:
                    self._decisione_fallimenti.pop(episode_id, None)
                    self._decisione_sospesa = False
                    self._decisione_ritenta = 0.0
                    if parla and esito and esito.get("eseguito"):
                        risposta = str(esito.get("risposta") or "").strip()
                        if risposta:
                            self._mostra_risposta(risposta)
                else:
                    tentativi = self._decisione_fallimenti.get(episode_id, 0) + 1
                    self._decisione_fallimenti[episode_id] = tentativi
                    LOGGER.warning(
                        "Isola non ha applicato una decisione progressiva "
                        "(%s/3): %s", tentativi,
                        (esito or {}).get("motivo", "nessuna transizione"),
                    )
                    if tentativi >= 3:
                        self._decisione_sospesa = True
                        self._mostra_stato(
                            "Attività progressiva in sospeso: la decisione "
                            "non è riuscita dopo tre tentativi."
                        )
                    else:
                        self._decisione_ritenta = (
                            time.monotonic() + 10.0 * tentativi
                        )
            except Exception:  # noqa: BLE001
                LOGGER.exception("Decisione progressiva di Isola fallita")
                self._decisione_ritenta = time.monotonic() + 10.0
            finally:
                self._decisione_progressiva_abilitata = False
                self._decisione_progressiva_episode_id = ""
                self._decisione_progressiva_thread_id = None
                self._decisione_richiesta_id = ""
                self._voce_in_corso.clear()

        threading.Thread(
            target=valuta, daemon=True, name="isola-decisione-progressiva"
        ).start()

    def _avanza_azioni(self) -> None:
        """Fa avanzare l'episodio di azione (PARTE AC, sez.89).

        Pilota begin_current_step() / complete_current_step() con le
        DURATE REALI del motore (duration / time_scale). NESSUN thread
        nuovo: gira nel tick, in main thread.

        - episodio non in corso          -> niente
        - passo non iniziato             -> begin + scadenza reale
        - scadenza raggiunta             -> complete (che aggiorna la
          stanza e, se il piano e' finito, chiama da solo
          _complete_episode)
        - eventi in cronologia           -> passo concluso, attesa di Emi,
          azione conclusa (l'avvio lo mostra gia' _applica_esito)
        """
        azioni = getattr(self, "azioni", None)
        if azioni is None:
            return
        try:
            vista = azioni.current_view()
        except Exception:  # noqa: BLE001
            LOGGER.exception("current_view fallito")
            return
        if vista.get("status") == "IN_ATTESA_DI_DECISIONE":
            # L'episodio progressivo attende la decisione di Isola,
            # richiesta fuori da qui dal tick. Nessun passo fisico avanza.
            return
        # H24 Fase 2, passo 2 — SOSPENSIONE. Il motore NON viene toccato:
        # plan e current_index restano dov'erano, quindi alla ripresa non
        # si perde nulla e non si ripete nessun passo.
        #
        # SEZIONE CRITICA (passo 2b): il controllo del flag E l'esecuzione
        # del passo stanno qui dentro, condivise con
        # segnala_attivita_chat(). Senza, il thread di invio poteva alzare
        # _sospeso fra "if self._sospeso" e begin/complete: un passo
        # avrebbe cominciato o finito DOCHE il messaggio di Emi era
        # gia' arrivato. Ora segnala_attivita_chat() attende la fine del
        # passo in corso, e da quando torna nessun passo parte piu'.
        evento = None
        with self._mx_avanzamento:
            # Lettura dell'episodio PRIMA di tutto: serve per capire se
            # e' un'attivita' autonoma (R-P5) e resta consistente perche'
            # il solo thread Qt lo muta.
            letto = getattr(azioni, "episode", None)
            autonomo = (
                isinstance(letto, dict)
                and str(letto.get("requester") or "emi") == "isola"
                and str(letto.get("status") or "")
                not in ("COMPLETATO", "ANNULLATO")
            )
            if not autonomo and not self.cognizione.chat_attiva:
                # Nessuna attivita' autonoma da fermare e conversazione
                # finita: il latch non deve restare appeso per ore, o il
                # prossimo episodio partirebbe gia' sospeso a distanza.
                self._messaggio_arrivato = 0.0
            # 2c — CONTROLLO A FILO: se il messaggio e' ARRIVATO mentre
            # stavamo dentro questa sezione, non si comincia e non si
            # completa. E' il latch, non _sospeso: _sospeso puo' non
            # essere ancora scritto perche' l'invio attende il lock.
            if autonomo and self._messaggio_arrivato and not self._sospeso:
                self._sospeso = True
                self._sospeso_da = self._messaggio_arrivato
                LOGGER.info("attivita' autonoma sospesa al messaggio (latch)")
                return
            if self._sospeso:
                return
            if self._sospeso_da:
                # Prima ripresa dopo una sospensione: il tempo passato a
                # conversare non deve essere sottratto al passo in corso,
                # altrimenti complete_current_step() scatterebbe subito.
                # (Fallback: _libera_sospensione() compensa gia' in
                # fretta; questo ramo copre i percorsi che non passano
                # di li, come una ripresa impostata a mano.)
                scarto = time.monotonic() - self._sospeso_da
                if self._azione_scadenza:
                    self._azione_scadenza += scarto
                LOGGER.info("ripresa dopo %.0f s di sospensione", scarto)
                self._sospeso_da = 0.0
            if vista.get("status") != "IN_CORSO":
                return
            episodio = letto or {}
            indice = int(episodio.get("current_index", 0))
            piano = episodio.get("plan") or []
            if not (0 <= indice < len(piano)):
                return
            passo = piano[indice]

            if not episodio.get("step_started"):
                # 2c — ultimo controllo, a filo con la chiamata
                if autonomo and self._messaggio_arrivato:
                    return
                try:
                    evento = azioni.begin_current_step()
                except Exception:  # noqa: BLE001
                    LOGGER.exception("begin_current_step fallito")
                    return
                if not evento.ok:
                    return                  # es. attesa di Emi: non avanza
                durata = float(passo.get("duration", 0.0))
                self._azione_scadenza = (
                    time.monotonic()
                    + max(0.0, float(azioni.real_seconds_for(durata)))
                )
                return

            if time.monotonic() < self._azione_scadenza:
                return                      # il passo sta ancora durando
            # 2c — ultimo controllo, a filo con la chiamata
            if autonomo and self._messaggio_arrivato:
                return
            try:
                evento = azioni.complete_current_step()
            except Exception:  # noqa: BLE001
                LOGGER.exception("complete_current_step fallito")
                return
        # --- fine sezione critica: la gestione degli eventi resta fuori,
        #     cosi' il lock non copre _salva_resoconto (SQLite + proiezione)
        #     ne' la generazione della voce.
        if evento is None or not evento.ok:
            return
        # eventi significativi nella cronologia di Isola. La chat e'
        # riservata agli episodi chiesti da Emi: le attivita' di Isola
        # (requester="isola") restano silenti e finiscono nel log.
        parla = self._parla_in_chat(episodio)
        # DOPPIA RISPOSTA (0.8.4): la chat ha gia' risposto all'avvio di
        # QUESTO episodio -> avanzamento e completamento restano nel TAB
        # AZIONE. WAITING_EMI resta invece parlando: e' una DOMANDA, non
        # un secondo eco della stessa richiesta.
        if (
            parla
            and evento.event_type in ("EPISODE_COMPLETED", "STEP_COMPLETED")
            and str((episodio or {}).get("id") or "") in self._risposte()
        ):
            parla = False
            LOGGER.info(
                "eco %s non inviato in chat (risposta gia' data all'avvio)",
                evento.event_type,
            )
        if evento.event_type == "EPISODE_COMPLETED":
            if parla:
                self._voce_isola(
                    "L'attività richiesta da Emi è stata completata e il motore "
                    "lo conferma. Esito registrato: " + str(evento.display)
                    + ". Comunica il risultato con parole tue, senza aggiungere "
                      "dettagli non verificati."
                )
            else:
                LOGGER.info("episodio di Isola completato (silente): %s",
                            evento.display)
            # FASE 7: il resoconto FEDELE dell'episodio entra in SQLite.
            # Deriva solo dai dati reali (richiesta, obiettivo, passi
            # previsti/completati, esito): non lo inventa Gemma. UNA
            # scrittura per episodio — questo ramo scatta una volta
            # sola, perche' poi lo stato non e' piu' IN_CORSO e il tick
            # esce prima (nessuna duplicazione).
            self._salva_resoconto(episodio)
        elif evento.event_type == "WAITING_EMI":
            if parla:
                self._voce_isola(
                    "L'attività è in attesa di un'informazione o di un intervento "
                    "di Emi. Dettaglio necessario: " + str(evento.display)
                    + ". Formula tu una sola domanda naturale e breve per "
                      "chiedere ciò che serve."
                )
            else:
                LOGGER.info("episodio di Isola in attesa (silente): %s",
                            evento.display)
        elif evento.event_type == "STEP_COMPLETED":
            if parla:
                self._voce_isola(
                    "Hai appena completato questo singolo passaggio: "
                    + str(evento.display)
                    + ". Aggiorna Emi con una breve frase spontanea nella tua "
                      "voce. Non dire che l'intera attività è conclusa."
                )
            else:
                LOGGER.info("passo di Isola completato (silente): %s",
                            evento.display)
        elif evento.event_type == "PHASE_COMPLETED":
            LOGGER.info("Fase progressiva completata: %s", evento.display)
            self._richiedi_decisione_progressiva()

    # ------------------------------------------------------------------
    # FASE H24 — silenzio in chat per le attivita' di Isola
    # ------------------------------------------------------------------
    def registra_decisione_afk(self, decisione: str, attivita: str,
                               frase: str, avviata: bool = False,
                               motivo: str = "") -> None:
        """Memoria breve della decisione AFK (0.9.0), origine propria.

        Conserva: decisione (condivisa | tempo libero), attivita' scelta,
        frase formulata da Gemma, data e ora (ts). NON e' una battuta di
        chat e NON e' un resoconto di azione: resta fuori da storia() e
        da rigenera_proiezione(). Un'attività non avviata NON viene
        registrata come eseguita: il resoconto lo scrive solo il motore.
        """
        etichetta = ("attivita' condivisa" if str(decisione) == "condivisa"
                     else "tempo libero")
        ts = time.strftime("%Y-%m-%d %H:%M:%S")
        # STATO coerente con il motore, mai anticipato: "si" SOLO dopo
        # event.ok. Se l'avvio e' stato rifiutato lo si DICE.
        if avviata:
            stato, riga_avvio = "attività avviata", "si"
        elif motivo:
            stato, riga_avvio = ("attività non partita",
                                 f"non partita ({str(motivo)[:60]})")
        else:
            stato, riga_avvio = "nessuna attività", "nessuna attivita"
        testo = (f"Decisione AFK: {etichetta}\n"
                 f"Attivita': {str(attivita or 'nessuna').strip()}\n"
                 f"Isola: {str(frase or '').strip()}\n"
                 f"Avvio: {riga_avvio}")
        try:
            self.memoria.aggiungi(ts=ts, label="Isola", testo=testo,
                                  origine=ORIGINE_AFK, riga=None)
        except Exception:  # noqa: BLE001 — la memoria non blocca H24
            LOGGER.exception("Decisione AFK non salvata")
        # Stato corrente per il TAB AZIONI: ogni decisione SOSTITUISCE
        # la precedente (nessun accumulo).
        self.afk = {
            "decisione": str(decisione or "tempo_libero"),
            "attivita": str(attivita or ""),
            "frase": str(frase or ""),
            "stato": stato,
            "quando": ts,
        }

    def _avvia_turno_iniziativa(self) -> bool:
        """Avvia un turno interno: Isola decide se desidera un'attività."""
        if (
            self._iniziativa_in_corso or self._voce_in_corso.is_set()
            or self.sta_scrivendo or self.cognizione.chat_attiva
            or self.emi_attivo()
            or self._in_corso.is_set() or self._chiuso.is_set()
        ):
            return False
        episodio = getattr(self.azioni, "episode", None) if self.azioni else None
        if isinstance(episodio, dict) and str(episodio.get("status") or "") not in (
            "COMPLETATO", "ANNULLATO"
        ):
            return False
        prenota = getattr(self, "prenota_pianificatore", None)
        prenotato = False
        if callable(prenota):
            try:
                prenotato = bool(prenota())
            except Exception:  # noqa: BLE001
                LOGGER.exception("Prenotazione turno iniziativa fallita")
                return False
            if not prenotato:
                return False
        self._voce_in_corso.set()
        self._iniziativa_in_corso = True

        ora = datetime.now().strftime("%Y-%m-%d %H:%M")
        ora_locale = datetime.now().hour
        fascia = (
            "notte" if ora_locale < 6 else
            "mattina" if ora_locale < 12 else
            "pomeriggio" if ora_locale < 18 else
            "sera"
        )
        posizione = ""
        try:
            posizione = leggi_presenza(
                getattr(self.cognizione, "uploads_dir", None)
            ).isola or ""
        except Exception:  # noqa: BLE001
            pass
        conversazione = ""
        try:
            conversazione = "\n".join(
                ("Emi: " if m.get("role") == "user" else "Isola: ")
                + str(m.get("content") or "")
                for m in list(self.conversazione.storia() or [])[-8:]
                if isinstance(m, dict)
            )
        except Exception:  # noqa: BLE001
            LOGGER.debug("Cronologia non disponibile per iniziativa", exc_info=True)
        condivisa = ""
        try:
            residuo = leggi_attivita_condivisa(
                getattr(self.cognizione, "uploads_dir", None)
            )
            if isinstance(residuo, dict) and residuo:
                condivisa = (
                    "ATTIVITÀ CONDIVISA ANCORA APERTA:\n"
                    + str(residuo.get("obiettivo") or "")[:240]
                    + "\nPassi già registrati: "
                    + "; ".join(str(x) for x in (residuo.get("passi_fatti") or [])[-5:])
                )
        except Exception:  # noqa: BLE001
            LOGGER.debug("Attività condivisa non leggibile", exc_info=True)
        spunto = ""
        try:
            fonte = getattr(self.cognizione, "contesto_iniziativa_autonoma", None)
            if callable(fonte):
                spunto = str(fonte() or "").strip()
        except Exception:  # noqa: BLE001
            LOGGER.debug("Contesto cognitivo non disponibile", exc_info=True)

        contesto = (
            "È un momento di autonomia nella tua giornata. Emi non ti sta "
            "chiedendo nulla e non devi inventare una richiesta da parte sua. "
            "Decidi TU se desideri iniziare una piccola attività oppure se "
            "preferisci non fare nulla e continuare a pensare/riposare. "
            "Considera la fascia oraria, il tuo stato, la posizione e la "
            "conversazione recente. Segui il tuo ritmo quotidiano orientativo: "
            "risveglio tra le 7 e le 10 con colazione e igiene; spuntino verso "
            "le 11; pranzo verso le 13; tempo libero nel pomeriggio; cena tra "
            "le 18 e le 18:30; riposo notturno indicativamente tra le 22 e l'1. "
            "Non forzare una routine se il contesto suggerisce altro.\n"
            "Distingui due casi: se dalle battute emerge un'attività che tu ed "
            "Emi stavate facendo insieme e il residuo condiviso è ancora aperto, "
            "scegli 'condivisa' e valuta di continuare proprio quella, senza "
            "sostituirla con un'attività estranea e senza darla per conclusa. "
            "Se stavate semplicemente conversando, scegli 'tempo_libero' e "
            "segui liberamente interessi, memorie e desideri. Anche non fare "
            "nulla è una scelta valida.\n"
            "Se agisci, scegli un'attività semplice, concreta e compatibile "
            "con la casa e con ciò che sai davvero. Non inventare oggetti, "
            "stanze o azioni già compiute. La frase che registri deve essere "
            "un periodo naturale completo, in prima persona e con la tua voce; "
            "se non agisci, spiega brevemente perché preferisci riposare.\n"
            f"ORA LOCALE: {ora} ({fascia}).\n"
            f"POSIZIONE DI ISOLA: {posizione or 'non disponibile'}.\n"
            + (condivisa + "\n" if condivisa else "")
            + "CONTESTO COGNITIVO:\n" + (spunto[:1200] or "non disponibile")
            + "\nCONVERSAZIONE RECENTE:\n"
            + (conversazione[-1400:] or "nessuna battuta recente")
            + "\nSe scegli di agire, usa decidi_iniziativa_autonoma. "
              "Se non desideri un'attività, usa lo stesso strumento con "
              "azione=false. Non parlare in chat: questo è un turno interno."
        )
        # La preparazione del contesto può aver richiesto tempo: ricontrolla
        # Emi prima di aprire il turno interno.
        if self.sta_scrivendo or self.cognizione.chat_attiva or self.emi_attivo():
            rilascia = getattr(self, "rilascia_pianificatore", None)
            if prenotato and callable(rilascia):
                rilascia()
            self._iniziativa_in_corso = False
            self._voce_in_corso.clear()
            return False

        def valuta() -> None:
            self._iniziativa_abilitata = True
            self._iniziativa_thread_id = threading.get_ident()
            self._iniziativa_tool_applicata = False
            try:
                esito = self.conversazione.rispondi(
                    "", origine="decisione_afk", solo_isola=True,
                    contesto_decisione=contesto, salva_risposta=False,
                    strumenti_consentiti=["decidi_iniziativa_autonoma"],
                )
                if not esito.get("eseguito"):
                    LOGGER.info("Iniziativa autonoma senza decisione: %s",
                                esito.get("motivo") or "nessun tool utilizzato")
            except Exception:  # noqa: BLE001
                LOGGER.exception("Turno cognitivo dell'iniziativa fallito")
            finally:
                self._iniziativa_abilitata = False
                self._iniziativa_thread_id = None
                self._iniziativa_tool_applicata = False
                self._iniziativa_in_corso = False
                self._voce_in_corso.clear()
                rilascia = getattr(self, "rilascia_pianificatore", None)
                if prenotato and callable(rilascia):
                    try:
                        rilascia()
                    except Exception:  # noqa: BLE001
                        LOGGER.exception("Rilascio iniziativa fallito")

        threading.Thread(
            target=valuta, daemon=True, name="isola-iniziativa-autonoma"
        ).start()
        return True

    def decidi_iniziativa_autonoma(
        self,
        azione: bool = False,
        decisione: str = "tempo_libero",
        attivita: str = "",
        frase: str = "",
    ) -> str:
        """Applica la scelta di Isola sull'iniziativa, senza decidere al suo posto."""
        if (
            not self._iniziativa_abilitata
            or self._iniziativa_thread_id != threading.get_ident()
            or self._iniziativa_tool_applicata
        ):
            return json.dumps({"applicata": False,
                               "motivo": "Tool disponibile solo nel turno interno di iniziativa."},
                              ensure_ascii=False)
        if (
            self.sta_scrivendo or self.cognizione.chat_attiva
            or self.emi_attivo() or self.azioni is None
        ):
            return json.dumps({"applicata": False,
                               "motivo": "Iniziativa non applicabile mentre Emi è attivo o il motore manca."},
                              ensure_ascii=False)
        episodio = getattr(self.azioni, "episode", None)
        if isinstance(episodio, dict) and str(episodio.get("status") or "") not in (
            "COMPLETATO", "ANNULLATO"
        ):
            return json.dumps({"applicata": False,
                               "motivo": "Esiste già un'attività in corso."},
                              ensure_ascii=False)
        scelta = str(decisione or "").strip().lower()
        if scelta not in {"condivisa", "tempo_libero"} or not isinstance(azione, bool):
            return json.dumps({"applicata": False,
                               "motivo": "Decisione o valore azione non valido."},
                              ensure_ascii=False)
        attivita = str(attivita or "").strip()[:240]
        frase = str(frase or "").strip()[:300]
        if azione and not attivita:
            return json.dumps({"applicata": False,
                               "motivo": "Un'attività scelta deve avere un obiettivo."},
                              ensure_ascii=False)
        self._iniziativa_tool_applicata = True
        evento = None
        if azione:
            evento = self.azioni.start_afk(
                attivita, descrizione=frase or attivita,
                condivisa=(scelta == "condivisa"),
            )
        avviata = bool(evento is not None and evento.ok)
        motivo = (
            "" if avviata else
            str(getattr(evento, "reason", "") or "")
            if evento is not None else ""
        )
        self.registra_decisione_afk(
            scelta, attivita if avviata else "",
            frase if avviata else (frase or "Ho scelto di non iniziare un'attività."),
            avviata=avviata, motivo=motivo,
        )
        return json.dumps({
            "applicata": True,
            "esito": "avviata" if avviata else "nessuna_attivita",
            "attivita": attivita if avviata else "",
            "nota": "Il motore ha avviato l'attività." if avviata
                    else "Nessuna attività avviata; la decisione è stata registrata.",
        }, ensure_ascii=False)

    def richiedi_reazione_percezione(self, stimolo: str, evento: dict) -> bool:
        """Consegna uno stimolo sensoriale a Isola; non decide la reazione."""
        if (
            not stimolo or not isinstance(evento, dict)
            or not self.azioni or self.sta_scrivendo
            or self.cognizione.chat_attiva
            or self._in_corso.is_set()
            or self._voce_in_corso.is_set() or self._chiuso.is_set()
        ):
            return False
        episodio = getattr(self.azioni, "episode", None)
        if isinstance(episodio, dict) and str(episodio.get("status") or "") not in (
            "COMPLETATO", "ANNULLATO"
        ):
            return False
        prenota = getattr(self, "prenota_pianificatore", None)
        prenotato = False
        if callable(prenota):
            try:
                prenotato = bool(prenota())
            except Exception:  # noqa: BLE001
                LOGGER.exception("Prenotazione reazione sensoriale fallita")
                return False
            if not prenotato:
                return False
        if self.sta_scrivendo or self.cognizione.chat_attiva:
            rilascia = getattr(self, "rilascia_pianificatore", None)
            if prenotato and callable(rilascia):
                rilascia()
            return False
        self._voce_in_corso.set()
        self._percezione_evento = dict(evento)
        self._percezione_stimolo = str(stimolo)
        contesto = (
            "HAI PERCEPITO UNO STIMOLO UDITIVO NELLA CASA. Questa è una "
            "percezione, non una richiesta di Emi. Ricevi soltanto il suono "
            "e la sua provenienza acustica; non conosci l'identità di chi "
            "lo ha prodotto e non devi dedurre o dichiarare dove si trovi "
            "Emi. Decidi TU se ignorarlo o avvicinarti per capire meglio. "
            "Se non vuoi reagire, usa decidi_reazione_percezione con azione=false. "
            "Se vuoi indagare, pianifica un movimento concreto verso la "
            "provenienza indicata, senza inventare altri obiettivi. Il tool "
            "verifica che il rumore sia ancora presente e che il movimento "
            "sia diretto alla stanza da cui proviene. Non parlare in chat.\n"
            + str(stimolo)[:300]
        )

        def valuta() -> None:
            self._percezione_abilitata = True
            self._percezione_thread_id = threading.get_ident()
            self._percezione_tool_applicata = False
            try:
                esito = self.conversazione.rispondi(
                    "", origine="percezione_ambientale", solo_isola=True,
                    contesto_decisione=contesto, salva_risposta=False,
                    strumenti_consentiti=["decidi_reazione_percezione"],
                )
                if not esito.get("eseguito"):
                    LOGGER.info("Reazione alla percezione non valutata: %s",
                                esito.get("motivo") or "nessun tool utilizzato")
            except Exception:  # noqa: BLE001
                LOGGER.exception("Turno cognitivo della percezione fallito")
            finally:
                self._percezione_abilitata = False
                self._percezione_thread_id = None
                self._percezione_tool_applicata = False
                self._percezione_evento = None
                self._percezione_stimolo = ""
                self._voce_in_corso.clear()
                rilascia = getattr(self, "rilascia_pianificatore", None)
                if prenotato and callable(rilascia):
                    try:
                        rilascia()
                    except Exception:  # noqa: BLE001
                        LOGGER.exception("Rilascio reazione sensoriale fallito")

        threading.Thread(
            target=valuta, daemon=True, name="isola-reazione-percezione"
        ).start()
        return True

    def decidi_reazione_percezione(
        self,
        azione: bool = False,
        obiettivo: str = "",
        passi: Optional[list] = None,
        frase: str = "",
    ) -> str:
        """Applica la reazione scelta da Isola a uno stimolo uditivo verificato."""
        if (
            not self._percezione_abilitata
            or self._percezione_thread_id != threading.get_ident()
            or self._percezione_tool_applicata
        ):
            return json.dumps({"applicata": False,
                               "motivo": "Tool disponibile solo nel turno interno di percezione."},
                              ensure_ascii=False)
        evento = self._percezione_evento
        if not isinstance(evento, dict):
            return json.dumps({"applicata": False, "motivo": "Stimolo non disponibile."},
                              ensure_ascii=False)
        from isola_posizioni import (
            percezione_sonora, consuma_evento_ambientale,
            ultimo_evento_ambientale,
        )
        evento_attuale = ultimo_evento_ambientale()
        if (
            not isinstance(evento_attuale, dict)
            or str(evento_attuale.get("id") or "") != str(evento.get("id") or "")
        ):
            return json.dumps({"applicata": False,
                               "motivo": "È arrivato uno stimolo più recente."},
                              ensure_ascii=False)
        stimolo_corrente = percezione_sonora(
            getattr(self.cognizione, "uploads_dir", None), evento=evento
        )
        if not stimolo_corrente:
            consuma_evento_ambientale(evento)
            return json.dumps({"applicata": False,
                               "motivo": "Lo stimolo non è più presente."},
                              ensure_ascii=False)
        if not isinstance(azione, bool):
            return json.dumps({"applicata": False,
                               "motivo": "Il valore azione deve essere booleano."},
                              ensure_ascii=False)
        if not azione:
            self._percezione_tool_applicata = True
            consuma_evento_ambientale(evento)
            return json.dumps({"applicata": True, "esito": "ignorato",
                               "nota": "Isola ha scelto di non reagire."},
                              ensure_ascii=False)
        if self.sta_scrivendo or self.cognizione.chat_attiva:
            return json.dumps({"applicata": False,
                               "motivo": "Emi è tornato attivo: reazione annullata."},
                              ensure_ascii=False)
        piano = validate_plan({
            "azione": True, "obiettivo": obiettivo,
            "passi": passi if isinstance(passi, list) else [],
            "frase": frase,
        }, min_steps=1, max_steps=8)
        if not piano or not piano.get("azione"):
            return json.dumps({"applicata": False,
                               "motivo": "Piano di movimento non valido."},
                              ensure_ascii=False)
        destinazione = str(evento.get("arrivo") or evento.get("stanza") or "").strip()
        movimenti = [
            p for p in (piano.get("passi") or [])
            if str(p.get("intent") or "").strip().lower() == "muovi"
        ]
        if not destinazione or not any(
            str(p.get("luogo") or "").strip().casefold() == destinazione.casefold()
            for p in movimenti
        ):
            return json.dumps({"applicata": False,
                               "motivo": "Il piano deve includere un movimento verso la provenienza del rumore."},
                              ensure_ascii=False)
        episodio = getattr(self.azioni, "episode", None)
        if isinstance(episodio, dict) and str(episodio.get("status") or "") not in (
            "COMPLETATO", "ANNULLATO"
        ):
            return json.dumps({"applicata": False,
                               "motivo": "Un'altra attività è già in corso."},
                              ensure_ascii=False)
        evento_azione = self.azioni.start_generated(
            piano, requester="isola", richiesta=""
        )
        if not evento_azione.ok:
            return json.dumps({"applicata": False,
                               "motivo": str(evento_azione.display or evento_azione.reason)},
                              ensure_ascii=False)
        self._percezione_tool_applicata = True
        consuma_evento_ambientale(evento)
        return json.dumps({
            "applicata": True, "esito": "movimento_avviato",
            "obiettivo": str(piano.get("obiettivo") or obiettivo),
            "nota": "Il motore ha accettato il movimento verso il rumore.",
        }, ensure_ascii=False)

    def _risposte(self) -> set:
        """Episodi per cui la chat ha GIA' risposto all'avvio (lazy).

        Accesso difensivo: le sottoclassi di test costruiscono il
        Controllore senza passare da __init__, quindi il campo puo'
        mancare. Lo si crea al primo uso, senza mai farlo fallire.
        """
        valore = self.__dict__.get("_risposte_chat")
        if valore is None:
            valore = set()
            self.__dict__["_risposte_chat"] = valore
        return valore

    @staticmethod
    def _parla_in_chat(episodio: Any) -> bool:
        """True se gli eventi di QUESTO episodio possono parlare a Emi.

        L'origine e' il campo `requester` dell'episodio, non il testo del
        messaggio: le attivita' con requester="isola" (iniziativa autonoma
        H24 e reazioni ai rumori) restano completamente silenziose nella
        chat, ne' all'avvio, ne' ai singoli passi, ne' alla conclusione o
        all'annullamento. L'avanzamento resta visibile nel TAB AZIONE, che
        legge il motore, e il resoconto fedele finisce comunque in SQLite.
        Gli episodi con requester="emi" (richieste di Emi) e quelli senza
        campo (casi precedenti) mantengono il comportamento di sempre.
        """
        try:
            return str((episodio or {}).get("requester") or "emi") == "emi"
        except Exception:  # noqa: BLE001 — mai zittire Emi per un dubbio
            return True

    # -----------------------------------------------------------------
    # ATTIVITA' CONDIVISA (0.8.0) — sola lettura + chiusura per rimozione
    # -----------------------------------------------------------------
    def _attivita_condivisa(self) -> dict:
        """Residuo dell'attivita' condivisa aperta, oppure {}.

        Nessuna scrittura, nessuna interpretazione: un file mancante o
        corrotto torna {} e il comportamento resta identico a prima.
        """
        try:
            uploads = getattr(getattr(self, "cognizione", None),
                              "uploads_dir", None)
            return leggi_attivita_condivisa(uploads)
        except Exception:  # noqa: BLE001 — il residuo e' opzionale
            LOGGER.exception("Lettura attivita' condivisa fallita")
            return {}

    def _chiudi_attivita_condivisa(self, motivo: str = "") -> bool:
        """Rimuove la chiave: l'unica via di chiusura (docs/VERIFICA.md)."""
        try:
            uploads = getattr(getattr(self, "cognizione", None),
                              "uploads_dir", None)
            return chiudi_attivita_condivisa(uploads, motivo)
        except Exception:  # noqa: BLE001
            LOGGER.exception("Chiusura attivita' condivisa fallita")
            return False

    def _segna_passaggio_attivita(self, nuova: str) -> bool:
        """Caso (2): Emi ha proposto un'attivita' DIVERSA (0.8.1).

        Conserva il contesto precedente e segna il passaggio: NON e' una
        chiusura, l'attivita' condivisa resta aperta finche' Emi non la
        dichiara conclusa.
        """
        try:
            uploads = getattr(getattr(self, "cognizione", None),
                              "uploads_dir", None)
            return segna_passaggio_attivita(uploads, nuova)
        except Exception:  # noqa: BLE001
            LOGGER.exception("Passaggio attivita' condivisa non registrato")
            return False

    def registro_azioni(self) -> str:
        """Vista breve e verificabile delle azioni per il prompt chat.

        Lo stato corrente arriva dall'episodio del motore; gli episodi
        terminali arrivano dai resoconti salvati in SQLite. Nessun testo
        generato dal modello viene promosso a prova di esecuzione.
        """
        righe: list[str] = []
        episodio = getattr(self.azioni, "episode", None) if self.azioni else None
        if isinstance(episodio, dict):
            stato = str(episodio.get("status") or "SCONOSCIUTO")
            richiesta = str(episodio.get("richiesta") or "").strip()
            obiettivo = str(episodio.get("goal") or "").strip()
            piano = list(episodio.get("plan") or [])
            storico = list(episodio.get("completed_steps") or [])
            indice = max(0, min(int(episodio.get("current_index", 0)), len(piano)))
            completati = len(storico) + indice
            totale_noto = len(storico) + len(piano)
            if stato in (
                "IN_CORSO", "IN_ATTESA_DI_EMI", "IN_ATTESA_DI_DECISIONE"
            ):
                riga = f"EPISODIO ATTUALE: {stato}; id={episodio.get('id', '')}"
                if richiesta:
                    riga += f"; richiesta={richiesta}"
                if obiettivo:
                    riga += f"; obiettivo={obiettivo}"
                riga += f"; passi completati={completati}; passi pianificati finora={totale_noto}"
                righe.append(riga)
            elif stato in ("COMPLETATO", "ANNULLATO"):
                riga = f"ULTIMO EPISODIO: {stato}; id={episodio.get('id', '')}"
                if richiesta:
                    riga += f"; richiesta={richiesta}"
                if obiettivo:
                    riga += f"; obiettivo={obiettivo}"
                riga += f"; passi completati={completati}; passi pianificati finora={totale_noto}"
                righe.append(riga)

        try:
            archivio = self.memoria.messaggi(
                origine="azione", limite=5, recenti=True)
        except Exception:  # noqa: BLE001
            LOGGER.exception("Registro azioni SQLite non leggibile")
            archivio = []
        for record in archivio:
            # Il testo ORIGINALE, riga per riga: la normalizzazione in
            # una riga sola serve solo a capire se c'e' qualcosa.
            grezzo = str(record.get("testo") or "")
            if not grezzo.strip():
                continue
            # RIEPILOGO SINTETICO, mai il testo narrativo: ID, stato e
            # passi bastano alla regola qui sotto, mentre il resoconto
            # completo (con i display dei passi) finiva riletto in chat
            # come una battuta di Isola (docs/VERIFICA.md).
            riepilogo = _riepilogo_resoconto(grezzo)
            if riepilogo:
                righe.append(f"RESOCONTO ARCHIVIATO: {riepilogo}")
        # 0.8.0 — l'attivita' condivisa aperta NON e' un episodio: non ha
        # piu' un episodio in RAM ma non e' conclusa. Va detta al
        # Pianificatore, altrimenti Emi al ritorno non ritrova il filo.
        riga_condivisa = riga_attivita_condivisa(self._attivita_condivisa())
        if riga_condivisa:
            righe.append(riga_condivisa)
        if not righe:
            return ("Nessun episodio di azione registrato. Non affermare di "
                    "aver eseguito azioni fisiche non documentate.")
        return "\n".join(righe)[:5000]

    def _salva_azione_non_avviata(self, richiesta: str,
                                   motivo: str = "") -> None:
        """Registra che il motore NON ha avviato l'azione richiesta."""
        try:
            testo = (
                f"Richiesta di Emi: {str(richiesta or '').strip()}\n"
                "Esito verificato dal motore: NON_AVVIATO. "
                "Nessun episodio e nessun passo sono stati eseguiti."
            )
            if motivo:
                testo += f" Motivo: {str(motivo).strip()}"
            self.memoria.aggiungi(
                ts=time.strftime("%Y-%m-%d %H:%M:%S"),
                label="Isola", testo=testo, origine="azione", riga=None,
            )
        except Exception:  # noqa: BLE001
            LOGGER.exception("Esito azione non avviata non salvato")

    def _salva_resoconto(self, episodio: dict) -> None:
        """Resoconto verificabile dell'episodio -> SQLite.

        Vengono archiviati soltanto episodi terminali realmente gestiti
        dal motore. COMPLETATO e ANNULLATO restano distinti; i passi
        completati non vengono confusi con quelli soltanto pianificati.
        """
        if not isinstance(episodio, dict):
            return
        # DOPPIA RISPOSTA (0.8.4): episodio terminale -> la memoria di
        # "gia' risposto" si svuota qui, in un solo punto.
        self._risposte().discard(str((episodio or {}).get("id") or ""))
        if episodio.get("_resoconto_salvato"):
            return
        stato = str(episodio.get("status") or "")
        if stato not in ("COMPLETATO", "ANNULLATO"):
            return
        try:
            piano_corrente = list(episodio.get("plan") or [])
            storico = list(episodio.get("completed_steps") or [])
            indice_corrente = max(0, min(
                int(episodio.get("current_index", 0)), len(piano_corrente)))
            piano = storico + piano_corrente
            completati = len(storico) + indice_corrente
            # Passo 5, correzione B — autonoma SOLO requester=="isola".
            # Prima era requester != "emi": qualsiasi altro valore veniva
            # etichettato "iniziativa autonoma di Isola" ed entrava nel
            # contesto dell'assenza. Ora i tre casi sono distinti.
            richiedente = str(episodio.get("requester") or "").strip().lower()
            autonomo = richiedente == "isola"
            richiesta = str(episodio.get("richiesta") or "").strip()
            if not richiesta and richiedente == "emi":
                for r in reversed(self.memoria.messaggi()):
                    if str(r.get("ruolo") or "") == "emi":
                        richiesta = str(r.get("testo") or "")
                        break

            righe = [f"ID episodio: {episodio.get('id') or 'non disponibile'}"]
            # Tre etichette, non due: un requester sconosciuto (o assente)
            # NON diventa un'iniziativa autonoma di Isola.
            if autonomo:
                righe.append("Origine: iniziativa autonoma di Isola")
            elif richiedente == "emi":
                righe.append("Origine: richiesta di Emi")
            else:
                righe.append("Origine: richiedente non specificato")
            if richiesta:
                righe.append(f"Richiesta di Emi: {richiesta}")
            obiettivo = str(episodio.get("goal") or "").strip()
            if obiettivo:
                righe.append(f"Obiettivo: {obiettivo}")

            if piano:
                previsti = "; ".join(
                    f"{i + 1}) {(p.get('meta') or {}).get('intent') or 'altro'}"
                    + (f" -> {(p.get('meta') or {}).get('luogo')}"
                       if (p.get('meta') or {}).get('luogo') else "")
                    for i, p in enumerate(piano))
                righe.append(f"Passi pianificati ({len(piano)}): {previsti}")

            fatti = [
                str(p.get("display") or "").strip()
                for p in piano[:completati]
                if str(p.get("display") or "").strip()
            ]
            if fatti:
                righe.append(f"Passi completati ({len(fatti)}): " + "; ".join(fatti))

            non_fatti = [
                str(p.get("display") or "").strip()
                for p in piano[completati:]
                if str(p.get("display") or "").strip()
            ]
            if stato == "ANNULLATO" and non_fatti:
                righe.append(
                    f"Passi non eseguiti ({len(non_fatti)}): " + "; ".join(non_fatti))

            esito = str(episodio.get("final_display") or "").strip()
            if stato == "COMPLETATO":
                righe.append(f"Esito verificato dal motore: COMPLETATO"
                             + (f" — {esito}" if esito else ""))
            else:
                righe.append(f"Esito verificato dal motore: ANNULLATO"
                             + (f" — {esito}" if esito else ""))

            testo = "\n".join(righe)
            salvato = self.memoria.aggiungi(
                ts=time.strftime("%Y-%m-%d %H:%M:%S"),
                label="Isola", testo=testo, origine="azione", riga=None,
            )
            # La chiamata e' idempotente per la vita dell'episodio:
            # anche se SQLite segnala un duplicato, non si ritenta a ogni tick.
            episodio["_resoconto_salvato"] = True
            if salvato and getattr(self.conversazione, "proiezione_attiva", False):
                self.memoria.rigenera_proiezione()
            LOGGER.info("resoconto episodio %s salvato: %s",
                        str(episodio.get("id") or "")[:12], stato)
        except Exception:  # noqa: BLE001 — mai bloccare il ciclo azioni
            LOGGER.exception("Resoconto azione non salvato")

    # ------------------------------------------------------------------
    # H24 FASE 2, PASSO 3 — RIPRESA / ABBANDONO DI UN'ATTIVITA' SOSPESA
    # ------------------------------------------------------------------
    def _libera_sospensione(self, *, verifica_messaggio: bool = False) -> None:
        """Riavvia l'avanzamento: compensa il tempo sospeso e riapre.

        Chiamato dal thread "isola-ripresa" (e in via di fallback da
        _avanza_azioni). Prende _mx_avanzamento per non interferire con
        il thread Qt mentre compensa la scadenza. L'ordine e' fisso:
        compensa -> azzera il latch -> abbassa _sospeso, cosi' il thread
        Qt non puo' rientrare nella ramo del latch fra le due.

        verifica_messaggio=True (percorso "riprendi"): il CONTROLLO FINALE
        dei 60 s sta DENTRO il lock, insieme alla liberazione. Prima
        stava fuori: fra i 60 s rilevati e l'acquisizione del lock poteva
        arrivare un messaggio di Emi, e si azzerava comunque il latch,
        riattivando l'attivita' a meta' conversazione. Ora si rilegge
        dentro: segnala_attivita_chat() aggiorna _ultimo_messaggio e
        chat_attiva PRIMA di prendere _mx_avanzamento, quindi qui si
        vedono. Se il messaggio e' arrivato: si esce SENZA toccare nulla
        (resta sospeso, latch intatto) e si rivaluta al prossimo riposo.
        """
        with self._mx_avanzamento:
            if verifica_messaggio and (
                    self.cognizione.chat_attiva
                    or time.monotonic() - self._ultimo_messaggio
                    < ATTESA_RIPRESA_S):
                # CONTROLLO FINALE ATOMICO con la liberazione.
                LOGGER.info("ripresa rimandata: e' arrivato un messaggio "
                            "di Emi durante la valutazione")
                return                      # nessun campo toccato
            if self._sospeso_da:
                scarto = time.monotonic() - self._sospeso_da
                if self._azione_scadenza:
                    self._azione_scadenza += scarto
                LOGGER.info("ripresa dopo %.0f s di sospensione", scarto)
                self._sospeso_da = 0.0
            self._messaggio_arrivato = 0.0
            self._sospeso = False

    def _valuta_ripresa_autonoma(self) -> None:
        """Gestisce i gate temporali; la scelta appartiene a Isola."""
        if (not self._sospeso or self._ripresa_in_corso
                or self._voce_in_corso.is_set()):
            return
        if self.sta_scrivendo or self.cognizione.chat_attiva:
            return
        adesso = time.monotonic()
        if adesso - self._ultimo_messaggio < ATTESA_RIPRESA_S:
            return
        if adesso < self._ripresa_ritenta:
            return
        azioni = getattr(self, "azioni", None)
        if azioni is None:
            return
        episodio = getattr(azioni, "episode", None)
        if not isinstance(episodio, dict):
            self._libera_sospensione()
            return
        if str(episodio.get("requester") or "emi") != "isola":
            self._libera_sospensione()
            return
        if str(episodio.get("status") or "") in ("COMPLETATO", "ANNULLATO"):
            self._libera_sospensione()
            return
        if not callable(getattr(self, "prenota_pianificatore", None)):
            # Il worker condiviso non è disponibile: non lasciare il corpo
            # sospeso indefinitamente. In assenza di una decisione valida
            # si conserva il comportamento prudente precedente: riprendere.
            LOGGER.info("ripresa senza worker cognitivo: ripresa tecnica")
            self._libera_sospensione(verifica_messaggio=True)
            return
        self._ripresa_in_corso = True
        self._ripresa_ritenta = adesso + 10.0
        threading.Thread(
            target=self._esegui_turno_ripresa, args=(dict(episodio),),
            daemon=True, name="isola-ripresa",
        ).start()

    def _contesto_ripresa(self, episodio: dict) -> str:
        """Raccoglie fatti dell'episodio e della conversazione, senza interpretarli."""
        piano = list(episodio.get("plan") or [])
        storico = list(episodio.get("completed_steps") or [])
        try:
            indice = max(0, min(int(episodio.get("current_index", 0)), len(piano)))
        except (TypeError, ValueError):
            indice = 0

        def descrizioni(voci: list) -> list[str]:
            out = []
            for voce in voci:
                if isinstance(voce, dict):
                    testo = str(voce.get("display") or voce.get("text") or "").strip()
                else:
                    testo = str(voce or "").strip()
                if testo:
                    out.append(testo[:220])
            return out

        fatti = descrizioni(storico + piano[:indice])
        residui = descrizioni(piano[indice:])
        cronologia = []
        ultimo_emi = ""
        try:
            messaggi = list(self.conversazione.storia() or [])
            for messaggio in messaggi:
                if not isinstance(messaggio, dict):
                    continue
                ruolo = str(messaggio.get("role") or "")
                testo = str(messaggio.get("content") or "").strip()
                if not testo:
                    continue
                if ruolo == "user":
                    ultimo_emi = testo
                cronologia.append(
                    ("Emi: " if ruolo == "user" else "Isola: ") + testo
                )
        except Exception:  # noqa: BLE001 — la cronologia è solo contesto
            LOGGER.debug("Cronologia non disponibile per la ripresa", exc_info=True)

        condivisa = ""
        try:
            residuo = leggi_attivita_condivisa(
                getattr(self.cognizione, "uploads_dir", None)
            )
            if isinstance(residuo, dict) and residuo:
                condivisa = (
                    "ATTIVITÀ CONDIVISA ANCORA APERTA: "
                    + str(residuo.get("obiettivo") or "")[:240]
                    + "\nPassi registrati: "
                    + "; ".join(str(x)[:140] for x in
                                (residuo.get("passi_fatti") or [])[-5:])
                )
        except Exception:  # noqa: BLE001
            LOGGER.debug("Residuo condiviso non disponibile", exc_info=True)

        posizione = ""
        try:
            presenza = leggi_presenza(getattr(self.cognizione, "uploads_dir", None))
            posizione = str(getattr(presenza, "isola", "") or "")
        except Exception:  # noqa: BLE001
            pass

        attesa = episodio.get("waiting") or {}
        if not isinstance(attesa, dict):
            attesa = {}
        sospensione = max(0, int(time.monotonic() - self._sospeso_da)) if self._sospeso_da else 0
        return (
            "Devi decidere se riprendere oppure abbandonare una tua attività "
            "autonoma che era già in corso prima che Emi tornasse a scrivere. "
            "Il corpo è fermo: durante la sospensione non è stato eseguito "
            "nessun passo. Questa è una decisione silenziosa, non una risposta "
            "da inviare in chat.\n\n"
            f"OBIETTIVO ORIGINARIO: {str(episodio.get('goal') or episodio.get('obiettivo') or 'non disponibile')[:400]}\n"
            f"POSIZIONE ATTUALE DI ISOLA: {posizione or 'non disponibile'}\n"
            f"PASSI COMPLETATI ({len(fatti)}): " + ("; ".join(fatti) or "nessuno registrato") + "\n"
            f"PASSI RESIDUI ({len(residui)}): " + ("; ".join(residui) or "nessuno") + "\n"
            f"STATO DI ATTESA REGISTRATO: {str(attesa.get('display') or attesa.get('type') or 'nessuno')[:240]}\n"
            f"DURATA DELLA SOSPENSIONE: circa {sospensione} secondi\n"
            + (condivisa + "\n" if condivisa else "")
            + (f"ULTIMO MESSAGGIO DI EMI: {ultimo_emi[:700]}\n" if ultimo_emi else "")
            + "CONVERSAZIONE RECENTE:\n"
            + ("\n".join(cronologia[-8:])[-1800:] or "nessuna battuta disponibile")
            + "\n\nValuta se l'attività conserva senso e coerenza dopo ciò che Emi "
              "ha detto. Se sì, scegli riprendi. Se non è più pertinente o sarebbe "
              "sbagliato proseguirla, scegli abbandona. Non inventare eventi, "
              "progressi o intenzioni di Emi. Usa una sola volta il tool "
              "decidi_ripresa_attivita. Non scrivere una risposta conversazionale."
        )

    def _esegui_turno_ripresa(self, episodio: dict) -> None:
        """Avvia il turno cognitivo silenzioso e libera sempre i gate."""
        prenotato = False
        voce_acquisita = False
        try:
            prenota = getattr(self, "prenota_pianificatore", None)
            if callable(prenota):
                prenotato = bool(prenota())
            if not prenotato:
                LOGGER.info("Ripresa rinviata: worker cognitivo occupato")
                return
            if self._voce_in_corso.is_set():
                return
            self._voce_in_corso.set()
            voce_acquisita = True
            if (self.sta_scrivendo or self.cognizione.chat_attiva
                    or time.monotonic() - self._ultimo_messaggio < ATTESA_RIPRESA_S):
                return

            self._ripresa_episode_id = str(episodio.get("id") or "")
            self._ripresa_abilitata = True
            self._ripresa_thread_id = threading.get_ident()
            self._ripresa_tool_applicata = False
            contesto = self._contesto_ripresa(episodio)
            esito = self.conversazione.rispondi(
                "", origine="decisione_ripresa", solo_isola=True,
                contesto_decisione=contesto, salva_risposta=False,
                strumenti_consentiti=["decidi_ripresa_attivita"],
            )
            if not esito.get("eseguito"):
                LOGGER.info("Turno di ripresa senza esito: %s",
                            esito.get("motivo") or "nessuna risposta")
            if not self._ripresa_tool_applicata:
                # Errore, tool non chiamato o risposta non interpretabile:
                # non bloccare per sempre un'attività già valida.
                self._libera_sospensione(verifica_messaggio=True)
        except Exception:  # noqa: BLE001
            LOGGER.exception("Turno cognitivo di ripresa fallito")
            self._libera_sospensione(verifica_messaggio=True)
        finally:
            self._ripresa_abilitata = False
            self._ripresa_thread_id = None
            self._ripresa_episode_id = ""
            self._ripresa_tool_applicata = False
            if voce_acquisita:
                self._voce_in_corso.clear()
            if prenotato:
                rilascia = getattr(self, "rilascia_pianificatore", None)
                if callable(rilascia):
                    try:
                        rilascia()
                    except Exception:  # noqa: BLE001
                        LOGGER.exception("Rilascio worker ripresa fallito")
            self._ripresa_in_corso = False

    def decidi_ripresa_attivita(self, esito: str = "riprendi",
                                motivo: str = "") -> str:
        """Applica la scelta di Isola all'attività autonoma sospesa."""
        if (
            not self._ripresa_abilitata
            or self._ripresa_thread_id != threading.get_ident()
            or self._ripresa_tool_applicata
        ):
            return json.dumps({
                "applicata": False,
                "motivo": "Tool disponibile soltanto nel turno interno di ripresa.",
            }, ensure_ascii=False)
        scelta = str(esito or "").strip().lower()
        if scelta not in {"riprendi", "abbandona"}:
            return json.dumps({
                "applicata": False,
                "motivo": "Scelta non valida: usa riprendi oppure abbandona.",
            }, ensure_ascii=False)
        if (self.sta_scrivendo or self.cognizione.chat_attiva
                or time.monotonic() - self._ultimo_messaggio < ATTESA_RIPRESA_S):
            return json.dumps({
                "applicata": False,
                "motivo": "Emi è tornato attivo: l'attività resta sospesa.",
            }, ensure_ascii=False)
        episodio = getattr(self.azioni, "episode", None) if self.azioni else None
        if (
            not isinstance(episodio, dict)
            or str(episodio.get("id") or "") != self._ripresa_episode_id
            or str(episodio.get("requester") or "") != "isola"
            or str(episodio.get("status") or "") in ("COMPLETATO", "ANNULLATO")
        ):
            return json.dumps({
                "applicata": False,
                "motivo": "L'attività non è più quella sospesa da valutare.",
            }, ensure_ascii=False)
        self._ripresa_tool_applicata = True
        risultato = self._applica_esito_ripresa(
            {"esito": scelta, "motivo": str(motivo or "").strip()[:240]},
            dict(episodio),
        )
        return json.dumps(risultato, ensure_ascii=False)

    def _applica_esito_ripresa(self, esito: Any, episodio: dict) -> dict:
        """Applica la scelta di Isola; non contiene logica decisionale."""
        scelta = str((esito or {}).get("esito") or "").strip().lower()
        motivo = str((esito or {}).get("motivo") or "").strip()
        attuale = getattr(self.azioni, "episode", None) if self.azioni else None
        if (
            not isinstance(attuale, dict)
            or str(attuale.get("id") or "") != str(episodio.get("id") or "")
        ):
            return {"applicata": False, "motivo": "L'episodio è cambiato."}
        if scelta == "abbandona":
            evento = self.azioni.cancel(
                ("Attività autonoma abbandonata da Isola: " + motivo)[:240]
            )
            if not evento.ok:
                return {"applicata": False,
                        "motivo": str(evento.display or evento.reason or "Annullamento rifiutato.")}
            self._libera_sospensione()
            LOGGER.info("Attività autonoma abbandonata da Isola: %s",
                        motivo or "nessun motivo indicato")
            return {"applicata": True, "esito": "abbandonata",
                    "nota": "Il corpo ha chiuso l'attività come annullata."}
        if scelta == "riprendi":
            self._libera_sospensione(verifica_messaggio=True)
            if self._sospeso:
                return {"applicata": True, "esito": "rinviata",
                        "nota": "È arrivato un nuovo messaggio: l'attività resta sospesa."}
            return {"applicata": True, "esito": "ripresa",
                    "nota": "Il corpo ha riattivato l'attività dal passo residuo."}
        return {"applicata": False, "motivo": "Scelta non riconosciuta."}

    # ------------------------------------------------------------------
    # SALUTO DI RICONGIUNGIMENTO — Isola entra nella stanza di Emi
    # ------------------------------------------------------------------
    def _saluta_ricongiungimento(self) -> None:
        """Fronte di arrivo: Isola e'entrata dove si trova Emi.

        CHIAMA: tick(), subito dopo _avanza_azioni().
        NON simula nulla: il grilletto e' la lettura del file che
        _aggiorna_stanza() scrive davvero in complete_current_step(),
        quindi la posizione cambia SOLO a movimento compiuto.
        Il testo lo scrive Gemma via _voce_isola -> Conversazione (DNA):
        qui passa un solo contesto fattuale, il Pianificatore non c'e'.
        Se la voce e' gia' in corso o Emi sta scrivendo, il fronte NON
        viene consumato: si riprova al tick successivo.
        """
        try:
            esito = leggi_presenza(
                getattr(self.cognizione, "uploads_dir", None))
        except Exception:  # noqa: BLE001 — lettura fallita: nessun saluto
            return
        if esito is None:
            return
        chiave = (str(esito.stato or ""),
                  str(esito.isola or "").strip().lower())
        precedente = self._ricongiungimento_prev
        self._ricongiungimento_prev = chiave

        if precedente is None:
            return                      # prima lettura: si inizializza
        if chiave[0] != CONSENTITA:
            return                      # ancora separati o ignoti
        if precedente[0] == CONSENTITA:
            return                      # gia' insieme: nessun fronte
        if chiave[1] == precedente[1]:
            # la stanza di ISOLA non e' cambiata: e' Emi entrato da lei.
            # Lei non si e' mossa, quindi non "ritrova" nessuno.
            return
        # --- ORIGINE DEL MOVIMENTO (0.9.2): due casi, un solo saluto ---
        # (a) lo spostamento e' la risposta a una richiesta ESPRESSA di
        #     Emi (episodio con requester="emi" o con `richiesta`): la
        #     chat ha GIA' risposto in _inoltra -> nessun secondo saluto
        #     automatico per lo STESSO movimento;
        # (b) spostamento autonomo (rumore, iniziativa: requester="isola",
        #     richiesta vuota) -> saluto spontaneo come prima.
        # Il fronte e' gia' stato consumato sopra: qui si sceglie solo se
        # parlare. NON si disattiva nulla globalmente.
        episodio = (getattr(self.azioni, "episode", None)
                    if self.azioni else None)
        if isinstance(episodio, dict):
            origine = str(episodio.get("requester") or "").strip().lower()
            richiesta = str(episodio.get("richiesta") or "").strip()
            if origine == "emi" or richiesta:
                LOGGER.info(
                    "ricongiungimento: spostamento richiesto da Emi -> "
                    "nessun saluto automatico (risposta gia' data)")
                return
        # --- fronte positivo: nessuna interruzione, nessuna perdita ---
        if (self.sta_scrivendo
                or self.cognizione.chat_attiva
                or self._voce_in_corso.is_set()):
            self._ricongiungimento_prev = precedente   # si riprova dopo
            return
        LOGGER.info("ricongiungimento: Isola in %s con Emi", esito.isola)
        self._voce_isola(
            "Sei appena entrata nella stanza dove si trova Emi, dopo aver "
            "seguito un rumore. E' un incontro spontaneo: non c'e' una "
            "domanda da cui rispondere. Salutalo brevemente e con le tue "
            "parole, una o due frasi. Non dire di aver compiuto altro e "
            "non inventare dettagli."
        )

    def tick(self) -> bool:
        if self._chiuso.is_set():
            return False
        # Le decisioni progressive vengono applicate dal tool dedicato
        # durante il turno cognitivo interno di Isola.
        # --- AZIONI: avanzano SEMPRE, anche mentre Isola scrive ---
        try:
            self._avanza_azioni()
        except Exception:  # noqa: BLE001
            LOGGER.exception("Avanzamento azioni fallito")
        # Se una voce precedente era ancora in corso quando la fase è
        # terminata, il prossimo tick riprova qui senza perdere la decisione.
        try:
            self._richiedi_decisione_progressiva()
        except Exception:  # noqa: BLE001
            LOGGER.exception("Richiesta decisione progressiva fallita")
        # --- SALUTO DI RICONGIUNGIMENTO: subito dopo l'avanzamento, cosi'
        # il fronte e' letto DOPO che complete_current_step() ha scritto
        # la posizione, e PRIMA del ritorno per "Isola sta scrivendo"
        # (altrimenti il fronte andrebbe perso). Non tocca H24.
        try:
            self._saluta_ricongiungimento()
        except Exception:  # noqa: BLE001 — mai fermare il tick
            LOGGER.exception("Saluto di ricongiungimento fallito")
        # --- ISOLA STA SCRIVENDO: niente pensieri.
        # Prima dei controlli di riposo, perche' chat_attiva si spegne
        # dopo 8 s anche se la risposta e' ancora in corso.
        if self.sta_scrivendo:
            return False
        # FASE 4c: la pubblicazione AUTOMATICA dei desideri in chat e'
        # stata rimossa. I desideri restano nella vita cognitiva di
        # Isola (categoria DESIDERIO, pannello SEZ-11, intuizioni,
        # archivi): nessun percorso li pubblica piu' da solo.
        if self.cognizione.chat_attiva:
            if time.monotonic() - self._ultimo_messaggio >= self._attesa_riposo:
                self.segnala_riposo_chat()
            return False
        # H24 Fase 2, passo 3 — RIPRESA. Si entra qui solo con
        # chat_attiva False (cioe' almeno ATTESA_RIPOSO dall'ultimo
        # messaggio): la soglia vera e' ATTESA_RIPRESA_S, dentro.
        try:
            self._valuta_ripresa_autonoma()
        except Exception:  # noqa: BLE001 — mai fermare il tick
            LOGGER.exception("Valutazione di ripresa fallita")
        if self._in_corso.is_set():
            return False
        # --- PENSIERO AUTONOMO ---
        # Stesso cancello del cervello (is_locked_by_webui, 19 call
        # site): Emi non e' attivo solo se la chat e' ferma oltre la
        # soglia OPPURE la finestra non e' in primo piano. Finche' e'
        # bloccato, il pensiero non parte nemmeno qui.
        if self.cognizione.is_locked_by_webui():
            return False
        # FASE H24-1 — qui Isola e' davvero a riposo (Emi non scrive, nessun
        # pensiero in corso, finestra libera): e' il momento giusto per
        # chiederle se ha voglia di fare qualcosa di proprio. Si auto-limita
        # con le due soglie, quindi non interpellera' il pianificatore a
        # ogni tick.
        self._iniziativa_autonoma()
        if time.monotonic() < self._prossimo_pensiero:
            return False
        self._in_corso.set()
        self._thread = threading.Thread(
            target=self._genera, daemon=True, name="isola-pensiero"
        )
        self._thread.start()
        return True

    # ------------------------------------------------------------------
    # FASE H24-1 — INIZIATIVA AUTONOMA: solo il "quando"
    # ------------------------------------------------------------------
    def _iniziativa_autonoma(self) -> bool:
        """Gestisce soltanto soglie e cadenza; Isola decide nel turno interno."""
        if self.azioni is None or self.conversazione is None:
            return False
        adesso = time.monotonic()
        riposa_da = adesso - max(self._ultimo_messaggio, self._riposo_da)
        if riposa_da < INIZIATIVA_RIPOSO_S:
            return False
        if adesso - self._ultima_iniziativa < INIZIATIVA_INTERVALLO_S:
            return False
        # si segna il tentativo anche se poi non parte: senza questo, un
        # CicloPonte impegnato provocherebbe una richiesta ogni 500 ms
        self._ultima_iniziativa = adesso
        try:
            return bool(self._avvia_turno_iniziativa())
        except Exception:  # noqa: BLE001 — mai fermare il ciclo dei pensieri
            LOGGER.debug("iniziativa autonoma non richiesta", exc_info=True)
            return False

    def _annulla(self) -> bool:
        return self.cognizione.chat_attiva

    def _prossimo_trigger(self) -> str:
        """Da dove parte il prossimo pensiero.

        Il motore aggiunge il CONTESTO CORPOREO solo per "AVVIO SISTEMA"
        e "RIPRESA DOPO ATTIVITA" (isola_cognitive_engine, riga1741):
        con un trigger sempre uguale ("FLUSSO INTERIORE") il primo
        pensiero della sessione non riceveva MAI il corpo.
        """
        if self._primo_pensiero:
            self._primo_pensiero = False
            return "AVVIO SISTEMA"
        if self._ripresa_dopo_chat:
            self._ripresa_dopo_chat = False
            return "RIPRESA DOPO ATTIVITA"
        return "FLUSSO INTERIORE"

    def _genera(self) -> None:
        try:
            esito = self.cognizione.generate_thought_via_lm_studio(
                trigger_source=self._prossimo_trigger(),
                cancel_check=self._annulla,
            )
            if esito:
                self._coda_pensieri.put(esito)
        except Exception:  # noqa: BLE001
            LOGGER.exception("Generazione del pensiero fallita")
        finally:
            self._in_corso.clear()
            pausa = self._rand.randint(self._pausa[0], self._pausa[1])
            self._prossimo_pensiero = time.monotonic() + pausa / 1000.0

    def svuota_pensieri(self, limite: int = 20) -> list[tuple]:
        presi: list[tuple] = []
        while len(presi) < limite:
            try:
                presi.append(self._coda_pensieri.get_nowait())
            except queue.Empty:
                break
        return presi

    @property
    def pensiero_in_corso(self) -> bool:
        return self._in_corso.is_set()

    # ------------------------------------------------------------------
    # Chat
    # ------------------------------------------------------------------
    # ------------------------------------------------------------------
    # FASE 1 — GATE DI PRESENZA (docs/VERIFICA.md sez.12 e 13)
    # Un solo controllo, PRIMA di ogni chiamata a conversazione.rispondi:
    # il messaggio bloccato non entra nello storico e quindi non arriva
    # nemmeno al ponte (che legge la proiezione della cronologia).
    # Entrambi i percorsi sono coperti e nessuno e' aggirabile:
    #   sincrono  -> invia()
    #   asincrono -> invia_in_thread() -> _invia_sotto(), che e'
    #                raggiungibile SOLO da invia_in_thread()
    # ------------------------------------------------------------------
    def gate_presenza(self) -> tuple[bool, str, str]:
        """Esito del gate di presenza, per i chiamanti esterni (P1).

        Ritorna (bloccato, avviso, stato), con stato in
        {consentita, stanze_diverse, posizione_sconosciuta}.
        Nessuna posizione di default: un errore di lettura vale ignoto,
        come prima — qui non si sblocca inventando una stanza.
        """
        try:
            esito = leggi_presenza(
                getattr(self.cognizione, "uploads_dir", None))
        except Exception:  # noqa: BLE001 — nessuna lettura: resta ignoto
            esito = None
        # nessuna posizione -> non si sblocca inventando una stanza
        if esito is None:
            return True, avviso_blocco(None), "posizione_sconosciuta"
        if not esito.consentita:
            stato = str(esito.stato or "posizione_schiusa")
            # l'unico stato che apre il ricongiungimento e' DIVERSE:
            # tutto il resto (mancato, etichetta non riconosciuta) resta
            # posizione sconosciuta, come da regola FASE 2.
            if stato != DIVERSE:
                stato = "posizione_sconosciuta"
            return True, avviso_blocco(esito), stato
        return False, "", "consentita"

    def _gate_presenza(self) -> Optional[str]:
        """Avviso da mostrare, oppure None se la comunicazione e' permessa."""
        bloccato, avviso, _stato = self.gate_presenza()
        return avviso if bloccato else None

    def _prova_ricongiungimento(self, stato: str) -> None:
        """P4 — un tentativo di Emi con il gate chiuso riapre la finestra.

        Vale SOLO per stanze_diverse: e' l'unico stato in cui lo stimolo
        del rumore esiste gia' (percezione_sonora). Qui NON si passa il
        messaggio, NON si chiama il pianificatore e NON si crea stimoli:
        si accorcia solo il backoff, e solo se e' attivo.
        """
        if stato != DIVERSE:
            return
        rinforza = getattr(self, "rinnova_percipione", None)
        if not callable(rinforza):
            return                      # shell vecchia: niente hook
        try:
            rinforza()
        except Exception:  # noqa: BLE001 — mai fermare l'invio
            LOGGER.debug("ricongiungimento non rinnovato", exc_info=True)

    def invia(self, testo: str) -> dict[str, Any]:
        testo = (testo or "").strip()
        if not testo:
            return {"eseguito": False, "motivo": "messaggio vuoto"}
        # FASE 1: qui si decide se il messaggio entra o no.
        # Prima di segnala_attivita_chat(): nessun turno comincia.
        bloccato, blocco, stato = self.gate_presenza()
        if bloccato:
            # P4 — IL MESSAGGIO NON PASSA: il gate resta dov'e'.
            self._prova_ricongiungimento(stato)
            self._mostra_risposta(blocco)
            return {
                "eseguito": False,
                "motivo": "comunicazione non possibile",
                "avviso": blocco,
            }
        return self._inoltra(testo)

    # ------------------------------------------------------------------
    # FASE 4 — INGRESSO UNICO: chat e azioni nello stesso punto
    # (docs/VERIFICA.md sez.22)
    # Il messaggio di Emi viene valutato UNA SOLA volta, dal
    # pianificatore:
    #   AZIONE   -> battuta di Isola + start_generated, SENZA una seconda
    #               chiamata a Gemma
    #   RIFIUTO  -> motivazione in chat, nessun movimento
    #   NESSUNA  -> Conversazione.rispondi (strumenti e memoria)
    # In ogni caso il messaggio e' registrato UNA volta e marcato per il
    # ponte, che non lo rielabora piu'. Il gate di presenza resta il
    # primo controllo, invariato, e il ciclo autonomo dei rumori non
    # passa da qui.
    # ------------------------------------------------------------------
    def contesto_assenza(self, dal_orologio: str, dal_monotonic: float) -> str:
        """Blocco di contesto con le attivita' AUTONOME fatte durante
        l'assenza di Emi (H24 Fase 2, passo 5).

        Ritorna una STRINGA per il system prompt: nessun testo viene
        mostrato in chat da qui, la decisione di raccontare resta a
        Isola. Ritorna "" quando non c'e' nulla di raccontabile, quindi
        il turno resta identico a prima.

        REGOLE:
          - finestra: almeno ATTESA_RIPRESA_S di silenzio, altrimenti
            non e' un'assenza (e i messaggi consecutivi non confondono
            l'intervallo);
          - SOLO attivita' autonome: la riga "Origine:" deve dire
            "iniziativa autonoma". Le richieste di Emi e le righe senza
            origine dichiarata restano fuori;
          - non si inventa nulla: obiettivo ed esito vengono soltanto
            letti dai resoconti gia' in SQLite;
          - distingue completata / annullata / ancora in corso;
          - dichiara che e' avanzamento narrativo, non un riscontro
            fisico (vincolo del passo 5).
        """
        if not dal_orologio or dal_monotonic <= 0:
            return ""
        if time.monotonic() - dal_monotonic < ATTESA_RIPRESA_S:
            return ""                       # non e' un'assenza
        memoria = getattr(self, "memoria", None)
        if memoria is None:
            return ""
        # 0.9.0 — DECISIONI AFK interrogate PRIMA: l'ultima chiamata che
        # resta in memoria resta quella dei resoconti (origine="azione"),
        # esattamente come prima di questa modifica.
        voci_afk: list = []
        try:
            decisioni = memoria.messaggi(
                origine=ORIGINE_AFK, da_ts=dal_orologio, limite=10,
                recenti=True)
        except Exception:  # noqa: BLE001 — fonte opzionale
            decisioni = []
        # Solo le NOSTRE etichette: mai testo grezzo (che puo' contenere
        # ID o righe tecniche) — il blocco dell'assenza non deve mai
        # diventare un rapporto con identificativi.
        etichette = ("Decisione AFK:", "Attivita':", "Isola:", "Avvio:")
        for record in (decisioni or []):
            righe_dec = [riga.strip()
                         for riga in str(record.get("testo") or "").split("\n")
                         if riga.strip().startswith(etichette)]
            if not righe_dec:
                continue
            voce = "Isola ha deciso: " + " · ".join(righe_dec)
            if voce not in voci_afk:
                voci_afk.append(voce)

        try:
            righe = memoria.messaggi(
                origine="azione", da_ts=dal_orologio, limite=40, recenti=True)
        except Exception:  # noqa: BLE001 — il contesto e' opzionale
            LOGGER.exception("Resoconti dell'assenza non leggibili")
            return ""
        voci = [v for v in (_voce_assenza(str(r.get("testo") or ""))
                            for r in righe) if v]
        troncato = len(righe) >= 40
        corso = self._attivita_autonoma_in_corso(dal_orologio)
        if corso:
            voci.append(corso)
        # 0.8.0 — l'attivita' condivisa non finisce con l'episodio: se e'
        # ancora aperta va detta qui (anche da sola), cosi' al ritorno
        # Emi ritrova il filo senza che si inventi nulla.
        riga_condivisa = riga_attivita_condivisa(self._attivita_condivisa())
        if riga_condivisa:
            voci.append(riga_condivisa)
        # 0.9.0 — le DECISIONI AFK si aggiungono al blocco: al ritorno
        # Emi ritrova anche ciò che Isola ha SCELTO, non solo ciò che ha
        # eseguito. Deduplicate, mai duplicate.
        for voce in voci_afk:
            if voce not in voci:
                voci.append(voce)
        if not voci:
            return ""
        adesso = time.strftime("%Y-%m-%d %H:%M:%S")
        righe_blocco = [
            "[Cosa hai fatto mentre Emi non scriveva — CONTESTO INTERNO, "
            "non un messaggio]",
            "Intervallo: da " + dal_orologio + " a " + adesso + ".",
            "Questo e' cio' che il motore registra: avanzamento di un "
            "attivita' narrativa, NON un riscontro fisico. Non e' un "
            "avvenimento accertato.",
        ] + ["- " + v for v in voci]
        if troncato:
            righe_blocco.append(
                "- …e altre attivita' dell'assenza non elencate qui.")
        righe_blocco += [
            "Se e' naturale puoi raccontargliene qualcosa con le tue "
            "parole, in prima persona e brevemente — oppure no: non sei "
            "tenuto a raccontare tutto, ne' a raccontare qualcosa, e la "
            "conversazione puo' benissimo riprendere su altro. Non citare "
            "ID, stati tecnici, numeri di passo, log o rapporti, non "
            "inventare dettagli che qui non compaiono e non ripetere "
            "questo testo cosi' com'e'.",
        ]
        return "\n".join(righe_blocco)

    def _attivita_autonoma_in_corso(self, dal_orologio: str) -> str:
        """Riga per l'attivita' autonoma ancora in corso (nessun resoconto).

        Un episodio non terminato non ha ancora un resoconto in SQLite:
        qui lo si descrive SENZA presentarlo come concluso.

        Passo 5, correzione A: deve essere INIZIATO DURANTE l'assenza.
        Il motore registra created_at in ISO UTC (utc_now() in
        isola_azioni.py, sia per start_generated sia per start_staged):
        qui si converte su epoch e si confronta con la finestra locale,
        mai stringa UTC contro orario locale. Se created_at manca o non
        e' interpretabile, l'attivita' NON viene inclusa: meglio un
        silenzio che un'affermazione non verificata.
        """
        if not dal_orologio:
            return ""                        # finestra ignota: non si indovina
        inizio_assenza = _epoch_da_locale(dal_orologio)
        if inizio_assenza is None:
            return ""                        # finestra illeggibile: nessun rischio
        azioni = getattr(self, "azioni", None)
        if azioni is None:
            return ""
        try:
            episodio = getattr(azioni, "episode", None)
        except Exception:  # noqa: BLE001
            return ""
        if not isinstance(episodio, dict):
            return ""
        if str(episodio.get("requester") or "") != "isola":
            return ""                        # solo autonomo (R-P5 + correz. B)
        if str(episodio.get("status") or "") in ("COMPLETATO", "ANNULLATO"):
            return ""                        # gia' nel resoconto
        creato = _epoch_da_iso(episodio.get("created_at"))
        if creato is None:
            return ""                        # mancante o illeggibile: fuori
        if creato < inizio_assenza:
            return ""                        # iniziata PRIMA dell'assenza
        obiettivo = str(episodio.get("goal") or "").strip()
        if not obiettivo:
            return ""                        # niente da dire senza inventare
        return f"«{_clip_testo(obiettivo, 160)}»: ancora in corso."

    def avvia_azione_fisica(
        self,
        obiettivo: str = "",
        passi: Optional[list] = None,
        condivisa: bool = False,
        conclusione: str = "",
        frase: str = "",
    ) -> str:
        """Esegue una decisione fisica presa da Isola durante il turno chat.

        Non interpreta la richiesta e non chiama un modello: valida i dati,
        aggiorna lo stato operativo e crea l'episodio nel motore.
        """
        if self.azioni is None:
            return json.dumps({"avviata": False,
                               "motivo": "Il motore delle azioni non è disponibile."},
                              ensure_ascii=False)

        # 0.9.1 — CONTESTO PER RICHIESTA: si legge SOLO lo slot del
        # thread corrente, mai un campo condiviso sull'istanza.
        if not getattr(self._slot_turno(), "chat", False):
            return json.dumps({
                "avviata": False,
                "motivo": "Lo strumento è disponibile solo durante una richiesta chat di Emi.",
            }, ensure_ascii=False)

        richiesta = str(getattr(self._slot_turno(), "richiesta", "") or "")
        piano = validate_plan({
            "azione": True, "obiettivo": obiettivo,
            "passi": passi if isinstance(passi, list) else [],
            "condivisa": bool(condivisa), "conclusione": conclusione,
            "frase": frase,
        }, min_steps=1, max_steps=24)
        if not piano or not piano.get("azione"):
            self._salva_azione_non_avviata(richiesta, "piano non valido")
            return json.dumps({"avviata": False,
                               "motivo": "Il piano non contiene passi fisici validi."},
                              ensure_ascii=False)

        # Se il nuovo obiettivo prosegue chiaramente l'attività condivisa,
        # non basta un campo "condivisa" omesso dal modello per trasformarlo
        # in un passaggio a un'attività diversa.
        attivita_precedente = self._attivita_condivisa()
        if (
            attivita_precedente
            and not piano.get("condivisa")
            and coerente_con_attivita_aperta(
                attivita_precedente, str(piano.get("obiettivo") or "")
            )
        ):
            piano["condivisa"] = True

        episodio_precedente = None
        episodio_sostituito = False
        with self._mx_avanzamento:
            episodio_precedente = getattr(self.azioni, "episode", None)
            if (isinstance(episodio_precedente, dict)
                    and str(episodio_precedente.get("status") or "")
                    not in ("COMPLETATO", "ANNULLATO")):
                annullamento = self.azioni.cancel(
                    "Sostituita da una nuova decisione di Isola")
                if not annullamento.ok:
                    return json.dumps({
                        "avviata": False,
                        "motivo": str(annullamento.display or annullamento.reason
                                      or "L'attività precedente non può essere interrotta."),
                    }, ensure_ascii=False)
                episodio_sostituito = True
                self._sospeso = False
                self._sospeso_da = 0.0
                self._messaggio_arrivato = 0.0
                self._azione_scadenza = 0.0

            evento = self.azioni.start_generated(
                piano, requester="emi", richiesta=richiesta)
            if evento.ok:
                self._sospeso = False
                self._sospeso_da = 0.0
                self._messaggio_arrivato = 0.0
                self._azione_scadenza = 0.0
                self._decisione_sospesa = False
                self._decisione_ritenta = 0.0
                self._decisione_richiesta_id = ""
                if evento.episode_id:
                    self._decisione_fallimenti.pop(evento.episode_id, None)

        if episodio_sostituito and episodio_precedente:
            self._salva_resoconto(episodio_precedente)

        if not evento.ok:
            motivo = str(evento.reason or evento.display or "avvio non riuscito")
            self._salva_azione_non_avviata(richiesta, evento.reason)
            return json.dumps({"avviata": False, "motivo": motivo},
                              ensure_ascii=False)

        attivita = attivita_precedente
        if attivita and not piano.get("condivisa"):
            self._segna_passaggio_attivita(
                str(piano.get("obiettivo") or "").strip())

        if evento.episode_id:
            self._risposte().add(str(evento.episode_id))
        return json.dumps({
            "avviata": True, "episode_id": evento.episode_id,
            "obiettivo": str(piano.get("obiettivo") or ""),
            "stato": "IN_CORSO",
            "nota": "Il motore ha accettato l'attività. Non dichiararla già completata.",
        }, ensure_ascii=False)

    def gestisci_chiarimento_attivita(self, esito: str = "") -> str:
        """Applica l'esito del chiarimento deciso da Isola nel turno chat.

        La valutazione del significato della risposta appartiene a Isola.
        Questo handler non chiama modelli: verifica lo stato atteso e
        applica la transizione richiesta al motore delle azioni.
        """
        # 0.9.1 — CONTESTO PER RICHIESTA: stessa regola di
        # avvia_azione_fisica, solo lo slot del thread corrente.
        if not getattr(self._slot_turno(), "chat", False):
            return json.dumps({
                "applicato": False,
                "motivo": "Strumento disponibile solo durante un turno chat di Emi.",
            }, ensure_ascii=False)
        if self.azioni is None:
            return json.dumps({
                "applicato": False,
                "motivo": "Motore delle azioni non disponibile.",
            }, ensure_ascii=False)

        scelta = str(esito or "").strip().lower()
        if scelta not in {"risolto", "annulla"}:
            return json.dumps({
                "applicato": False,
                "motivo": "Esito non valido: scegliere risolto oppure annulla.",
            }, ensure_ascii=False)

        richiesta = str(getattr(self._slot_turno(), "richiesta", "") or "")
        episodio = None
        with self._mx_avanzamento:
            episodio = getattr(self.azioni, "episode", None)
            attesa = (episodio or {}).get("waiting") or {}
            valido = (
                isinstance(episodio, dict)
                and episodio.get("staged")
                and episodio.get("status") == "IN_ATTESA_DI_EMI"
                and attesa.get("type") == "CHIARIMENTO_PROGRESSIVO"
            )
            if not valido:
                return json.dumps({
                    "applicato": False,
                    "motivo": "Non c'è un chiarimento progressivo in attesa.",
                }, ensure_ascii=False)

            if scelta == "risolto":
                evento = self.azioni.resume_staged_decision(richiesta)
                if evento.ok:
                    episode_id = str(episodio.get("id") or "")
                    self._decisione_richiesta_id = ""
                    self._decisione_ritenta = 0.0
                    self._decisione_fallimenti.pop(episode_id, None)
                    self._decisione_sospesa = False
            else:
                evento = self.azioni.cancel(
                    "Emi ha deciso di interrompere l'attività"
                )
                if evento.ok:
                    self._decisione_sospesa = False

        if not evento.ok:
            return json.dumps({
                "applicato": False,
                "motivo": str(evento.display or evento.reason or "Transizione rifiutata."),
            }, ensure_ascii=False)

        if scelta == "annulla":
            self._salva_resoconto(episodio)
            return json.dumps({
                "applicato": True,
                "esito": "annulla",
                "stato": "ANNULLATO",
                "nota": "L'attività è stata annullata e il resoconto è stato salvato.",
            }, ensure_ascii=False)

        return json.dumps({
            "applicato": True,
            "esito": "risolto",
            "stato": "IN_ATTESA_DI_DECISIONE",
            "nota": "La risposta di Emi è stata registrata. Isola può ora decidere come proseguire.",
        }, ensure_ascii=False)

    def decidi_prossima_fase(
        self,
        esito: str = "",
        obiettivo_fase: str = "",
        passi: Optional[list] = None,
        conclusione: str = "",
        domanda: str = "",
    ) -> str:
        """Applica al motore la scelta di Isola sulla fase successiva.

        Questo strumento non chiama modelli e non sceglie l'esito:
        controlla il perimetro della decisione e applica la transizione.
        """
        if (
            not self._decisione_progressiva_abilitata
            or self._decisione_progressiva_thread_id != threading.get_ident()
        ):
            return json.dumps({
                "applicata": False,
                "motivo": "Strumento disponibile solo durante la valutazione progressiva di Isola.",
            }, ensure_ascii=False)
        episodio = getattr(self.azioni, "episode", None) if self.azioni else None
        episode_id = self._decisione_progressiva_episode_id
        if (
            not isinstance(episodio, dict)
            or episodio.get("id") != episode_id
            or not episodio.get("staged")
            or episodio.get("status") != "IN_ATTESA_DI_DECISIONE"
        ):
            return json.dumps({
                "applicata": False,
                "motivo": "L'episodio non è più in attesa di una decisione.",
            }, ensure_ascii=False)

        scelta = str(esito or "").strip().lower()
        if scelta not in {"continua", "chiarimento", "completato"}:
            return json.dumps({"applicata": False,
                               "motivo": "Esito non riconosciuto."},
                              ensure_ascii=False)

        with self._mx_avanzamento:
            episodio = getattr(self.azioni, "episode", None)
            if (
                not isinstance(episodio, dict)
                or episodio.get("id") != episode_id
                or episodio.get("status") != "IN_ATTESA_DI_DECISIONE"
            ):
                return json.dumps({"applicata": False,
                                   "motivo": "Lo stato dell'episodio è cambiato."},
                                  ensure_ascii=False)

            episodio["decision_note"] = ""
            if scelta == "continua":
                if not str(obiettivo_fase or "").strip():
                    return json.dumps({"applicata": False,
                                       "motivo": "Manca l'obiettivo della nuova fase."},
                                      ensure_ascii=False)
                piano = validate_plan({
                    "azione": True,
                    "obiettivo": obiettivo_fase,
                    "passi": passi if isinstance(passi, list) else [],
                }, min_steps=1, max_steps=3)
                if not piano or not piano.get("azione"):
                    return json.dumps({"applicata": False,
                                       "motivo": "La fase non contiene passi validi."},
                                      ensure_ascii=False)
                evento = self.azioni.append_phase({
                    "obiettivo_fase": piano.get("obiettivo") or obiettivo_fase,
                    "passi": piano.get("passi") or [],
                })
                if not evento.ok:
                    if evento.reason in ("repeated_phase", "phase_limit", "goal_mismatch"):
                        fermata = self.azioni.cancel(evento.display)
                        if fermata.ok:
                            if evento.reason == "goal_mismatch":
                                messaggio = (
                                    "Mi fermo: la fase proposta non è collegata "
                                    "con sufficiente chiarezza all'obiettivo originale."
                                )
                            elif evento.reason == "phase_limit":
                                messaggio = "Mi fermo: è stato raggiunto il limite di fasi."
                            else:
                                messaggio = "Mi fermo: la fase proposta ripete un'attività già svolta."
                            episodio["final_display"] = messaggio
                            self._salva_resoconto(episodio)
                            return json.dumps({
                                "applicata": True, "esito": "interrotta",
                                "motivo": messaggio,
                            }, ensure_ascii=False)
                    return json.dumps({"applicata": False,
                                       "motivo": str(evento.display or evento.reason)},
                                      ensure_ascii=False)
                return json.dumps({
                    "applicata": True, "esito": "continua",
                    "fase": str(episodio.get("phase_goal") or obiettivo_fase),
                    "nota": "La fase è stata accettata dal motore e può iniziare.",
                }, ensure_ascii=False)

            if scelta == "chiarimento":
                evento = self.azioni.wait_staged_for_emi(str(domanda or "").strip())
                if not evento.ok:
                    return json.dumps({"applicata": False,
                                       "motivo": str(evento.display or evento.reason)},
                                      ensure_ascii=False)
                return json.dumps({
                    "applicata": True, "esito": "chiarimento",
                    "domanda": str(evento.display or domanda),
                }, ensure_ascii=False)

            # completato: il runtime verifica solo l'eventuale rientro
            # già previsto dall'episodio, senza inventare una nuova meta.
            ritorno = str(episodio.get("ritorno") or "").strip()
            partenza = str(episodio.get("partenza") or "").strip()
            posizione = ""
            try:
                from isola_posizioni import leggi_presenza
                posizione = leggi_presenza(
                    getattr(self.cognizione, "uploads_dir", None)
                ).isola or ""
            except Exception:  # noqa: BLE001
                pass
            if ritorno and partenza and posizione and posizione.lower() != partenza.lower():
                evento = self.azioni.append_phase({
                    "_finale": True,
                    "obiettivo_fase": f"Rientrare in {partenza}",
                    "conclusione": str(conclusione or "Ho completato l'attività."),
                    "passi": [{
                        "testo": f"Torno in {partenza}.",
                        "durata": 3.0, "intent": "muovi",
                        "oggetto": "", "luogo": partenza,
                    }],
                })
                if not evento.ok:
                    return json.dumps({"applicata": False,
                                       "motivo": str(evento.display or evento.reason)},
                                      ensure_ascii=False)
                return json.dumps({
                    "applicata": True, "esito": "rientro",
                    "nota": f"Obiettivo completato. Ora il motore esegue il rientro in {partenza}.",
                }, ensure_ascii=False)

            evento = self.azioni.finish_staged(
                str(conclusione or "Ho completato l'attività.")
            )
            if not evento.ok:
                return json.dumps({"applicata": False,
                                   "motivo": str(evento.display or evento.reason)},
                                  ensure_ascii=False)
            self._salva_resoconto(episodio)
            return json.dumps({
                "applicata": True, "esito": "completato",
                "nota": str(evento.display or conclusione),
            }, ensure_ascii=False)

    def _chat(self, testo: str, *, contesto_decisione: str = "") -> dict[str, Any]:
        """Turno ordinario: Isola formula la risposta usando il contesto interno."""
        # Il contesto dell'assenza e quello operativo sono indipendenti.
        assenza = ""
        try:
            assenza = self.contesto_assenza(*self._finestra_assenza)
        except Exception:  # noqa: BLE001 — il contesto e' opzionale
            LOGGER.exception("Contesto dell'assenza non disponibile")
            assenza = ""
        esito = self.conversazione.rispondi(
            testo, contesto_decisione=contesto_decisione,
            contesto_assenza=assenza,
        )
        if esito.get("eseguito"):
            self._mostra_risposta(esito.get("risposta", ""))
        else:
            self._mostra_stato(f"Chat: {esito.get('motivo', 'errore')}")
        return esito

    def _voce_isola(self, contesto_decisione: str) -> dict[str, Any]:
        """Genera una battuta di Isola in background, senza nuovo messaggio Emi."""
        # GUARD — una voce alla volta. Le chiamate esistenti (fasi di
        # attivita' chieste da Emi) restano invariate: qui si rifiuta
        # solo una SECONDA voce mentre la prima e' ancora in corso, per
        # non far uscire due battute sovrapposte in chat.
        if self._voce_in_corso.is_set():
            return {"eseguito": False, "motivo": "voce in corso",
                    "in_corso": True}
        self._voce_in_corso.set()

        def genera() -> None:
            try:
                esito = self.conversazione.rispondi(
                    "", contesto_decisione=contesto_decisione, solo_isola=True
                )
                if esito.get("eseguito"):
                    self._mostra_risposta(esito.get("risposta", ""))
                else:
                    self._mostra_stato(
                        f"Chat: {esito.get('motivo', 'errore')}"
                    )
            except Exception:  # noqa: BLE001
                LOGGER.exception("Generazione della voce di Isola fallita")
            finally:
                self._voce_in_corso.clear()

        threading.Thread(
            target=genera, name="Isola-voce-decisione", daemon=True
        ).start()
        return {"eseguito": True, "in_corso": True}

    def _registra_turno(self, testo: str, risposta: str) -> None:
        """Emi + Isola nello storico SENZA chiamare Gemma (una volta)."""
        try:
            self.memoria.aggiungi(
                ts=time.strftime("%Y-%m-%d %H:%M:%S"), label="Utente",
                testo=testo, origine="chat", riga=None,
            )
            self.memoria.aggiungi(
                ts=time.strftime("%Y-%m-%d %H:%M:%S"), label="Isola",
                testo=risposta, origine="chat", riga=None,
            )
        except Exception:  # noqa: BLE001
            LOGGER.exception("Registrazione del turno fallita")
            return
        try:
            if getattr(self.conversazione, "proiezione_attiva", False):
                self.memoria.rigenera_proiezione()
        except Exception:  # noqa: BLE001
            LOGGER.debug("Proiezione non rigenerata", exc_info=True)

    def _segna_ponte(self, testo: str) -> None:
        """Il ponte non deve rielaborare un messaggio gia' gestito qui."""
        ponte = getattr(self, "ponte", None)
        if ponte is None:
            return
        try:
            ponte.segna_gestito(testo)
        except Exception:  # noqa: BLE001
            LOGGER.debug("messaggio non marcato per il ponte", exc_info=True)

    def _e_interrupt(self, testo: str) -> bool:
        ponte = getattr(self, "ponte", None)
        if ponte is None:
            return False
        try:
            return bool(ponte.e_interrupt(testo))
        except Exception:  # noqa: BLE001
            return False

    def _slot_turno(self) -> threading.local:
        """Contesto del turno corrente: thread-local, nessun lock.

        0.9.1 — SOLUZIONE B: ogni turno gira nel proprio thread
        (_invia_sotto, tick della finestra, thread interni), quindi lo
        slot e' DEL TURNO e non dell'istanza: due turni concorrenti non
        possono piu' sovrascrivere la richiesta o il flag l'uno con
        l'altro.

        1.5.2 — il riferimento nasce in __init__ (percorso di produzione).
        Qui resta solo il ramo di compatibilita' per gli oggetti costruiti
        senza __init__ (test): la creazione usa setdefault, che per una
        dict ordinaria e' un'unica operazione in C senza releasing del GIL
        => due thread che arrivano insieme sul ramo pigro ricevono LO
        STESSO oggetto, mai due threading.local() distinti.
        """
        slot = self.__dict__.get("_turno")
        if slot is not None:
            return slot
        # Atomico: nessun lock, nessuna finestra fra lettura e scrittura.
        return self.__dict__.setdefault("_turno", threading.local())

    def _inoltra(self, testo: str) -> dict[str, Any]:
        """Unica valutazione del messaggio di Emi (gate gia' fatto).

        0.9.1 — CONTESTO PER RICHIESTA: il turno imposta QUI il proprio
        slot (richiesta + chat) e lo azzera SEMPRE nel finally, quindi
        anche nei rami di uscita anticipata.
        """
        slot = self._slot_turno()
        slot.richiesta = testo
        slot.chat = True
        try:
            return self._inoltra_turno(testo)
        finally:
            slot.richiesta = ""
            slot.chat = False

    def _inoltra_turno(self, testo: str) -> dict[str, Any]:
        """Corpo del turno: gate, contesto operativo, risposta."""
        # H24 Fase 2, passo 5 — FINESTRA DELL'ASSENZA. Va letta PRIMA di
        # segnala_attivita_chat(), che aggiorna l'orologio: altrimenti la
        # finestra partirebbe da questo messaggio e non da quello
        # precedente. Orologio di parete per SQLite + monotonic per la
        # soglia: due valori, due usi, nessuna confusione.
        self._finestra_assenza = (
            self._ultimo_messaggio_orologio, self._ultimo_messaggio)
        self.segnala_attivita_chat()

        # MARCATURA PRIMA DI TUTTO: il polling di CicloPonte.tick() non
        # deve intercettare un messaggio già preso in carico dal Controllore.
        # Stesso oggetto ponte -> stesso dict di stato: nessuna corsa
        # con il thread del ponte (docs/VERIFICA.md sez.23).
        self._segna_ponte(testo)

        # (0) ANNULLAMENTO: deterministico, nessuna chiamata a Gemma
        if self._e_interrupt(testo):
            event = None
            if self.azioni is not None:
                try:
                    event = self.azioni.cancel("Richiesta di Emi dalla chat")
                except Exception:  # noqa: BLE001
                    LOGGER.exception("Annullamento fallito")
            frase = (event.display if event is not None and event.ok
                     else "Non sto facendo nulla da annullare.")
            if (event is not None and event.ok
                    and event.event_type == "EPISODE_CANCELLED"):
                # Anche un episodio interrotto lascia un resoconto fedele:
                # i passi completati restano distinti da quelli non eseguiti.
                self._salva_resoconto(getattr(self.azioni, "episode", None) or {})
            self._registra_turno(testo, frase)
            self._mostra_risposta(frase)
            return {"eseguito": True, "risposta": frase, "tipo": "annulla"}

        # Stato dell'episodio corrente: una conversazione non deve essere
        # assorbita automaticamente da un'attività già in corso.
        episodio_attivo = getattr(self.azioni, "episode", None) if self.azioni else None
        attesa = (episodio_attivo or {}).get("waiting") or {}

        # 0.8.0 — ATTIVITA' CONDIVISA: prima aggiorna il residuo
        # dall'episodio operativo corrente, poi lo passa a Gemma.
        episodio_aperto = (
            isinstance(episodio_attivo, dict)
            and str(episodio_attivo.get("status") or "")
            not in ("COMPLETATO", "ANNULLATO")
        )
        if episodio_aperto and episodio_attivo.get("condivisa"):
            try:
                with self._mx_avanzamento:
                    self.azioni._salva_attivita_condivisa(episodio_attivo)
            except Exception:  # noqa: BLE001 — il contesto condiviso è facoltativo
                LOGGER.exception("Aggiornamento del residuo condiviso fallito")
        attivita = self._attivita_condivisa()
        if attivita and not episodio_aperto and dichiara_conclusione(testo):
            self._chiudi_attivita_condivisa(
                "dichiarazione esplicita di Emi: " + str(testo)[:80])
            attivita = {}
        if (
            isinstance(episodio_attivo, dict)
            and episodio_attivo.get("staged")
            and episodio_attivo.get("status") == "IN_ATTESA_DI_DECISIONE"
            and self._decisione_sospesa
            and testo.strip().lower() in {"riprova", "riprendi", "continua"}
        ):
            episode_id = str(episodio_attivo.get("id") or "")
            self._decisione_sospesa = False
            self._decisione_fallimenti[episode_id] = 0
            self._decisione_richiesta_id = ""
            self._decisione_ritenta = 0.0
            frase = "Riprovo a valutare come proseguire, senza perdere ciò che è già stato completato."
            self._registra_turno(testo, frase)
            self._mostra_risposta(frase)
            return {"eseguito": True, "risposta": frase, "tipo": "ripresa_decisione"}

        # La distinzione tra conversazione e nuova azione viene fatta
        # dalla mente di Isola nel turno chat, non da un classificatore
        # operativo separato.

        # Se Isola attende un chiarimento, la valutazione semantica avviene
        # nello stesso turno cognitivo della risposta. Il runtime fornisce
        # domanda e obiettivo; applica soltanto l'esito scelto da Isola
        # tramite il tool gestisci_chiarimento_attivita.

        # La richiesta viene interpretata UNA SOLA VOLTA dalla mente di
        # Isola, dentro Conversazione.rispondi(). Se decide un'azione,
        # Gemma invoca avvia_azione_fisica; il Controllore non formula un
        # secondo verdetto e non anticipa la decisione.
        # La richiesta del turno e' nello slot thread-local impostato
        # dal wrapper _inoltra (nessun campo condiviso sull'istanza).
        contesto_operativo = []
        if episodio_aperto and isinstance(episodio_attivo, dict):
            contesto_operativo.append(
                "ATTIVITÀ FISICA IN CORSO: "
                + str(episodio_attivo.get("goal") or "obiettivo non specificato")
                + ". Stato: "
                + str(episodio_attivo.get("status") or "sconosciuto")
                + ". Se la nuova battuta è conversazione, continua a parlarne "
                  "senza avviare un'altra azione. Se desideri cambiare attività, "
                  "usa avvia_azione_fisica: il runtime gestirà la sostituzione."
            )
        if (
            isinstance(episodio_attivo, dict)
            and episodio_attivo.get("staged")
            and episodio_attivo.get("status") == "IN_ATTESA_DI_EMI"
            and attesa.get("type") == "CHIARIMENTO_PROGRESSIVO"
        ):
            contesto_operativo.append(
                "CHIARIMENTO DI UN'ATTIVITÀ IN ATTESA: "
                + "la domanda posta da Isola è: "
                + str(attesa.get("display") or "domanda non disponibile")
                + ". L'obiettivo dell'attività è: "
                + str(episodio_attivo.get("goal") or "non specificato")
                + ". Valuta TU, nel tuo turno, se il messaggio appena ricevuto "
                  "da Emi risponde davvero alla domanda e fornisce "
                  "l'informazione necessaria. Se la risposta risolve il "
                  "chiarimento, usa gestisci_chiarimento_attivita con esito "
                  "'risolto'. Se Emi dichiara chiaramente di voler interrompere "
                  "questa attività, usa lo stesso strumento con esito 'annulla'. "
                  "Se il messaggio parla d'altro, è una battuta, o non risolve "
                  "la domanda, NON usare lo strumento: rispondi normalmente "
                  "e lascia l'attività in attesa. Non inventare informazioni."
            )
        if attivita:
            contesto_operativo.append(
                riga_attivita_condivisa(attivita)
                + " L'attività condivisa resta aperta finché Emi non ne dichiara "
                  "esplicitamente la conclusione."
            )
        # Il contesto del turno (richiesta + chat) e' gestito dal
        # wrapper _inoltra: qui si risponde soltanto.
        if contesto_operativo:
            return self._chat(
                testo, contesto_decisione="\n".join(contesto_operativo)
            )
        return self._chat(testo)


    def invia_in_thread(self, testo: str) -> None:
        # FASE 1: gate PRIMA del thread — il percorso asincrono non deve
        # mai arrivare a conversazione.rispondi()
        # E' QUESTO il percorso della finestra Qt (_invia → qui): per
        # questo P4 va anche qui, non solo in invia() che non ha chiamanti.
        bloccato, blocco, stato = self.gate_presenza()
        if bloccato:
            self._prova_ricongiungimento(stato)      # P4
            self._mostra_risposta(blocco)
            return
        if self._thread_invio and self._thread_invio.is_alive():
            return
        self._thread_invio = threading.Thread(
            target=self._invia_sotto, args=(testo,), daemon=True
        )
        self._thread_invio.start()

    def _invia_sotto(self, testo: str) -> None:
        try:
            self._inoltra(testo)
        except Exception:  # noqa: BLE001
            LOGGER.exception("Invio del messaggio fallito")
            self._mostra_stato("Chat: errore durante l'invio")

    # ------------------------------------------------------------------
    def avvia(self) -> None:
        self._chiuso.clear()
        self.cognizione.segnala_riposo()
        # nuova sessione: il primo pensiero riparte dal corpo
        self._primo_pensiero = True
        self._ripresa_dopo_chat = False
        # FASE H24-1: la sessione riparte da adesso. Senza, il primo tick
        # dopo l'avvio chiederebbe gia' un'iniziativa autonoma.
        self._riposo_da = time.monotonic()
        self._ultima_iniziativa = 0.0
        pausa = self._rand.randint(self._pausa[0], self._pausa[1])
        self._prossimo_pensiero = time.monotonic() + pausa / 1000.0
        self._mostra_stato("A riposo — in ascolto dei pensieri")

    def chiudi(self) -> None:
        self._chiuso.set()
        for thread in (self._thread, self._thread_invio):
            if thread and thread.is_alive():
                thread.join(timeout=3.0)

    def stato(self) -> dict[str, Any]:
        return {
            "chat_attiva": self.chat_attiva,
            "pensiero_in_corso": self.pensiero_in_corso,
            "in_coda": self._coda_pensieri.qsize(),
            "attesa_riposo_s": round(self._attesa_riposo, 1),
            "pausa_pensiero_ms": list(self._pausa),
            "prossimo_pensiero_tra_s": round(
                max(0.0, self._prossimo_pensiero - time.monotonic()), 1
            ),
            "proiezione_attiva": self.conversazione.proiezione_attiva,
        }
