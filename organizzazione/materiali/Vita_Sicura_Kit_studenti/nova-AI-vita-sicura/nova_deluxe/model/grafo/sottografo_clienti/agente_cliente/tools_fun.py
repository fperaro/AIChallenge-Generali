"""
Funzioni dei tool cliente "storici" (dati dell'app consulente) e ricerca del codice_cliente.

I dati arrivano dal mock `nova_deluxe/mock/clienti_store.py`. I parametri token, user_id e
logging_context sono presenti ma non vengono usati.
"""
from nova_deluxe.mock import clienti_store as store
from nova_deluxe.model.grafo.sottografo_clienti.agente_cliente import mcp_tools_fun
from nova_deluxe.utils.settings import Settings, get_settings

import logging
logger = logging.getLogger('nova_core_logger')


def retrieve_client_codice_cliente(nome: str, cognome: str, logging_context: str, token: str, user_cdagente=None, settings: Settings = None):
    """Ricerca del codice_cliente del cliente tra i clienti associati al consulente (cdagente).

    Ritorna {"codice_cliente": ...}, una lista di omonimi oppure una stringa "... non trovato".
    """

    settings = settings or get_settings()
    return mcp_tools_fun.cerca_cliente_fun(nome, cognome, user_cdagente)


def get_codice_cliente_fun(nome: str, cognome: str, logging_context: str, token: str, user_cdagente=None):

    logger.debug(f"Getting codice cliente Code for {nome} and {cognome}")

    json_codice_cliente = retrieve_client_codice_cliente(nome, cognome, logging_context, token, user_cdagente)

            # Se è già una lista, restituiscila direttamente perchè restituisce gli omonimi
    if isinstance(json_codice_cliente, list):
                return json_codice_cliente

            # Se è una stringa, restituiscila direttamente perchè non ha trovato il cliente
    if isinstance(json_codice_cliente, str):
                return json_codice_cliente

    return json_codice_cliente.get('codice_cliente')


def _cliente(codice_cliente):
    c = store.trova_per_codice_cliente(codice_cliente)
    if c is None:
        raise ValueError(f"Cliente con codice_cliente {codice_cliente} non trovato")
    return c


def get_anag_cliente_fun(token: str, codice_cliente: str, user_id: str, logging_context: str):

    logger.debug(f"Calling tool get_anag_cliente with codice_cliente {codice_cliente}")
    c = _cliente(codice_cliente)
    anag_json = {
        "nome": c["nome"], "cognome": c["cognome"], "data_nascita": c["data_nascita"],
        "luogo_nascita": c.get("luogo_nascita"), "codice_fiscale": c.get("codice_fiscale"),
        "stato_civile": c.get("stato_civile"), "professione": c.get("professione"),
        "residenza": c["indirizzo"], "domicilio": c.get("domicilio") or "Coincide con la residenza",
        "contatti": c.get("contatti"), "documento": c.get("documento"), "iban": c.get("iban_pagamento"),
        "interessi_esg": (c.get("target_market") or {}).get("preferenze_esg"),
    }

    return anag_json


def get_profilo_dialogo_cliente_fun(token: str, codice_cliente: str, user_id: str, logging_context: str):

    logger.debug(f"Calling tool get_profilo_dialogo_cliente with codice_cliente {codice_cliente}")
    c = _cliente(codice_cliente)
    profilo_dialogo_json = {
        "data_profilo": c.get("data_ultimo_profilo"),
        "nucleo_familiare": c.get("famiglia", []),
        "impegni_finanziari": c.get("impegni_finanziari", []),
        "altre_polizze_nucleo": [],
    }

    return profilo_dialogo_json


def get_brief_cliente_mcp_fun(token: str, codice_cliente: str, user_id: str, logging_context: str, user_cdagente):
    """Brief dal server MCP; le note, non esposte dal server MCP, restano dalle API dell'app consulente."""

    brief = mcp_tools_fun.get_brief_cliente_fun(codice_cliente, user_cdagente)
    if brief.get("status") == "forbidden":
        return brief

    try:
        brief["note"] = store.leggi_note(mcp_tools_fun.codice_soggetto_from_codice_cliente(codice_cliente))
    except Exception as e:
        logger.warning(f"Note non disponibili per il brief del codice_cliente {codice_cliente}: {e}")
        brief["note"] = "Note non disponibili"

    return brief
