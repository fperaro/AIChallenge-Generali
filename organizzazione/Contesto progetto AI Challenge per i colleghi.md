# Contesto del progetto: AI Challenge AIDA 2027 · Vita Sicura

> **Come usare questo file.** Leggetelo per allinearvi, oppure incollatelo all'inizio di una conversazione con un assistente AI (Claude, ChatGPT…), insieme al file `Guida_al_kit.md` del kit, prima di chiedergli aiuto sul vostro blocco. Contiene decisioni già prese: chiedete all'assistente di rispettarle.
> Versione del 15 dicembre 2026 (aggiornata con le decisioni del Blocco B del 15–16/12). Il piano completo è nel PDF `Piano di progetto AI Challenge Vita Sicura.pdf`.

## Parte 1 · Cosa vogliamo fare

### Il progetto in una frase

Un sistema che trasforma le 1.485 Next Best Action (NBA) del kit in un piano di 4 settimane per i 6 consulenti: rispetta tutte le regole del kit, dà un valore anche alle attività che non vendono subito, spiega le proprie scelte e si ricalcola quando il consulente lo modifica.

### Contesto

- Master in AI & Data Analytics for Business (Milano-Bicocca), caso Generali sulla compagnia **fittizia** Vita Sicura. Dati tutti simulati.
- Abbiamo scelto lo **stream 2 (pianificazione delle agende)**, con un modello statistico dello **stream 3** come motore di valore (non come progetto autonomo).
- Il brief chiede: agende utili e fattibili, il consulente che capisce e modifica il piano, confronto con una modalità di riferimento "a parità di clienti, risorse e ipotesi". Dice anche che non serve massimizzare le vendite nel breve: le attività informative sono utili anche senza produzione immediata.
- Gruppo di 3 persone, circa 10 ore a settimana ciascuno per 3 settimane (≈ 90 ore-persona).

### Che cosa ci distingue

Il kit porta tutti i gruppi verso lo stesso ottimizzatore. Ci distinguiamo con cinque elementi:

1. **Valore delle attività informative.** Il 48% delle NBA vale 0 € (riprofilare, approfondire). Noi diamo loro un valore: il colloquio fa emergere il bisogno, e una proposta mirata a un bisogno dichiarato aderisce molto di più (dal 31% fino al 46–56% nelle offerte storiche). In più ogni colloquio riduce il rischio di abbandono.
2. **Stima prudente e trasparente.** Valore prudente dal bootstrap (quantile 10%), bias di selezione corretto con pesi di probabilità inversa, sensibilità a ogni ipotesi non stimabile.
3. **Il consulente al centro.** Chiede "perché?" e riceve una spiegazione; conferma, rifiuta o sposta anche a parole ("giovedì salto"); il piano si ricalcola tenendo fermo il confermato.
4. **Prove di robustezza e di business.** Simulazione di assenze, rifiuti, esiti delle riprofilazioni e traffico; costo delle regole commerciali.
5. **Routing system per i viaggi.** Tra le modifiche proposte c'è un sistema di routing al posto del calcolo di viaggio chilometrico del kit (distanza in linea d'aria × 1,3 a 35 km/h).

### Il sistema, dal dato alla decisione ("predict-then-optimize")

| Passo | Che cosa succede | Blocco |
|---|---|---|
| 1. Valore di ogni NBA | Tre modelli statistici: adesione (regressione logistica sulle 1.800 offerte), premio per prodotto, abbandono (logistica mensile sul portafoglio). Valore in contributo economico €. Effetto consulente × prodotto nella tappa 7 | B |
| 2. Piano ottimale | Risolutore (es. CP-SAT di OR-Tools) sulle 4 settimane, a orizzonte mobile; slack con penalità solo sui vincoli morbidi | A |
| 3. Spiegazione | Un LLM risponde a "perché Rossi martedì?" con i numeri del piano | C |
| 4. Revisione | L'LLM traduce frasi in vincoli; il risolutore ricalcola tenendo fermo il confermato | C + A |
| 5. Verifica | Ogni piano passa `agenda.py verifica` con zero errori | A |
| 6. Prova di robustezza | Simulatore a ciclo chiuso: riferimento, piano fisso e orizzonte mobile sugli stessi scenari | A + B |
| 7. Scenari sulle regole | Risolvere con e senza una regola commerciale per misurarne il costo | A |

Il risolutore garantisce che il piano funzioni; l'AI sta in ciò che lo circonda. **Non** sostituiamo il risolutore con un LLM o con il reinforcement learning.

### Decisioni già prese

