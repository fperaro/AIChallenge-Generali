# BM25 sul glossario mock nova_deluxe/mock/data/financial/glossario.json.
from functools import lru_cache
from typing import Annotated, Any

from langchain_core.tools import tool
from langgraph.prebuilt import InjectedState

from nova_deluxe.mock.loader import load_json
from nova_deluxe.mock.text_search import BM25Index


@lru_cache
def _index() -> BM25Index:
    terms = load_json("financial/glossario.json")["terms"]
    # il termine pesa di piu' della definizione
    return BM25Index(terms, lambda t: f"{t['termine']} {t['termine']} {t['termine']} {t['definizione']}")


def formatting_context_financial(query, context):
    context_new = f''' <DEFIZIONI>\n'''
    for chunk in context:
        context_new = context_new + f'''{chunk}\n\n'''
    return context_new


@tool
def get_definition_from_rag(query: str):
    """
        Funzione che data una query relativa al significato di un termine ne recupera le definizioni

    """
    results = _index().search(query, k=3)
    # restituisce sempre 3 definizioni, anche se poco pertinenti
    if len(results) < 3:
        extra = [t for t in load_json("financial/glossario.json")["terms"] if t not in [r[0] for r in results]]
        results += [(t, 0.0) for t in extra[: 3 - len(results)]]
    return formatting_context_financial(query, [t["definizione"] for t, _ in results])
