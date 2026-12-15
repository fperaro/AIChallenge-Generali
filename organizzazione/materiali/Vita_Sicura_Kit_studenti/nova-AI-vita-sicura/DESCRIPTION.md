Hai a disposizione una versione molto semplice di un assistente multi-agente per consulenti assicurativi. Il grafo che trovate qui funzioona, ma ha dei problemi noti:

1. **Ambiguità.** Molte decisioni (quale agente, quale prodotto, quale cliente) sono affidate a regole testuali sparse nei prompt, che a volte si sovrappongono o si contraddicono.
2. **Costo e latenza.** Un turno di chat fa 4–7 chiamate LLM in sequenza, alcune ridondanti.

L'obiettivo è **ridurre le risposte sbagliate dovute ad ambiguità** e **ottimizzare il processo**
(latenza, numero di chiamate, token), senza perdere funzionalità.

---

## Punto di partenza: misurare

```bash
python eval/run_eval.py --sleep 3          # accuratezza di routing + latenze, salva logs/eval_*.jsonl
pytest                                     # test offline (LLM finto), devono restare verdi
```

- `eval/casi_routing.jsonl`: 53 casi, ognuno con l'agente atteso. Il campo `nota` spiega dove sta
  l'ambiguità. Aggiungete casi vostri: un buon dataset di valutazione **fa parte della consegna**.
- `logs/conversations.jsonl`: per ogni turno salva l'agente chiamato, la latenza e i tempi per nodo.
- `tests/test_e2e_fake_llm.py`: mostra come fissare la decisione dell'orchestratore e contare le chiamate
  LLM senza usare API.

Prima di modificare qualsiasi cosa, registrate la **baseline**: accuratezza, latenza media e mediana,
numero di chiamate LLM per turno.

---

## Ambiguità

Spunti, non una lista da completare. Scegliete quelli che ritenete più importanti e motivate la scelta.

**Routing dell'orchestratore** (`model/grafo/grafo_principale/prompt/`)
- Caso tipico: *"il cliente Mario Rossi mi chiede se con la polizza Salute Protetta è coperto per..."*. Il
  prompt impone "ATTIVAZIONE AUTOMATICA OGNI VOLTA CHE LA QUERY CONTIENE UN NOME PROPRIO DI PERSONA", quindi va a
  `omonimia_agent` → dati del cliente, mentre la domanda è sulle condizioni del prodotto (`product_agent`).
  Il nome è contesto, non oggetto della domanda. Confrontate con *"Mario Rossi ha già una polizza Salute Protetta?"*,
  dove invece servono i dati del cliente (casi `amb-*` in `eval/casi_routing.jsonl`).
- Confine `product_agent` / `financial_graph` (es. "Futuro Sicuro", "rendimenti", "bonus del 3%"): le regole 3–5
  impongono chiarimenti con testo fisso. Funzionano? Esiste un'alternativa migliore?
- L'orchestratore non ha un valore "chiedi chiarimento": quando deve chiederlo, chi risponde?
- Confine portafoglio / cliente singolo: "e i suoi appuntamenti?" vs "i miei appuntamenti", riuso di
  `client_name` del turno precedente.

**Prodotti** (`model/schemas/grafo_schemas/base_graph.py`, `model/grafo/products/utils/tools.py`)
- Il RAG riceve solo la domanda, senza storico: i follow-up ("e i massimali?") dipendono da come l'agente
  riformula la domanda.
- Domande su più prodotti: il prompt chiede di sceglierne uno. È la scelta giusta per i confronti?


---

## Ottimizzazione del processo

- **Catena di chiamate.** `product_agent` → tool → RAG → `product_agent` di nuovo → `cross_questions`: almeno
  4 chiamate LLM per una domanda di prodotto, e l'ultima riscrive l'intera risposta solo per il tono e i
  follow-up. Quali si possono eliminare, unire o rendere deterministiche?
- **Routing a due livelli.** I sottografi (clienti, financial) hanno un proprio orchestratore LLM dopo quello
  principale, e le regole sulle note sono duplicate in entrambi. Serve un solo routing? Si può fare a regole
  per i casi evidenti?
- **Parallelismo.** `guardrails_check` gira in parallelo con `summarize_agent`, ma se blocca la richiesta il resto
  del grafo è già stato eseguito (e pagato). Ha senso? Ci sono altri nodi parallelizzabili?
- **Tier dei modelli** (`utils/settings.py`). Ogni agente dichiara `main` o `lite`. Quali agenti reggono un
  modello più piccolo senza perdere accuratezza?
- **Contesto.** Trimming a 5000 token, riassunto sopra soglia, prompt di sistema molto lunghi ripetuti a ogni
  chiamata, 14 tool sovrapposti nel `client_agent` (`get_anagrafica_cliente` vs `get_anag_cliente`...).
- **Retrieval.** La soglia di rilevanza (0.60) su BM25 normalizzato passa quasi sempre. Calibrazione, numero di
  chunk, eventuale retrieval ibrido.