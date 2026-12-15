"""Ricerca testuale leggera (BM25) usata dai mock."""
import re
import unicodedata
from typing import Callable, List, Sequence, Tuple, TypeVar

from rank_bm25 import BM25Okapi

T = TypeVar("T")

_STOPWORDS = {
    "il", "lo", "la", "i", "gli", "le", "un", "uno", "una", "di", "a", "da", "in", "con", "su", "per", "tra", "fra",
    "e", "o", "che", "del", "della", "dei", "delle", "degli", "al", "alla", "ai", "alle", "nel", "nella", "nei",
    "sul", "sulla", "cos", "cosa", "qual", "quale", "quali", "come", "mi", "ti", "si", "è", "sono", "l", "d",
    "un'", "dell", "all", "dammi", "vorrei", "puoi", "sapere",
}


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in text if not unicodedata.combining(c))


def tokenize(text: str) -> List[str]:
    return [t for t in re.findall(r"[a-z0-9]+", normalize(text)) if t not in _STOPWORDS]


class BM25Index:
    def __init__(self, items: Sequence[T], text_of: Callable[[T], str]):
        self.items = list(items)
        corpus = [tokenize(text_of(i)) or ["_"] for i in self.items]
        self._bm25 = BM25Okapi(corpus)

    def search(self, query: str, k: int = 5, min_score: float = 0.0) -> List[Tuple[T, float]]:
        scores = self._bm25.get_scores(tokenize(query) or ["_"])
        ranked = sorted(zip(self.items, scores), key=lambda x: x[1], reverse=True)
        return [(item, float(s)) for item, s in ranked[:k] if s > min_score]
