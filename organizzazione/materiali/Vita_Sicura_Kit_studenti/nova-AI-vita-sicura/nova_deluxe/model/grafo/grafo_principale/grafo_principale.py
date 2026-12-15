# Standard library imports
import logging
# Typing imports
from typing import Any, Dict, Literal

from nova_deluxe.model.prompt.prompt_summary import get_summarize_agent_prompt
from nova_deluxe.utils.llm.llm_provider import get_agent_provider

# LangGraph imports
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode
from langgraph.checkpoint.memory import InMemorySaver

# Local project imports
from nova_deluxe.model.grafo.grafo_principale.prompt import prompt_grafo_principale as langgraph_prompt
from nova_deluxe.model.prompt.guardrails_prompt import get_guardrails_prompt
from nova_deluxe.model.grafo.sottografo_financial.grafo_financial import GrafoFinancial
from nova_deluxe.model.grafo.products.utils.tools import call_products_agent
from nova_deluxe.model.schemas.grafo_schemas.agent import BaseAgent, CrossQuestions_RefineAgent, SummarizeAgent, GuardrailsAgent, OmonimiaAgent
from nova_deluxe.model.grafo.sottografo_clienti.graph_client import GrafoClienti
from nova_deluxe.model.grafo.portafoglio.portafoglio_agent import PortafoglioAgent
from nova_deluxe.model.grafo.sottografo_clienti.agente_cliente.mcp_tools import (
    cerca_clienti_portafoglio, get_campagne_portafoglio,
    get_appuntamenti_settimana, get_appuntamenti_futuri, get_appuntamenti_passati,
)
from nova_deluxe.model.schemas.grafo_schemas.states import SuperAgentStateClient
from nova_deluxe.model.schemas.grafo_schemas.supervisor import SupervisorOutputClienti, SupervisorAgent

from nova_deluxe.utils.llm.llm_provider import AgentProvider
from nova_deluxe.utils.settings import Settings, get_settings, TypeGraphEnum
from nova_deluxe.model.schemas.grafo_schemas.base_graph import BaseGraphAssistente

logger = logging.getLogger("nova_core_logger")


risposta_guardrails=''' La domanda che hai posto non è conforme alla nostra policy interna, quindi non posso rispondere. Io posso aiutarti con:
1. Domande su CGA per i seguenti prodotti Vita Sicura:
                   - Futuro Sicuro (multiramo)
                   - Risparmio Costante (ramo I)
                   - Pensione Serenità (previdenza)
                   - Salute Protetta (salute)
                   - Casa Serena (casa)

 
2. Risposte a domande su clienti in particolare su:
                    a) Informazioni anagrafiche
                    b) Informazioni Rilevanti
                    c) Background Professionale
                    d) Appuntamenti passati (ultimi 5)
                    e) Appuntamenti futuri
                    f) Polizze
                    g) Note
 
3. Inserire, leggere note dei clienti

4. Domande relative a trend economici finanziari attuali.
'''


