## Avvio rapido

```bash
python -m venv .venv && source .venv/bin/activate      # Python >= 3.11
pip install -r requirements.txt                          # oppure: pip install -e ".[notebook,dev]"
cp .env.example .env                                     # inserisci GOOGLE_API_KEY (facoltativo: la chiede il notebook)
jupyter lab notebooks/chat_nova.ipynb
```

API key Gemini gratuita: https://aistudio.google.com/apikey.
Il free tier ha limiti di richieste al minuto e ogni turno di chat fa **4–7 chiamate LLM**: se ricevi
errori `429 / RESOURCE_EXHAUSTED` aspetta qualche secondo, oppure usa modelli `lite` per entrambi i tier
(`NOVA_MODEL_MAIN=gemini-3.1-flash-lite`).

Da script:

```python
from nova_deluxe.chat import build_graph, ChatSession
chat = ChatSession(build_graph(), cdagente="100001")
print(chat.send("Ciao, cosa sai fare?").text)
print(chat.send("Dammi il brief di Mario Rossi").text)
```

Valutazione del routing (accuratezza + latenze):

```bash
python eval/run_eval.py --sleep 3
```

Test offline (nessuna chiamata LLM): `pytest`.

---

## Architettura

```
                 ┌──────────────────┐
     START ─────►│ guardrails_check │────────────────────────────────► END
       │         └──────────────────┘   (in parallelo: se blocca, la risposta
       ▼                                  viene sostituita dal cross_questions)
 ┌────────────────┐    ┌──────────────┐
 │ summarize_agent│───►│ orchestrator │ (structured output → next_agent, query, client_name, ...)
 └────────────────┘    └──────┬───────┘
        ┌──────────────┬────────────┼──────────────┬──────────────┬────────────────────────┐
        ▼              ▼            ▼              ▼              ▼                        ▼
  product_agent  financial_graph  omonimia_agent  portafoglio_agent  vita_sicura_info_agent
   ⇄ tool RAG     (sottografo)       │            ⇄ tool mock
        │              │             ▼
        │              │       client_graph (sottografo: brief, polizze, note, agenda)
        └──────────────┴─────────────┴──────────────┴──────────────┴──► cross_questions_and_refine_agent ──► END
```

| Nodo | Cosa fa | Dati mock |
|---|---|---|
| `guardrails_check` | blocca richieste fuori policy (prompt injection, competitor, ...) | – |
| `summarize_agent` | riassume lo storico quando supera una soglia di token | – |
| `orchestrator` | sceglie l'agente (`SupervisorAgent`, output strutturato) | – |
| `product_agent` | identifica il prodotto e chiama il tool `call_products_agent` → RAG del prodotto | `mock/data/products/*.json` |
| `omonimia_agent` | risolve nome/cognome del cliente nel codice cliente (`codice_cliente`), gestisce omonimi e nomi simili | `mock/data/clienti/` |
| `client_graph` | sottografo: brief, polizze, note, appuntamenti del cliente | `mock/data/clienti/` |
| `portafoglio_agent` | elenchi clienti con filtri, campagne, agenda del consulente | `mock/data/clienti/` |
| `financial_graph` | sottografo finanziario: news, glossario, documenti, fondi/linee | `mock/data/financial/` |
| `vita_sicura_info_agent` | saluti, capacità, info aziendali, fallback | – |
| `cross_questions_and_refine_agent` | riscrive la risposta nel tono di Nova e aggiunge domande di follow-up | – |

### Struttura della repo

```
nova_deluxe/
├── chat.py                         # build_graph() + ChatSession
├── utils/
│   ├── settings.py                 # modelli per agente (tier main/lite), flag dei nodi
│   └── llm/llm_provider.py         # AgentProvider: Gemini / Anthropic con API key
├── mock/                           # dati mock + loader
├── model/
│   ├── grafo/
│   │   ├── grafo_principale/               # GRAFO PRINCIPALE + prompt orchestratore/agenti
│   │   ├── products/                       # tool e prompt dei RAG prodotto
│   │   ├── sottografo_clienti/  sottografo_financial/
│   │   ├── portafoglio/
│   ├── rag/                        # registry prodotti, retriever BM25, RagManager
│   ├── prompt/                     # guardrails, summary, cross-questions
│   └── schemas/grafo_schemas/      # stati, BaseAgent e sottoclassi, Supervisor, BaseGraph
notebooks/chat_nova.ipynb           # chat interattiva (ciclo while)
eval/                               # casi di routing + script di valutazione
tests/                              # smoke test offline
```