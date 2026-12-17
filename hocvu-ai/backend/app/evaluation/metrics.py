"""Ranking metrics precede relevance filtering. Rejections are measured separately."""

from dataclasses import dataclass

import numpy as np

from ..schemas.chat import LABELS, Method
from ..schemas.document import Source
from ..schemas.evaluation import Metrics, Miss, PageHit, Question
from ..services.hybrid_retriever import Result


@dataclass
class Trial:
    question: Question
    result: Result
    latency_ms: float


def unique_pages(hits: list[Source]) -> list[Source]:
    """First occurrence determines each page's rank."""
    pages = {}
    for hit in hits:
        pages.setdefault((hit.doc_id, hit.page_number), hit)
    return list(pages.values())


def score(method: Method, trials: list[Trial]) -> Metrics:
    recalls: dict[int, list[float]] = {1: [], 3: [], 5: []}
    reciprocal = []
    misses = []
    hits = doc_hits = legacy = rejected = outside = false_rejections = 0
    for trial in trials:
        q, result = trial.question, trial.result
        if q.expected_doc_id is None:
            outside += 1
            rejected += int(not result.relevant)
            continue
        false_rejections += int(not result.relevant)
        pages = unique_pages(result.hits)
        truth = {(q.expected_doc_id, page) for page in q.expected_pages}
        ranks = [rank for rank, p in enumerate(pages, 1) if (p.doc_id, p.page_number) in truth]
        for k in recalls:
            recalls[k].append(sum(rank <= k for rank in ranks) / len(truth))
        reciprocal.append(1 / ranks[0] if ranks else 0)
        legacy += int(any((h.doc_id, h.page_number) in truth for h in result.hits[:5]))
        doc_hits += int(any(h.doc_id == q.expected_doc_id for h in result.hits[:5]))
        if ranks and ranks[0] <= 5:
            hits += 1
        if not ranks or ranks[0] > 1:
            wrong_page = bool(pages and pages[0].doc_id == q.expected_doc_id)
            misses.append(
                Miss(
                    id=q.id,
                    question=q.question,
                    category=q.category,
                    expected_doc_name=q.expected_doc_name or "",
                    expected_pages=q.expected_pages,
                    first_correct_rank=ranks[0] if ranks else None,
                    miss_reason="wrong_page" if wrong_page else "wrong_document",
                    retrieved_top5=[
                        PageHit(
                            chunk_id=p.chunk_id,
                            doc_name=p.doc_name,
                            page_number=p.page_number,
                            score=p.score,
                        )
                        for p in pages[:5]
                    ],
                )
            )
    count = len(reciprocal)
    if not count:
        raise ValueError("Evaluation requires an answerable question")
    latencies = [t.latency_ms for t in trials]
    return Metrics(
        method=method,
        label=LABELS[method],
        status="evaluated",
        total_questions=len(trials),
        answerable_count=count,
        out_of_scope_count=outside,
        evaluated_count=count,
        correct_rejections=rejected,
        hits=hits,
        recall_at1=float(np.mean(recalls[1])),
        recall_at3=float(np.mean(recalls[3])),
        recall_at5=float(np.mean(recalls[5])),
        page_recall_at5=float(np.mean(recalls[5])),
        hit_rate_at5=hits / count,
        doc_recall_at5=doc_hits / count,
        legacy_page_recall_at5=legacy / count,
        mrr=float(np.mean(reciprocal)),
        average_latency_ms=float(np.mean(latencies)),
        p95_latency_ms=float(np.percentile(latencies, 95)),
        rejection_rate=rejected / outside if outside else None,
        false_rejection_rate=false_rejections / count,
        error_examples=misses,
    )
