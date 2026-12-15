# Standard library imports
import json
import logging
import os
import re
import time
from datetime import datetime
from typing import Any, Dict

# LangChain imports
from langchain_core.messages import HumanMessage

from nova_deluxe.model.schemas.grafo_schemas.states import OutputBaseGraphConversation, BaseAgentState
from nova_deluxe.model.schemas.grafo_schemas.utils_initial_states import init_conversation
from nova_deluxe.utils.node_timing import NodeTimingHandler
from nova_deluxe.utils.settings import Settings, get_settings, TypeGraphEnum
from nova_deluxe.utils.timer import Timer

logger = logging.getLogger('nova_core_logger')
timer = Timer()

emoji_pattern = re.compile("["
        u"\U0001F600-\U0001F64F"  # emoticons
        u"\U0001F300-\U0001F5FF"  # symbols & pictographs
        u"\U0001F680-\U0001F6FF"  # transport & map symbols
        u"\U0001F1E0-\U0001F1FF"  # flags (iOS)
                           "]+", flags=re.UNICODE)


class BaseGraphAssistente:
    """Classe base dei grafi: pre/post-processing dei messaggi e invocazione del grafo.

    - i log delle conversazioni vanno in un file JSONL locale
      (settings.conversation_log_path), utile per misurare latenze e agenti chiamati;
    """

    def __init__(self, settings: Settings = None, graph_type: TypeGraphEnum = TypeGraphEnum.GRAFO_PRINCIPALE,
                 blank_state: BaseAgentState = BaseAgentState(messages=[])):

        self.settings = settings or get_settings()
        self.graph_type = graph_type
        self.blank_state = blank_state
        self.last_node_timings = []  # [(node, seconds)] of the last graph run
        self.last_graph_seconds = None

