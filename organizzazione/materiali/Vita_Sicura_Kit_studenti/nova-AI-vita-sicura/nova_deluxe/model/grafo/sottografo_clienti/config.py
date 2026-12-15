"""Modelli degli agenti del sottografo clienti.

Stanno nel package del sottografo per non toccare le Settings condivise. Il modello e'
espresso come tier ("lite" = modello veloce).
"""
from nova_deluxe.utils.settings import AgentModel, GenerationConfig, ModelConfig

clienti_agent = AgentModel(model=ModelConfig(
    model_id="client_agent", tier="lite",
    generation_config=GenerationConfig(temperature=0.4, thinking_level="low", include_thoughts=False)))

# il note_agent del sottografo usa la config `omonimia_agent`
omonimia_agent = AgentModel(model=ModelConfig(
    model_id="omonimia_agent", tier="lite",
    generation_config=GenerationConfig(temperature=0, thinking_level="low", include_thoughts=False)))
