"""
RAG di prodotto.

FLusso:
    domanda -> retrieval -> formatting_context -> prompt_maker_<prodotto>(question, context) -> LLM -> risposta

"""
import importlib
import logging
import re
import time
from typing import Dict, Optional

from pydantic import BaseModel

from nova_deluxe.model.rag.embedding_retrieval.retriever import DocumentRetriever
from nova_deluxe.model.rag.embedding_retrieval.utils import formatting_context
from nova_deluxe.model.rag.products_registry import (
    ProductSettings,
    SupportedProducts,
    all_product_supported,
)
from nova_deluxe.utils.llm.llm_provider import AgentProvider
from nova_deluxe.utils.settings import ModelConfig, Settings
from nova_deluxe.utils.timer import Timer

logger = logging.getLogger("nova_core_logger")

# Soglia di rilevanza del primo chunk
CONTEXT_SCORE_THRESHOLD = 0.60


class RagResult(BaseModel):
    question: str
    answer: str
    conversation_id: str
    message_id: str
    timer: float


class QABot:
    """Wrapper del chat model del RAG: invia il prompt (stringa) e restituisce solo il testo."""

    def __init__(self, llm, model_config: ModelConfig):
        self.llm = llm
        self.model_config = model_config

    @staticmethod
    def __extract_text__(output) -> str:
        content = getattr(output, "content", output)
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            return next((item["text"] for item in content
                         if isinstance(item, dict) and item.get("type") == "text"), "")
        return str(content) if content is not None else ""

    def send_message_with_retry(self, content, retries=3):
        output = self.llm.with_retry(stop_after_attempt=retries).invoke(content)
        text_outputs = self.__extract_text__(output)
        # risposta vuota (es. thinking che esaurisce i token): un nuovo tentativo
        if not text_outputs or not text_outputs.strip():
            logger.warning(f"QABot: risposta vuota, nuovo tentativo. metadata={getattr(output, 'response_metadata', {})}")
            output = self.llm.with_retry(stop_after_attempt=retries).invoke(content)
            text_outputs = self.__extract_text__(output)
        return text_outputs


def qa_bot(llm_provider: AgentProvider, model_config: ModelConfig, settings: Settings,
           seed: Optional[int] = None) -> QABot:
    return QABot(llm=llm_provider.get_llm(model_config=model_config, settings=settings).get_llm(seed=seed),
                 model_config=model_config)


class ProductRag:

    def __init__(self, settings: Settings, product_settings: ProductSettings, agent_provider: AgentProvider,
                 model_config: Optional[ModelConfig] = None):
        self.settings = settings
        self.product_settings = product_settings
        self.vector_store = DocumentRetriever(product_settings.documents_file, k=product_settings.k)
        model_config = model_config or product_settings.rag_model_config or settings.rag_default_model.model
        self.llm = qa_bot(llm_provider=agent_provider, model_config=model_config, settings=settings)

    def __selection_norm_prompt(self, type_prompt: str):
        """Importa `<type_prompt>_<nome prodotto in minuscolo>` dal modulo del prompt del prodotto."""
        product_name = str(self.product_settings.name).lower()
        module_path = self.product_settings.prompt_module
        prompt_name = f"{type_prompt}_{product_name}"
        try:
            module = importlib.import_module(module_path)
            return getattr(module, prompt_name)
        except Exception as e:
            raise ImportError(f"Cannot import prompt function '{prompt_name}' from module '{module_path}': {e}") from e

    def build_prompt(self, context: list, question: str, system_prompt_override: Optional[str] = None) -> str:
        context_new = formatting_context(context)
        if system_prompt_override:
            return f"{system_prompt_override}\n\nCONTESTO:\n{context_new}\n\nDOMANDA:\n{question}"
        prompt = self.__selection_norm_prompt(type_prompt="prompt_maker")
        return prompt(question, context_new)

    def __compute_response__(self, context: list, question: str, system_prompt_override: Optional[str] = None) -> str:
        timer = Timer()

        # Check if we have relevant context (score >= 0.60)
        if context and len(context) > 0 and context[0][1] >= CONTEXT_SCORE_THRESHOLD:
            final_prompt = self.build_prompt(context, question, system_prompt_override)
            logger.debug(f"Final prompt RAG' : {final_prompt}")
            chat_response = self.llm.send_message_with_retry(final_prompt).rstrip()
        else:
            chat_response = "Mi dispiace, non sono in grado di fornire una risposta a questa domanda."

        logger.info(f"Response generated in {timer.elapsed_time_formatted()}")
        return chat_response.replace('"', "")

    def __retrieve_context__(self, question: str):
        timer = Timer()
        context = self.vector_store.search(question)
        logger.debug(f"Retrieved {len(context)} chunks in {timer.elapsed_time_formatted()}")
        return context

    def conversation(self, question: str, conversation_id: str, message_id: str, cdagente: str = "0000",
                     system_prompt_override: Optional[str] = None) -> RagResult:
        start = time.time()
        context = self.__retrieve_context__(question)
        chat_response = self.__compute_response__(context, question, system_prompt_override=system_prompt_override)
        elapsed = round(time.time() - start, 3)
        logger.info(f"Conversation ID: {conversation_id}. RAG total time {elapsed}")
        return RagResult(question=question, answer=chat_response, conversation_id=conversation_id,
                         message_id=str(message_id), timer=elapsed)


class RagManager:
    """Contiene i RAG di tutti i prodotti supportati."""

    def __init__(self, settings: Settings, agent_provider: AgentProvider):
        self.settings = settings
        self.agent_provider = agent_provider
        self.product_rags: Dict[SupportedProducts, ProductRag] = {}
        for prod in all_product_supported.values():
            logger.debug(f"Initializing RAG for product {prod.name}")
            self.product_rags[prod.name] = ProductRag(settings, prod, agent_provider)

    def selection_product_rag(self, question: str, conversation_id: str, message_id: str, product_selected="",
                              cdagente="0000", system_prompt_override: Optional[str] = None, sottostanti=None) -> RagResult:
        if product_selected not in self.product_rags:
            chat_response = (f"Mi dispiace, non posso aiutarti su questo prodotto. Posso aiutarti per "
                             f"{re.sub(r'(?<!^)(?=[A-Z])', ' ', str(list(self.product_rags.keys())[0]))}")
            return RagResult(question=question, answer=chat_response, conversation_id=conversation_id,
                             message_id=str(message_id), timer=0.0)

        return self.product_rags[product_selected].conversation(
            question, conversation_id, message_id, cdagente, system_prompt_override=system_prompt_override)