# TO DO?? Renderlo specifico per use case? 

    def __clean_product_name__(self, user_input: str):
        '''
        Set of rules to clean the user input from product names.
        '''

        user_input = user_input.replace('polizza salute', 'polizza SaluteProtetta')
        user_input = user_input.replace('prodotto sicuro', 'polizza FuturoSicuro')
        user_input = user_input.replace(' la protetta', 'la polizza SaluteProtetta')
        user_input = user_input.replace(' della protetta', ' della polizza SaluteProtetta')
        user_input = user_input.replace('casa serena', ' CasaSerena')
        user_input = user_input.replace('Casa Serena', ' polizza CasaSerena ')
        user_input = user_input.replace('polizza casa', ' polizza CasaSerena')
        user_input = user_input.replace('salute protetta ', 'SaluteProtetta ')
        user_input = user_input.replace('Salute Protetta ', 'SaluteProtetta ')
        user_input = user_input.replace('Salute protetta ', 'SaluteProtetta ')
        user_input = user_input.replace('saluteprotetta ', 'SaluteProtetta ')
        user_input = user_input.replace(' noa ', ' Nova ')
        user_input = user_input.replace(' neva ', ' Nova ')
        user_input = user_input.replace('futuro sicuro', 'FuturoSicuro')
        user_input = user_input.replace('Futuro Sicuro', 'FuturoSicuro')
        user_input = user_input.replace('risparmio costante', 'RisparmioCostante')
        user_input = user_input.replace('Risparmio Costante', 'RisparmioCostante')
        user_input = user_input.replace('pensione serenità', 'PensioneSerenita')
        user_input = user_input.replace('Pensione Serenità', 'PensioneSerenita')
        user_input = user_input.replace('pensione serenita', 'PensioneSerenita')
        user_input = user_input.replace('in futuro', 'in FuturoSicuro')
        user_input = user_input.replace('in pensione', 'in PensioneSerenita')
        user_input = user_input.replace('in risparmio', 'in RisparmioCostante')
        # Notification and Conversation Starter
        stripped = user_input.strip()
        if stripped == "FINANCIAL_NEWS" or stripped == "FINANCIAL_NEWS_QUERY":
            user_input = "Dammi il documento in pdf delle financial news"
        elif stripped == "PRODOTTI":
            user_input = "Su quali prodotti mi puoi aiutare?"
        return user_input

    def __add_human_message__(self, initial_state, user_input: str):
        '''
        Adding a human message to the initial state of the conversation.
        '''
        user_input = self.__clean_product_name__(user_input) 

        msg = HumanMessage(content=user_input)

        initial_state.messages.append(msg)

        return initial_state 

    def __clean_ai_message__(self, initial_state, model_msg: str):
        ''''
        Cleaning the AI message before returning it to the user.
        Used to removed common miskakes in the model response.
        '''
        logger.debug(f"Model response before cleaning to conv_id {initial_state.conversation_id}: {model_msg}")
        
        model_msg = model_msg.strip()
        model_msg = re.sub(r'(?<!\*)\*(?!\*)', '-', model_msg)
        model_msg = re.sub(r'\*', '', model_msg)
        model_msg = re.sub(r'\#', '', model_msg)
        model_msg = re.sub(r'^(noa) ', 'Nova ', model_msg, flags=re.IGNORECASE)
        model_msg = model_msg.replace(' noa ',' Nova ')
        model_msg = model_msg.replace('*', '')
        model_msg = model_msg.replace('RIFERENZI:', 'RIFERIMENTI:')

        logger.debug(f"Model response after cleaning to conv_id {initial_state.conversation_id}: {model_msg}")
        
        return model_msg

    def __get_complete_next_agent_name__(self, output_invoke):
        '''
        Get the next_agent from graph output or concatenation of next_agent and next_agent_[subgraph_name] if a subgraph is called.
        '''
        if 'graph'  in output_invoke['next_agent']:
            list_of_possible_next_agent=[i  for i in output_invoke.keys() if 'next_agent_'in i ]
            if 'next_agent_'+output_invoke['next_agent'].replace('_graph','') not in list_of_possible_next_agent:
                logger.warning(f"Expected subgraph key '{ 'next_agent_'+output_invoke['next_agent'].replace('_graph','')}' not found in state, insert it to save it correctly in the conversation log.")
                return output_invoke['next_agent']
            
            output_called_agent= output_invoke['next_agent']+ '_' + output_invoke[ 'next_agent_'+output_invoke['next_agent'].replace('_graph','')]
            logger.debug(f"Subgraph call detected. next_agent saved: {output_called_agent}")
            return output_called_agent
        else:
            return output_invoke['next_agent']

    def __compute_response__(self, initial_state, config: Dict[str, Any]):
        '''
        Invoke the graph with the initial state and configuration.
        '''
        timer = Timer()
        node_timing = NodeTimingHandler()
        config = {**config, "callbacks": [*config.get("callbacks", []), node_timing]}

        try:
            output = self.graph.invoke(initial_state, config=config)
        finally:
            # kept on the instance so callers (e.g. the provider comparison notebook) can read them
            self.last_node_timings = list(node_timing.timings)
            self.last_graph_seconds = timer.elapsed_time()
            logger.info(f"{node_timing.summary()}\n  total: {timer.elapsed_time_formatted()}")
        #output_text = next((item['text'] for item in output.content if item['type'] == 'text'), "")      
        
        return output  
    
    @staticmethod
    def extract_text_content(content, default: str = "") -> str:
        """
        Extract text from Gemini 3.x response content.

        Args:
            content: The content attribute from LLM response (can be a list or string)
            default: Default value to return if no text content is found

        Returns:
            The extracted text string, or the default value if not found
        """
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            return next(
                (item.get('text', default) for item in content
                 if item.get('type') == 'text'),
                default
            )
        return default

    def __get_model_output__(self,model_output):
        '''
        Get the last answer from the model output.
        '''
        model_msg = model_output['messages'][-1].content
        return self.extract_text_content(model_msg)
    
    # TO REFACTOR
    def __adding_edition_disclaimer__(self, chat_response: str, thread_id: str):
        '''
        Adding the edition disclaimer to the chat response of product RAG
        '''
        excluded_terms = (
        "non specificato",
        "non specificat",
        "specificato",
        "presente",
        "none")
        
        if ('RIFERIMENT' in chat_response) and ('Edizion' in chat_response):
            edition = chat_response[chat_response.find('Edizion')+9:chat_response.find('Sezione')].strip()
            edition = edition.replace('\n', '')
            if not edition:
                return chat_response

            if not any(term in edition.lower() for term in excluded_terms) and "Futuro Sicuro" not in chat_response:
                logger.info(f"Adding edition disclaimer to {thread_id} , edition {edition}")
                if type(edition) == str:
                    return '<h2>Risposta tratta dalle CGA di ' + edition + '</h2>' + '\n\n' + chat_response
            else:
                return chat_response
            
        else:
            return chat_response


    def __correct_llm_ortographical_errors__(self, chat_response: str):

        if 'RIFERENZI' in chat_response:
            return chat_response.replace('RIFERENZI', 'RIFERIMENTI')
        elif "RIFERENZE" in chat_response:
            return chat_response.replace('RIFERENZE', 'RIFERIMENTI')
        else:
            return chat_response


    def _build_output(self, model_msg, type_res, called_agent, config):
        return OutputBaseGraphConversation(
            model_msg=model_msg,
            thread_id=config['configurable']['thread_id'],
            called_agent=called_agent,
            type_res=type_res
        )
   
    def save_conversation_log(self, thread_id: str, message_id: str, user_input: str, ai_output: str,
                              latency: float, called_agent: str, cdagente: str = "000") -> bool:
        """Append di una riga JSON per ogni turno."""
        path = self.settings.conversation_log_path
        if not path:
            return False
        try:
            os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
            data = {
                "conversation_id": thread_id,
                "message_id": message_id,
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "cdagente": cdagente,
                "user_input": user_input,
                "ai_output": ai_output,
                "called_agent": called_agent,
                "latency": round(latency, 3),
                "node_timings": [(n, round(t, 3)) for n, t in self.last_node_timings],
            }
            with open(path, "a", encoding="utf-8") as f:
                f.write(json.dumps(data, ensure_ascii=False) + "\n")
            return True
        except Exception as e:
            logger.error(f"Failed to save conversation log. Reason: {e}")
            return False

    def get_state(self, thread_id: str):
        config = {"configurable": {"thread_id": thread_id}}
        return self.graph.get_state(config)

    def get_state_history(self, thread_id: str) -> str:
        config = {"configurable": {"thread_id": thread_id}}
        return str(list(self.graph.get_state_history(config)))

