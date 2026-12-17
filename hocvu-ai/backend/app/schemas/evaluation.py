from datetime import datetime
from typing import Literal, Self

from pydantic import model_validator

from .base import Schema
from .chat import Method


class EvalRequest(Schema):
    mode: Literal["all", "bm25", "embedding", "hybrid"] = "all"


class Question(Schema):
    id: str
    category: Literal["direct", "paraphrase", "out_of_scope"]
    question: str
    expected_doc_id: str | None
    expected_doc_name: str | None
    expected_pages: list[int]

    @model_validator(mode="after")
    def valid_label(self) -> Self:
        outside = self.category == "out_of_scope"
        if outside != (self.expected_doc_id is None) or outside == bool(self.expected_pages):
            raise ValueError(f"Inconsistent ground truth {self.id}")
        return self


class PageHit(Schema):
    chunk_id: str
    doc_name: str
    page_number: int
    score: float


class Miss(Schema):
    id: str
    question: str
    category: str
    expected_doc_name: str
    expected_pages: list[int]
    first_correct_rank: int | None = None
    miss_reason: Literal["wrong_document", "wrong_page"]
    retrieved_top5: list[PageHit]


class Metrics(Schema):
    method: Method
    label: str
    status: Literal["evaluated", "not_evaluated"] = "not_evaluated"
    error_message: str | None = None
    total_questions: int
    answerable_count: int
    out_of_scope_count: int
    evaluated_count: int = 0
    hits: int | None = None
    correct_rejections: int | None = None
    recall_at1: float | None = None
    recall_at3: float | None = None
    recall_at5: float | None = None
    hit_rate_at5: float | None = None
    page_recall_at5: float | None = None
    legacy_page_recall_at5: float | None = None
    doc_recall_at5: float | None = None
    mrr: float | None = None
    average_latency_ms: float | None = None
    p95_latency_ms: float | None = None
    rejection_rate: float | None = None
    false_rejection_rate: float | None = None
    error_examples: list[Miss] = []


class Report(Schema):
    generated_at: datetime | None = None
    dataset_name: str
    total_questions: int
    categories: dict[str, int]
    duration_ms: int | None = None
    model_name: str
    device: str | None = None
    chunk_count: int | None = None
    methods: dict[Method, Metrics]
