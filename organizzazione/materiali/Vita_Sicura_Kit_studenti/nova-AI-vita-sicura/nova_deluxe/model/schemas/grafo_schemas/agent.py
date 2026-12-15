import logging
from datetime import datetime
from typing import Dict, List, Optional, TypeVar, Any, Generic
import pendulum
from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, SystemMessage
from langchain_core.messages.utils import count_tokens_approximately, trim_messages
from langchain_core.prompts import PromptTemplate
from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field, model_validator

from nova_deluxe.model.prompt.utils import build_customized_prompt_parts
from nova_deluxe.utils.llm.llm_provider import AgentProvider
from nova_deluxe.utils.llm.seed import get_seed_from_graph_state
from nova_deluxe.utils.settings import EnableElement, ModelConfig, Settings, get_settings
from nova_deluxe.model.schemas.grafo_schemas.utils.guardrails import risposta_guardrails_generic
from nova_deluxe.model.schemas.grafo_schemas.states import BaseAgentState, SuperAgentStateClient
from nova_deluxe.model.prompt.dynamic_prompt import financial_cross_agent_prompt,generic_cross_agent_prompt
from nova_deluxe.model.grafo.sottografo_clienti.agente_cliente.tools_fun import retrieve_client_codice_cliente
# Documenti Financial: file locali in mock/data/financial/documents
from nova_deluxe.model.grafo.sottografo_financial.agente_report.tools import get_file_base64, FINANCIAL_FILES_SETTINGS
from nova_deluxe.model.schemas.grafo_schemas.states import SuperAgentState 
logger = logging.getLogger("nova_core_logger")
risposta_guardrails_note_agent = "La nota che hai inserito non è conforme alla nostra policy interna, quindi non posso inserirla"


OutStruct = TypeVar("OutStruct", bound=BaseModel)
# Generic state type - preserves specific state subclass through operations
StateT = TypeVar("StateT", bound=BaseAgentState)


