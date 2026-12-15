"""Accesso ai dati mock """
import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Optional

MOCK_DATA_DIR = Path(__file__).parent / "data"


@lru_cache
def load_json(relative_path: str) -> Any:
    """Legge un file JSON da nova_deluxe/mock/data (cache in memoria)."""
    with open(MOCK_DATA_DIR / relative_path, encoding="utf-8") as f:
        return json.load(f)


def list_users() -> list:
    return load_json("users.json")["users"]


def get_user(cdagente: str) -> Optional[Dict[str, Any]]:
    return next((u for u in list_users() if str(u["cdagente"]) == str(cdagente)), None)
