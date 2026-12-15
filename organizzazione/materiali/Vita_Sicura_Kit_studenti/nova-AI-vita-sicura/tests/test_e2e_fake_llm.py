"""
Test end-to-end OFFLINE con un LLM finto e "scriptato".

Il FakeLLM sostituisce il provider: risponde con testo fisso, chiama il primo tool
disponibile quando ha tool collegati e restituisce output strutturati decisi dal test
(es. il `next_agent` dell'orchestratore). Serve a verificare il cablaggio del grafo
(routing, tool, RAG mock, sottografi, cross-questions) senza API key ne' rete.

Pattern utile anche per i vostri test: fissate la decisione dell'orchestratore e
verificate cosa succede a valle, oppure misurate quante chiamate LLM fa un turno.
"""
import os
from typing import Any, Dict, List, Optional

import pytest
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.runnables import RunnableLambda

os.environ.setdefault("GOOGLE_API_KEY", "dummy-key-for-tests")
os.environ["NOVA_CONVERSATION_LOG"] = ""

import nova_deluxe.utils.llm.llm_provider as llm_provider  # noqa: E402
from nova_deluxe.chat import ChatSession, build_graph  # noqa: E402
from nova_deluxe.utils.settings import reset_settings  # noqa: E402

# Output strutturati restituiti dal FakeLLM, per nome dello schema Pydantic
STRUCTURED: Dict[str, Dict[str, Any]] = {}
# Argomenti dei tool chiamati dal FakeLLM, per nome del tool
TOOL_ARGS: Dict[str, Dict[str, Any]] = {
    "call_products_agent": {"query": "Cosa copre Salute Protetta in caso di infortunio?", "category_product": "SaluteProtetta"},
    "cerca_clienti_portafoglio": {"mesi_senza_visita": 6},
    "get_brief_cliente": {"codice_cliente": "5200013"},
    "get_definition_from_rag": {"query": "duration"},
}
CALLS: List[str] = []


class FakeLLM(BaseChatModel):
    tools: Optional[list] = None

    @property
    def _llm_type(self) -> str:
        return "fake"

    def bind_tools(self, tools, **kwargs):
        return FakeLLM(tools=list(tools))

    def with_structured_output(self, schema, **kwargs):
        def build(_):
            CALLS.append(f"structured:{schema.__name__}")
            return schema(**STRUCTURED.get(schema.__name__, {}))
        return RunnableLambda(build)

    def _generate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
        last = messages[-1] if messages else None
        if self.tools and not isinstance(last, ToolMessage):
            tool = self.tools[0]
            name = getattr(tool, "name", None) or tool.__name__
            CALLS.append(f"tool_call:{name}")
            msg = AIMessage(content="", tool_calls=[{"name": name, "args": TOOL_ARGS.get(name, {}), "id": "call-1"}])
        else:
            CALLS.append("text")
            msg = AIMessage(content="No" if "blocked (Yes or No)" in str(messages) else "Risposta finta di Nova.")
        return ChatResult(generations=[ChatGeneration(message=msg)])


@pytest.fixture(scope="module")
def graph():
    original = llm_provider._FACTORIES["google"]
    llm_provider._FACTORIES["google"] = lambda model_name, model_config: (lambda seed: FakeLLM())
    reset_settings()
    try:
        yield build_graph()
    finally:
        llm_provider._FACTORIES["google"] = original


def run(graph, next_agent: str, message: str, cdagente: str = "100001", **structured):
    CALLS.clear()
    STRUCTURED.clear()
    STRUCTURED["SupervisorOutputClienti"] = {"next_agent": next_agent, "query": message, **structured}
    STRUCTURED["CodiceClienteSelectionOutput"] = {"birth": None}
    return ChatSession(graph, cdagente=cdagente).send(message)


def test_info_agent(graph):
    turn = run(graph, "vita_sicura_info_agent", "Ciao!")
    assert turn.called_agent == "vita_sicura_info_agent"
    assert turn.text


def test_product_agent_calls_tool_and_rag(graph):
    turn = run(graph, "product_agent", "Cosa copre Salute Protetta in caso di infortunio?")
    assert turn.called_agent == "product_agent"
    assert "tool_call:call_products_agent" in CALLS
    assert "product_agentTools" in [n for n, _ in turn.node_timings]


def test_omonimia_homonyms_asks_birth_date(graph):
    turn = run(graph, "omonimia_agent", "Dammi il brief di Mario Rossi", client_name="Mario", client_surname="Rossi")
    assert "12/03/1965" in turn.text or "04/09/1988" in turn.text, turn.text


def test_omonimia_similar_name(graph):
    turn = run(graph, "omonimia_agent", "Che polizze ha Ana Ferrara?", client_name="Ana", client_surname="Ferrara")
    assert "Anna Ferraro" in turn.text, turn.text


def test_portafoglio_agent_calls_tool(graph):
    turn = run(graph, "portafoglio_agent", "Clienti non visitati da 6 mesi")
    assert "tool_call:cerca_clienti_portafoglio" in CALLS


def test_financial_glossario(graph):
    STRUCTURED_FINANCIAL = {"next_agent_financial": "glossario_agent", "query": "Cos'è la duration?"}
    CALLS.clear(); STRUCTURED.clear()
    STRUCTURED["SupervisorOutputClienti"] = {"next_agent": "financial_graph", "query": "Cos'è la duration?"}
    STRUCTURED["SupervisorOutputFinancial"] = STRUCTURED_FINANCIAL
    turn = ChatSession(graph, cdagente="100001").send("Cos'è la duration?")
    assert turn.called_agent.startswith("financial_graph")
    assert "tool_call:get_definition_from_rag" in CALLS


def test_client_brief_reaches_client_graph(graph):
    # cliente univoco del consulente 100002: omonimia_agent risolve il codice cliente e passa a client_graph
    STRUCTURED_CLIENT = {"next_agent_client": "client_agent", "query": "Dammi il brief di Paolo Conti"}
    CALLS.clear(); STRUCTURED.clear()
    STRUCTURED["SupervisorOutputClienti"] = {"next_agent": "omonimia_agent", "query": "Dammi il brief di Paolo Conti",
                                             "client_name": "Paolo", "client_surname": "Conti"}
    STRUCTURED["SupervisorOutputCliente"] = STRUCTURED_CLIENT
    chat = ChatSession(graph, cdagente="100002")
    turn = chat.send("Dammi il brief di Paolo Conti")
    assert "client_graph" in [n for n, _ in turn.node_timings], turn.node_timings
    assert "tool_call:get_brief_cliente" in CALLS, CALLS
    tool_output = " ".join(str(m.content) for m in chat.state()["messages"] if m.type == "tool")
    assert "CONTI" in tool_output.upper() and "Error" not in tool_output, tool_output[:300]
