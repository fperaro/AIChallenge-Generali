"""Note cliente: store in memoria
(nova_deluxe/mock/clienti_store.py), inizializzato con le note di mock/data/clienti/clients.json."""
from nova_deluxe.mock import clienti_store as store

import logging
logger = logging.getLogger('nova_core_logger')


def read_note_cliente_fun(token: str, user_id: str, logging_context: str, codice_cliente: str):

    logger.info("Calling read_notes")

    note = store.leggi_note(codice_cliente)

    return note


def insert_note_cliente_fun(token: str, codice_cliente: str, note: str, user_id: str, logging_context: str, guardrails: bool = True):

    if guardrails:
        logger.info("Calling insert_node")
        msg = store.inserisci_nota(codice_cliente, note)
        return msg
    else:
        return
