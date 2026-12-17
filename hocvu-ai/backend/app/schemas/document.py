from datetime import datetime
from typing import Literal

from .base import Schema


class Chunk(Schema):
    chunk_id: str
    doc_id: str
    doc_name: str
    page_number: int
    content: str
    is_sample: bool


class Source(Chunk):
    score: float


class Document(Schema):
    doc_id: str
    doc_name: str
    page_count: int
    chunk_count: int
    is_sample: bool
    indexed_at: datetime


class EmbeddingStatus(Schema):
    status: Literal["ready", "loading", "unavailable"]
    model_name: str
    message: str
    device: str | None = None


class OllamaStatus(Schema):
    available: bool
    base_url: str
    model_name: str
    version: str | None = None
    reason: str
    message: str


class Health(Schema):
    ok: bool = True
    embedding_status: EmbeddingStatus
    ollama_status: OllamaStatus


class SessionState(Schema):
    session_id: str
    using_sample_data: bool
    documents: list[Document]
    total_chunks: int
    embedding_status: EmbeddingStatus
    ollama_status: OllamaStatus
    max_upload_size_mb: int
    session_ttl_seconds: int


class SampleRequest(Schema):
    session_id: str | None = None
    only_if_empty: bool = False


class UploadResult(Schema):
    added_document: Document
    added_documents: list[Document]
    session: SessionState
