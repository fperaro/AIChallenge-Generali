"""Inizializzazione (una sola volta per processo) del RagManager."""
from functools import lru_cache

from nova_deluxe.model.rag.rag import RagManager
from nova_deluxe.utils.llm.llm_provider import get_agent_provider
from nova_deluxe.utils.settings import get_settings


@lru_cache(maxsize=1)
def start_rag_manager() -> RagManager:
    return RagManager(settings=get_settings(), agent_provider=get_agent_provider())