class BaseAgent(Generic[StateT]):
    """
    Base agent class for handling LLM interactions with tools and prompts.
    
    Generic over StateT to preserve the specific state type through operations.
    """

    def __init__(
        self,
        name: str,
        system_prompt_template: str,
        settings: Settings,
        llm_config: ModelConfig,
        llm_provider: AgentProvider,
        tools: Optional[List[BaseTool]] = None,
        schema: Optional[OutStruct] = None,
        trim_max_tokens: int = 5000,
    ):
        self.name = name
        self.tools: Dict[str, BaseTool] = {tool.name: tool for tool in tools or []}
        self.schema = schema
        self.trim_max_tokens = trim_max_tokens
        self.settings = settings
        self.system_prompt = PromptTemplate.from_template(system_prompt_template)

        # Initialize main LLM
        self.llm = llm_provider.get_llm(model_config=llm_config, settings=settings)

        # Bind tools to LLM if provided
        if tools:
            self.llm = self.llm.bind_tools(tools)
            logger.debug(f"Tools bound to LLM for agent '{name}': {[tool.name for tool in tools]}")

    @staticmethod
    def _extract_text_content(content, default: str = "") -> str:
        """Extract text from Gemini 3.x response content."""
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            return next(
                (item.get('text', default) for item in content
                 if item.get('type') == 'text'),
                default
            )
        return default

    def _clean_messages_for_llm(self, messages: List[AnyMessage]) -> List[AnyMessage]:
        """
        Clean messages by extracting only text content before sending to LLM.
        Keeps metadata in state, but removes it from LLM input.
        Preserves essential fields like tool_calls, id, etc.
        """
        cleaned_messages = []
        for msg in messages:
            if isinstance(msg, AIMessage):
                text_content = self._extract_text_content(msg.content)
                # If no text extracted and no tool calls, pass original content to avoid empty parts
                if not text_content and not msg.tool_calls:
                    cleaned_messages.append(msg)
                    continue
                cleaned_msg = AIMessage(
                    content=text_content,
                    name=msg.name,
                    id=msg.id,
                    tool_calls=msg.tool_calls,
                    invalid_tool_calls=msg.invalid_tool_calls
                )
                cleaned_messages.append(cleaned_msg)
            elif isinstance(msg, HumanMessage):
                text_content = self._extract_text_content(msg.content) if not isinstance(msg.content, str) else msg.content
                if text_content:
                    cleaned_messages.append(HumanMessage(content=text_content))
                else:
                    cleaned_messages.append(msg)
            else:
                cleaned_messages.append(msg)

        return cleaned_messages

    def _modify_response(self, response: AIMessage) -> AIMessage:
        """Add agent name to response message."""
        response.name = self.name
        return response

    def _trim_messages(self, messages: List[AnyMessage]) -> List[AnyMessage]:
        """Trim messages to stay within token limits."""
        result = trim_messages(
            messages,
            strategy="last",
            token_counter=count_tokens_approximately,
            max_tokens=self.trim_max_tokens,
            start_on="human",
            end_on=("human", "tool"),
        )
        if result == []:
            logger.warning("All messages were trimmed due to token limits. Increasing trim_max_tokens")
            while result == [] and self.trim_max_tokens <= 9000:
                self.trim_max_tokens += 1000
                result = trim_messages(
                    messages,
                    strategy="last",
                    token_counter=count_tokens_approximately,
                    max_tokens=self.trim_max_tokens,
                    start_on="human",
                    end_on=("human", "tool"),
                )
        #ancora vuoto?????
        if result == []:
            logger.error("All messages were trimmed even after increasing trim_max_tokens. Returning original messages.")
            return messages
        return result

    def _create_system_message(self, state: StateT) -> SystemMessage:
        """Create system message from template and state."""
        return SystemMessage(
            self.system_prompt.format(
                **{k: state.model_dump()[k] for k in self.system_prompt.input_variables}
            )
        )

    def call_agent(self, state: StateT) -> Dict[str, List[AIMessage]]:
        """
        Call agent with context and token management.

        Args:
            state: Current conversation state containing messages and context

        Returns:
            Dictionary containing the agent's response message
        """
        system_message = self._create_system_message(state)
        # Validate prompt content
        prompt_content = system_message.content if hasattr(system_message, "content") else str(system_message)

        if not prompt_content or not prompt_content.strip():
            logger.warning("Empty prompt, cannot send request to LLM.")
            return {
                "messages": [
                    AIMessage(
                        content="Error: empty prompt, cannot generate response.",
                        name=self.name
                    )
                ]
            }

        # Trim messages and combine with system message
        trimmed_messages = self._trim_messages(state.messages)
        messages = [system_message] + trimmed_messages

        logger.debug(f"len message{len(messages)} before cleaning")
        # Clean messages before sending to LLM (removes metadata, keeps only text)
        cleaned_messages = self._clean_messages_for_llm(messages)

        logger.debug(f"len message{len(cleaned_messages)} after cleaning")
        logger.debug(f"Agent '{self.name}' calling LLM with {len(cleaned_messages)} messages")

        # Invoke LLM with retry logic
        answer = (
            self.llm.get_llm(get_seed_from_graph_state(state))
            .with_retry(stop_after_attempt=3)
            .invoke(cleaned_messages)
        )
        #answer =next((item['text'] for item in answer.content if item['type'] == 'text'), "") 
        answer = self._modify_response(answer)
        
        logger.debug(f"Agent '{self.name}' received response from LLM")
        return {"messages": [answer]}

    def call_agent_structured(self, state: StateT) -> Dict:
        """
        Call agent with structured output.

        Args:
            state: Current conversation state

        Returns:
            Updated state with agent response and metadata
        """
        system_message = self._create_system_message(state)
        messages = [system_message] + state.messages

        # Clean messages before sending to LLM
        cleaned_messages = self._clean_messages_for_llm(messages)

        logger.debug(f"Agent '{self.name}' calling LLM with structured output")

        answer = (
            self.llm.get_llm(get_seed_from_graph_state(state))
            .with_structured_output(self.schema)
            .with_retry(stop_after_attempt=3)
            .invoke(cleaned_messages)
        )
        
        # Build state update from structured response
        state_update = answer.model_dump(exclude_none=True, exclude_unset=True)
        state_update["messages"] = state.messages
        
        # Add specific fields if they exist in the answer
        for field in ["next_agent", "query", "client_name", "client_surname"]:
            if hasattr(answer, field):
                state_update[field] = getattr(answer, field)

        return state_update
 
# indice = pendulum day_of_week (lunedì = 0)
GIORNI_SETTIMANA = ("lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica")


class DataOdiernaAgent(BaseAgent[StateT]):
    """BaseAgent che aggiunge al prompt di sistema la data di oggi, calcolata a ogni chiamata.

    La data non è nello stato: senza, gli agenti con tool su date (agenda, appuntamenti)
    risolvono richieste come "settimana prossima" o "dal 26 al 30" su date inventate.
    """

    def _create_system_message(self, state: StateT) -> SystemMessage:
        oggi = pendulum.now("Europe/Rome")
        system_message = super()._create_system_message(state)
        return SystemMessage(
            f"{system_message.content}\n\nOggi è {GIORNI_SETTIMANA[oggi.day_of_week]} "
            f"{oggi.format('DD/MM/YYYY')} (formato date per i tool: {oggi.format('YYYY-MM-DD')})."
        )


