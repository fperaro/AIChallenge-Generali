import random
from typing import Optional


def get_seed_from_graph_state(graph_state) -> int:
    if hasattr(graph_state, "conversation_id"):
        return get_seed_from_conversation_id(graph_state.conversation_id)

    raise ValueError("graph_state does not have a 'conversation_id' field")

def __get_random_seed__():
    return random.randint(0, 100)

def ensure_seed(seed: Optional[int]) -> int:
    return seed if seed is not None else __get_random_seed__()

def get_seed_from_conversation_id(conversation_id:str) -> int:
    return (conversation_id.__hash__() % 100) if conversation_id else __get_random_seed__()