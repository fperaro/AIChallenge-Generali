# Vita Sicura · Guida ai dati

Scegliete lo stream nella consegna. La cartella **nova-AI-vita-sicura** contiene l'assistente virtuale della rete di Vita Sicura, chiamato Nova. La cartella **dati** contiene sette CSV con intestazione, separatore virgola, decimali con il punto e codifica UTF-8. Potete aprirli con un foglio di calcolo o con lo strumento che preferite.

| File in dati | Una riga rappresenta |
|---|---|
| profilazione_clienti.csv | Un cliente e l’ultima profilazione disponibile al 30/11/2026  |
| portafoglio_mensile.csv | Una polizza in un mese, con cliente e prodotto  |
| offerte.csv | Una proposta commerciale storica con esito a 30 giorni  |
| prodotti.csv | Un prodotto del catalogo, con condizioni e coefficiente economico convenzionale  |
| nba.csv | Un’azione candidata per un cliente, affidata a un consulente | |
| agenda_rete.csv | Una fascia di lavoro, un impegno già preso o una disponibilità del cliente  |
| imprese_pilota.csv | Un’impresa e il sito considerato nel pilota  |
Le chiavi per collegare le tabelle sono **cliente_id**, **prodotto_id** e **consulente_id**. Tutti i dati sono simulati.

## Conoscere il cliente

I clienti hanno un identificativo stabile, data di nascita, data di inizio relazione, consulente e zona assegnati. Latitudine e longitudine indicano il centro della zona. Il canale preferito descrive la modalità di contatto, il consenso marketing vale 1 o 0. La base clienti comprende anche chi ha cessato tutti i contratti. Per selezionare i clienti attivi cercate almeno una polizza attiva a fine novembre 2026.

**profilo_aggiornato_il** data le sole dichiarazioni del profilo. Se manca, nessuna scheda è disponibile. Anche una scheda datata può contenere risposte parziali. Il vuoto significa «informazione non disponibile». Nelle colonne numeriche uno zero esplicito è una risposta. I profili meno recenti sono in media meno completi.

| Campo del profilo | Interpretazione |
|---|---|
| bisogno_prioritario, bisogno_secondario | Esigenze espresse dal cliente. Le categorie sono risparmio, investimento, previdenza, salute, casa e assistenza. Un bisogno secondario vuoto può richiedere una domanda. |
| propensione_rischio | Tolleranza dichiarata alle oscillazioni, espressa come bassa, media o alta. La capacità economica di sostenere perdite richiede una verifica propria. |
| orizzonte_anni | Anni per cui il cliente dichiarava di poter impegnare risorse al momento della profilazione. |
| budget_mensile_fascia_eur | Fascia della somma mensile che il cliente dichiara di poter destinare complessivamente a risparmio e protezione. Le fasce sono 0–49, 50–149, 150–299 e 300+ euro. Per un premio unico occorre conoscere anche la liquidità disponibile. |
| tipo_nucleo, numero_componenti, figli_a_carico_nel_nucleo | Struttura del nucleo, persone conviventi incluso il cliente e numero di figli a carico conviventi. Le dichiarazioni descrivono il singolo cliente. Non consentono di ricostruire legami fra clienti del portafoglio. |

## Leggere portafoglio, offerte e catalogo

Lo storico va da dicembre 2024 a novembre 2026. **polizza_id + mese** identifica una riga. I campi di contratto si ripetono ogni mese. **premi_totali_eur** include gli aggiuntivi, **liquidazioni_eur** include i riscatti. Il valore a fine mese è uno stock. Per i prodotti di accumulo il saldo finale è pari a saldo iniziale più premi e rendimento, meno costi prelevati e liquidazioni. Salute e Casa hanno valore di accumulo zero e possono registrare sinistri. **attiva_fine_mese** indica lo stato in quel mese. Dopo la cessazione il contratto esce dalla serie.

La dashboard applica filtri per prodotto, provincia, canale distributivo, coorte di sottoscrizione ed età al 30/11/2026.

