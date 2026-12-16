# Blocco B · Valore delle NBA: decisioni prese

Responsabile: Francesco. Versione del 16 dicembre 2026, pomeriggio (prima stesura il 15/12), sessioni di lavoro con Claude.
Questo file sostituisce la bozza del 15/12 mattina, che era stata azzerata.

Le voci sono di tre tipi:
- **Decisa da Francesco:** scelta presa esplicitamente in sessione.
- **Scelta di implementazione:** fatta scrivendo il codice, coerente con le decisioni; si può rivedere.
- **[IPOTESI]:** un numero che i dati non danno. Si cambia in un solo punto (`IPOTESI` in `comune.py`) e la sua influenza è misurata in `output/sensibilita.csv`.

## 0. Cosa è stato fatto, in ordine

1. **15/12, esplorazione:** lettura dei 7 CSV e della Guida; struttura dei dati e stranezze (712 NBA a 0 €, 138 prerequisiti, consenso 0 solo su attività informative).
2. **15/12, impostazione del valore:** unità in contributo economico, importanza del cliente, consenso (D1–D4, D7).
3. **15/12, modelli:** prove di adesione, premio e abbandono; ricerca di altro segnale nei materiali (Nova, dashboard, documenti Generali) e circa 30 variabili nuove; scelta della logistica (D5–D6). Prima `nba_valori.csv` su main.
4. **16/12, confronto sul valore:** metrica del contributo catturato; interazioni e prior provate e scartate (D12–D14).
5. **16/12, bias di selezione:** modelli delle scelte della rete e logistica pesata (D15). Nuova `nba_valori.csv`.

## 1. A cosa serve il Blocco B

Le 1.485 NBA valgono circa 1.130 ore di lavoro, contro circa 960 ore di turni (che contengono già impegni e viaggi). L'ottimizzatore di Dario deve quindi scegliere quali NBA fare. Il Blocco B gli dà un numero per NBA: `nba_valori.csv` con `nba_id, valore_atteso, valore_prudente` in euro (contratto invariato).

## 2. Decisioni

