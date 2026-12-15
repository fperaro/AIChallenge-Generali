# Typing imports
from typing import (
    Annotated
)
from langgraph.prebuilt import InjectedState
from langchain_core.tools import tool



from nova_deluxe.model.grafo.sottografo_clienti.agente_cliente import tools_fun
import logging
logger = logging.getLogger('nova_core_logger')





@tool
def get_codice_cliente(nome: Annotated[str, InjectedState("client_name")],
            cognome: Annotated[str, InjectedState("client_surname")],
            logging_context: Annotated[str, InjectedState("logging_context")],
            token: Annotated[str, InjectedState("token")],
            user_cdagente: Annotated[str, InjectedState("user_cdagente")]):
    """
        Funzione che preso in input nome e cognome del cliente calcola la variabile di stato {codice_cliente}
        Args:
            nome (str): Nome del cliente
            cognome (str) : Cognome del cliente

        Returns:
            codice_cliente: codice_cliente riferito all'utente
    """

    return tools_fun.get_codice_cliente_fun(nome, cognome, logging_context, token, user_cdagente)



@tool
def get_anag_cliente(token: Annotated[str, InjectedState("token")],
                     user_id: Annotated[str, InjectedState("user_id")],
                     logging_context: Annotated[str, InjectedState("logging_context")],
                     codice_cliente: str):
    """
        Funzione che preso in input il codice_cliente del cliente ritorna un json con le informazioni sulla anagrafica del cliente
        Args:
            codice_cliente : codice_cliente del cliente
            user_id: user id dell'utente che chiede informazioni
            logging_context: logging dell'utente che chiede informazioni

        Returns:
            anag_json: json con anagrafica relative al cliente
    """

    return tools_fun.get_anag_cliente_fun(token, codice_cliente, user_id, logging_context)

@tool
def get_profilo_dialogo_cliente(token: Annotated[str, InjectedState("token")],
                     user_id: Annotated[str, InjectedState("user_id")],
                     logging_context: Annotated[str, InjectedState("logging_context")],
                     codice_cliente: str):
    """
        Funzione che preso in input il codice_cliente del cliente ritorna un json con le informazioni sul profilo del cliente
        Args:
            codice_cliente : codice_cliente del cliente
            user_id: user id dell'utente che chiede informazioni
            logging_context: logging dell'utente che chiede informazioni

        Returns:
            profilo_cliente: json con info profilo relative al cliente
    """

    return tools_fun.get_profilo_dialogo_cliente_fun(token, codice_cliente, user_id, logging_context)
