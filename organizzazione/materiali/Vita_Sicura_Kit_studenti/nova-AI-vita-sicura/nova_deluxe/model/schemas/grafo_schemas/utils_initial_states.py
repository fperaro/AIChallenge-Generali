from nova_deluxe.model.schemas.grafo_schemas.states import BaseAgentState, SuperAgentState, SuperAgentStateClient
import time
import uuid
# Standard library imports
import logging
logger = logging.getLogger("nova_core_logger")


from nova_deluxe.utils.timer import Timer




def get_conversation_id( thread_id):
        """
        Reuse thread_id if existing conversation,
        otherwise create a new conversation_id
        """

        timer = Timer()
        if thread_id in {"000", None, "", " "}:
            thread_id = (
                    str(int(round(time.time() * 1000) / 1000)) + "_" + str(uuid.uuid4())
            )
            logger.info(f"Starting new conversation {thread_id}")

        else:
            logger.info(f"Continuing conversation {thread_id}")

        logger.info(
            f"Conversation_id:{thread_id}. Total time:{timer.elapsed_time_formatted()}"
        )
        return thread_id

def init_conversation(header_info, thread_id: str , message_id: str, state: BaseAgentState):
        """Stato iniziale della richiesta, costruito su una COPIA dello stato vuoto del grafo.

        `state` è il `blank_state` del grafo, un unico oggetto condiviso da tutte le richieste:
        modificarlo direttamente faceva sì che richieste contemporanee si sovrascrivessero
        conversation_id, messages, cdagente e token (risposte scambiate tra conversazioni e utenti).
        """
        state = state.model_copy(deep=True)

        thread_id = get_conversation_id(thread_id)

        state.messages = []
        state.conversation_id = thread_id
        state.message_id = str(message_id)
        state.logging_context = header_info.logging_context
        state.user_name = header_info.user_name.capitalize()
        state.user_surname = header_info.user_surname.capitalize()
        state.user_cdagente = header_info.cdagente
        state.token= header_info.token
        state.user_id = header_info.user_id
        state.default_product = header_info.default_product

        return state

