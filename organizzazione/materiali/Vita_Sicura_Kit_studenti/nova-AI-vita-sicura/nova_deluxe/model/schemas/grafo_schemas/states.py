from typing import (
    Annotated, Any, List, Optional, Union
)
from langchain_core.messages import (
     AnyMessage
)

from pydantic import BaseModel, Field

from langgraph.graph import add_messages


# TO DO: Rendilo + generico
class BaseAgentState(BaseModel):
    messages: Annotated[List[AnyMessage], add_messages]
    summary: str = Field(default=None, description="Context of the conversation")
    conversation_id: str ='000'
    message_id: str ='1'
    guardrails: bool = True
    next_agent: Optional[str] = None
    token: str = Field(default=None, description="Token for authentication")
    query: Optional[str] = Field(default=None, description="User question and input")
    logging_context: Optional[str] = Field(default='', description="Logging context for tracing requests")
    user_name: str = ''
    user_surname: str =''
    user_cdagente: str = Field(default="", description="ID of the user")
    attachments: Optional[dict] = Field(default_factory=dict, description="Attachments in the conversation, such as PDFs or MP3s")
    user_id: Optional[str] = None
    default_product: Optional[str] = Field(default=None, description="Prodotto di default risolto dal canale (header). Usato come fallback quando il prodotto non e' in query ne' nello storico")


class SuperAgentState(BaseAgentState):
    category_product: str = Field(default="", description="Product category for tool call_products_agent")
    next_agent_financial: Optional[str] = Field(default=None, description="Next Agent to call in subgraph financial")
    requested_document_type: Optional[str] = Field(default=None, description="Type of document requested by user (e.g., 'report', 'podcast', 'market_report', 'company_profile'). Used by document agents to return correct file.")

class SuperAgentStateClient(SuperAgentState):
    next_agent_client: Optional[str] = Field(default=None, description="Next Agent to call in subgraph client")
    codice_cliente: Optional[Union[str, list]] = Field(default=None, description="Client's unique ID for which the user has requested information, it is a string or a list of strings if multiple results are found")
    client_name: Optional[str] =  Field(default=None, description="Client's name for which the user has requested information")
    client_surname: Optional[str] =  Field(default=None, description="Client's surname for which the user has requested information")
    client_birth_date: Optional[str] = Field(default=None, description="Client's birth date in the format YYYY-MM-DD for which the user has requested information")
    codice_cliente_client_key: Optional[str] = Field(default=None, description="Normalized NAME|SURNAME of the client the codice_cliente refers to, used to reuse the codice_cliente across turns")


# header info: da mock/data/users.json
class OutputExtractHeadersInfo(BaseModel):
    user_id: str 
    user_name: str
    user_surname: str
    cdagente: str
    codice_dominio: str
    token: str
    logging_context: Optional[str]
    default_product: Optional[str] = None

class OutputBaseGraphConversation(BaseModel):
    model_msg: str
    thread_id: str
    called_agent: str
    attachments: Optional[dict] = Field(default_factory=dict, description="Attachments in the conversation, such as PDFs or MP3s")