**offerte.csv** include proposte accettate e rifiutate. **adesione_30g** vale 1 o 0 e diventa osservabile a **esito_disponibile_il**. Quando c’è stata adesione, **polizza_emessa_id** permette di seguire il contratto. Definite il tasso di adesione sulle offerte presentate e considerate la selezione operata dalla rete. Per evitare duplicazioni, aggregate lo storico per polizza o cliente prima di collegarlo alle offerte.

In **prodotti.csv**, le età sono limiti all’ingresso, **quota_gestione_separata** è una frazione da 0 a 1 e i campi con suffisso **pct** esprimono punti percentuali. Il coefficiente di contributo del primo anno si moltiplica per **premio_riferimento_eur**, preso una sola volta per polizza. La base è il premio unico per Futuro Sicuro e il premio annuo (i.e. ricorrente) per gli altri prodotti. Il contributo convenzionale incorpora i costi ordinari. Per una campagna potete assumere 500 euro di costo fisso, 5 euro per contatto e 30 euro per ora aggiuntiva della rete.

## Costruire e rivedere il piano

In **agenda_rete.csv**, filtrate **ORARIO_RETE** per vedere i turni e la zona di partenza e rientro, **IMPEGNO** per gli appuntamenti da preservare e **DISPONIBILITA_CLIENTE** per le finestre comunicate. I turni sono al mattino e al pomeriggio. I viaggi e gli appuntamenti devono rientrare nell’orario lavorativo. Dove non sono registrate finestre, l’orario va verificato con il cliente.

In **nba.csv**, durata, consulente, finestra, eventuale prerequisito e produzione attesa a 90 giorni sono dati. 

In presenza il consulente raggiunge la zona del cliente, da remoto resta nell’ultima posizione. Nella stessa zona il tempo di viaggio è zero. Tra zone calcolate la distanza in km come radice di [(111 × differenza di latitudine)² + (79 × differenza di longitudine)²]. Moltiplicate per 1,3, assumete una velocità di 35 km/h, aggiungete 8 minuti e arrotondate ai 5 minuti superiori. Le coordinate dei centri di zona sono nel CSV dei clienti.

**Il piano del gruppo** è un CSV salvato da voi, con quattro colonne: **nba_id, inizio, modalita, stato**. L’inizio usa il formato locale 2027-01-11T11:30, la modalità PRESENZA o REMOTO. Salvate le proposte come PROPOSTO. Il consulente può cambiare orario, confermare con CONFERMATO o escludere con RIFIUTATO e salvare la revisione nello stesso file. I vincoli si verificano sul piano attivo. Gli impegni iniziali restano in agenda.

Il supporto facoltativo **strumenti/agenda.py** usa Python 3.10+ e la libreria standard. Non è necessario per la realizzazione del vostro progetto. Se volete, dalla cartella estratta, con il vostro piano salvato come piano.csv:

```sh
python strumenti/agenda.py verifica piano.csv
python strumenti/agenda.py leggi piano.csv --consulente A01 --settimana 2027-01-11
```

L’assegnazione agli slot e il confronto con un piano di riferimento spettano al gruppo.

Il quadro normativo per la copertura assicurativa sulle imprese - per l'ultimo stream - e le FAQ MIMIT sono in bibliografia nella consegna. Per eventuali estensioni, [Registro Imprese](https://www.registroimprese.it/it/elenchi-di-imprese) descrive il servizio di elenchi e [ISPRA](https://www.isprambiente.gov.it/it/archivio/notizie-e-novita-normative/notizie-ispra/2025/05/con-idrogeo-puoi-sapere-se-il-territorio-dove-vivi-e-a-rischio-frane-e-alluvioni) presenta le mappe di frane e alluvioni.

## Schede dei cinque prodotti

Condizioni di riferimento al 30 novembre 2026.

### FS — Futuro Sicuro

Multiramo a premio unico, minimo 5.000 euro; ingresso 18–85 anni. Orizzonte minimo didattico 10 anni. Composizione standard: 50% gestione separata, 50% fondi. Costo d’ingresso 1,5%, gestione annua 1,2%; lo storico contabilizza costi semplificati.