class GuardrailsAgent(BaseAgent[StateT]):
    """Agent for evaluating query safety using guardrails."""

    def call_agent(self, state: StateT) -> Dict[str, bool]:
        """
        Evaluate if a query is safe or should be blocked.

        Args:
            state: Current conversation state

        Returns:
            Dictionary with guardrails status (True = safe, False = blocked)
        """

        model = self.llm.get_llm(get_seed_from_graph_state(state))
        chain = self.system_prompt | model
        
        if not isinstance(state.messages, list) or not state.messages:
            logger.warning("Guardrails: messages is empty or not a list. Defaulting to safe.")
            return {"guardrails": True}
        
        query = state.messages[-1]

        try:
            output = chain.with_retry(stop_after_attempt=3).invoke({"query": query})
            output_text = self._extract_text_content(output.content)
            is_blocked = "yes" in output_text.lower()
            
            if is_blocked:
                logger.info("Guardrails: Question blocked")
                return {"guardrails": False}
            else:
                logger.info("Guardrails: Question is safe")
                return {"guardrails": True}

        except Exception as e:
            logger.error(f"Error during guardrail processing: {e}. Defaulting to safe.")
            return {"guardrails": True}


class SummarizeAgent(BaseAgent[StateT]):
    """Agent for summarizing conversation history."""

    DEFAULT_SUMMARY = "L'utente sta avendo una conversazione con Nova."

    def _clean_and_filter_messages(self, state_dict: Dict) -> str:
        """
        Extract and format human and AI messages from state.

        Args:
            state_dict: State dictionary containing messages

        Returns:
            Formatted string of filtered messages
        """
        filtered_content = []

        for msg in state_dict.get("messages", []):
            msg_type = msg.get("type")
            content = msg.get("content")

            if msg_type == "human":
                filtered_content.append(f"Human message:\n{content}\n")
            elif msg_type == "ai":
                # Handle list or string content
                if isinstance(content, list) and content:
                    content = content[-1]
                if isinstance(content, str) and content.strip():
                    filtered_content.append(f"AI message:\n{content}\n")

        return "\n".join(filtered_content)

    def call_agent(self, state: StateT) -> Dict[str, str]:
        """
        Summarize conversation if it exceeds token threshold.

        Args:
            state: Current conversation state

        Returns:
            Dictionary with summary of the conversation
        """
        # Check if summarization is needed based on message token count
        token_threshold = self.trim_max_tokens / 2
        
        if count_tokens_approximately(state.messages) < token_threshold:
            return {"summary": self.DEFAULT_SUMMARY}

        # Clean and filter messages
        state_dump = state.model_dump()
        filtered_messages = self._clean_and_filter_messages(state_dump)

        # Check again after filtering
        if count_tokens_approximately(filtered_messages) < token_threshold:
            return {"summary": self.DEFAULT_SUMMARY}

        # Generate summary using LLM
        model = self.llm.get_llm(get_seed_from_graph_state(state))
        chain = self.system_prompt | model

        try:
            output = chain.with_retry(stop_after_attempt=3).invoke({"messages": filtered_messages})

            # Extract summary from output
            summary = self._extract_text_content(output.content)

            logger.debug(f"SummarizeAgent generated summary: {summary}")
            return {"summary": summary}
            
        except Exception as e:
            logger.error(f"Error during summarization: {e}")
            return {"summary": self.DEFAULT_SUMMARY}



class OrchestratorAgent(BaseAgent[StateT]):
    """
    Agent for orchestrating multi-agent workflows with tool binding.
    
    Inherits from BaseAgent and uses the speech_bot model configuration.
    """

    def __init__(
        self,
        name: str,
        system_prompt_template: str,
        settings: Settings,
        agent_provider: AgentProvider,
        llm_config: ModelConfig ,
        tools: Optional[List[BaseTool]] = None,
        max_tokens: int = 6000,
    ):
        super().__init__(
            name=name,
            system_prompt_template=system_prompt_template,
            settings=settings,
            llm_config=llm_config,
            llm_provider=agent_provider,
            tools=tools,
            trim_max_tokens=max_tokens,
        )

class CodiceClienteSelectionOutput(BaseModel):
    birth: Optional[str] = Field(default=None, description="Data di nascita del cliente selezionato, formato YYYY-MM-DD")
    possible_codici_cliente: List[dict] = Field(default_factory=list, description="Lista di clienti con stesso nome e cognome, distinti per date di nascita")


