"""
Provider dei modelli LLM.

`AgentProvider` chiama direttamente le API pubbliche del provider, autenticate con API KEY:

    google     -> langchain_google_genai.ChatGoogleGenerativeAI   (env GOOGLE_API_KEY)
    anthropic  -> langchain_anthropic.ChatAnthropic               (env ANTHROPIC_API_KEY)

Interfaccia usata dagli agenti:
    handle = agent_provider.get_llm(model_config=..., settings=...)
    handle = handle.bind_tools(tools)          # opzionale
    chat_model = handle.get_llm(seed)          # BaseChatModel di LangChain
    chat_model.with_structured_output(...).with_retry(...).invoke(messages)
"""
import logging
import os
from functools import lru_cache
from typing import Callable, List, Optional, Sequence

from langchain_core.language_models import BaseChatModel
from langchain_core.tools import BaseTool

from nova_deluxe.utils.settings import ModelConfig, Settings, get_settings

logger = logging.getLogger("nova_core_logger")


class LLMHandle:
    """Costruisce il chat model on demand (con il seed della conversazione) e ricorda i tool."""

    def __init__(self, factory: Callable[[Optional[int]], BaseChatModel], model_name: str,
                 tools: Optional[Sequence[BaseTool]] = None):
        self._factory = factory
        self.model_name = model_name
        self._tools = list(tools) if tools else None

    def bind_tools(self, tools: Sequence[BaseTool]) -> "LLMHandle":
        return LLMHandle(self._factory, self.model_name, tools)

    def get_llm(self, seed: Optional[int] = None):
        model = self._factory(seed)
        return model.bind_tools(self._tools) if self._tools else model


def _google_factory(model_name: str, model_config: ModelConfig) -> Callable[[Optional[int]], BaseChatModel]:
    from langchain_google_genai import ChatGoogleGenerativeAI

    if not os.getenv("GOOGLE_API_KEY"):
        raise RuntimeError("GOOGLE_API_KEY non impostata: impostala nel notebook o nel file .env")

    gen = model_config.generation_config.model_dump(exclude_none=True)

    def factory(seed: Optional[int]) -> BaseChatModel:
        kwargs = dict(model=model_name, **gen)
        if seed is not None:
            kwargs["seed"] = seed
        return ChatGoogleGenerativeAI(**kwargs)

    return factory


def _anthropic_factory(model_name: str, model_config: ModelConfig) -> Callable[[Optional[int]], BaseChatModel]:
    from langchain_anthropic import ChatAnthropic

    if not os.getenv("ANTHROPIC_API_KEY"):
        raise RuntimeError("ANTHROPIC_API_KEY non impostata: impostala nel notebook o nel file .env")

    gen = model_config.generation_config
    kwargs = {"model": model_name, "max_tokens": gen.max_output_tokens or 4096}
    if gen.temperature is not None:
        kwargs["temperature"] = gen.temperature

    def factory(seed: Optional[int]) -> BaseChatModel:  # Anthropic non supporta il seed
        return ChatAnthropic(**kwargs)

    return factory


_FACTORIES = {
    "google": _google_factory,
    "anthropic": _anthropic_factory,
}


class AgentProvider:
    def get_llm(self, model_config: ModelConfig, settings: Optional[Settings] = None) -> LLMHandle:
        settings = settings or get_settings()
        provider = settings.llm_provider
        if provider not in _FACTORIES:
            raise ValueError(f"Provider LLM non supportato: {provider}. Valori: {list(_FACTORIES)}")
        model_name = settings.resolve_model_name(model_config)
        logger.debug(f"LLM {model_config.model_id}: provider={provider} model={model_name}")
        return LLMHandle(_FACTORIES[provider](model_name, model_config), model_name)


@lru_cache
def get_agent_provider() -> AgentProvider:
    return AgentProvider()