1. Tutti i numeri principali usano la **formula di viaggio ufficiale** e il verificatore del kit. Il traffico reale entra solo nella simulazione.
2. Il **piano di riferimento** è greedy: NBA in ordine di produzione attesa, ciascuna nel primo slot valido. Si fissa il primo giorno e non si cambia.
3. L'ottimizzatore accetta **appuntamenti fissati ed esclusi** fin dalla prima versione.
4. Le **slack** si usano solo sui vincoli morbidi (carico tra i giorni, quota di attività informative, margine sui viaggi, orari da confermare). Mai sulle regole del kit.
5. Non tocchiamo le regole di legge o di fatto: consenso, riprofilazione prima di una proposta di investimento, finestre dichiarate, impegni, turni. Gli **scenari sulle regole** riguardano solo regole commerciali e stanno in una sezione separata.
6. **Effetto consulente:** nei dati grezzi c'è solo su Futuro Sicuro (A04 e A05 aderiscono al 38–40% contro il 23–30% degli altri). Il consulente non è nelle offerte: è ricavato dall'assegnazione attuale, va dichiarato. Si presenta come spunto di affiancamento, non come classifica. Entra nel modello solo con la tappa 7.
7. Nessuna sezione autonoma prodotto × segmento nella presentazione.
8. **Valore delle NBA (Blocco B, 15/12):** l'unità è il **contributo economico** (premio × coefficiente del primo anno), non la produzione. Valore = probabilità di adesione × contributo + valore dell'informazione (RIPROFILARE/APPROFONDIRE) + quota del valore della relazione (rischio di abbandono × margine del portafoglio). Durata e viaggi non entrano nel valore: li gestisce l'ottimizzatore. Il valore delle proposte sbloccate non si somma alla riprofilazione, perché lo cattura il vincolo di prerequisito. Il modello di adesione si giudica sul contributo che fa raccogliere: scegliendo il 50% di offerte storiche migliori cattura l'82% del contributo (80% ordinando solo per prodotto, 50% a caso); interazioni e prior più forti non migliorano; il bias di selezione è corretto con pesi di probabilità inversa e cambia poco la classifica (correlazione 0,997) (16/12). Dettagli e ipotesi in `Francesco/blocco_b/DECISIONI.md`.

## Parte 2 · La strada per farlo

### Le tappe

| Tappa | Prodotto | Fatta quando… | Chi | Ore | Priorità |
|---|---|---|---|---|---|
| 0. Fondamenta | Repository, lettura della guida, contratti, regola di riferimento | Contratti scritti nel README | Tutti | 2 a testa | Nucleo |
| 1. Riferimento verificato | Caricamento dati, matrice 24×24, piano greedy | Supera il verificatore | A | 5 | Nucleo |
| 2. Ottimizzatore base | 4 settimane, sola produzione a 90 giorni, fissati/esclusi, catene riprofilazione → proposta | Batte il riferimento in € a parità di regole | A | 12 | Nucleo |
| 3. Valore delle NBA | Modello di adesione, valore delle riprofilazioni, stima prudente, sensibilità, nota metodologica | `nba_valori.csv` validato | B | 12 | Nucleo |
| 4. Interfaccia e revisione | Mappa, piano per giorno, conferma/rifiuta/sposta, LLM testo → vincoli | La scena "giovedì salto" funziona | C | 15 | Nucleo |
| 5. Integrazione | Valori di B in A, orizzonte mobile e slack, ricalcolo collegato | La catena completa gira | A + C | 5 | Nucleo |
| 6. Spiegazione del piano | LLM che risponde a "perché?" | Tre domande tipo con risposte corrette | C | 3 | Alta |
| 7. Capacità del consulente | Effetto consulente × prodotto nel modello | L'effetto su Futuro Sicuro resta, gli altri si annullano | B | 3 | Alta |
| 8. Simulazione | Ciclo chiuso: riferimento, piano fisso, orizzonte mobile | Differenza in € con intervallo, ≥ 100 scenari | A + B | 15 | Alta |
| 9. Scenari sulle regole | Costo delle regole commerciali | Tabella regola → € persi → costi non stimabili | A | 5 | Media |
| 10. Racconto | Business case (500 € fissi, 5 € a contatto, 30 € per ora di rete), pilota, slide, due prove | La demo gira da zero su un altro computer | Tutti, guida C | 12 | Nucleo |
| 11. Accesso da Nova | "Pianificami la settimana" in chat | — | — | 10+ | Solo se avanza tempo |

**Budget:** nucleo ≈ 67 ore, priorità alta ≈ 21 ore, totale ≈ 88 su 90. Non c'è margine per imprevisti.

**Regola di decisione:** se a metà della seconda settimana la catena completa (tappa 5) non gira, si rinuncia alla simulazione e **non** si presenta l'orizzonte mobile come "MPC", ma come semplice ricalcolo dopo le modifiche del consulente.

### Chi fa cosa