class CrossQuestions_RefineAgent(BaseAgent):
    """
    Agent for generating cross-questions to refine responses.
    
    TODO: Consider making this more generic and enriching per use case.
    """

    def __init__(
        self,
        name: str,
        system_prompt_template: str,
        settings: Settings,
        llm_config: ModelConfig,
        llm_provider: AgentProvider,
        #generic_prompt_template: str,
        #financial_prompt_template: str ='',
        tools: Optional[List[BaseTool]] = None,
        schema: Optional[OutStruct] = None,
        trim_max_tokens: int = 6000,
    ):
        super().__init__(
            name,
            system_prompt_template,
            settings,
            llm_config,
            llm_provider,
            tools=tools,
            schema=schema, 
            trim_max_tokens=trim_max_tokens,
        )
        self.financial_prompt = PromptTemplate.from_template(financial_cross_agent_prompt())
        self.generic_prompt = PromptTemplate.from_template(generic_cross_agent_prompt())

    def _should_skip_cross_questions(self, state: SuperAgentState) -> bool:
        """Check if cross-questions should be skipped."""
        if self.settings.enable_cross_questions == EnableElement.DISABLED:
            return True
        
        if not state.guardrails:
            return True
            
        # portafoglio_agent: elenchi di clienti dai tool, la riscrittura rischia di alterarli
        if state.next_agent in {"note_agent", "portafoglio_agent"}:
            return True
        
        if state.next_agent_financial in {"report_agent", "document_agent", "sottostanti_agent"}:
            return True
            
        return False

    def _extract_answer_and_references(self, answer: str) -> tuple[str, str]:
        """
        Split answer into main content and references section.
        
        Args:
            answer: Full answer text
            
        Returns:
            Tuple of (main_answer, references_section)
        """
        # Normalize reference marker
        answer = answer.replace("RIFERENZI:", "RIFERIMENTI:")
        answer = answer.replace("RIFERENZE", "RIFERIMENTI")
        
        reference_index = answer.find("RIFERIMENTI")
        if reference_index != -1:
            return answer[:reference_index], answer[reference_index:]
        return answer, ""

    def _append_references(self, content: str, references: str) -> str:
        """Append references to content if references exist."""
        if not references:
            return content
        return f"{content}\n\n{references}"

    def call_agent(
        self, 
        state: SuperAgentState, 
        nodes: List
    ) -> Optional[Dict[str, List[AIMessage]]]:
        """
        Generate cross-questions to refine the agent's response.
        
        Args:
            state: Current conversation state
            nodes: Available agent nodes for cross-questioning
            
        Returns:
            Dictionary with refined message, or None if skipped
        """
        if self._should_skip_cross_questions(state):
            if not state.guardrails:
                message = risposta_guardrails_note_agent if state.next_agent == "note_agent" else risposta_guardrails_generic  # Should use risposta_guardrails_note_agent for note_agent
                state.messages[-1].content = message
            return None




        logger.debug(f"CrossQuestions_RefineAgent processing for next_agent: {state.next_agent}")

        # Extract answer content
        last_message = state.messages[-1]
        answer = self._extract_text_content(last_message.content)
        if not answer:
            # The LLM can return no text block (e.g. thinking-only, max tokens, safety): skip refinement
            block_types = [item.get('type') for item in last_message.content] if isinstance(last_message.content, list) else []
            logger.warning(
                f"CrossQuestions_RefineAgent: empty answer from '{state.next_agent}', skipping refinement. "
                f"block_types={block_types}, response_metadata={getattr(last_message, 'response_metadata', {})}"
            )
            return None

        # Split answer and references
        answer_main, answer_references = self._extract_answer_and_references(answer)

        # Get current weekday
        weekday = datetime.now().strftime("%A")

        # Build customized prompt parts
        available_agents_functions, customised_cross_questions = build_customized_prompt_parts(
            nodes, state.next_agent)

        # Choose appropriate prompt
        prompt = self.financial_prompt if state.next_agent == "financial_graph" else self.generic_prompt

        # Generate cross-questions
        model = self.llm.get_llm(get_seed_from_graph_state(state))
        chain = prompt | model
        
        output = chain.with_retry(stop_after_attempt=3).invoke({
            "query": state.query,
            "answer": answer_main,
            "next_agent": state.next_agent,
            "agents_functions": available_agents_functions,
            "customized_cross_questions": customised_cross_questions,
            "weekday": weekday,
            "message_id": state.message_id[0],
            "user_name": state.user_name,
        })

        # Append references to output
        output_text = self._extract_text_content(output.content)

        output_text_with_references = self._append_references(output_text, answer_references)

        return {"messages": [AIMessage(output_text_with_references)]}



