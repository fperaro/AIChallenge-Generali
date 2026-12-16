# Blocco B · Valore delle NBA

Produce `output/nba_valori.csv` (`nba_id, valore_atteso, valore_prudente`, in euro di contributo economico) per l'ottimizzatore del Blocco A. Metodo e decisioni in [DECISIONI.md](DECISIONI.md).

## Per Dario: come usare `nba_valori.csv`

- 1.485 righe, una per NBA, nessuna a 0. Colonne: `nba_id`, `valore_atteso`, `valore_prudente`, in euro di **contributo economico** (non produzione).
- Il valore **non** include durata e viaggi: il valore per minuto lo calcola l'ottimizzatore.
- Il valore di una PROPORRE con prerequisito **non** è sommato alla sua RIPROFILARE: serve il vincolo di prerequisito (la proposta vale solo se la riprofilazione è nel piano, in una settimana precedente).
- `valore_prudente` (quantile 10% del bootstrap) è adatto a un piano robusto o a uno scenario prudente.
- Il dettaglio delle componenti è in `output/nba_valori_dettaglio.csv`, utile anche a Marta per spiegare il «perché».

## Come si esegue

Dalla cartella `Francesco/blocco_b`, con Python 3.10+:

```sh
pip install -r requirements.txt
python valore_nba.py     # stima i modelli e scrive i valori (~30 s)
python validazione.py    # AUC, validazione temporale, calibrazione (~20 s)
python confronto_modelli.py  # confronto sul valore catturato, interazioni, prior (~10 s)
```

I dati vengono letti da `organizzazione/materiali/Vita_Sicura_Kit_studenti/dati/` (nel repository) oppure da `materiali/Vita_Sicura_Kit_studenti/dati/` (copia sul Desktop).

## File

| File | Contenuto |
|---|---|
| `comune.py` | Percorsi, caricamento dei CSV, **ipotesi** (`IPOTESI`), variabili del modello di adesione |
| `modelli.py` | I tre modelli: adesione (logistica pesata per il bias di selezione), premio (media per prodotto), abbandono (logistica mensile); pesi di selezione |
| `valore_nba.py` | Combina i modelli nel valore di ogni NBA, bootstrap per il valore prudente, sensibilità |
| `validazione.py` | Confronto logistica / random forest / gradient boosting, validazione temporale, calibrazione |
| `confronto_modelli.py` | Confronto sul contributo catturato, interazioni prodotto × caratteristiche, prior sull'abbandono |

## Output

| File | Contenuto |
|---|---|
| `nba_valori.csv` | **Contratto con il Blocco A** |
| `nba_valori_dettaglio.csv` | Le tre componenti del valore, p(adesione), contributo, valore sbloccato (solo informativo) |
| `coefficienti_adesione.csv`, `coefficienti_abbandono.csv` | Coefficienti, errori standard e p-value |
| `premio_per_prodotto.csv` | Premio medio e contributo se il cliente aderisce |
| `sensibilita.csv` | Effetto di ogni ipotesi sulla classifica e sul totale |
| `sintesi_per_azione.csv` | Valori medi e totali per tipo di azione |
| `validazione.txt` | Metriche dei modelli |
| `bias_selezione.txt` | Diagnostica della correzione del bias di selezione |
| `confronto_modelli.txt` | Contributo catturato per modello, dentro ogni prodotto, prior sull'abbandono |
