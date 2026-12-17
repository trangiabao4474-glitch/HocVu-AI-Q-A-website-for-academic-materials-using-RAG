"""Isolated benchmark over the fixed sample PDFs. No LLM calls."""

import logging
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from uuid import uuid4

from pydantic import TypeAdapter, ValidationError

from ..config import DATA
from ..schemas.chat import LABELS, Method
from ..schemas.evaluation import Metrics, Question, Report
from ..services.hybrid_retriever import Retriever
from ..services.session_store import SessionStore
from ..services.text_preprocessing import normalize
from .metrics import Trial, score

log = logging.getLogger(__name__)
REPORT_PATH = DATA / "eval-results.json"


def questions(path: Path = DATA / "eval-questions.json") -> list[Question]:
    items = TypeAdapter(list[Question]).validate_json(path.read_bytes())
    if len({q.id for q in items}) != len(items):
        raise ValueError("Duplicate evaluation IDs")
    return items


def empty_report(store: SessionStore, items: list[Question]) -> Report:
    counts = Counter(q.category for q in items)
    return Report(
        dataset_name="HocVu AI · PDF mẫu",
        categories=dict(counts),
        total_questions=len(items),
        model_name=store.settings.embedding_model,
        methods={
            m: Metrics(
                method=m,
                label=label,
                total_questions=len(items),
                answerable_count=len(items) - counts["out_of_scope"],
                out_of_scope_count=counts["out_of_scope"],
            )
            for m, label in LABELS.items()
        },
    )


def read_report(store: SessionStore, path: Path = REPORT_PATH) -> Report:
    try:
        report = Report.model_validate_json(path.read_bytes())
        if set(report.methods) == set(LABELS):
            return report
    except (FileNotFoundError, ValidationError):
        log.info("event=no_compatible_report")
    return empty_report(store, questions())


def benchmark(retriever: Retriever, items: list[Question], method: Method) -> Metrics:
    trials = []
    retriever.search("Tra cứu quy định", method, exhaustive=True)
    for item in items:
        start = perf_counter()
        result = retriever.search(normalize(item.question), method, exhaustive=True)
        latency = 1000 * (perf_counter() - start)
        if result.method != method:
            raise RuntimeError("Không chấm kết quả thay thế bằng BM25.")
        trials.append(Trial(item, result, latency))
    return score(method, trials)


def evaluate(store: SessionStore, mode: str = "all", path: Path = REPORT_PATH) -> Report:
    """Write the complete report in one atomic replacement, never score a fallback."""
    start = perf_counter()
    items = questions()
    report = empty_report(store, items)
    corpus = store.sample_corpus()
    if not corpus.retriever:
        raise ValueError("Không có dữ liệu mẫu.")
    report.chunk_count = len(corpus.chunks)
    report.device = store.model.status.device
    for method, metric in report.methods.items():
        if mode not in ("all", method):
            metric.error_message = "Không được chọn trong lần chạy này."
        elif method != "bm25" and store.model.status.status != "ready":
            metric.error_message = store.model.status.message
        else:
            try:
                report.methods[method] = benchmark(corpus.retriever, items, method)
            except RuntimeError as exc:
                metric.error_message = str(exc)
    report.generated_at = datetime.now(UTC)
    report.duration_ms = round(1000 * (perf_counter() - start))
    temp = path.with_suffix(f".{uuid4().hex}.tmp")
    temp.write_text(report.model_dump_json(by_alias=True, indent=2), encoding="utf8")
    temp.replace(path)
    return report


def csv_report(report: Report) -> str:
    import pandas as pd

    rows = [
        {
            "generatedAt": report.generated_at,
            "model": report.model_name,
            "device": report.device,
            **metric.model_dump(by_alias=True, exclude={"error_examples"}),
        }
        for metric in report.methods.values()
    ]
    return pd.DataFrame(rows).to_csv(index=False, float_format="%.6f")
