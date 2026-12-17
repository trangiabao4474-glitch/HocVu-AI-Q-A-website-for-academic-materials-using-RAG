"""Benchmark retrieval without starting a web server or generating LLM answers."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.config import Settings
from app.evaluation.evaluator import csv_report, evaluate
from app.services.embedding_service import Embeddings
from app.services.session_store import SessionStore


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--mode", choices=["all", "bm25", "embedding", "hybrid"], default="all"
    )
    parser.add_argument("--csv", type=Path)
    args = parser.parse_args()
    config = Settings()
    model = Embeddings(config)
    if args.mode != "bm25":
        model.load()
    report = evaluate(SessionStore(config, model), args.mode)
    print(csv_report(report))
    if args.csv:
        args.csv.write_text(csv_report(report), encoding="utf-8-sig", newline="")
    if any(
        m.status != "evaluated"
        for key, m in report.methods.items()
        if args.mode in ("all", key)
    ):
        raise SystemExit(
            "Some requested methods are unavailable. See the report for details."
        )


if __name__ == "__main__":
    main()
