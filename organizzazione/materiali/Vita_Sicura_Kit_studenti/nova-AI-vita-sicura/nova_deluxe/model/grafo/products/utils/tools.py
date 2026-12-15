# Typing imports
from typing import (
    Annotated, Any, List, Optional
)
from langgraph.prebuilt import InjectedState
from langchain_core.tools import tool

import logging
logger = logging.getLogger('nova_core_logger')

from nova_deluxe.model.rag.start_rag import start_rag_manager
import difflib


@tool
def call_products_agent(
                         query: str,
                         category_product:str,
                        conversation_id: Annotated[str, InjectedState("conversation_id")]='000',
                        message_id: Annotated[str, InjectedState("message_id")]='1',
                        cdagente: Annotated[str, InjectedState("user_cdagente")]='0000')-> str:

    """
    Funzione che risponde alla domanda dell'utente su un prodotto specifico

    Args:
        query (str): Domanda dell'utente.
        category_product (str): Nome del prodotto su cui fare la domanda
        conversation_id (str) : id della conversazione, presente nello stato.
        message_id (str): id del messaggio, presente nello stato.
        cdagente (str): codice utente, presente nello stato.
        default_product (str): prodotto di default del canale, presente nello stato.

    Returns:
        output: risposta dell'API alla domanda dell'utente.
    """
    logger.debug(f"Calling Products Agent with {category_product}, {query}, {conversation_id}, {message_id}")

    ragmanager = start_rag_manager()

    validated_product_selected = validate_product_name(category_product, ragmanager)


    try:
        rag_result = ragmanager.selection_product_rag(question=query,
                                                        conversation_id=conversation_id,
                                                        message_id=message_id,
                                                        product_selected=validated_product_selected,
                                                        cdagente=cdagente)

        return rag_result.answer
    
    except Exception as e:

        logger.error(f"Exception in call_products_agent: {e}")

        return "c'è stato un errore"


def validate_product_name(input_product, ragmanager):
    product_list = [product.value for product in ragmanager.product_rags.keys()]
    matches = difflib.get_close_matches(input_product.lower(), [p.lower() for p in product_list], n=1, cutoff=0.6)
    if matches:
        return next((p for p in product_list if p.lower() == matches[0]), matches[0])
    return None
