# Calendario di lavoro con date reali

Versione del 15 dicembre 2026 (aggiornata: consegna confermata il 20 gennaio 2027). Gruppo: Francesco, Marta, Dario. Le voci segnate **[IPOTESI]** non vengono da nessun documento: vanno confermate dal gruppo.

## Cosa sappiamo

- Il kickoff con le slide di Generali è del **4 dicembre 2026**.
- La consegna è **mercoledì 20 gennaio 2027** (confermata da Francesco il 15/12). Il **formato** della consegna resta da chiarire: la Guida dice solo «scegliete lo stream nella consegna».
- Il documento chiede di bilanciare «ragionamento business, solidità del metodo e valore creato/capacità liberata», ma **non dà pesi** né una griglia di valutazione.
- Il verificatore (`agenda.py`) controlla che la modalità sia PRESENZA o REMOTO, ma **non** che coincida con quella della NBA (720 NBA in presenza, 765 da remoto). Se la modalità cambia, cambia anche il calcolo dei viaggi.

## Chi fa cosa

| Blocco | Responsabile | Tappe |
|---|---|---|
| A · Ottimizzatore | Dario | 1, 2, 5, 8 (ciclo), 9 |
| B · Valore delle NBA | Francesco | 3, 7, 8 (probabilità degli eventi) |
| C · Interfaccia e racconto | Marta | 4, 5 (ricalcolo), 6, 10 |

## Calendario

Si comincia mercoledì 16 dicembre, ~10 ore a persona per ciascuna delle 3 settimane di lavoro, nessun lavoro nei festivi. Regola del piano applicata alla consegna del 20/1: date invariate fino al 30/12, blocco del codice **7 giorni prima della consegna** (mer 13/1). I giorni in più rispetto alla vecchia ipotesi (12/1) sono **margine per gli imprevisti** (il budget è 88 ore su 90), non spazio per funzionalità nuove.

| Date | Fase | Tappe | Punto di controllo (fine fase) |
|---|---|---|---|
| **mer 16/12** | Giorno 1 | 0 | Contratti nel README, regola greedy fissata |
| **gio 17/12 – mer 23/12** | Settimana 1 | 1, 2 (Dario) · 3 (Francesco) · 4 su piano finto (Marta) | **mer 23/12**: il piano di Dario supera `agenda.py verifica`; Francesco consegna una prima `nba_valori.csv` |
| gio 24/12 – dom 27/12 | **Pausa di Natale** | — | — |
| **lun 28/12 – mer 30/12** | Settimana 2, prima metà | 5, 6, 7 | **mer 30/12**: la catena completa gira? → **decisione sulla simulazione** e sugli scenari con vincoli rilassati |
| gio 31/12 – ven 1/1 | **Pausa di Capodanno** | — | — |
| **sab 2/1 – mar 5/1** | Settimana 2, seconda metà | 8 (se approvata), 9 | **mar 5/1**: primi risultati della simulazione |
| mer 6/1 | **Epifania** | — | — |
| **gio 7/1 – mar 12/1** | Margine e completamento | chiusura 8 e 9 (inclusi gli scenari What-if con vincoli rilassati, solo se il nucleo era pronto il 30/12), correzione imprevisti | **mar 12/1**: metriche finali e risultati What-if pronti |
| **mer 13/1** | **Blocco del codice** | — | Nessuna funzionalità nuova da qui in poi |
| **gio 14/1 – mar 19/1** | Settimana 3 | 10 (guida Marta) | **ven 15/1** prima prova completa della demo; **lun 18/1** seconda prova su un altro computer; **mar 19/1** ultime correzioni a slide e business case |
| **mer 20/1** | **Consegna** | — | — |

Note:

- La settimana 2 è spezzata dai festivi: ha circa 5 giorni utili invece di 7. Le 10 ore a testa vanno distribuite su 28–30/12 e 2–5/1. **[IPOTESI]** Ognuno dichiara entro il 23/12 in quali giorni delle feste è disponibile.
- Il punto di controllo del 30/12 è il più importante: decide se si fa la simulazione. Conviene una breve call quel giorno.
- Se al 30/12 la catena completa non gira: si salta la simulazione e il ricalcolo si presenta come semplice revisione, non come MPC (regola del piano). Il margine del 7–12/1 serve allora a chiudere il nucleo.
- La tappa 11 (Nova) entra solo se la tappa 8 è finita.
- **Avanzamento Blocco B (16/12):** `nba_valori.csv` è pronta in `Francesco/blocco_b/output/` (versione del 16/12, con correzione del bias di selezione), in anticipo sul controllo del 23/12. Decisioni in `Francesco/blocco_b/DECISIONI.md`.

## Questioni aperte (note per il gruppo)

Da tenere d'occhio e chiarire tra noi, con le informazioni che arrivano dal master:

1. **Formato della consegna** e dove si dichiara lo stream («nella consegna», dice la Guida).
2. **Pesi dei criteri di valutazione.** Il documento nomina solo ragionamento business, solidità del metodo e valore creato/capacità liberata, senza pesi. Finché non sappiamo di più, li trattiamo come equivalenti [IPOTESI].
3. **Modalità del piano diversa da quella della NBA.** Il verificatore non lo controlla. Decisione prudente: trattiamo la modalità della NBA come vincolo e non sfruttiamo questa lacuna nei numeri principali. Al massimo diventa uno scenario separato.
4. Quanti gruppi hanno scelto lo stream 2.