class GrafoPrincipale(BaseGraphAssistente):
    def __init__(self, settings: Settings, agent_provider: AgentProvider, graph_type=TypeGraphEnum.GRAFO_PRINCIPALE,  blank_state: SuperAgentStateClient = SuperAgentStateClient(messages=[])):

        super().__init__(settings=settings, graph_type=graph_type, blank_state= blank_state)


        self.orchestrator_agent = SupervisorAgent(
            name="orchestrator",
            system_prompt_template=langgraph_prompt.get_orchestrator_agent_prompt(self.graph_type),
            tools=[],
            schema=SupervisorOutputClienti,
            settings=settings,
            llm_config=settings.supervisor_grafo_clienti.model,
            llm_provider=agent_provider
        )

        self.vita_sicura_info_agent = BaseAgent(
            name="vita_sicura_info_agent",
            tools=[],
            system_prompt_template=langgraph_prompt.get_vita_sicura_info_agent_prompt(),
            settings=settings,
            llm_config=settings.vita_sicura_info_agent.model,
            llm_provider=agent_provider
        )

        self.product_agent = BaseAgent(
            name="product_agent",
            tools=[call_products_agent],
            system_prompt_template=langgraph_prompt.get_protection_prompt(self.graph_type),
            settings=settings,
            llm_config=settings.product_agent.model,
            llm_provider=agent_provider
        )

        # Agente Portafoglio: ricerche sul portafoglio e agenda del consulente senza un cliente
        # specifico. Usa i tool MCP per cdagente: aggiunto SOLO se il server MCP è configurato.
        self.enable_portafoglio_agent = bool(settings.mcp_cliente_insight.enabled and settings.mcp_cliente_insight.url)
        if self.enable_portafoglio_agent:
            self.portafoglio_agent = PortafoglioAgent(
                name="portafoglio_agent",
                tools=[cerca_clienti_portafoglio, get_campagne_portafoglio,
                       get_appuntamenti_settimana, get_appuntamenti_futuri, get_appuntamenti_passati],
                system_prompt_template=langgraph_prompt.get_portafoglio_agent_prompt(),
                settings=settings,
                llm_config=settings.portafoglio_agent.model,
                llm_provider=agent_provider
            )

        self.omonimia_agent = OmonimiaAgent(
            name="omonimia_agent",
            tools=[],
            system_prompt_template=langgraph_prompt.get_omonimia_prompt(),
            settings=settings,
            llm_config=settings.note_agent.model,
            llm_provider=agent_provider,
            type_omonimia='cliente'
        )
        #When we add a subgraph to another graph, we need to call it '_graph' instead of '_agent' to save the correct value of next_agent in the conversation log
        self.client_graph = GrafoClienti(settings=settings, agent_provider=get_agent_provider())


        self.summarize_agent = SummarizeAgent(
            name="summarize_agent",
            tools=[],
            system_prompt_template=get_summarize_agent_prompt(),
            settings=settings,
            llm_config=settings.summarize_agent.model,
            llm_provider=agent_provider
        )
        #When we add a subgraph to another graph, we need to call it '_graph' instead of '_agent' to save the correct value of next_agent in the conversation log
        self.financial_graph = GrafoFinancial(settings=settings, agent_provider=get_agent_provider())


        self.guardrails_check = GuardrailsAgent(
            name="guardrails_check",
            tools=[],
            system_prompt_template=get_guardrails_prompt(),
            settings=settings,
            llm_config=settings.guardrails_check_agent.model,
            llm_provider=agent_provider
        )

        self.cross_questions_and_refine_agent= CrossQuestions_RefineAgent(
            name= "cross_questions_and_refine_agent",
            tools=[],
            system_prompt_template='',
            settings=settings,
            llm_config=settings.crossquestions_refine_agent.model,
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
            ) -> Literal[get_agent_tools_node_name(name), "cross_questions_and_refine_agent"]:
                if state.messages[-1].tool_calls:
                    return f"{name}Tools"
                return  "cross_questions_and_refine_agent"

            return get_conditional_path

        # Funzione che specifica il routing dal Supervisor
        # il valore di return -> Literal[...] è fondamentale per visualizzare correttamente i collegamenti nel grafico
        def supervisor_agent_routing(
            state: SuperAgentStateClient,
        ) -> Literal[
            self.product_agent.name,
            self.vita_sicura_info_agent.name,
            self.omonimia_agent.name,
            "client_graph",
            "financial_graph",
        ]:
            if state.next_agent == self.product_agent.name:
                return self.product_agent.name
            if state.next_agent == self.vita_sicura_info_agent.name:
                return self.vita_sicura_info_agent.name
            if state.next_agent == self.omonimia_agent.name:
                return self.omonimia_agent.name

            if state.next_agent == "client_graph":
                return "client_graph"
            if state.next_agent == "financial_graph":
                return "financial_graph"
            if self.enable_portafoglio_agent and state.next_agent == self.portafoglio_agent.name:
                return self.portafoglio_agent.name
            logger.info(
                f"Conv {state.conversation_id}. Next agent not recognized: {state.next_agent}. Defaulting to product agent.")

            return self.product_agent.name

        def gestione_codice_cliente_routing(state: SuperAgentStateClient) -> Literal[
            "client_graph",
            END
        ]:

            logger.debug(f"Entrata in gestione_codice_cliente_routing con stato: {state}")
            # codice_cliente vuoto, cliente appena chiesto o omonomia
            if state.codice_cliente in [None, "None", 'unknown', 'Unknown', ""] or isinstance(state.codice_cliente, list):
                return END
            if isinstance(state.codice_cliente, str):
                return 'client_graph'
            if state.next_agent == "client_graph":
                return "client_graph"
            else:
                return END

        self.workflow = StateGraph(SuperAgentStateClient)

        # add nodes to graph
        self.workflow.add_node(
            self.orchestrator_agent.name, self.orchestrator_agent.call_agent_structured
        )  # orchestrator node

        self.workflow.add_node(
            self.summarize_agent.name, self.summarize_agent.call_agent
        )

        self.workflow.add_node(
            self.vita_sicura_info_agent.name, self.vita_sicura_info_agent.call_agent
        )  # Vita Sicura agent info node

        self.workflow.add_node(
            self.omonimia_agent.name, self.omonimia_agent.call_agent_omonimia_client
        )

        self.workflow.add_node(
            self.product_agent.name, self.product_agent.call_agent
        )  # Protection agent node

        self.workflow.add_node(
            ToolNode(
                tools=self.product_agent.tools.values(),  # Tool del protection agent
                handle_tool_errors=True,
                name=get_agent_tools_node_name(self.product_agent.name),
            )
        )

        self.workflow.add_node(
            'financial_graph', self.financial_graph.graph
        )


        self.workflow.add_node(
            'client_graph', self.client_graph.graph
        )

        self.workflow.add_node(
            self.guardrails_check.name, self.guardrails_check.call_agent
        )

        # Nodo Portafoglio + relativo ToolNode: aggiunti SOLO se il server MCP è configurato.
        if self.enable_portafoglio_agent:
            self.workflow.add_node(
                self.portafoglio_agent.name, self.portafoglio_agent.call_agent
            )
            self.workflow.add_node(
                ToolNode(
                    tools=self.portafoglio_agent.tools.values(),
                    handle_tool_errors=True,
                    name=get_agent_tools_node_name(self.portafoglio_agent.name),
                )
            )

        self.available_nodes = self.workflow.nodes.keys()

        self.workflow.add_node(self.cross_questions_and_refine_agent.name, lambda state : self.cross_questions_and_refine_agent.call_agent(state,nodes=self.available_nodes))

        # Set entry point
        self.workflow.add_edge(START, self.guardrails_check.name)
        self.workflow.add_edge(START, self.summarize_agent.name)

        self.workflow.add_edge(self.summarize_agent.name, self.orchestrator_agent.name)


        # Set edges

        # path_map costruito dinamicamente: include 'portafoglio_agent' solo se abilitato.
        orchestrator_routing_targets = [
            self.product_agent.name,
            self.vita_sicura_info_agent.name,
            self.omonimia_agent.name,
            "client_graph",
            "financial_graph",
        ]
        if self.enable_portafoglio_agent:
            orchestrator_routing_targets.append(self.portafoglio_agent.name)

        self.workflow.add_conditional_edges(
            self.orchestrator_agent.name, supervisor_agent_routing, orchestrator_routing_targets
        )

        self.workflow.add_conditional_edges(
            self.product_agent.name,
            agent_tool_conditional_path(self.product_agent.name),
        )
        self.workflow.add_edge(
            get_agent_tools_node_name(self.product_agent.name),
            self.product_agent.name,
        )

        # Edge del ciclo agente<->tool per il Portafoglio agent (solo se abilitato).
        if self.enable_portafoglio_agent:
            self.workflow.add_conditional_edges(
                self.portafoglio_agent.name,
                agent_tool_conditional_path(self.portafoglio_agent.name),
            )
            self.workflow.add_edge(
                get_agent_tools_node_name(self.portafoglio_agent.name),
                self.portafoglio_agent.name,
            )

        self.workflow.add_conditional_edges(
            self.omonimia_agent.name, gestione_codice_cliente_routing
        )
    
        
        # se next agent è noteagent
        # self.workflow.add_edge(self.guardrails_check.name, get_agent_tools_node_name(self.note_agent.name))

        self.workflow.add_edge(self.guardrails_check.name, END)
        self.workflow.add_edge(self.vita_sicura_info_agent.name, self.cross_questions_and_refine_agent.name)
        self.workflow.add_edge("financial_graph", self.cross_questions_and_refine_agent.name)


        self.workflow.add_edge(self.cross_questions_and_refine_agent.name, END)

        # Memoria della conversazione: in memoria (si perde al riavvio del kernel).
        self.checkpointer = InMemorySaver()

        self.graph = self.workflow.compile(
            checkpointer=self.checkpointer
        )
