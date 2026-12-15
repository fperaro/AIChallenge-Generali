"""Configurazione modelli del sottografo Financial."""
from nova_deluxe.utils.settings import AgentModel, GenerationConfig, ModelConfig


def _m(model_id: str, tier: str, **gen) -> AgentModel:
    return AgentModel(model=ModelConfig(model_id=model_id, tier=tier, generation_config=GenerationConfig(**gen)))


supervisor_grafo_financial = _m("financial_supervisor", "lite", temperature=0.1, thinking_level="low")
fs_agent = _m("fs_agent", "lite", temperature=0.2, thinking_level="minimal")
glossario_agent = _m("glossario_agent", "lite", temperature=0.1, thinking_level="minimal")
document_agent_financial = _m("document_agent_financial", "lite", temperature=0.1, thinking_level="low")
sottostanti_agent = _m("sottostanti_agent", "main", temperature=0.8, thinking_level="low")
# modello che legge le pagine dei documenti sui sottostanti
sottostanti_rag = _m("vision_sottostanti", "main", thinking_level="low")