class DocumentOutputFinancial(BaseModel):
    """Structured output of document_agent: always returns the most appropriate doc_key."""
    doc_key: str = Field(description="Chiave del documento da restituire. Valori: financial_news, panoramica_gestioni, podcast, guida_incontro, futuro_sicuro_schede_fondi, futuro_sicuro_composizioni_suggerite, futuro_sicuro_note_gestore_su_misura, futuro_sicuro_osservatorio_percorsi, futuro_sicuro_approfondimento_azionario, futuro_sicuro_approfondimento_obbligazionario, futuro_sicuro_ribilanciamento_percorsi, futuro_sicuro_note_gestore_programmata.")


class DocumentFinancialAgent(BaseAgent):
    """LLM agent that decides which document to return, or asks for clarification when ambiguous."""

    def call_agent_structured(self, state: StateT) -> Dict:
        trimmed = self._trim_messages(state.messages)
        storico_cleaned = self._clean_messages_for_llm(trimmed)


        query = state.query or (state.messages[-1].content if state.messages else "")

        system_message = SystemMessage(
            content=self.system_prompt.format(
                query=query,
                storico_conversazione=storico_cleaned,
            )
        )

        answer: DocumentOutputFinancial = (
            self.llm.get_llm(get_seed_from_graph_state(state))
            .with_structured_output(DocumentOutputFinancial)
            .with_retry(stop_after_attempt=3)
            .invoke([system_message, HumanMessage(content='.')])
        )

        return {
            "next_agent_financial": self.name,
            "requested_document_type": answer.doc_key,
        }


class DocumentRetrieverFinancial:
    """Deterministic node: reads requested_document_type from state, fetches file, writes attachments."""

    def __init__(self, settings: Settings = None):
        from nova_deluxe.utils.settings import get_settings as _get_settings
        self.settings = settings or _get_settings()

    def call_document_retriever(self, state) -> Dict:
        doc_type = getattr(state, 'requested_document_type', None)
        files_settings = FINANCIAL_FILES_SETTINGS

        if not doc_type or doc_type not in files_settings:
            logger.warning(f"document_retriever: invalid doc_type '{doc_type}', defaulting to 'financial_news'")
            doc_type = 'financial_news'

        config = files_settings[doc_type]
        return {
            "requested_document_type": "CLARIFICATION_NEEDED",
            "messages": [AIMessage(content=config['message'], name="document_retriever")],
            "attachments": {
                "type": config["file_key"],
                "content": get_file_base64(config['file_type'], config["bkt_filename"]),
                "name_file": config['bkt_filename'],
            },
        }





class CodiceClienteSelectionOutput(BaseModel):
    birth: Optional[str] = Field(default=None, description="Data di nascita del cliente selezionato, formato YYYY-MM-DD")
    possible_codici_cliente: List[dict] = Field(default_factory=list, description="Lista di clienti con stesso nome e cognome, distinti per date di nascita")

