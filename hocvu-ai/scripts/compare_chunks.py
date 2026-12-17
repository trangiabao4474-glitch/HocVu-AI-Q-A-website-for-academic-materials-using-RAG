"""Compare the frozen TypeScript extraction with current page-local chunks."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.config import DATA, Settings
from app.evaluation.evaluator import benchmark, questions
from app.schemas.chat import LABELS
from app.schemas.document import Chunk
from app.services.embedding_service import Embeddings
from app.services.hybrid_retriever import Retriever
from app.services.session_store import SessionStore
from pydantic import TypeAdapter


def main() -> None:
    settings = Settings()
    model = Embeddings(settings)
    model.load()
    if model.status.status != "ready":
        raise SystemExit("This experiment requires E5")
    legacy = TypeAdapter(list[Chunk]).validate_json(
        (DATA / "baseline/ts-chunks.json").read_bytes()
    )
    current = SessionStore(settings, model).sample_corpus().retriever
    dev = json.loads((DATA / "dev-questions.json").read_text(encoding="utf8"))
    for method in LABELS:
        correct = sum(
            current.search(row["question"], method).relevant == row["answerable"]
            for row in dev
        )
        print(f"Dev {method}: {correct}/{len(dev)} correct accept/reject decisions")
    for label, index in (
        ("TypeScript chunks", Retriever(legacy, settings, model)),
        ("Python chunks", current),
    ):
        print(label, len(index.chunks))
        for method in LABELS:
            metrics = benchmark(index, questions(), method)
            print(
                method,
                metrics.recall_at1,
                metrics.recall_at3,
                metrics.recall_at5,
                metrics.legacy_page_recall_at5,
                metrics.mrr,
            )


if __name__ == "__main__":
    main()
