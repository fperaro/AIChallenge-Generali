# Recap progetto AI Challenge – Vita Sicura

Dec 15, 2026 · @Francesco

## Il tipo di lavoro

Costruiamo un sistema che trasforma le 1.485 Next Best Action (NBA) del kit in un piano di 4 settimane per i 6 consulenti di Vita Sicura. Il piano rispetta tutte le regole del kit, dà un valore anche alle attività che non vendono subito, spiega le proprie scelte e si ricalcola quando il consulente lo modifica.

- **Challenge:** AI Challenge AIDA 2027, Master in AI & Data Analytics for Business (Milano-Bicocca), caso Generali sulla compagnia fittizia Vita Sicura. Dati tutti simulati. Kickoff il 4 dicembre 2026.
- **Stream scelto:** stream 2, pianificazione delle agende. Un modello statistico dello stream 3 (prodotti e segmenti) fa da motore di valore, non da progetto a sé.
- **Cosa chiede il brief:** agende utili e fattibili, un consulente che capisce e modifica il piano, un confronto con una modalità di riferimento «a parità di clienti, risorse e ipotesi». Non serve massimizzare le vendite nel breve: le attività informative contano anche senza produzione immediata.
- **Dati:** 6 consulenti (A01–A06), 24 zone tra Ferrara e Ravenna, orizzonte di 20 giorni lavorativi (11/01–05/02/2027), 240 appuntamenti già fissati e non spostabili.
- **Impegno:** 3 persone, circa 10 ore a settimana ciascuno per 3 settimane (≈ 90 ore-persona).

Lo schema è «predict-then-optimize»: un modello prevede il valore di ogni NBA, un risolutore (es. CP-SAT di OR-Tools) costruisce il piano, un LLM fa da interfaccia con il consulente. Non sostituiamo il risolutore con un LLM o con il reinforcement learning.

| Blocco | Responsabile | Cosa produce | Tappe |
| --- | --- | --- | --- |
| A · Ottimizzatore | Dario | Piano greedy di riferimento, risolutore sulle 4 settimane, `ripianifica()`, simulazione, scenari sulle regole | 1, 2, 5, 8 (ciclo), 9 |
| B · Valore delle NBA | Francesco | `nba_valori.csv` (valore atteso e prudente, in contributo economico €; prima versione pronta il 15/12), effetto consulente × prodotto, probabilità degli eventi | 3, 7, 8 (probabilità) |
| C · Interfaccia e racconto | Marta | Mappa e piano per giorno, conferma/rifiuta/sposta, LLM che spiega e traduce frasi in vincoli, slide e demo | 4, 5 (ricalcolo), 6, 10 |

I blocchi si parlano con tre contratti, da non cambiare senza avvisare: `nba_valori.csv` (nba\_id, valore\_atteso, valore\_prudente), `piano.csv` (formato del kit: nba\_id, inizio, modalita, stato) e `ripianifica(piano_corrente, fissati, esclusi, vincoli_extra)`.

## Cosa ci distingue dagli altri gruppi

Il kit porta tutti i gruppi verso lo stesso ottimizzatore con gli stessi numeri, quindi l'ottimizzatore da solo non basta. Ci distinguiamo su cinque punti.

| Punto | Soluzione standard | Cosa facciamo noi |
| --- | --- | --- |
| 1. Valore delle attività informative | Usa solo la produzione attesa: il 48% delle NBA vale 0 € e finisce in fondo alla coda | Riprofilare e approfondire valgono l'informazione che raccolgono: con il bisogno dichiarato l'adesione sale dal 31% fino al 46–56% (offerte storiche). In più ogni colloquio riduce il rischio di abbandono. Tutto in contributo economico € |
| 2. Stima prudente e trasparente | Prende le probabilità come certe | Valore prudente dal bootstrap (quantile 10%), bias di selezione corretto con pesi di probabilità inversa, sensibilità a ogni ipotesi |
| 3. Il consulente al centro | Piano statico o ricalcolato da zero | Chiede «perché?» e riceve una spiegazione; modifica anche a parole («giovedì salto»); il piano si ricalcola tenendo fermo il confermato |
| 4. Prove di robustezza | Un solo piano, sui dati del kit | Simuliamo assenze, rifiuti, esiti delle riprofilazioni e traffico: il piano che si adatta recupera più valore |
| 5. Vincoli rilassati: agende migliori | Accetta l'organizzazione attuale come data | Mostriamo quanto valore in più si ottiene allentando i vincoli commerciali, per esempio assegnando clienti e operazioni ai consulenti più adatti |

