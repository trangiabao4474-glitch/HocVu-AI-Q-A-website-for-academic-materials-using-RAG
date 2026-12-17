"""FAISS rows are rebuilt together with their ordered chunk metadata."""

import numpy as np

from ..schemas.document import Chunk, Source
from .embedding_service import Embeddings


class VectorStore:
    def __init__(
        self, chunks: list[Chunk], model: Embeddings, previous: "VectorStore | None" = None
    ):
        import faiss

        self.chunks = chunks
        self.index = faiss.IndexFlatIP(model.dimension)
        self.vectors: dict[str, np.ndarray] = {}
        old = previous.vectors if previous is not None else {}
        missing = list(dict.fromkeys(c.content for c in chunks if c.content not in old))
        if missing:
            matrix = model.encode(missing)
            faiss.normalize_L2(matrix)
            # A row view would retain the entire batch after other documents are deleted.
            self.vectors.update((key, row.copy()) for key, row in zip(missing, matrix, strict=True))
        for c in chunks:
            if c.content in old:
                self.vectors[c.content] = old[c.content]
        if chunks:
            self.index.add(np.stack([self.vectors[c.content] for c in chunks]).astype("float32"))

    def search(self, vector: np.ndarray, limit: int) -> list[Source]:
        import faiss

        if self.index.ntotal == 0:
            return []
        query = np.array(vector, dtype=np.float32, order="C", copy=True).reshape(1, -1)
        faiss.normalize_L2(query)
        scores, rows = self.index.search(query, min(limit, self.index.ntotal))
        return [
            Source(**self.chunks[row].model_dump(), score=float(score))
            for score, row in zip(scores[0], rows[0], strict=True)
            if row >= 0
        ]
