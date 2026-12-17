"""Rank keyword and vector results independently before fusing them."""

from collections import defaultdict
from dataclasses import dataclass
from threading import Lock

from ..config import Settings
from ..schemas.chat import Method
from ..schemas.document import Chunk, Source
from .bm25_retriever import KeywordIndex
from .embedding_service import Embeddings
from .vector_store import VectorStore


def fuse(rankings: list[list[Source]], k: int) -> list[Source]:
    scores: dict[str, float] = defaultdict(float)
    lookup = {}
    for ranking in rankings:
        seen = set()
        for rank, source in enumerate(ranking, 1):
            key = source.chunk_id
            if key not in seen:
                seen.add(key)
                lookup[key] = source
                scores[key] += 1 / (k + rank)
    return [
        lookup[key].model_copy(update={"score": score})
        for key, score in sorted(scores.items(), key=lambda pair: -pair[1])
    ]


@dataclass
class Result:
    method: Method
    hits: list[Source]
    relevant: bool
    coverage: float
    similarity: float


class Retriever:
    """A snapshot of a corpus. Only the initial lazy FAISS build can mutate it."""

    def __init__(
        self,
        chunks: list[Chunk],
        settings: Settings,
        model: Embeddings,
        previous: VectorStore | None = None,
    ):
        self.settings = settings
        self.chunks = chunks
        self.keyword = KeywordIndex(chunks, settings)
        self.model = model
        self._lock = Lock()
        self.vectors: VectorStore | None = None
        if chunks and model.status.status == "ready":
            self.vectors = VectorStore(chunks, model, previous)

    def search(self, question: str, method: Method, *, exhaustive: bool = False) -> Result:
        depth = len(self.chunks) if exhaustive else self.settings.top_k
        semantic = []
        if method != "bm25":
            if self.model.status.status == "ready":
                try:
                    with self._lock:
                        if self.vectors is None:
                            self.vectors = VectorStore(self.chunks, self.model)
                    semantic = self.vectors.search(self.model.encode([question], query=True), depth)
                except Exception:
                    self.model.fail()
            if not semantic:
                method = "bm25"
        lexical = self.keyword.search(question, depth) if method != "embedding" else []
        if method == "hybrid":
            # The same candidate depth is used online and in exhaustive evaluation.
            k = self.settings.top_k
            hits = fuse([lexical[:k], semantic[:k]], self.settings.rrf_k)
            if exhaustive:
                seen = {s.chunk_id for s in hits}
                hits.extend(
                    s
                    for s in fuse([lexical, semantic], self.settings.rrf_k)
                    if s.chunk_id not in seen
                )
        else:
            hits = semantic if method == "embedding" else lexical
        coverage = self.keyword.coverage(question, hits[0]) if hits else 0
        similarity = semantic[0].score if semantic else 0
        relevant = bool(hits) and self.accept(method, coverage, similarity)
        return Result(method, hits[:depth], relevant, coverage, similarity)

    def accept(self, method: Method, coverage: float, similarity: float) -> bool:
        """Thresholds selected on dev-questions.json, independent of final evaluation."""
        if method == "bm25":
            return coverage >= self.settings.min_coverage
        if method == "embedding":
            return similarity >= self.settings.min_similarity
        return similarity >= self.settings.hybrid_similarity or coverage >= 0.90
