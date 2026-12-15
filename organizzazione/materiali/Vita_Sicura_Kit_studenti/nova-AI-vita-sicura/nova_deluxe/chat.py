"""
Punto di ingresso per usare il grafo da notebook o da script.

    from nova_deluxe.chat import build_graph, ChatSession
    graph = build_graph()
    chat = ChatSession(graph, cdagente="100001")
    print(chat.send("Ciao!").text)

ChatSession gestisce conversation_id, message_id e le informazioni dell'utente
(da mock/data/users.json) per ogni turno di chat.
"""
import logging
import re
from dataclasses import dataclass, field
from typing import List, Optional

from nova_deluxe.mock.loader import get_user, list_users
from nova_deluxe.model.schemas.grafo_schemas.states import OutputExtractHeadersInfo
from nova_deluxe.utils.llm.llm_provider import get_agent_provider
from nova_deluxe.utils.settings import Settings, TypeGraphEnum, get_settings


def build_graph(settings: Optional[Settings] = None):
    """Istanzia il grafo principale (prodotti + financial + clienti)."""
    from nova_deluxe.model.grafo.grafo_principale.grafo_principale import (
        GrafoPrincipale,
    )
    settings = settings or get_settings()
    return GrafoPrincipale(
        settings=settings,
        agent_provider=get_agent_provider(),
        graph_type=TypeGraphEnum.GRAFO_PRINCIPALE,
    )


def header_info_for(cdagente: str) -> OutputExtractHeadersInfo:
    user = get_user(cdagente)
    if user is None:
        raise ValueError(f"Utente mock {cdagente} non trovato. Disponibili: {[u['cdagente'] for u in list_users()]}")
    return OutputExtractHeadersInfo(**{k: user.get(k) for k in OutputExtractHeadersInfo.model_fields})


def html_to_text(msg: str) -> str:
    """La risposta del grafo e' pensata per l'app (<br>, <h2>, <a>): versione leggibile da terminale."""
    msg = msg.replace("<br>", "\n")
    msg = re.sub(r"<a [^>]*href=\"([^\"]+)\"[^>]*>(.*?)</a>", r"\2 (\1)", msg)
    return re.sub(r"<[^>]+>", "", msg)


@dataclass
class Turn:
    user_input: str
    text: str
    called_agent: str
    latency: float
    node_timings: list
    attachments: Optional[dict] = None


@dataclass
class ChatSession:
    graph: object
    cdagente: str = "100001"
    conversation_id: str = "000"   # "000" = nuova conversazione
    message_id: int = 0
    history: List[Turn] = field(default_factory=list)

    def send(self, user_input: str) -> Turn:
        output = self.graph.init_and_run_conversation(
            user_input=user_input,
            header_info=header_info_for(self.cdagente),
            conversation_id=self.conversation_id,
            message_id=str(self.message_id),
        )
        self.conversation_id = output.thread_id
        self.message_id += 1
        turn = Turn(
            user_input=user_input,
            text=html_to_text(output.model_msg),
            called_agent=output.called_agent,
            latency=self.graph.last_graph_seconds or 0.0,
            node_timings=list(self.graph.last_node_timings),
            attachments=output.attachments,
        )
        self.history.append(turn)
        return turn

    def reset(self, cdagente: Optional[str] = None):
        """Nuova conversazione (eventualmente con un altro utente mock)."""
        self.cdagente = cdagente or self.cdagente
        self.conversation_id = "000"
        self.message_id = 0
        self.history = []

    def state(self):
        """Stato LangGraph corrente della conversazione (utile per il debug)."""
        return self.graph.get_state(self.conversation_id).values
