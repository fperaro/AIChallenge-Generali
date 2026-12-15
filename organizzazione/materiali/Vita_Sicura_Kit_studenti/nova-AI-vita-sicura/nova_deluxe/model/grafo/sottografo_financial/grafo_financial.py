# Standard library imports
import logging
# Typing imports
from typing import Any, Dict, Literal

# LangGraph imports
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode

# Local project imports
from nova_deluxe.model.schemas.grafo_schemas.agent import BaseAgent, DocumentFinancialAgent, DocumentRetrieverFinancial
from nova_deluxe.model.schemas.grafo_schemas.states import SuperAgentStateClient
from nova_deluxe.model.schemas.grafo_schemas.supervisor import (
    SupervisorFinancial,
    SupervisorOutputFinancial,
)
from nova_deluxe.utils.llm.llm_provider import AgentProvider
from nova_deluxe.utils.settings import Settings
from nova_deluxe.model.schemas.grafo_schemas.base_graph import BaseGraphAssistente

import nova_deluxe.model.grafo.sottografo_financial.financial_prompt.financial_prompt as financial_prompt
from nova_deluxe.model.grafo.sottografo_financial import config as financial_config

# agente_news: news lette da mock/data/financial/financial_news.json
from nova_deluxe.model.grafo.sottografo_financial.agente_news.tools import get_financial_collection_from_fs
from nova_deluxe.model.grafo.sottografo_financial.agente_glossario.tools import get_definition_from_rag
from nova_deluxe.model.grafo.sottografo_financial.agente_sottostanti.tools import get_answer_from_vision_rag


logger = logging.getLogger("nova_core_logger")


