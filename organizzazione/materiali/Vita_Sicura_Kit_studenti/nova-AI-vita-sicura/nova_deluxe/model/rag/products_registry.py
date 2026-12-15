"""
Registry dei prodotti gestiti da product_agent.

Per ogni prodotto:
- prompt_module: modulo con la funzione `prompt_maker(question, context, ...)` del RAG
- documents_file: chunk mock (JSON) in nova_deluxe/mock/data/products/
- description: entra nella lista prodotti dei prompt di orchestratore e product_agent
"""
from typing import Dict, Optional

from pydantic import BaseModel

from nova_deluxe.utils.settings import ModelConfig, StrEnum


class SupportedProducts(StrEnum):
    FuturoSicuro = "FuturoSicuro"
    RisparmioCostante = "RisparmioCostante"
    PensioneSerenita = "PensioneSerenita"
    SaluteProtetta = "SaluteProtetta"
    CasaSerena = "CasaSerena"


class ProductSettings(BaseModel):
    name: SupportedProducts
    display_name: str = ""  # nome leggibile (es. "Pensione Serenità"); vuoto -> derivato da `name`
    famiglia: str = ""  # MULTIRAMO | RAMO_I | PREVIDENZA | SALUTE | CASA
    description: str = ""
    prompt_module: str
    documents_file: str
    # None -> settings.rag_default_model
    rag_model_config: Optional[ModelConfig] = None
    k: int = 6  # chunk restituiti dal retriever


_PROMPT_PKG = "nova_deluxe.model.grafo.products.prompt"


def _p(name: SupportedProducts, display_name: str, famiglia: str, module: str, docs: str,
       description: str = "") -> ProductSettings:
    return ProductSettings(name=name, display_name=display_name, famiglia=famiglia, description=description,
                           prompt_module=f"{_PROMPT_PKG}.{module}", documents_file=docs)


# L'ordine determina l'ordine della lista prodotti nei prompt
all_product_supported: Dict[SupportedProducts, ProductSettings] = {
    SupportedProducts.FuturoSicuro: _p(
        SupportedProducts.FuturoSicuro, "Futuro Sicuro", "MULTIRAMO",
        "prodinvest_prompt_making_futuro_sicuro", "futuro_sicuro.json",
        "polizza vita multiramo di Vita Sicura Assicurazioni (gestione separata + fondi interni, Gestione Su Misura o Gestione Programmata con linee di investimento)."),
    SupportedProducts.RisparmioCostante: _p(
        SupportedProducts.RisparmioCostante, "Risparmio Costante", "RAMO_I",
        "prompt_making_risparmio_costante", "risparmio_costante.json",
        "assicurazione vita intera di Ramo I a premi ricorrenti, rivalutabile in base alla gestione separata, con garanzia complementare Non Autosufficienza."),
    SupportedProducts.PensioneSerenita: _p(
        SupportedProducts.PensioneSerenita, "Pensione Serenità", "PREVIDENZA",
        "prompt_making_pensione_serenita", "pensione_serenita.json",
        "piano individuale pensionistico di previdenza complementare di Vita Sicura Assicurazioni, sottoscrivibile anche tramite welfare aziendale."),
    SupportedProducts.SaluteProtetta: _p(
        SupportedProducts.SaluteProtetta, "Salute Protetta", "SALUTE",
        "prompt_making_salute_protetta", "salute_protetta.json",
        "assicurazione malattia e infortuni a moduli (spese mediche, ricoveri, cure dentarie, infortuni e Pacchetto Lesioni) con rete di strutture convenzionate."),
    SupportedProducts.CasaSerena: _p(
        SupportedProducts.CasaSerena, "Casa Serena", "CASA",
        "prompt_making_casa_serena", "casa_serena.json",
        "assicurazione dell'abitazione (incendio, danni da acqua, eventi atmosferici, furto, responsabilità civile della famiglia)."),
}
