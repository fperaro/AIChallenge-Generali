# Standard library imports
import logging
# Typing imports
from typing import Any, Dict, Literal


# LangGraph imports
from langgraph.graph import END, START, StateGraph

from langgraph.prebuilt import ToolNode

# Local project imports
import nova_deluxe.model.grafo.sottografo_clienti.prompt.prompt_grafo_clienti as prompt_subgrafo_clienti
from nova_deluxe.model.grafo.sottografo_clienti.agente_cliente.tools import (
    get_profilo_dialogo_cliente,
    get_anag_cliente,
    get_codice_cliente,
)
from nova_deluxe.model.grafo.sottografo_clienti.agente_cliente.mcp_tools import (
    get_alert_cliente,
    get_anagrafica_cliente,
    get_appuntamenti_futuri,
    get_appuntamenti_passati,
    get_appuntamenti_settimana,
    get_bisogni_cliente,
    get_brief_cliente_mcp,
    get_campagne_attive_cliente,
    get_nbo_cliente,
    get_portafoglio_cliente,
    get_target_market_cliente,
)
from nova_deluxe.model.grafo.sottografo_clienti.agente_note.tools import insert_note_cliente, read_note_cliente
from nova_deluxe.model.schemas.grafo_schemas.agent import BaseAgent, DataOdiernaAgent, OrchestratorAgent
from nova_deluxe.model.schemas.grafo_schemas.states import SuperAgentState, SuperAgentStateClient
from nova_deluxe.model.schemas.grafo_schemas.supervisor import (
    SupervisorAgent,
    SupervisorOutput, SupervisorAgentClient, SupervisorOutputCliente
)
from nova_deluxe.utils.llm.llm_provider import AgentProvider
from nova_deluxe.utils.settings import Settings
from nova_deluxe.model.grafo.sottografo_clienti import config as clienti_config
from nova_deluxe.model.schemas.grafo_schemas.base_graph import BaseGraphAssistente

logger = logging.getLogger("nova_core_logger")




class GrafoClienti(BaseGraphAssistente):
    def __init__(self, settings: Settings, agent_provider: AgentProvider):
        # Initialize base graph (settings, etc.)
        super().__init__(settings=settings)

        self.orchestrator_client_agent = SupervisorAgent(
            name="orchestrator_client",
            system_prompt_template=prompt_subgrafo_clienti.get_orchestrator_client_agent_prompt(),
            tools=[],
            schema=SupervisorOutputCliente,
            settings=settings,
            llm_config=settings.supervisor_grafo_clienti.model,
            llm_provider=agent_provider
        )


        # Dati cliente dai tool MCP; dall'app consulente restano stato civile, domicilio, documenti e
        # contatti (get_anag_cliente), nucleo familiare e impegni finanziari (get_profilo_dialogo_cliente).
        # Le note restano al note_agent.
        client_agent_tools = [
            get_brief_cliente_mcp,
            get_codice_cliente,
            get_anagrafica_cliente,
            get_anag_cliente,
            get_profilo_dialogo_cliente,
            get_target_market_cliente,
            get_bisogni_cliente,
            get_portafoglio_cliente,
            get_alert_cliente,
            get_nbo_cliente,
            get_campagne_attive_cliente,
            get_appuntamenti_settimana,
            get_appuntamenti_passati,
            get_appuntamenti_futuri,
        ]

        # con la data di oggi nel prompt: i tool sugli appuntamenti lavorano per date
        self.client_agent = DataOdiernaAgent(
            name="client_agent",
            tools=client_agent_tools,
            system_prompt_template=prompt_subgrafo_clienti.get_client_agent_prompt(),
            settings=settings,
            llm_config=clienti_config.clienti_agent.model,
            llm_provider=agent_provider
        )

        self.note_agent = BaseAgent(
            name="note_agent",
            tools=[insert_note_cliente, read_note_cliente, get_codice_cliente],
            system_prompt_template=prompt_subgrafo_clienti.get_note_agent_prompt(),
            settings=settings,
            llm_config=clienti_config.omonimia_agent.model,
            llm_provider=agent_provider
        )


        # Routing functions

        # Funzione per generare in automatico il nome del nodo Tool a partire dal nome dell'Agent che ne fa uso
        def get_agent_tools_node_name(name: str) -> str:
            return f"{name}Tools"

        # Funzione per il routing di quei agenti che utilizzano solo dei tools
        # Se l'Agente può dialogare sia con tools che con altri agent allora questa funzione và copiata e
        # specializzata per lo specifico agent, includendo nei return anche gli altri possibili percorsi
        def agent_tool_conditional_path( name: str):
            def get_conditional_path(
                state: SuperAgentStateClient,
            ) -> Literal[get_agent_tools_node_name(name), END]:
                if state.messages[-1].tool_calls:
                    return f"{name}Tools"
                return END

            return get_conditional_path

        # Funzione che specifica il routing dal Supervisor
        # il valore di return -> Literal[...] è fondamentale per visualizzare correttamente i collegamenti nel grafico
        def supervisor_agent_routing(
            state: SuperAgentStateClient,
        ) -> Literal[
            self.client_agent.name,
            self.note_agent.name
        ]:
            if state.next_agent_client == self.client_agent.name:
                return self.client_agent.name
            if state.next_agent_client == self.note_agent.name:
                return self.note_agent.name
            logger.info(
                f"Conv {state.conversation_id}. Next agent not recognized: {state.next_agent_client}. Defaulting to client agent.")
            # Fallback to client agent if unrecognized
            return self.client_agent.name

        self.workflow = StateGraph(SuperAgentStateClient)

        # add nodes to graph
        self.workflow.add_node(
            self.orchestrator_client_agent.name, self.orchestrator_client_agent.call_agent_structured
        )  # orchestrator node

        # Removed product_agent node (undefined in this graph)

        self.workflow.add_node(
            self.client_agent.name, self.client_agent.call_agent
        )  # Client agent node

        self.workflow.add_node(
            ToolNode(
                tools=self.client_agent.tools.values(),  # Tool del client agent
                handle_tool_errors=True,
                name=get_agent_tools_node_name(self.client_agent.name),
            )
        )

        self.workflow.add_node(
            self.note_agent.name, self.note_agent.call_agent
        )  # Client note node

        self.workflow.add_node(
            ToolNode(
                tools=self.note_agent.tools.values(),  # Tool del note agent
                handle_tool_errors=True,
                name=get_agent_tools_node_name(self.note_agent.name),
            )
        )


        self.available_nodes = self.workflow.nodes.keys()

        # Set entry point
        self.workflow.add_edge(START, self.orchestrator_client_agent.name)

        # Set edges
        self.workflow.add_conditional_edges(
            self.orchestrator_client_agent.name, supervisor_agent_routing
        )


        self.workflow.add_conditional_edges(
            self.client_agent.name, agent_tool_conditional_path(self.client_agent.name)
        )
        self.workflow.add_edge(
            get_agent_tools_node_name(self.client_agent.name), self.client_agent.name
        )

        self.workflow.add_conditional_edges(
            self.note_agent.name, agent_tool_conditional_path(self.note_agent.name)
        )
        self.workflow.add_edge(
            get_agent_tools_node_name(self.note_agent.name), self.note_agent.name
        )
        
        # Nessun checkpointer: da sottografo eredita quello del grafo padre
        self.graph = self.workflow.compile()

   
    










