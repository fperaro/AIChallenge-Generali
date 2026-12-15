# Typing imports
from typing import (
    Annotated
)
from langgraph.prebuilt import InjectedState
from langchain_core.tools import tool

from nova_deluxe.model.grafo.sottografo_clienti.agente_note import tools_fun

import logging
logger = logging.getLogger('nova_core_logger')



@tool
def insert_note_cliente(token: Annotated[str, InjectedState("token")],
                        codice_cliente: str,
                        note: str,
                        user_id: Annotated[str, InjectedState("user_id")],  
                        logging_context:Annotated[str, InjectedState("logging_context")],
                        guardrails: Annotated[bool, InjectedState("guardrails")] = True  ):
    """
        Funzione che preso in input il codice_cliente del cliente e una nota inserisce inserisce al db la nota per quel cliente
        Args:
            token : token di autenticazione
            codice_cliente: codice_cliente univoco per il cliente
            note: nota da inserire nel database
            user_id: user id dell'utente che chiede informazioni
            logging_context: territorio dell'utente che chiede informazioni
            guardrails: flag che indica se la nota può essere inserita

    """

    return tools_fun.insert_note_cliente_fun(token, codice_cliente, note, user_id, logging_context, guardrails)


@tool
def read_note_cliente(token: Annotated[str, InjectedState("token")],
                      user_id: Annotated[str, InjectedState("user_id")],  logging_context:Annotated[str, InjectedState("logging_context")],
                        codice_cliente: str ):
    """
        Funzione che preso in input il codice_cliente del cliente ritorna un la lista di note del cliente
        Args:
            token : token di autenticazione
            user_id: user id dell'utente che chiede informazioni
            logging_context: logging_context dell'utente che chiede informazioni
            codice_cliente: codice identificativo del cliente

    """

    return tools_fun.read_note_cliente_fun(token, user_id, logging_context, codice_cliente)



