from pydantic import Field, BaseModel
from typing import Optional, Literal
# local import
from nova_deluxe.model.schemas.grafo_schemas.states import BaseAgentState, SuperAgentState, SuperAgentStateClient
from nova_deluxe.model.schemas.grafo_schemas.agent import BaseAgent


# LangChain imports
from langchain_core.messages import AIMessage, SystemMessage

import logging

from nova_deluxe.utils.llm.seed import get_seed_from_graph_state

logger = logging.getLogger("nova_core_logger")


class SupervisorOutput(BaseModel):
    """L'output del supervisor agent"""

    next_agent: str = Field(...,description="Prossimo agente da interrogare") 
    query: str = Field(...,description="Domanda dell'utente")
    category_product: Optional[str] = Field(default=None, description="Categoria del prodotto per agente products")
    client_name: Optional[str] = Field(default=None, description="Nome del cliente per client_agent")
    client_surname: Optional[str] = Field(default=None, description="Cognome del cliente per client_agent")
    codice_cliente: Optional[str] = Field(default=None, description="Codice codice_cliente del cliente per client_agent")
    
class SupervisorOutputClienti(BaseModel):
    """L'output del supervisor agent del grafo con clienti: senza codice_cliente, valorizzato solo da omonimia_agent"""

    next_agent: str = Field(...,description="Prossimo agente da interrogare")
    query: str = Field(...,description="Domanda dell'utente")
    category_product: Optional[str] = Field(default=None, description="Categoria del prodotto per agente products")
    client_name: Optional[str] = Field(default=None, description="Nome del cliente per client_agent")
    client_surname: Optional[str] = Field(default=None, description="Cognome del cliente per client_agent")

class SupervisorAgent(BaseAgent):
    # Sovrascriviamo il metodo call_agent_structured in modo che nello stato venga salvato anche il prossimo agente da chiamare
    def call_agent_structured(self, state: BaseAgentState):
                
        rendered = self.system_prompt.format(
            **{k: state.model_dump()[k] for k in self.system_prompt.input_variables}
        )
        
        messages = [SystemMessage(rendered)] + state.messages


        answer: SupervisorOutput = (
            self.llm.get_llm(get_seed_from_graph_state(state))
            .with_structured_output(self.schema)
            .with_retry(stop_after_attempt=3)
            .invoke(messages)
        )
        

        state_update = answer.model_dump(exclude_none=True, exclude_unset=True)

        return state_update
    

class SupervisorOutputFinancial(BaseModel):
    """L'output del supervisor agent"""

    next_agent_financial: str = Field(...,description="Prossimo agente da interrogare")
    query: Optional[str] = Field(default=None, description="Domanda dell'utente")
    requested_document_type: Optional[str] = Field(default=None, description="Type of document to return (e.g., 'report', 'podcast'). Set when routing to document_agent.")

    
class SupervisorFinancial(SupervisorAgent):
    def call_agent_structured(self, state: SuperAgentState):
        messages = [
            SystemMessage(
                self.system_prompt.format(
                    **{
                        k: state.model_dump()[k]
                        for k in self.system_prompt.input_variables
                    }
                )
            )
        ] + state.messages
        answer: SupervisorOutputFinancial = (
            self.llm.get_llm(get_seed_from_graph_state(state))
            .with_structured_output(self.schema)
            .with_retry(stop_after_attempt=3)
            .invoke(messages)
        )

        
        state_update = answer.model_dump(exclude_none=True, exclude_unset=True)
        
        return state_update



class SupervisorOutputCliente(BaseModel):
    """L'output del supervisor agent"""

    next_agent_client: str = Field(..., description="Prossimo agente da interrogare")
    query: str = Field(..., description="Domanda dell'utente")



class SupervisorAgentClient(BaseAgent):
    # Sovrascriviamo il metodo call_agent_structured in modo che nello stato venga salvato anche il prossimo agente da chiamare
    def call_agent_structured(self, state: SuperAgentState):


        print("Dentro il sottografo cliente!")

        messages = [
            SystemMessage(
                self.system_prompt.format(
                    **{
                        k: state.model_dump()[k]
                        for k in self.system_prompt.input_variables
                    }
                )
            )
        ] + state.messages
        answer: SupervisorOutputCliente = (
            self.llm.get_llm(get_seed_from_graph_state(state))
            .with_structured_output(self.schema)
            .with_retry(stop_after_attempt=3)
            .invoke(messages)
        )
                
        state_update = answer.model_dump(exclude_none=True, exclude_unset=True)

        print(f"Dentro il sottografo cliente! {answer.next_agent_client}")


        logger.info(f"[Client Graph] Updated next agent to {answer.next_agent_client}")

        return state_update