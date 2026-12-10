# Registro delle modifiche

Tutte le modifiche rilevanti di Bolletta Luce Italia sono documentate in questo file.

Il progetto usa il versionamento semantico e i tag nel formato \`vMAJOR.MINOR.PATCH\`.

## [0.4.0] - 2026-12-11

### Aggiunto

- Contratti multipli con fornitore, offerta e data di decorrenza passata o futura.
- Selezione del contratto da modificare nell'Options Flow.
- Attivazione automatica del contratto valido nella data corrente.
- Ripartizione giornaliera dei mesi a cavallo di due contratti.
- Backup preventivo delle stime prima del ricalcolo, con conservazione delle ultime tre copie.
- Sensori Contratto attivo, Prossimo contratto, Contratti configurati e Riepilogo bolletta.
- Attributi con elenco contratti, archivio delle stime e risultato dell'ultimo ricalcolo.
- Test automatici del motore contratti e della ripartizione mensile.

### Modificato

- Config flow iniziale esteso a sei pagine con decorrenza del primo contratto.
- Options Flow esteso a sette pagine per selezionare, aggiungere o sostituire un contratto.
- Le bollette reali importate sono escluse dal ricalcolo.
- Le configurazioni 0.3 vengono migrate automaticamente in un contratto iniziale senza cambiare storage o identificativi.
- Il calcolatore supporta periodi frazionari e combinazione di più contratti nello stesso mese.
- Aggiunta al coordinatore la fotografia delle sorgenti e del contratto utilizzato.

### Sicurezza dei dati

- Nessun dato personale, indirizzo di fornitura, POD o identificativo contrattuale è incluso nel repository.
- La versione dello storage resta invariata per conservare lo storico esistente.

## [0.3.0] - 2026-11-10

### Aggiunto

- Servizio \`bolletta_luce_italia.importa_storico\` per inserire o aggiornare più bollette mensili con un'unica chiamata.
- Importazione dei consumi F1, F2 e F3, del periodo di fatturazione e del dettaglio economico facoltativo.
- Sensori per totale confrontabile, totale energia senza RAI, canone RAI, bonus e sconti, totale da pagare e numero di bollette archiviate.
- Archivio delle bollette importate esposto come attributo del relativo sensore.

### Modificato

- L'importazione è idempotente: una bolletta già presente viene aggiornata in base al mese senza creare duplicati.
- Il confronto con la stima usa il totale della bolletta più il RAI, mantenendo separati bonus, crediti e importo effettivamente pagato.
- Gli esempi pubblici usano esclusivamente valori neutri e non contengono dati reali.

## [0.2.3] - 2026-11-10

### Corretto

- Estesa la precisione libera a tutti i campi numerici decimali del config flow e delle opzioni.
- Conservato il passo intero esclusivamente per il numero delle rate RAI.

## [0.2.2] - 2026-11-10

### Corretto

- Risolto l'errore durante l'apertura della seconda pagina del config flow.
- Adeguata la precisione numerica ai requisiti di Home Assistant.

## [0.2.1] - 2026-11-10

### Aggiunto

- Icona brand locale e versione ad alta risoluzione.

### Corretto

- Aumentata la precisione dei campi tariffari.

## [0.2.0] - 2026-11-10

### Aggiunto

- Configurazione e Options Flow multipagina.
- Applicazione immediata senza riavviare Home Assistant.

## [0.1.1] - 2026-11-10

### Corretto

- Risolto l'errore 400 del config flow.

## [0.1.0] - 2026-11-10

### Aggiunto

- Prima versione installabile di Bolletta Luce Italia.
