# BM25 sulle pagine mock dei documenti sui sottostanti (gia' testo) + LLM testuale.
import logging
from functools import lru_cache
from typing import Annotated, Any, List, Optional

from langchain_core.messages import HumanMessage
from langchain_core.tools import tool
from langgraph.prebuilt import InjectedState

from nova_deluxe.mock.loader import load_json
from nova_deluxe.mock.text_search import BM25Index
from nova_deluxe.model.grafo.sottografo_financial import config as financial_config
from nova_deluxe.model.grafo.sottografo_financial.agente_sottostanti.product_map import (
    get_product_sottostanti_map,
)
from nova_deluxe.model.grafo.sottografo_financial.financial_prompt.financial_prompt import get_visual_qa_prompt
from nova_deluxe.utils.llm.llm_provider import get_agent_provider
from nova_deluxe.utils.settings import get_settings

logger = logging.getLogger("nova_core_logger")

SOTTOSTANTI_PRODUCTS = ["FuturoSicuro", "RisparmioCostante"]


@lru_cache
def _pages() -> list:
    return load_json("financial/sottostanti_pages.json")["pages"]


@lru_cache
def _index() -> BM25Index:
    return BM25Index(_pages(), lambda p: p["text"] + " " + " ".join(p["sottostanti"]))


def retrieve_pages(query: str, top_k: int = 8, sottostanti: Optional[List[str]] = None) -> list:
    results = [p for p, _ in _index().search(query, k=len(_pages()))]
    if sottostanti:
        wanted = {s.lower() for s in sottostanti}
        filtered = [p for p in results if wanted & {s.lower() for s in p["sottostanti"]}]
        results = filtered or results
    return results[:top_k]


def vision_run(query: str, top_k: int = 8, sottostanti: Optional[List[str]] = None) -> str:
    pages = retrieve_pages(query, top_k=top_k, sottostanti=sottostanti)
    if not pages:
        return "Non ho trovato informazioni sui sottostanti richiesti."
    logger.info("[VISION RAG mock] pagine: " + ", ".join(f"{p['source']} p{p['page']}" for p in pages))
    images_index = "\n\n".join(f"[Fonte: {p['source']} - Pagina: {p['page']}]\n{p['text']}" for p in pages)
    llm = get_agent_provider().get_llm(financial_config.sottostanti_rag.model, get_settings()).get_llm()
    answer = llm.with_retry(stop_after_attempt=3).invoke([HumanMessage(get_visual_qa_prompt(query, images_index))])
    content = answer.content
    if isinstance(content, list):
        content = next((c.get("text", "") for c in content if isinstance(c, dict) and c.get("type") == "text"), "")
    return content


@tool
def get_answer_from_vision_rag(
    query: str,
    product_name: Optional[str],
):
    """
    Risponde a domande sui sottostanti finanziari analizzando visivamente le pagine dei documenti PDF.
    Usare per domande su performance, composizione, rendimenti, tabelle numeriche dei fondi sottostanti.

    Args:
        query: domanda dell'utente sui sottostanti finanziari.
        product_name: nome del prodotto Vita Sicura menzionato nella query (es. "FuturoSicuro", "RisparmioCostante").
            Passare None se la domanda non fa riferimento a un prodotto specifico.
    """
    sottostanti = None
    if product_name:
        product_map = get_product_sottostanti_map(products=SOTTOSTANTI_PRODUCTS)
        sottostanti = product_map.get(product_name) or None

    return vision_run(query, top_k=13, sottostanti=sottostanti)
