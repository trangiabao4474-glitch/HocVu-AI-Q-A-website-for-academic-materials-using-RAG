import numpy as np
import pytest

from app.schemas.document import Chunk, Source
from app.services.bm25_retriever import KeywordIndex
from app.services.hybrid_retriever import fuse
from app.services.session_store import SessionStore
from app.services.vector_store import VectorStore


def chunk(key):
    return Chunk(
        chunk_id=key, doc_id=key, doc_name="Test", page_number=1, content=key, is_sample=False
    )


def test_single_chunk_positive(settings):
    index = KeywordIndex([chunk("Hồ sơ bảo lưu")], settings)
    assert index.search("BẢO LƯU?", 5)[0].score > 0
    assert not index.search("tuyết", 5)
    assert not index.search("là gì", 5)


def test_rrf():
    a, b = [Source(**chunk(k).model_dump(), score=1) for k in ("a", "b")]
    result = fuse([[a, b], [b, b]], 60)
    assert len(result) == 2 and result[0].chunk_id == "b"
    assert result[0].score == pytest.approx(1 / 62 + 1 / 61)


def test_faiss_row_mapping():
    """Mock embeddings only. The FAISS index and all searches are real."""

    class Tiny:
        dimension = 2

        def encode(self, texts):
            calls.extend(texts)
            return np.array([[3, 0] if s == "a" else [0, 2] for s in texts], dtype=np.float32)

    calls = []
    first = VectorStore([chunk("a")], Tiny())
    second = VectorStore([chunk("b"), chunk("a")], Tiny(), first)
    third = VectorStore([chunk("b")], Tiny(), second)
    assert calls == ["a", "b"]
    assert third.index.ntotal == 1
    assert len(third.search(np.array([0, 7]), 5)) == 1
    assert second.search(np.array([1, 0]), 5)[0].chunk_id == "a"
    assert third.search(np.array([0, 1]), 5)[0].score == pytest.approx(1)


@pytest.mark.live
def test_real_e5_and_hybrid(settings):
    from app.services.embedding_service import Embeddings

    model = Embeddings(settings)
    model.load(download=False)
    assert model.status.status == "ready"
    store = SessionStore(settings, model)
    corpus = store.activate("test")
    assert store.activate("test") is corpus
    search = corpus.retriever
    assert search.vectors.index.ntotal == len(corpus.chunks)
    assert search.vectors.index.d == model.dimension
    vectors = search.vectors
    for method in ("bm25", "embedding", "hybrid"):
        r = search.search("Mẫu đơn xin bảo lưu kết quả học tập có mã gì?", method)
        assert r.method == method and r.relevant
        assert r.hits[0].page_number == 2 and "HV-BL01" in r.hits[0].content
        assert not search.search("Hôm nay thời tiết Đà Nẵng như thế nào?", method).relevant
    assert search.vectors is vectors
    remaining = store.remove("test", "sample-bao-luu-ket-qua")
    assert remaining.retriever.vectors.index.ntotal == len(remaining.chunks)
    assert not any(c.doc_id == "sample-bao-luu-ket-qua" for c in remaining.chunks)
