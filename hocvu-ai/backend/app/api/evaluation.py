from threading import Lock

from fastapi import APIRouter, HTTPException, Response

from ..evaluation.evaluator import csv_report, evaluate, read_report
from ..schemas.evaluation import EvalRequest, Report
from .common import Deps

router = APIRouter(prefix="/eval")
_guard = Lock()


@router.get("")
def report(deps: Deps) -> Report:
    return read_report(deps.store)


@router.post("/run")
def run(deps: Deps, body: EvalRequest | None = None) -> Report:
    if not _guard.acquire(blocking=False):
        raise HTTPException(409, "Đã có một lần đánh giá đang chạy.")
    try:
        mode = body.mode if body else "all"
        if mode != "bm25" and deps.store.model.status.status == "loading":
            deps.store.model.load()
        return evaluate(deps.store, mode)
    finally:
        _guard.release()


@router.get("/csv")
def export_csv(deps: Deps) -> Response:
    data = read_report(deps.store)
    if not data.generated_at:
        raise HTTPException(409, "Hãy chạy đánh giá trước khi xuất CSV.")
    return Response(
        csv_report(data).encode("utf-8-sig"),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="hocvu-evaluation.csv"'},
    )