| | Blocco A · Ottimizzatore | Blocco B · Valore delle NBA | Blocco C · Interfaccia e racconto |
|---|---|---|---|
| Responsabile | Dario | Francesco | Marta |
| Tappe | 1, 2, 5, 8 (ciclo), 9 | 3, 7, 8 (probabilità degli eventi) | 4, 5 (ricalcolo), 6, 10 |
| Riceve | `nba_valori.csv` (prima versione pronta dal 15/12 in `Francesco/blocco_b/output/`) | Solo i CSV del kit | `piano.csv`, `ripianifica()` (all'inizio un piano finto) |
| Ore | ≈ 33 | ≈ 28 | ≈ 30 |

**Contratti tra i blocchi** (non si cambiano senza avvisare):
- `nba_valori.csv` → `nba_id, valore_atteso, valore_prudente` (euro)
- `piano.csv` → formato ufficiale del kit: `nba_id, inizio, modalita, stato`
- `ripianifica(piano_corrente, fissati, esclusi, vincoli_extra) → piano.csv + metriche`

### Calendario

- **Giorno 1:** tappa 0.
- **Settimana 1:** tappe 1–2 (A), 3 (B), 4 su piano finto (C). Controllo: il piano di A supera il verificatore.
- **Settimana 2, prima metà:** tappe 5, 6, 7. Controllo: la catena gira → decisione sulla simulazione.
- **Settimana 2, seconda metà:** tappa 8 (se approvata), 9 (se avanza tempo).
- **Settimana 3:** blocco del codice a metà settimana, poi tappa 10.

La consegna è **mercoledì 20 gennaio 2027**. Blocco del codice mercoledì 13/1, prove della demo il 15/1 e il 18/1. Date reali di tutti i punti di controllo in `organizzazione/calendario.md`.

### Metriche

Vincoli violati (deve essere 0) · produzione attesa a 90 giorni · valore delle attività informative · minuti di viaggio aggiuntivi · NBA coperte e rinviate · tempo di ricalcolo · penalità slack pagate · valore negli scenari simulati · costo delle regole commerciali.

## Fatti chiave sui dati e sulle regole del kit

- **Orizzonte:** 20 giorni lavorativi, 11/01–05/02/2027. 6 consulenti (A01–A06), turni 9–13 e 14–18, con zona base.
- **nba.csv:** 1.485 NBA (PROPORRE 773, APPROFONDIRE 434, RIPROFILARE 278), circa 250 per consulente, durata 30 o 60 minuti, finestra di date, modalità, consulente già assegnato, `produzione_attesa_90g_eur`. Il 48% vale 0 €. 138 NBA richiedono una RIPROFILARE precedente.
- **agenda_rete.csv:** righe `ORARIO_RETE` (240 turni), `IMPEGNO` (240 appuntamenti già presi, 180 in presenza e 60 da remoto: **non spostabili**, il verificatore li legge dal file) e `DISPONIBILITA_CLIENTE` (3.712 finestre; solo 464 dei 895 clienti con NBA le hanno).
- **Coordinate:** centri di 24 zone (Ferrara e Ravenna), non indirizzi.
- **Viaggi:** partenza dalla zona base, rientro entro fine turno. Stessa zona: 0. Tra zone: km = √[(111·Δlat)² + (79·Δlon)²] × 1,3; minuti = km / 35 × 60 + 8, arrotondati ai 5 superiori. In presenza si va dal cliente, da remoto si resta dove si è. Ogni attività sta in un solo turno (non scavalca la pausa).
- **Regole del verificatore** (un errore invalida tutto): NBA unica, dentro la sua finestra di date, dentro un turno, dentro le finestre del cliente se dichiarate, un'attività per cliente a settimana, consenso per PROPORRE, prerequisito presente nel piano e finito prima, nessuna sovrapposizione, tempo di viaggio sufficiente.
- **Conseguenza importante:** riprofilazione e proposta allo stesso cliente cadono in **settimane diverse**.
- **Da chiarire con gli organizzatori:** il verificatore non controlla che la modalità del piano coincida con quella della NBA. Non sfruttarlo senza conferma.
- **offerte.csv:** 1.800 proposte con esito a 30 giorni (adesione 35%; 31–41% per prodotto). Non contiene il consulente. Le ha scelte la rete: c'è bias di selezione, però debole (chi riceve un'offerta è quasi casuale; il prodotto dipende soprattutto dai limiti di età).
- **Segnale debole nei dati (Blocco B):** il premio e la `produzione_attesa_90g_eur` dipendono solo dal prodotto; l'abbandono è circa 6% annuo quasi uguale per tutti; l'adesione si prevede con AUC circa 0,6 (logistica e random forest equivalenti). I clienti con consenso 0 non hanno PROPORRE.
- **Guida del kit:** cliente attivo = almeno una polizza attiva a fine novembre 2026; vuoto = dato non disponibile, zero = risposta.

## Questioni aperte

- Formato della consegna finale (la data è il 20/1/2027).
- Pesi dei criteri di valutazione.
- Quanti gruppi hanno scelto lo stream 2.
- Modalità del piano diversa da quella della NBA: ammessa o no?
