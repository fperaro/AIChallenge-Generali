"""
Configurazione centrale di Nova Deluxe.

Contiene:
- la configurazione dei modelli per ogni agente (ModelConfig)
- i flag che accendono/spengono i nodi del grafo
- il tipo di grafo

I modelli non sono legati a un provider: ogni agente dichiara un `tier`
("main" = modello piu' capace, "lite" = modello veloce/economico) e il provider
scelto (Gemini di default) risolve il tier nel nome del modello.
Vedi `nova_deluxe/utils/llm/llm_provider.py`.

Override da variabili d'ambiente (o dal notebook):
    NOVA_LLM_PROVIDER   google | anthropic          (default: google)
    NOVA_MODEL_MAIN     nome del modello "main"      (default dipende dal provider)
    NOVA_MODEL_LITE     nome del modello "lite"      (default dipende dal provider)
"""
import os
from enum import Enum
from functools import lru_cache
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class StrEnum(str, Enum):
    def __str__(self) -> str:
        return str(self.value)


# --------------------------------------------------------------------------------------
# Modelli
# --------------------------------------------------------------------------------------

DEFAULT_MODELS: Dict[str, Dict[str, str]] = {
    "google": {"main": "gemini-3.5-flash", "lite": "gemini-3.1-flash-lite"},
    "anthropic": {"main": "claude-sonnet-5-5", "lite": "claude-haiku-5-5"},
}


class GenerationConfig(BaseModel):
    temperature: Optional[float] = None
    top_p: Optional[float] = None
    top_k: Optional[int] = None
    max_output_tokens: Optional[int] = None
    thinking_budget: Optional[int] = None
    thinking_level: Optional[Literal["minimal", "low", "medium", "high"]] = None
    include_thoughts: Optional[bool] = None


class ModelConfig(BaseModel):
    model_id: str = "unique-model-id"
    tier: Literal["main", "lite"] = "main"
    # se valorizzato vince sul tier (es. "gemini-3.5-flash")
    model_name: Optional[str] = None
    generation_config: GenerationConfig = GenerationConfig()


def _model(model_id: str, tier: str = "main", **generation) -> ModelConfig:
    return ModelConfig(model_id=model_id, tier=tier, generation_config=GenerationConfig(**generation))


class AgentModel(BaseModel):
    """Wrapper che espone la configurazione come `settings.<agente>.model`."""
    model: ModelConfig


# --------------------------------------------------------------------------------------
# Enum di dominio
# --------------------------------------------------------------------------------------

class TypeGraphEnum(StrEnum):
    GRAFO_PRINCIPALE = "grafo_principale"


class EnableElement(StrEnum):
    ENABLED = "enabled"
    DISABLED = "disabled"


class McpClienteInsightConfig(BaseModel):
    """Interruttore dei tool cliente-insight (portafoglio/agenda/campagne): i tool leggono i dati mock."""
    enabled: bool = True
    url: str = "mock://cliente-insight"


# --------------------------------------------------------------------------------------
# Settings
# --------------------------------------------------------------------------------------

class Settings(BaseModel):
    # ---- LLM -------------------------------------------------------------------------
    llm_provider: str = Field(default_factory=lambda: os.getenv("NOVA_LLM_PROVIDER", "google"))
    model_main: Optional[str] = Field(default_factory=lambda: os.getenv("NOVA_MODEL_MAIN"))
    model_lite: Optional[str] = Field(default_factory=lambda: os.getenv("NOVA_MODEL_LITE"))
    llm_max_retries: int = 3

    # ---- Grafo -----------------------------------------------------------------------

    # ---- Flag dei nodi ---------------------------------------------------------------
    enable_cross_questions: EnableElement = EnableElement.ENABLED
    mcp_cliente_insight: McpClienteInsightConfig = McpClienteInsightConfig()

    # ---- Log locale delle conversazioni ----------------------------------------------
    conversation_log_path: Optional[str] = Field(
        default_factory=lambda: os.getenv("NOVA_CONVERSATION_LOG", "logs/conversations.jsonl"))

    # ---- Modelli per agente (grafo principale) ---------------------------------------
    # usato sia dall'orchestratore principale sia da quello del sottografo clienti
    supervisor_grafo_clienti: AgentModel = AgentModel(model=_model(
        "clienti_supervisor", "lite", temperature=0.1, thinking_level="minimal"))
    vita_sicura_info_agent: AgentModel = AgentModel(model=_model(
        "vita_sicura_info_agent", "lite", temperature=0.4, top_p=0.3, top_k=20, thinking_level="minimal"))
    product_agent: AgentModel = AgentModel(model=_model(
        "product_agent", "lite", temperature=0.5, thinking_level="low"))
    portafoglio_agent: AgentModel = AgentModel(model=_model(
        "portafoglio_agent", "main", temperature=0.2, thinking_level="low"))
    note_agent: AgentModel = AgentModel(model=_model(
        "note_agent", "lite", temperature=0.2, thinking_level="minimal"))
    summarize_agent: AgentModel = AgentModel(model=_model(
        "summarize_agent", "lite", temperature=0.5, thinking_level="minimal"))
    guardrails_check_agent: AgentModel = AgentModel(model=_model(
        "guardrails_check", "lite", temperature=0.5, thinking_level="minimal"))
    crossquestions_refine_agent: AgentModel = AgentModel(model=_model(
        "crossquestions_refine_agent", "lite", temperature=0.4, thinking_level="minimal"))

    # ---- RAG -------------------------------------------------------------------------
    # modello di default dei RAG prodotto (ogni prodotto puo' sovrascriverlo nel registry)
    rag_default_model: AgentModel = AgentModel(model=_model(
        "rag_product", "main", temperature=0.2, max_output_tokens=2500, top_p=0.7, top_k=40, thinking_level="low"))

    def resolve_model_name(self, model_config: ModelConfig) -> str:
        if model_config.model_name:
            return model_config.model_name
        override = self.model_main if model_config.tier == "main" else self.model_lite
        if override:
            return override
        return DEFAULT_MODELS.get(self.llm_provider, DEFAULT_MODELS["google"])[model_config.tier]


@lru_cache
def get_settings() -> Settings:
    return Settings()


def reset_settings() -> Settings:
    """Ricarica le Settings (es. dopo aver cambiato le variabili d'ambiente nel notebook)."""
    get_settings.cache_clear()
    return get_settings()