# TO DO
    def conversation_assistente(self, user_input: str, initial_state, save_log: bool = True) -> OutputBaseGraphConversation:
        '''
        Main method to handle the conversation with the assistant.
        '''
        turn_timer = Timer()
        config = {"configurable": {"thread_id": initial_state.conversation_id}}

        logger.debug(f"Conversation Request with thread_id: {initial_state.conversation_id} and user_input: {user_input}. ")
        logger.debug(f"Current state: {initial_state}")

        initial_state = self.__add_human_message__(initial_state, user_input)

        model_output = self.__compute_response__(initial_state, config)

        model_msg = self.__get_model_output__(model_output)

        called_agent = self.__get_complete_next_agent_name__(model_output)

        logger.debug(f"LAST MESSAGES FROM GRAFO in conversation {initial_state.conversation_id}: {model_output['messages']}. Total time:{timer.elapsed_time_formatted()}")

        model_msg = self.__clean_ai_message__(initial_state, model_msg)

        model_msg = self.__correct_llm_ortographical_errors__(model_msg)
        model_msg = self.__adding_edition_disclaimer__(model_msg, initial_state.conversation_id)

        logger.debug(f"RISPOSTA DEL GRAFO in conversation {initial_state.conversation_id}: {model_msg}")

        model_msg = model_msg.replace('\n', '<br>')

        if save_log:
            self.save_conversation_log(initial_state.conversation_id, initial_state.message_id, user_input,
                                       model_msg, turn_timer.elapsed_time(), called_agent, initial_state.user_cdagente)

        return OutputBaseGraphConversation(
            model_msg=model_msg,
            thread_id=config['configurable']['thread_id'],
            called_agent=called_agent,
            attachments=model_output.get('attachments'))

    def init_and_run_conversation(self, user_input: str, header_info, conversation_id: str = '000', message_id: str = '0', save_log: bool = True):

        initial_state = init_conversation(header_info, conversation_id, message_id, self.blank_state)

        output = self.conversation_assistente(user_input, initial_state, save_log)
        return output
