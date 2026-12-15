"""
Retriever locale BM25 sui chunk mock.

Solo BM25 (rank_bm25), con filtro su `metadata.source`, senza modelli di embedding ne'
servizi esterni: e' un punto di partenza volutamente elementare da migliorare.

Score: lo score BM25 grezzo non ha una scala fissa. Viene normalizzato in [0, 1]
dividendo per lo score del miglior chunk, e i chunk con score grezzo 0 (nessuna parola
in comune con la domanda) vengono scartati. Il RAG risponde solo se il primo chunk ha
score >= 0.60: con questa normalizzazione la soglia e' sempre
superata quando c'e' almeno una parola in comune (vedi DESCRIPTION.md).
"""
import logging
import re
import unicodedata
from typing import List, Optional, Sequence, Tuple

from langchain_core.documents import Document
from rank_bm25 import BM25Okapi

from nova_deluxe.mock.loader import load_json

logger = logging.getLogger("nova_core_logger")

_STOPWORDS = {
    "il", "lo", "la", "i", "gli", "le", "un", "uno", "una", "di", "a", "da", "in", "con", "su", "per", "tra", "fra",
    "e", "o", "ma", "che", "chi", "cosa", "come", "quale", "quali", "quanto", "quanti", "del", "dello", "della",
    "dei", "degli", "delle", "al", "allo", "alla", "ai", "agli", "alle", "dal", "dalla", "dai", "nel", "nella",
    "nei", "sul", "sulla", "sui", "mi", "ti", "si", "ci", "vi", "non", "è", "e'", "sono", "ha", "hanno", "c'è",
    "puoi", "posso", "mio", "mia", "miei", "mie", "suo", "sua", "l", "d", "all", "dell", "nell", "sull",
}


def tokenize(text: str) -> List[str]:
    text = unicodedata.normalize("NFD", (text or "").lower()).encode("ascii", "ignore").decode()
    return [t for t in re.findall(r"[a-z0-9]+", text) if t not in _STOPWORDS and len(t) > 1]


class DocumentRetriever:
    """Indice BM25 su un file di chunk mock (nova_deluxe/mock/data/products/<file>.json).

    Formato del file: {"documents": [{"page_content": "...", "metadata": {...}}, ...]}
    """

    def __init__(self, documents_file: str, k: int = 6, default_filter: Optional[Sequence[str]] = None):
        data = load_json(f"products/{documents_file}")
        self.documents: List[Document] = [
            Document(page_content=d["page_content"], metadata={**d.get("metadata", {}), "id": d.get("metadata", {}).get("id", f"{documents_file}-{i}")})
            for i, d in enumerate(data["documents"])
        ]
        self.k = k
        self.default_filter = list(default_filter) if default_filter else None
        self._corpus_tokens = [tokenize(self._indexed_text(d)) for d in self.documents]
        self._bm25 = BM25Okapi(self._corpus_tokens)

    @staticmethod
    def _indexed_text(doc: Document) -> str:
        # titolo/sezione/keywords entrano nell'indice, non solo il testo
        m = doc.metadata
        return " ".join(str(x) for x in (doc.page_content, m.get("header", ""), m.get("title", ""), m.get("keywords", "")))

    def search(self, query: str, k: Optional[int] = None,
               filter_override: Optional[Sequence[str]] = None) -> List[Tuple[Document, float]]:
        """Ritorna [(Document, score normalizzato)] ordinati per score, filtrati su metadata.source."""
        k = k or self.k
        active_filter = list(filter_override) if filter_override is not None else self.default_filter
        scores = self._bm25.get_scores(tokenize(query))

        candidates = [
            (doc, float(score)) for doc, score in zip(self.documents, scores)
            if score > 0 and (active_filter is None or doc.metadata.get("source") in active_filter)
        ]
        candidates.sort(key=lambda x: x[1], reverse=True)
        candidates = candidates[:k]
        if not candidates:
            logger.debug(f"BM25: nessun chunk per '{query}' (filtro {active_filter})")
            return []
        top = candidates[0][1]
        return [(doc, round(score / top, 4)) for doc, score in candidates]