class GrafoFinancial(BaseGraphAssistente):
    def __init__(self, settings: Settings, agent_provider: AgentProvider, blank_state = SuperAgentStateClient(messages=[])):

        self.settings = settings
        self.blank_state = blank_state
    
        self.orchestrator_financial_agent = SupervisorFinancial(
            name="orchestrator_financial",
            system_prompt_template=financial_prompt.get_orchestrator_financial_prompt(),
            tools=[],
            schema=SupervisorOutputFinancial,
            settings=settings,
            llm_config=financial_config.supervisor_grafo_financial.model,
            llm_provider=agent_provider
        )

        self.glossario_agent = BaseAgent(
            name="glossario_agent",
            tools=[get_definition_from_rag],
            system_prompt_template=financial_prompt.get_glossario_prompt(),
            settings=settings,
            llm_config=financial_config.glossario_agent.model,
            llm_provider=agent_provider
        )

        self.fs_agent = BaseAgent(
            name="fs_agent",
            tools=[get_financial_collection_from_fs],
            system_prompt_template=financial_prompt.get_fs_prompt(),
            settings=settings,
            llm_config=financial_config.fs_agent.model,
            llm_provider=agent_provider
        )

        self.document_agent = DocumentFinancialAgent(
            name="document_agent",
            system_prompt_template=financial_prompt.get_document_agent_prompt(),
            settings=settings,
            llm_config=financial_config.document_agent_financial.model,
            llm_provider=agent_provider
        )

        self.document_retriever = DocumentRetrieverFinancial(settings=settings)

        self.sottostanti_agent = BaseAgent(
            name="sottostanti_agent",
            tools=[get_answer_from_vision_rag],
            system_prompt_template=financial_prompt.get_sottostanti_agent_prompt(),
            settings=settings,
            llm_config=financial_config.sottostanti_agent.model,
            llm_provider=agent_provider
        )
        

        # Routing functions

        # Funzione per generare in automatico il nome del nodo Tool a partire dal nome dell'Agent che ne fa uso
        def get_agent_tools_node_name(name: str) -> str:
            return f"{name}Tools"

        # Funzione per il routing di quei agenti che utilizzano solo dei tools
        # Se l'Agente può dialogare sia con tools che con altri agent allora questa funzione và copiata e
        # specializzata per lo specifico agent, includendo nei return anche gli altri possibili percorsi
        def agent_tool_conditional_path(name: str):
            def get_conditional_path(
                state: SuperAgentStateClient,
            ) -> Literal[get_agent_tools_node_name(name), END]:
                if state.messages[-1].tool_calls:
                    return f"{name}Tools"
                return END

            return get_conditional_path

        # Funzione che specifica il routing dal Supervisor
        # il valore di return -> Literal[...] è fondamentale per visualizzare correttamente i collegamenti nel grafico
        def orchestrator_financial_agent_routing(
            state: SuperAgentStateClient,
        ) -> Literal[
            self.glossario_agent.name,
            self.fs_agent.name,
            self.sottostanti_agent.name,
            "document_agent",
            END
        ]:
            if state.next_agent_financial in ["document_agent"]:
                return "document_agent"
            if state.next_agent_financial == self.glossario_agent.name:
                return self.glossario_agent.name
            if state.next_agent_financial == self.fs_agent.name:
                return self.fs_agent.name
            if state.next_agent_financial == self.sottostanti_agent.name:
                return self.sottostanti_agent.name
            return END

        self.workflow = StateGraph(SuperAgentStateClient)

        # add nodes to graph
        self.workflow.add_node(
            self.orchestrator_financial_agent.name, self.orchestrator_financial_agent.call_agent_structured
        )  # orchestrator node

        self.workflow.add_node(
            self.fs_agent.name, self.fs_agent.call_agent
        )  # Vita Sicura agent info node

        self.workflow.add_node(
            ToolNode(
                tools=self.fs_agent.tools.values(),  # Tool del protection agent
                handle_tool_errors=True,
                name=get_agent_tools_node_name(self.fs_agent.name),
            )
        )

        self.workflow.add_node(
            self.glossario_agent.name, self.glossario_agent.call_agent
        )  # Vita Sicura agent info node

        self.workflow.add_node(
            ToolNode(
                tools=self.glossario_agent.tools.values(),  # Tool del client agent
                handle_tool_errors=True,
                name=get_agent_tools_node_name(self.glossario_agent.name),
            )
        )

        self.workflow.add_node(
            self.document_agent.name, self.document_agent.call_agent_structured
        )

        self.workflow.add_node(
            "document_retriever", self.document_retriever.call_document_retriever
        )

        self.workflow.add_node(
            self.sottostanti_agent.name, self.sottostanti_agent.call_agent
        )

        self.workflow.add_node(
            ToolNode(
                tools=self.sottostanti_agent.tools.values(),
                handle_tool_errors=True,
                name=get_agent_tools_node_name(self.sottostanti_agent.name),
            )
        )

        def document_agent_routing(
            state: SuperAgentStateClient,
        ) -> Literal["document_retriever", END]:
            doc_type = getattr(state, 'requested_document_type', None)
            if doc_type and doc_type != "CLARIFICATION_NEEDED":
                return "document_retriever"
            return END

        self.workflow.add_conditional_edges(
            self.document_agent.name, document_agent_routing
        )

        self.workflow.add_edge("document_retriever", END)

        # Set entry point
        self.workflow.add_edge(START, self.orchestrator_financial_agent.name)

        # Set edges
        self.workflow.add_conditional_edges(
            self.orchestrator_financial_agent.name, orchestrator_financial_agent_routing
        )

        self.workflow.add_conditional_edges(
            self.fs_agent.name,
            agent_tool_conditional_path(self.fs_agent.name),
        )
        self.workflow.add_edge(
            get_agent_tools_node_name(self.fs_agent.name),
            self.fs_agent.name,
        )

        self.workflow.add_conditional_edges(
            self.glossario_agent.name, agent_tool_conditional_path(self.glossario_agent.name)
        )
        self.workflow.add_edge(
            get_agent_tools_node_name(self.glossario_agent.name),
            self.glossario_agent.name
        )

        self.workflow.add_conditional_edges(
            self.sottostanti_agent.name, agent_tool_conditional_path(self.sottostanti_agent.name)
        )

        self.workflow.add_edge(
            get_agent_tools_node_name(self.sottostanti_agent.name),
            END
        )

        # compilato senza checkpointer: la memoria e' quella del grafo padre
        self.graph = self.workflow.compile()