class OmonimiaAgent(BaseAgent):
    def __init__(self, name: str, system_prompt_template: str, settings: Settings, llm_config: ModelConfig, llm_provider: AgentProvider, tools: Optional[List[BaseTool]] = None, schema: Optional[OutStruct] = CodiceClienteSelectionOutput, trim_max_tokens: int = 6000, type_omonimia = 'cliente'):
        super().__init__(name, system_prompt_template, settings, llm_config, llm_provider, tools=tools, schema=CodiceClienteSelectionOutput, trim_max_tokens=trim_max_tokens)

        self.type_omonimia = type_omonimia

    def call_agent(self, state: SuperAgentStateClient):

        try:

            logger.debug(f"Retrieving codice cliente for state: {state}")

            codice_cliente_result = retrieve_client_codice_cliente(
                state.client_name,
                state.client_surname,
                state.logging_context,
                state.token,
                state.user_cdagente,
                settings=self.settings,
            )


            logger.debug(f"STATE in codice_cliente_retriever {state}")
            logger.debug(f"{codice_cliente_result}")
            if isinstance(codice_cliente_result, dict) and "codice_cliente" in codice_cliente_result:
                return {"codice_cliente": codice_cliente_result["codice_cliente"], "messages": [AIMessage(content=f"Codice cliente trovato con nome {state.client_name} e cognome {state.client_surname} uguale a {codice_cliente_result['codice_cliente']}", name=self.name)]}
            
            #elif isinstance(codice_cliente_result, list) and len(codice_cliente_result) >1:
            #    return {"codice_cliente": codice_cliente_result, "messages": [f"Ho trovato diversi clienti con nome {state.client_name} e cognome {state.client_surname}. Per favore, conferma la data di nascita tra: {[i['birth']+'-' for i in codice_cliente_result]}"]}

            elif isinstance(codice_cliente_result, str) and "non trovato" in codice_cliente_result.lower():

                return {
                    "codice_cliente": None,
                    "messages": [AIMessage(
                        content=self._cliente_non_trovato_message(state, codice_cliente_result),
                        name=self.name)]
                }

            else:

                logger.debug(f"Trovata omonimia o nessun risultato per {state.client_name} {state.client_surname}. Risultato: {codice_cliente_result}")
                # Aggiorna lo stato con la lista di risultati
                state.codice_cliente = codice_cliente_result

                seed = get_seed_from_graph_state(state)

                system_message = SystemMessage(
                    self.system_prompt.format(
                        **{k: state.model_dump()[k] for k in self.system_prompt.input_variables}
                    )
                )
                messages = [system_message] + state.messages
                logger.debug(f"Messages for LLM: {messages}")

                trimmed_messages = trim_messages(
                    state.messages,
                    strategy="last",
                    token_counter=count_tokens_approximately,
                    max_tokens=self.trim_max_tokens,
                    start_on="human",
                    end_on=("human", "tool"),
                )
                messages = [system_message] + trimmed_messages

                # Clean messages before sending to LLM
                cleaned_messages = self._clean_messages_for_llm(messages)

                logger.debug(f"Messages for LLM: {cleaned_messages}")


                answer = (
                        self.llm.get_llm(get_seed_from_graph_state(state))
                        .with_structured_output(self.schema)
                        .with_retry(stop_after_attempt=3)
                        .invoke(cleaned_messages)
                    )
                # answer is already structured output (self.schema), no need to extract
                possible_birth=[i['birth'] for i in codice_cliente_result]
                logger.debug(f"Answer from LLM : {answer.birth}")

                if answer.birth is None or answer.birth.strip() == "" or answer.birth.strip()=="None":
                    return {"codice_cliente":codice_cliente_result, "messages": [AIMessage(content=f"Ho trovato più clienti chiamati {state.client_name} {state.client_surname}. Potresti dirmi quali tra queste è la data di nascita del cliente che stai cercando? {' , '.join(possible_birth)}", name=self.name)]}
                else:
                    if answer.birth in possible_birth:
                        chosen_codice_cliente = [s for s in codice_cliente_result if s['birth'] == answer.birth][0]['codice_cliente']
                        logger.debug(f"State codice cliente updated with birth {answer.birth}: {state.codice_cliente}")
                        
                        return {"codice_cliente": chosen_codice_cliente,"client_birth_date":answer.birth, "messages": [AIMessage(content=f"Codice cliente trovato con nome {state.client_name} e cognome {state.client_surname} uguale a {state.codice_cliente}", name=self.name)]}
                    else:
                        try:
                            chosen_birth=pendulum.parse(answer.birth.strip()).format('DD/MM/YYYY')
                            chosen_codice_cliente = [s for s in codice_cliente_result if s['birth'] == chosen_birth][0]['codice_cliente']
                            logger.debug(f"State codice cliente updated with birth {chosen_birth}: {state.codice_cliente}")
                            return {"codice_cliente": chosen_codice_cliente,"client_birth_date":chosen_birth, "messages": [AIMessage(content=f"Codice cliente trovato con nome {state.client_name} e cognome {state.client_surname} uguale a {state.codice_cliente}", name=self.name)]}

                        except Exception as e:
                            logger.debug(f"Birth date {answer.birth} not found in possible_birth: {possible_birth}")

                            return {"codice_cliente":codice_cliente_result, "messages": [AIMessage(content=f"Non ho trovato la data di nascita {answer.birth} tra quelle disponibili: {' , '.join(possible_birth)}. Per favore, riprova.", name=self.name)]}

        except Exception as e:
            logger.error(f"Error in OmonimiaAgent call_agent: {e}")
            return {"codice_cliente": state.codice_cliente, "messages": [AIMessage(
                content="Si è verificato un errore durante la ricerca del cliente, per favore riprova più tardi.",
                name=self.name)]}

    @staticmethod
    def _cliente_non_trovato_message(state: SuperAgentStateClient, codice_cliente_result=None) -> str:
        # con client_data_source="mcp" la ricerca è limitata ai clienti del consulente:
        # "non trovato" vale anche per un cliente esistente ma non associato
        non_trovato = (
            f"Non risultano clienti con nome {state.client_name} e cognome {state.client_surname} "
            f"associati al tuo portafoglio."
        )
        # clienti dal nome simile (errori di battitura o di dettatura): proposti, mai scelti in automatico
        simili = getattr(codice_cliente_result, "simili", None)
        if not simili:
            return f"{non_trovato} Ti chiedo di verificare che nome e cognome siano corretti."

        def descrizione(c):
            nascita = f", nato/a il {c['data_nascita']}" if c.get("data_nascita") else ""
            return f"{c['nome']} {c['cognome']}{nascita}"

        if len(simili) == 1:
            return f"{non_trovato} Intendevi {descrizione(simili[0])}? Se sì, confermamelo e procedo."
        elenco = "\n".join(f"- {descrizione(c)}" for c in simili)
        return f"{non_trovato} Intendevi uno di questi clienti?\n{elenco}\nIndicami quale e procedo."

    def _cliente_mancante_message(self, state: SuperAgentStateClient) -> str:
        # domanda senza un cliente identificato (es. richiesta sul portafoglio) o nome incompleto:
        # meglio chiedere il cliente che chiamare la ricerca con nome/cognome vuoti
        parziale = " ".join(
            p.strip() for p in (state.client_name, state.client_surname) if p and p.strip()
            and p.strip().upper() not in ("NONE", "NULL")
        )
        if parziale:
            return (
                f"Per cercare il cliente mi servono nome e cognome: ho capito solo \"{parziale}\". "
                f"Puoi indicarmeli entrambi?"
            )
        richiesta = "Per aiutarti ho bisogno di sapere a quale cliente ti riferisci: indicami nome e cognome."
        mcp = self.settings.mcp_cliente_insight
        if mcp.enabled and mcp.url:
            # le ricerche sul portafoglio le gestisce portafoglio_agent
            return (f"{richiesta} Se invece cerchi un elenco di clienti (ad esempio non visitati da un certo "
                    f"periodo, di un comune o in campagna), chiedimelo pure senza indicare un nome.")
        return (f"{richiesta} Al momento non posso ancora cercare elenchi di clienti nel tuo portafoglio "
                f"(ad esempio clienti non visitati da un certo periodo, per zona o in campagna).")

    @staticmethod
    def _get_client_key(state: SuperAgentStateClient) -> Optional[str]:
        """Chiave normalizzata nome|cognome del cliente a cui si riferisce il codice_cliente nello stato."""
        name = (state.client_name or "").strip().upper()
        surname = (state.client_surname or "").strip().upper()
        # l'LLM a volte restituisce il valore nullo come stringa
        if name in ("", "NONE", "NULL") or surname in ("", "NONE", "NULL"):
            return None
        return f"{name}|{surname}"

    def call_agent_omonimia_client(self, state: SuperAgentStateClient):
        client_key = self._get_client_key(state)
        if client_key is None:
            logger.info(
                f"Conv {state.conversation_id}. omonimia_agent senza cliente "
                f"(nome={state.client_name!r}, cognome={state.client_surname!r}): chiedo il cliente"
            )
            return {
                "codice_cliente": None,
                "codice_cliente_client_key": None,
                "messages": [AIMessage(content=self._cliente_mancante_message(state), name=self.name)],
            }
        same_client = state.codice_cliente_client_key == client_key

        # Cliente già risolto in un turno precedente: riuso il codice_cliente senza richiamare AppConsulente
        if same_client and isinstance(state.codice_cliente, str) and state.codice_cliente:
            logger.debug(f"Codice cliente in cache per {client_key}: {state.codice_cliente}")
            return {"next_agent": "client_agent", "codice_cliente": state.codice_cliente}

        # Omonimi in attesa di scelta della data di nascita: riuso la lista già recuperata
        pending_homonyms = state.codice_cliente if same_client and isinstance(state.codice_cliente, list) and state.codice_cliente else None

        state_update = self._resolve_codice_cliente_client(state, pending_homonyms)
        resolved_codice_cliente = state_update.get("codice_cliente")
        state_update["codice_cliente_client_key"] = client_key if isinstance(resolved_codice_cliente, (str, list)) and resolved_codice_cliente else None
        return state_update

    def _resolve_codice_cliente_client(self, state: SuperAgentStateClient, pending_homonyms: Optional[list] = None):
        try:
            if pending_homonyms:
                codice_cliente_result = pending_homonyms
            else:
                logger.debug(f"Retrieving codice cliente for state: {state}")

                codice_cliente_result = retrieve_client_codice_cliente(
                    state.client_name,
                    state.client_surname,
                    state.logging_context,
                    state.token,
                    state.user_cdagente,
                    settings=self.settings,
                )
            logger.debug(f"Codice cliente result: {codice_cliente_result}")

            # Caso 1: risultato univoco
            if isinstance(codice_cliente_result, dict) and "codice_cliente" in codice_cliente_result:
                chosen_codice_cliente = codice_cliente_result["codice_cliente"]
                return {
                        "next_agent": "client_agent",
                        "codice_cliente": chosen_codice_cliente,
                        "messages": [AIMessage(content=f"Codice cliente trovato per {state.client_name} {state.client_surname}: {chosen_codice_cliente}", name=self.name)],
                    }

            # Caso 2: più risultati o lista non vuota
            if isinstance(codice_cliente_result, list) and len(codice_cliente_result) > 0:
                state.codice_cliente = codice_cliente_result  # salvo i possibili risultati nello stato

                possible_birth = [item['birth'] for item in codice_cliente_result]

                # Prepara prompt per provare a scegliere automaticamente la data
                system_message = SystemMessage(
                    self.system_prompt.format(
                        **{k: state.model_dump()[k] for k in self.system_prompt.input_variables}
                    )
                )
                trimmed_messages = trim_messages(
                    state.messages,
                    strategy="last",
                    token_counter=count_tokens_approximately,
                    max_tokens=self.trim_max_tokens,
                    start_on="human",
                    end_on=("human", "tool"),
                )
                messages = [system_message] + trimmed_messages

                # Clean messages before sending to LLM
                cleaned_messages = self._clean_messages_for_llm(messages)

                answer = (
                    self.llm.get_llm(get_seed_from_graph_state(state))
                    .with_structured_output(self.schema)
                    .with_retry(stop_after_attempt=3)
                    .invoke(cleaned_messages)
                )

                logger.debug(f"Structured selection birth: {answer.birth}")

                selected_birth = (answer.birth or "").strip() if hasattr(answer, 'birth') else ""

                # Se non è riuscito a scegliere, chiedi esplicitamente
                if not selected_birth:
                    return {
                        "codice_cliente": codice_cliente_result,
                        "messages": [AIMessage(content=f"Ho trovato più clienti chiamati {state.client_name} {state.client_surname}. Qual è la data di nascita corretta tra: {', '.join(possible_birth)}?", name=self.name)],
                    }

                # Prova match diretto
                if selected_birth in possible_birth:
                    chosen_codice_cliente = [s for s in codice_cliente_result if s.get('birth') == selected_birth][0]['codice_cliente']
                    return {
                        "next_agent": "client_agent",
                        "codice_cliente": chosen_codice_cliente,
                        "client_birth_date": selected_birth,
                        "messages": [AIMessage(content=f"Codice cliente selezionato per {state.client_name} {state.client_surname}", name=self.name)],
                    }

                # Prova a normalizzare la data (es. formati diversi)
                try:
                    normalized_birth = pendulum.parse(selected_birth).format('DD/MM/YYYY')
                    if normalized_birth in possible_birth:
                        chosen_codice_cliente = [s for s in codice_cliente_result if s.get('birth') == normalized_birth][0]['codice_cliente']

                        return {
                            "next_agent": "client_agent",
                            "codice_cliente": chosen_codice_cliente,
                            "client_birth_date": normalized_birth,
                            "messages": [AIMessage(content=f"Codice cliente selezionato per {state.client_name} {state.client_surname}", name=self.name)],
                        }
                except Exception:
                    logger.debug("Impossibile normalizzare la data di nascita suggerita dall'LLM")

                # Se arrivo qui, chiedi conferma all'utente
                return {
                    "codice_cliente": codice_cliente_result,
                    "messages": [AIMessage(content=f"Non ho trovato la data {selected_birth} tra quelle disponibili: {', '.join(possible_birth)}. Per favore, indica quella corretta.", name=self.name)],
                }

            # Caso 3: nessun risultato
            logger.debug(f"Nessun risultato per {state.client_name} {state.client_surname}")
            return {
                "codice_cliente": [],
                "messages": [AIMessage(content=self._cliente_non_trovato_message(state, codice_cliente_result), name=self.name)],
            }

        except Exception as e:
            logger.error(f"Error in OmonimiaAgent call_agent_omonimia_client: {e}")
            # codice_cliente a None: un codice_cliente del cliente precedente manderebbe gestione_codice_cliente_routing nel client_graph
            return {"codice_cliente": None, "messages": [AIMessage(content="Si è verificato un errore durante la ricerca del cliente, per favore riprova più tardi.", name=self.name)]}
