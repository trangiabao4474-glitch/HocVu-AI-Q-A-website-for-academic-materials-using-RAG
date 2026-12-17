"""Vietnamese keyword retrieval and a corpus-relative confidence signal."""

import math
from collections import Counter

from rank_bm25 import BM25Okapi

from ..config import Settings
from ..schemas.document import Chunk, Source
from .text_preprocessing import tokens


class KeywordIndex:
    """BM25Okapi with positive IDF, including for one- and two-chunk sessions."""

    def __init__(self, chunks: list[Chunk], settings: Settings):
        self.chunks = chunks
        self.terms = [tokens(c.content) for c in chunks]
        self.model = None
        self.weights: dict[str, float] = {}
        if any(self.terms):
            self.model = BM25Okapi(self.terms, k1=settings.bm25_k1, b=settings.bm25_b)
            frequencies = Counter(term for doc in self.terms for term in set(doc))
            # Okapi's default IDF can be zero or negative when df >= N/2.
            self.weights = {
                term: math.log1p((len(chunks) - df + 0.5) / (df + 0.5))
                for term, df in frequencies.items()
            }
            self.model.idf = self.weights

    def search(self, question: str, limit: int) -> list[Source]:
        query = list(dict.fromkeys(tokens(question)))
        if not self.model or not query:
            return []
        scores = self.model.get_scores(query)
        order = (-scores).argsort(kind="stable")
        return [
            Source(**self.chunks[i].model_dump(), score=float(scores[i]))
            for i in order[:limit]
            if scores[i] > 0
        ]

    def coverage(self, question: str, result: Source) -> float:
        """Bounded IDF-weighted share of query terms present in one passage."""
        terms = set(tokens(question))
        if not terms:
            return 0.0
        found = set(tokens(result.content))
        unknown_weight = math.log1p(len(self.chunks) + 1)
        weights = {t: self.weights.get(t, unknown_weight) + 0.5 for t in terms}
        return sum(w for t, w in weights.items() if t in found) / sum(weights.values())
