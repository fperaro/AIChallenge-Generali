import json
import logging
import re
from typing import Dict, List

logger = logging.getLogger("nova_core_logger")

MAPPING_SYSTEM_PROMPT = """Estrai i sottostanti finanziari di primo livello collegati al prodotto.

REGOLA PRINCIPALE: riporta SOLO:
- Gestioni Separate (es. "Gestione Separata Fondo Euro Gestione Classica")
- Linee di Investimento (es. "Linea Opportunità Sicura", "Linea d'investimento 1")
- Fondi Interni autonomi che NON appartengono a nessuna Linea di Investimento già elencata

NON includere MAI:
- Fondi OICR, ETF, o qualsiasi fondo che compone internamente una Linea di Investimento
- Fondi con nomi come "Fondo Vita Sicura X", "Fondo XYZ Protetto" — questi sono OICR dentro una linea, NON linee
- Qualsiasi strumento che il documento elenca come componente o come OICR di una linea

REGOLA DI ORO: se nel documento compare una "Linea di Investimento", elenca SOLO quella linea — non i fondi che la compongono.

Rispondi SOLO con un oggetto JSON valido. Ogni nome deve essere una stringa tra virgolette doppie.
Non aggiungere testo, spiegazioni o markdown fuori dal JSON.
Se un nome è duplicato, riportalo una sola volta.
Se non trovi sottostanti, rispondi con: {"sottostanti": []}

ESEMPIO CORRETTO — RisparmioCostante (Ramo I, solo gestione separata):
{"sottostanti": ["Gestione Separata Fondo Euro Gestione Classica"]}

ESEMPIO CORRETTO — Futuro Sicuro (i fondi OICR dentro le linee NON vanno inclusi):
{"sottostanti": ["Gestione Separata Fondo Euro Gestione Classica", "Linea d'investimento 1", "Linea d'investimento 2", "Linea d'investimento 3", "Linea d'investimento 4", "Linea d'investimento 5", "Linea d'investimento 6"]}

ESEMPIO CORRETTO — prodotto con "Linea Opportunità Sicura" che contiene OICR come "Fondo Vita Sicura Flessibile Protetto":
{"sottostanti": ["Gestione Separata Fondo Euro Gestione Classica", "Linea Opportunità Sicura"]}

ESEMPIO ERRATO — non fare così (OICR dentro la linea elencati separatamente):
{"sottostanti": ["Gestione Separata Fondo Euro Gestione Classica", "Linea Opportunità Sicura", "Fondo Vita Sicura Flessibile Protetto", "Fondo Vita Sicura Global Protetto", "Fondo Vita Sicura Trends Protetto"]}

ESEMPIO ERRATO — non fare così (Fondi Interni dentro linee elencati separatamente):
{"sottostanti": ["Gestione Separata Fondo Euro Gestione Classica", "Linea d'investimento 1", "Fondo Interno Strategia Dynamic 0-100", "Fondo Interno Strategia Moderate Global", "Linea d'investimento 2"]}
"""

MAPPING_QUERY = (
    "Quali sono le Gestioni Separate e le Linee di Investimento di primo livello di questo prodotto? "
    "Cerca in particolare nel paragrafo 'Scelta della Linea di investimento' o sezioni simili. "
    "Non elencare i fondi OICR o ETF che compongono le linee."
)

_product_map_cache: Dict[str, List[str]] = {}


def get_product_sottostanti_map(products: List = None) -> Dict[str, List[str]]:
    """
    Returns prodotto -> [sottostanti] map.

    La mappa e' letta da mock/data/financial/product_sottostanti.json. MAPPING_SYSTEM_PROMPT,
    MAPPING_QUERY e _parse_json_list servono a costruirla interrogando il RAG di ogni prodotto.
    """
    if _product_map_cache:
        return _product_map_cache

    from nova_deluxe.mock.loader import load_json
    data = {k: v for k, v in load_json("financial/product_sottostanti.json").items() if not k.startswith("_")}
    products = [str(p) for p in (products or data.keys())]
    _product_map_cache.update({p: data.get(p, []) for p in products})
    logger.info(f"[MAP SOTTOSTANTI]: {_product_map_cache}")
    return _product_map_cache


def enrich_query_with_product_sottostanti(query: str, product_name: str, product_map: Dict[str, List[str]]) -> str:
    """
    Arricchisce la query con i nomi dei sottostanti del prodotto identificato dall'LLM.
    Se product_name non è nel dizionario, ritorna la query invariata.
    """
    sottostanti = product_map.get(product_name)
    if not sottostanti:
        logger.debug(f"enrich_query: prodotto '{product_name}' non in mappa, query invariata")
        return query

    names = ", ".join(sottostanti)
    enriched = f"{query} [sottostanti di {product_name}: {names}]"
    logger.debug(f"enrich_query: '{query}' -> '{enriched}'")
    return enriched


def _parse_json_list(text: str) -> List[str]:
    clean = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    try:
        data = json.loads(clean)
        return [s for s in data.get("sottostanti", []) if isinstance(s, str) and s.strip()]
    except (json.JSONDecodeError, AttributeError):
        pass

    # LLM sometimes returns unquoted JS-style: {sottostanti: [Name One, Name Two]}
    bracket_match = re.search(r'\[([^\]]+)\]', clean, re.DOTALL)
    if bracket_match:
        raw_items = bracket_match.group(1)
        items = [item.strip().strip('"\'') for item in raw_items.split(',')]
        result = [s for s in items if s]
        if result:
            logger.warning(f"product_map: JSON parse failed, used regex fallback")
            return result

    logger.warning(f"product_map: parse failed entirely")
    return []
