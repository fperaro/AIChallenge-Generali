"""Smoke test offline: nessuna chiamata LLM (la API key e' fittizia, i modelli non vengono invocati)."""
import os

import pytest

os.environ.setdefault("GOOGLE_API_KEY", "dummy-key-for-tests")
os.environ["NOVA_LLM_PROVIDER"] = "google"
os.environ["NOVA_CONVERSATION_LOG"] = ""

from nova_deluxe.chat import build_graph, header_info_for  # noqa: E402
from nova_deluxe.model.schemas.grafo_schemas.states import SuperAgentStateClient  # noqa: E402
from nova_deluxe.model.schemas.grafo_schemas.utils_initial_states import init_conversation  # noqa: E402
from nova_deluxe.mock.loader import list_users  # noqa: E402
from nova_deluxe.utils.settings import reset_settings  # noqa: E402

EXPECTED_NODES = {
    "guardrails_check", "summarize_agent", "orchestrator", "product_agent", "product_agentTools",
    "omonimia_agent", "client_graph", "financial_graph", "vita_sicura_info_agent", "portafoglio_agent",
    "portafoglio_agentTools", "cross_questions_and_refine_agent",
}


@pytest.fixture(scope="module")
def graph():
    reset_settings()
    return build_graph()


def test_graph_compiles_with_all_nodes(graph):
    nodes = set(graph.graph.get_graph().nodes)
    assert EXPECTED_NODES <= nodes, EXPECTED_NODES - nodes


def test_system_prompts_render(graph):
    state = init_conversation(header_info_for("100001"), "000", "0", SuperAgentStateClient(messages=[]))
    agents = [graph.orchestrator_agent, graph.product_agent, graph.vita_sicura_info_agent,
              graph.omonimia_agent, graph.portafoglio_agent]
    for agent in agents:
        rendered = agent._create_system_message(state).content
        assert rendered.strip(), agent.name


def test_mock_users_have_header_fields():
    for user in list_users():
        header = header_info_for(user["cdagente"])
        assert header.cdagente == user["cdagente"]
