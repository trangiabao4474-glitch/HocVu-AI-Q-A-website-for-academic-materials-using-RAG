import json
from collections import Counter

import pytest

from app.config import DATA
from app.evaluation.evaluator import csv_report, evaluate, questions
from app.evaluation.metrics import Trial, score
from app.schemas.document import Source
from app.services.hybrid_retriever import Result
from app.services.session_store import SessionStore


def test_ground_truth():
    items = questions()
    assert Counter(q.category for q in items) == {"direct": 18, "paraphrase": 14, "out_of_scope": 8}
    dev = json.loads((DATA / "dev-questions.json").read_text(encoding="utf8"))
    assert not {row["question"] for row in dev}.intersection(q.question for q in items)


def test_page_dedup_before_cutoff_and_mrr():
    items = questions()
    q = items[0]
    hits = [
        Source(
            doc_id=q.expected_doc_id,
            doc_name="sample",
            chunk_id=str(i),
            is_sample=True,
            content="example",
            score=1,
            page_number=2 if i < 5 else 1,
        )
        for i in range(6)
    ]
    metrics = score(
        "bm25",
        [
            Trial(q, Result("bm25", hits, False, 0, 0), 2),
            Trial(items[-1], Result("bm25", [], False, 0, 0), 8),
        ],
    )
    assert metrics.recall_at1 == 0 and metrics.recall_at3 == metrics.recall_at5 == 1
    assert metrics.legacy_page_recall_at5 == 0 and metrics.mrr == 0.5
    assert metrics.rejection_rate == 1 and metrics.false_rejection_rate == 1
    assert metrics.average_latency_ms == 5 and metrics.p95_latency_ms == pytest.approx(7.7)


def test_offline_benchmark_never_labels_fallback(settings, model, tmp_path):
    report = evaluate(SessionStore(settings, model), path=tmp_path / "report.json")
    assert report.methods["bm25"].status == "evaluated"
    assert report.methods["embedding"].status == "not_evaluated"
    assert report.methods["hybrid"].recall_at5 is None
    assert "legacyPageRecallAt5" in csv_report(report)