| # | Decisione | Tipo |
|---|---|---|
| D1 | **L'unità è il contributo economico in euro** (premio × `coeff_contributo_primo_anno` di prodotti.csv), non la produzione. La produzione è il volume di premi, in gran parte soldi del cliente; il contributo è ciò che la compagnia guadagna. Esempio: FS da 23.700 € → 427 € di contributo; CS da 436 € → 39 €. In produzione FS vale circa 55 volte CS, in contributo circa 11 volte. | Decisa da Francesco |
| D2 | **Il valore di una NBA tiene conto della probabilità di adesione, dell'importanza del cliente e del valore delle attività informative**, tutto in euro, così l'ottimizzatore somma i valori senza pesi arbitrari. | Decisa da Francesco |
| D3 | **Importanza del cliente = rischio di abbandono × valore del suo portafoglio**: perdere un cliente piccolo pesa meno. | Decisa da Francesco |
| D4 | **Consenso marketing = 0: nessuna penalità aggiuntiva.** Nei dati questi clienti (122, con 148 NBA) hanno solo APPROFONDIRE e RIPROFILARE, nessuna PROPORRE. Il valore dell'informazione si moltiplica per la probabilità di recuperare il consenso nel colloquio [IPOTESI 30%]. Non vale zero: il colloquio può recuperare il consenso e riduce l'abbandono. | Decisa da Francesco |
| D5 | **I pesi vengono da modelli statistici**, non da scelte a mano: tre modelli, uno per ingrediente (sezione 3). | Decisa da Francesco |
| D6 | **Modello di adesione = regressione logistica**, con random forest e gradient boosting come controllo. Sono equivalenti (vedi sezione 4); la logistica dà probabilità ben calibrate e coefficienti leggibili, utili per spiegare il piano al consulente (Blocco C). Il documento Generali chiede un «approccio statistico o inferenziale semplice e motivato». | Decisa da Francesco |
| D7 | **Durata e viaggi non entrano nel valore.** Il rapporto valore/tempo lo calcola l'ottimizzatore: metterlo anche qui lo conterebbe due volte. | Proposta accettata |
| D8 | **Il valore delle proposte sbloccate da una RIPROFILARE non si somma al suo valore.** Lo cattura già l'ottimizzatore con il vincolo di prerequisito (la proposta vale solo se la riprofilazione è nel piano). È riportato a titolo informativo in `valore_sbloccato_info`. | Scelta di implementazione |
| D9 | **Il valore della relazione di un cliente si divide in parti uguali tra le sue NBA**, per non contarlo più volte se l'ottimizzatore ne sceglie più d'una. | Scelta di implementazione |
| D10 | **Valore prudente = quantile 10% del valore atteso su 200 ricampionamenti bootstrap** dei dati storici (i tre modelli vengono ristimati ogni volta). Misura l'incertezza delle stime, non quella delle ipotesi. | Scelta di implementazione |
| D12 | **I modelli si confrontano sul valore, non solo sull'AUC:** quota del contributo realmente raccolto nelle offerte storiche se si fossero fatte solo le migliori secondo il modello (`confronto_modelli.py`). È la misura che conta per l'ottimizzatore. | Decisa da Francesco (16/12) |
| D13 | **Niente interazioni prodotto × caratteristiche nel modello di adesione.** Provate con penalità di forza diversa: non migliorano né l'AUC né il valore catturato, e nella validazione temporale peggiorano (0,831 contro 0,844). | Decisa sui risultati (16/12) |
| D14 | **Nessuna prior informativa sul modello di abbandono, per ora.** Prior gaussiane più forti non alzano l'AUC (0,56), restringono solo l'intervallo di rischio (da 2–16% a 5–8% all'anno). Con 223 chiusure e 10 variabili le stime sono già stabili. Una prior torna utile nel modello gerarchico della tappa 7, per i sottogruppi piccoli. | Decisa sui risultati (16/12) |
| D15 | **Correzione del bias di selezione con pesi di probabilità inversa.** La logistica di adesione è pesata: ogni offerta conta in proporzione inversa a quanto era probabile che la rete la facesse (a quel cliente, in quel mese, con quel prodotto). Rende le probabilità valide per tutti i clienti, non solo per quelli che la rete sceglie di solito. | Decisa da Francesco (16/12) |
| D11 | **Effetto consulente rinviato alla tappa 7.** Nei dati grezzi su FS A04 e A05 aderiscono al 38–40% contro il 23–30% degli altri. Il consulente non è nelle offerte: è ricavato dall'assegnazione attuale. Per ora non entra nel modello. | Scelta di implementazione |

## 3. Come si calcola il valore

```
valore_atteso = valore_commerciale + valore_informazione + valore_relazione
```

**Valore commerciale (solo PROPORRE)** = p(adesione) × premio medio del prodotto × coefficiente di contributo.
- p(adesione) viene dal modello 1, con le variabili disponibili *prima* del colloquio: bisogno e orizzonte dichiarati non esistono ancora, e si usa lo stato «non dichiarato», presente anche in 357 offerte storiche. Il mese è gennaio–febbraio, come il periodo del piano.
- Il premio medio viene dal modello 2.

**Valore dell'informazione (RIPROFILARE e APPROFONDIRE).** Il colloquio fa emergere il bisogno del cliente, e una proposta mirata a un bisogno dichiarato aderisce molto di più. Nelle offerte: 31% se il prodotto non corrisponde al bisogno, 40% se corrisponde solo nel profilo, 46% se corrisponde solo al bisogno dichiarato, 56% se corrisponde a entrambi (45 offerte).
```
valore_informazione = offerte/anno × anni [IPOTESI 1] × Σ_prodotti peso × Δp × contributo
```
- Δp = p(adesione con bisogno dichiarato coerente) − p(adesione oggi), dal modello 1.
- peso: 1 sul prodotto che risponde al bisogno prioritario del profilo; se manca o è ASSISTENZA, il mix dei bisogni dichiarati nello storico.
- offerte/anno per cliente = 0,94 (1.800 offerte, 1.000 clienti, 23 mesi).
- × probabilità di recupero del consenso [IPOTESI 30%] se il consenso è 0.

**Valore della relazione (tutte le NBA)** = Σ_polizze del cliente (rischio annuo di chiusura × margine annuo) × anni di margine persi [IPOTESI 3] × riduzione del rischio grazie al colloquio [IPOTESI 15%], diviso per il numero di NBA del cliente.
- Il rischio annuo di chiusura viene dal modello 3.
- Margine annuo [IPOTESI]: per FS, RC e PS costo di gestione annuo × valore accumulato; per SP e CS premio annuo × coefficiente di contributo.

## 4. I tre modelli e cosa dicono i dati

Risultati completi in `output/validazione.txt` e `output/coefficienti_*.csv`.

**Modello 1 · Adesione** (logistica sulle 1.800 offerte, adesione media 34,7%).
- Variabili che contano (p < 0,1): bisogno dichiarato coerente con il prodotto (+), bisogno del profilo coerente (+), orizzonte dichiarato più lungo del minimo (+), SP proposto a over 60 (+, 55% contro 33%), sinistro negli ultimi 6 mesi (+), cliente senza polizze attive (−), gennaio–febbraio (−).
- Variabili che non contano: consulente, offerte precedenti, valore del portafoglio, propensione al rischio, budget, nucleo familiare.
- **Correzione del bias di selezione (D15).** Due modelli descrivono le scelte della rete: (a) a chi fa un'offerta in un mese, con una logistica sul pannello cliente-mese; (b) quale prodotto propone, con un logit multinomiale. Peso = probabilità media / probabilità stimata, troncato all'1–99%. Cosa è emerso (`output/bias_selezione.txt`): chi riceve un'offerta è quasi casuale (AUC 0,52); la scelta del prodotto dipende soprattutto dai limiti di età (nessun PS dopo i 64 anni). I pesi vanno da 0,46 a 2,07, con un campione efficace di 1.612 offerte su 1.800. I coefficienti cambiano poco: la classifica delle NBA con e senza correzione ha correlazione di rango 0,997, e il valore totale scende del 7%.
- AUC (0,5 = caso): logistica 0,612, random forest 0,626, gradient boosting 0,603 in validazione incrociata. Nella validazione temporale (stima fino a febbraio 2026, prova su 619 offerte successive): logistica 0,584, random forest 0,587. Il quinto di offerte più promettenti aderisce al 49%, il meno promettente al 24%, e le probabilità sono ben calibrate.
- Limite: il segnale è debole e i modelli più complessi non fanno meglio. I dati sono simulati con poche regole: crediamo che il limite sia nei dati e non nel metodo.

**Modello 2 · Premio** (625 polizze nate da offerte accettate). Il prodotto da solo spiega il 93,6% della varianza del log-premio; età, budget, rischio e canale non aggiungono niente. Anche `produzione_attesa_90g_eur` di nba.csv dipende solo dal prodotto. Premio atteso = media del prodotto (`output/premio_per_prodotto.csv`).

**Modello 3 · Abbandono** (logistica mensile su 41.099 polizza-mesi, 223 chiusure tra riscatti totali e disdette). Tasso di chiusura di circa il 6,3% annuo, quasi uguale per tutti (AUC 0,56). Segnali deboli: canale banca e portafoglio iniziale (+). Quindi l'importanza del cliente è in pratica proporzionale al margine del suo portafoglio.
- Nota di metodo: le polizze del cliente vanno contate a inizio mese. Contarle a fine mese usa un'informazione futura e gonfia l'AUC a 0,74.

**Confronto sul valore** (`output/confronto_modelli.txt`). Facendo solo il 50% di offerte migliori:
- a caso si raccoglie il 50% del contributo;
- ordinando solo per prodotto (come fa la produzione attesa del kit) l'**80%**;
- con la logistica l'**82%** (81% con la correzione del bias), e l'**84%** contro l'81% nella validazione temporale.
- La versione corretta va leggermente peggio sullo storico. È atteso: lo storico è proprio il campione selezionato dalla rete, mentre la correzione punta a valere per tutti i clienti delle NBA.

Il grosso lo fa il prodotto, perché FS ha il contributo più alto. Il modello aggiunge valore soprattutto *dentro* ogni prodotto: la metà migliore aderisce molto più della peggiore (PS 40% contro 21%, SP 52% contro 30%, FS 38% contro 23%), ed è questo che serve a scegliere tra NBA dello stesso prodotto.

## 5. Risultati (prima versione di `nba_valori.csv`)

| Azione | NBA | Valore atteso medio | Valore prudente medio | Totale atteso |
|---|---|---|---|---|
| PROPORRE | 773 | 45,9 € | 35,0 € | 35.469 € |
| APPROFONDIRE | 434 | 16,2 € | 10,4 € | 7.014 € |
| RIPROFILARE | 278 | 15,2 € | 9,8 € | 4.238 € |

(versione del 16/12, con la correzione del bias di selezione; totale 46.721 €)

- Nessuna NBA vale 0. Le attività informative valgono il 24% del totale, e il 39% di loro vale più della proposta CS mediana.
- La correlazione di rango con `produzione_attesa_90g_eur` è 0,69: la classifica cambia parecchio.
- **Sensibilità** (`output/sensibilita.csv`): cambiare riduzione dell'abbandono, anni persi o recupero del consenso lascia la classifica quasi uguale (correlazione di rango ≥ 0,97). L'ipotesi che pesa di più è l'orizzonte del valore dell'informazione: con 2 anni invece di 1 la classifica ha correlazione 0,90 e le attività informative salgono al 36% del totale.

## 6. Limiti dichiarati

- **Bias di selezione:** corretto con pesi di probabilità inversa (D15), ma solo per le caratteristiche osservate. Se la rete sceglieva in base a informazioni che non sono nei dati (per esempio una conversazione), quella parte resta.
- **Profilo «dal futuro»:** il profilo è quello al 30/11/2026, anche per le offerte vecchie. La validazione temporale ne tiene conto in parte.
- **Effetto del colloquio sull'abbandono non stimabile:** nello storico non ci sono le visite. È un'ipotesi con sensibilità.
- I clienti di Nova (`clients.json`, 39 clienti di Milano) non si collegano ai nostri e non sono usati.

## 7. Prossimi passi possibili

- Modello gerarchico bayesiano per prodotto (con prior), insieme all'effetto consulente della tappa 7.
- Profilo usato solo per le offerte successive alla sua data (eliminare il «profilo dal futuro»).

- Rivedere con Dario come usa `valore_prudente` e il vincolo di prerequisito (D8).
- Tappa 7: effetto consulente × prodotto (D11).
- Tappa 8: probabilità degli eventi per la simulazione (adesione dal modello 1, esito delle riprofilazioni).
