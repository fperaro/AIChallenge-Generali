# Legge nova_deluxe/mock/data/financial/financial_news.json (edizioni ordinate per data).
from langchain_core.tools import tool

import logging

from nova_deluxe.mock.loader import load_json

logger = logging.getLogger('nova_core_logger')


@tool
def get_financial_collection_from_fs(key: str):
    """
        Funzione che legge l'ultima edizione delle financial news e ritorna la sezione richiesta.
        Args:
            key (str): una tra week_summary, macroeconomics, obbligazionario, azionario, comingups, version
    """
    edizioni = sorted(load_json("financial/financial_news.json")["news"], key=lambda d: d["date"], reverse=True)
    first_doc = edizioni[0] if edizioni else None
    if not first_doc:
        logger.info('Nessun documento trovato.')
        return "Nessuna financial news disponibile."

    final_dict = {}

    final_dict["week_summary"] = str(first_doc["week_summary"]["title"]) + "\n\n" + str(
        first_doc["week_summary"]["content"])
    final_dict["macroeconomics"] = first_doc["topics"]["macro"]["summary"]
    final_dict["obbligazionario"] = first_doc["topics"]["obbli"]["summary"]
    final_dict["azionario"] = first_doc["topics"]["stock"]["summary"]

    version = first_doc["version"]

    comingups = ""

    for i in first_doc["comingups"]:
        comingups = comingups + "\n\n" + i

    final_dict["comingups"] = comingups
    final_dict["version"] = first_doc["version"]

    # una key non prevista solleva KeyError (gestito dal ToolNode)
    final_dict[key] = f'{final_dict[key]}\n\nVita Sicura Bollettino dei Mercati del {version}'

    return final_dict[key]