### L'idea nuova: rilassare i vincoli di ottimizzazione

Nel kit ogni NBA ha già un consulente assegnato e ogni cliente ha un solo consulente. Sono scelte commerciali, non regole di legge: se le allentiamo, il risolutore può costruire agende migliori. Esempi di scenari:

- **Riassegnare clienti e operazioni al consulente più adatto.** Su Futuro Sicuro A04 e A05 convertono più della media nei dati grezzi, ma quanto resta dopo il partial pooling lo dirà il modello del Blocco B (tappa 7): una prima stima indicava un effetto moderato, non un raddoppio. Spostare a loro le proposte Futuro Sicuro, e ad altri le attività che fanno meglio, aumenta il valore atteso.
- **Riassegnare per zona.** Dare i clienti al consulente con la zona base più vicina riduce i minuti di viaggio e libera tempo per altre NBA.
- **Allentare altre regole commerciali,** come il limite di un'attività per cliente a settimana, per misurarne il costo in euro.

Come lo presentiamo:

1. Il piano principale resta quello che rispetta tutte le regole e passa `agenda.py verifica` con zero errori.
2. Gli scenari rilassati stanno in una sezione separata «What-if», con una tabella «vincolo allentato → € guadagnati, minuti di viaggio risparmiati, costi non stimabili» (cambio di referente per il cliente, relazione, formazione).
3. Non tocchiamo mai consenso, riprofilazione prima di una proposta di investimento, finestre dei clienti, impegni già presi e turni.
4. Il risultato si legge come spunto di organizzazione e affiancamento, non come classifica dei consulenti.

Chi fa cosa **\[IPOTESI da confermare nel gruppo\]:** Dario aggiunge al risolutore le variabili di assegnazione consulente (estensione della tappa 9, scenari sulle regole); Francesco fornisce il valore di ogni NBA per ciascun consulente, grazie all'effetto consulente × prodotto della tappa 7; Marta mostra il confronto prima/dopo nella demo.

Attenzione: il formato `piano.csv` del kit non ha una colonna consulente, quindi il verificatore non può controllare un piano riassegnato. Va controllato con una nostra estensione del verificatore **\[IPOTESI\]**. La tappa 9 vale 5 ore a priorità media e il budget è già a 88 ore su 90: l'idea entra davvero solo se il nucleo è pronto al controllo del 30/12.

## I nostri plus

Il nostro punto di forza è un piano che regge davanti a chi lo valuta: valido per il verificatore ufficiale, misurato in euro e spiegabile al consulente.

- **Risponde punto per punto al brief.** Agende fattibili, consulente che capisce e modifica, confronto con un riferimento a parità di condizioni, valore delle attività informative.
- **Zero errori garantiti.** Ogni piano passa `agenda.py verifica` e usa la formula di viaggio ufficiale, quindi i nostri numeri sono confrontabili con quelli degli altri gruppi.
- **Un confronto chiaro in euro.** Riferimento greedy contro piano ottimizzato, e negli scenari What-if quanto vale allentare ogni vincolo commerciale.
- **Onestà sui limiti.** Stima prudente, bias di selezione corretto e misurato, effetto consulente presentato come spunto di affiancamento. Copre il criterio «solidità del metodo».
- **Business case concreto.** Costi del kit (500 € fissi, 5 € per contatto, 30 € per ora di rete) e proposta di pilota. Copre «valore creato e capacità liberata».
- **Una demo che si vede.** La scena «giovedì salto» mostra l'AI che serve al consulente, non un LLM messo al posto del risolutore.
- **Lavoro in parallelo da subito.** Contratti fissati tra i blocchi: Dario può già usare la prima `nba_valori.csv` del Blocco B (`Francesco/blocco_b/output/`), Marta parte con un piano finto, Francesco solo dai CSV.
- **Regola di riserva già decisa.** Se la catena completa non gira al 30/12, si rinuncia alla simulazione e si presenta un semplice ricalcolo, senza promesse che non possiamo provare.

