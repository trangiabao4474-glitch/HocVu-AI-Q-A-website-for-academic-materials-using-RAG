from typing import Literal

from pydantic import Field

from .base import Schema
from .document import EmbeddingStatus, Source

Method = Literal["bm25", "embedding", "hybrid"]
LABELS: dict[Method, str] = {
    "bm25": "BM25",
    "embedding": "Semantic Search",
    "hybrid": "Hybrid Search",
}
NO_ANSWER = "Mình chưa tìm thấy thông tin này trong tài liệu."


class Query(Schema):
    question: str = Field("", max_length=4000)
    session_id: str | None = None
    method: Method = "bm25"


class Generation(Schema):
    answer: str
    used_chunk_ids: list[str]


class Answer(Schema):
    mode: Literal["ollama", "extractive"]
    mode_label: str
    model_name: str | None = None
    requested_method: Method
    retrieval_method: Method
    embedding_status: EmbeddingStatus
    answer: str
    insufficient_evidence: bool
    sources: list[Source]
    latency_ms: int
    reason: str
    message: str