Obiettivo: investimento di risorse già disponibili su un orizzonte lungo. La componente in fondi è esposta a oscillazioni; la componente in gestione separata è separata concettualmente e la sua garanzia non si estende all’intero contratto. Ai fini della challenge assumiamo tutela del capitale della sola componente in gestione separata al termine dell’orizzonte contrattuale, al netto dei costi; il riscatto anticipato non assicura il recupero del premio versato. Versamenti aggiuntivi possibili; confrontare liquidità necessaria e capacità di sostenere variazioni di valore. In caso di decesso la prestazione didattica è il valore del contratto. Nessuna maggiorazione o bonus da calcolare.

### RC — Risparmio Costante

Ramo I a premi ricorrenti, impegno minimo annuo 600 euro, equivalente mensile 50 euro; ingresso 18–80 anni. Orizzonte minimo didattico 10 anni. Gestione separata 100%. Costo d’ingresso 2%, gestione annua 0,9%.

Obiettivo: accumulo graduale. Versamenti aggiuntivi possibili. Per il caso si possono sospendere i versamenti futuri senza penale aggiuntiva; restano i costi ordinari e l’eventuale impatto sul capitale finale. Il riscatto anticipato può avere valore inferiore ai premi versati. Assumiamo tutela del capitale a termine al netto dei costi; non un rendimento certo da promettere. In caso di decesso prestazione pari al valore del contratto. Il generatore usa un conto di accumulo semplificato, non una proiezione attuariale.

### PS — Pensione Serenità

Piano Individuale Pensionistico: impegno annuo minimo 600 euro, equivalente mensile 50 euro; ingresso 18–64 anni. Orizzonte didattico minimo 10 anni, da confrontare con il progetto previdenziale. Composizione standard semplificata: 30% gestione separata e 70% fondi. Costo d’ingresso 1%, gestione annua 1,1%.

Obiettivo: integrazione previdenziale. Prestazioni e accesso alle risorse sono soggetti alle specifiche regole della previdenza complementare; per la challenge non si calcolano fiscalità, anticipazioni, riscatti speciali o coefficienti di rendita. Gli importi di uscita dello storico sono aggregati didattici: non permettono di inferire diritti individuali. Il capitale non è immediatamente equivalente a reddito pensionistico. Se serve un confronto, dichiarare ipotesi aggiuntive, senza presentare rendimenti o pensioni come certi.

### SP — Salute Protetta

Copertura sanitaria annuale; ingresso 18–75 anni. Premio annuo didattico da 300 euro; premio effettivamente osservato in polizza. Copre spese ammesse per ricoveri, interventi, diagnostica e terapie, fino a 20.000 euro annui, con quota a carico del cliente del 10%. Per semplicità il caso non modella carenze o accertamenti sanitari: per un lancio reale sarebbero da definire.

Obiettivo: sostenere spese sanitarie coperte. Non è una copertura LTC né garantisce accesso illimitato a prestazioni o servizi domiciliari. Opzioni come dentale e servizi digitali possono essere oggetto di proposta; non sono già incluse nei dati base. Le liquidazioni storiche sono sinistri, non riscatti di un capitale accumulato.

### CS — Casa Serena

Copertura annuale abitazione e famiglia; ingresso del contraente 18–85 anni. Premio annuo didattico da 180 euro. Il pacchetto base assume protezione dell’abitazione per incendio e alcuni danni, responsabilità civile e assistenza domestica entro limiti della scheda di caso: 150.000 euro per fabbricato, 20.000 euro per contenuto e 100.000 euro RC. Non si stima un prezzo tecnico dai massimali.

Obiettivo: protezione dell’abitazione e del nucleo. Non è una copertura dei rischi catastrofali dei beni d’impresa e non va usata per dimostrare l’adempimento Cat Nat di una PMI. Le liquidazioni storiche sono sinistri. Non fornisce un capitale pensionistico o una rendita per non autosufficienza.
