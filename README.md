# Bolletta Luce Italia

Bolletta Luce Italia è un'integrazione personalizzata per Home Assistant che stima, confronta e archivia la bolletta elettrica italiana partendo dai consumi F1, F2 e F3.

[![Apri nel Marketplace di Home Assistant](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=atcodrinky&repository=ha-bolletta-luce-italia&category=integration)

## Funzioni

- tariffa indicizzata al PUN oppure prezzo fisso;
- tre fasce F1, F2 e F3;
- contratti multipli con data di decorrenza passata o futura;
- attivazione automatica del contratto alla data configurata;
- ripartizione giornaliera dei mesi a cavallo di due contratti;
- ricalcolo opzionale delle stime archiviate con backup preventivo;
- protezione delle bollette reali importate;
- CdispD, distribuzione, oneri, quote fisse, quota potenza, accise, IVA e canone RAI;
- archivio mensile persistente;
- importazione idempotente delle bollette reali;
- ripartizione opzionale della ricarica auto tra rete e fotovoltaico;
- modifica delle opzioni senza riavviare Home Assistant;
- sensore riepilogo predisposto per la card Lovelace dedicata.

## Installazione

1. Aggiungere il repository dal pulsante Marketplace oppure come repository personalizzato di tipo Integrazione.
2. Installare Bolletta Luce Italia.
3. Riavviare Home Assistant al primo caricamento o dopo un aggiornamento del codice.
4. Aprire Impostazioni, Dispositivi e servizi, Aggiungi integrazione.
5. Cercare Bolletta Luce Italia.

## Configurazione iniziale

La configurazione guidata contiene sei pagine:

1. fornitore, offerta e data di decorrenza;
2. sorgenti energia F1, F2 e F3;
3. tariffa fissa o indicizzata;
4. rete e quote fisse;
5. imposte e canone RAI;
6. ricarica auto opzionale.

I sensori sorgente non vengono modificati dall'integrazione.

## Contratti con decorrenza

Dalle opzioni dell'integrazione è possibile:

- selezionare un contratto esistente;
- aggiungere un nuovo contratto;
- indicare una decorrenza passata, odierna o futura;
- modificare i parametri del contratto selezionato;
- scegliere se ricalcolare le stime archiviate compatibili.

Un contratto futuro resta inattivo fino alla sua data di decorrenza. Il giorno previsto diventa automaticamente il contratto usato dal calcolo, senza riavviare Home Assistant.

Se una decorrenza cade a metà mese, la stima mensile viene suddivisa per giorni tra i contratti. Le quote fisse e il canone RAI vengono ripartiti con la stessa proporzione. Il record mensile conserva i segmenti e i contratti utilizzati.

## Ricalcolo e sicurezza dello storico

Prima del ricalcolo viene salvata una copia delle stime mensili. Sono mantenuti gli ultimi tre backup.

Il ricalcolo:

- aggiorna soltanto le stime mensili archiviate;
- non modifica le bollette reali importate;
- usa i prezzi storici già archiviati quando una vecchia tariffa indicizzata non dispone più dei PUN del periodo;
- registra metodo, data e contratti impiegati.

Le bollette reali possono essere sostituite soltanto importando esplicitamente lo stesso mese.

## Sensori principali

Oltre al dettaglio economico e ai consumi, la versione 0.4.0 espone:

- Riepilogo bolletta;
- Contratto attivo;
- Prossimo contratto;
- Contratti configurati;
- archivio delle stime e ultimo risultato del ricalcolo come attributi del sensore Bollette archiviate.

Il sensore Riepilogo bolletta contiene gli attributi necessari alla futura card compatta ed espandibile.

## Tariffa indicizzata

Per ogni fascia:

    prezzo = PUN × fattore perdite + spread

Nel ricalcolo di una stima storica indicizzata, se non sono disponibili i PUN originali viene conservato il prezzo unitario archiviato. Questo evita di applicare il PUN corrente a un mese passato.

## Prezzo fisso

Per un'offerta monoraria inserire lo stesso valore nei campi F1, F2 e F3. Il valore deve essere coerente con quanto indicato dal contratto: non aggiungere nuovamente perdite o sconti già compresi nel prezzo.

## Bollette reali

Il servizio \`bolletta_luce_italia.importa_storico\` importa consumi F1/F2/F3, periodo e dettaglio economico. L'operazione è idempotente: lo stesso mese viene aggiornato e non duplicato.

Il servizio \`bolletta_luce_italia.registra_bolletta\` rimane disponibile per un inserimento essenziale con consumo totale e importo.

## Migrazione dalla versione 0.3

La migrazione è automatica:

- la configurazione precedente diventa il contratto iniziale;
- l'identificativo della configurazione non cambia;
- sensori ed entità mantengono i propri identificativi;
- bollette e stime archiviate rimangono nello stesso storage;
- la versione dello storage non viene incrementata per evitare perdite di dati.

## Ricarica auto

La funzione è disattivata per impostazione predefinita. Quando viene attivata richiede almeno i kWh mensili della wallbox prelevati dalla rete. I kWh provenienti dal fotovoltaico sono facoltativi.

Le quote fisse non vengono attribuite all'auto salvo attivazione dell'opzione dedicata.

## Limiti

- La ripartizione di un mese di transizione usa una proporzione giornaliera dei consumi mensili; le bollette reali importate restano il riferimento definitivo.
- CdispD e componenti ARERA devono essere aggiornati dalle opzioni quando cambiano.
- La card Lovelace dedicata verrà sviluppata dopo la validazione del motore dei contratti.
- L'integrazione è destinata alle forniture elettriche domestiche italiane.

## Versionamento

Il progetto usa il versionamento semantico e tag nel formato \`vMAJOR.MINOR.PATCH\`. Ogni versione è documentata nel registro delle modifiche.

## Licenza

Distribuito con licenza MIT.