## Calendario

Si parte mercoledì 16 dicembre e si consegna **mercoledì 20 gennaio 2027**. Il blocco del codice è mercoledì 13/1, sette giorni prima della consegna come vuole il piano. Il controllo più importante resta mercoledì 30/12, che decide se facciamo la simulazione.

| Date | Fase | Chi fa cosa | Controllo a fine fase |
| --- | --- | --- | --- |
| mer 16/12 | Giorno 1 (tappa 0) | Tutti: repository, contratti nel README, regola del piano di riferimento | Contratti scritti |
| gio 17/12 – mer 23/12 | Settimana 1 | Dario: riferimento e ottimizzatore base (tappe 1–2) · Francesco: valore delle NBA (tappa 3) · Marta: interfaccia su piano finto (tappa 4) | **mer 23/12:** il piano di Dario supera il verificatore; Francesco consegna la prima `nba_valori.csv` |
| gio 24/12 – dom 27/12 | Pausa di Natale | — | — |
| lun 28/12 – mer 30/12 | Settimana 2, prima metà | Integrazione (tappa 5), spiegazione del piano (6), effetto consulente (7) | **mer 30/12:** la catena completa gira? Decisione sulla simulazione e sugli scenari con vincoli rilassati |
| gio 31/12 – ven 1/1 | Pausa di Capodanno | — | — |
| sab 2/1 – mar 5/1 | Settimana 2, seconda metà | Simulazione (tappa 8, se approvata), scenari sulle regole (tappa 9) | **mar 5/1:** primi risultati |
| mer 6/1 | Epifania | — | — |
| gio 7/1 – mar 12/1 | Margine e completamento | Chiusura di simulazione e scenari What-if con vincoli rilassati (solo se il nucleo era pronto il 30/12), correzione degli imprevisti | **mar 12/1:** metriche finali e risultati What-if |
| mer 13/1 | Blocco del codice | — | Nessuna funzionalità nuova da qui |
| gio 14/1 – mar 19/1 | Settimana 3 (tappa 10) | Tutti, guida Marta: business case, slide, prove della demo | **ven 15/1** prima prova; **lun 18/1** seconda prova su un altro computer; **mar 19/1** ultime correzioni |
| mer 20/1 | Consegna | — | — |

- La settimana 2 ha circa 5 giorni utili invece di 7. Ognuno dice entro il 23/12 in quali giorni delle feste è disponibile **\[IPOTESI\]**.
- I giorni dal 7 al 12/1 sono margine per gli imprevisti (il budget è 88 ore su 90), non spazio per funzionalità nuove. Gli scenari con vincoli rilassati ci entrano solo se il nucleo è pronto.
- **Se al 30/12 la catena non gira:** si salta la simulazione, il ricalcolo si presenta come semplice revisione e il margine serve a chiudere il nucleo.

Calendario completo: `organizzazione/calendario.md` nella cartella del progetto.

## Questioni aperte e ipotesi

Queste sono note interne al gruppo, da chiarire con le informazioni che arrivano dal master.

- [ ] Formato della consegna finale (la data è mercoledì 20/1/2027).
- [ ] Pesi dei criteri di valutazione (ragionamento business, solidità del metodo, valore creato): li trattiamo come equivalenti **\[IPOTESI\]**.
- [ ] Modalità del piano diversa da quella della NBA: il verificatore non lo controlla. La trattiamo come vincolo; al massimo diventa uno scenario What-if.
- [ ] Quanti gruppi hanno scelto lo stream 2.
- [ ] Quali vincoli rilassare negli scenari What-if e come verificare un piano con consulenti riassegnati: da decidere tra Dario e Francesco entro il 30/12 **\[IPOTESI\]**.

Fonti: Piano di progetto (PDF, 15/12/2026), Contesto progetto per i colleghi, `organizzazione/calendario.md`, documento della challenge Generali × Bicocca, decisioni del Blocco B (`Francesco/blocco_b/DECISIONI.md`).
