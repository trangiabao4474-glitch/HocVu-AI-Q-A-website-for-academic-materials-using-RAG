from pathlib import PureWindowsPath

from fastapi import APIRouter, HTTPException, UploadFile
from starlette.concurrency import run_in_threadpool

from ..schemas.document import UploadResult
from ..services.pdf_processor import InvalidPDF
from .common import Client, Deps

router = APIRouter()


@router.post("/upload")
async def upload(client: Client, deps: Deps, file: list[UploadFile] | None = None) -> UploadResult:
    """Repeat the file field to index a batch atomically."""
    sid = client.resolve()
    if not file:
        raise HTTPException(400, "Vui lòng chọn tệp PDF để tải lên.")
    limit = deps.settings.max_upload_size_mb
    batch = []
    for item in file:
        name = PureWindowsPath(item.filename or "").name
        if not name.lower().endswith(".pdf"):
            raise HTTPException(422, "Chỉ hỗ trợ tệp PDF.")
        data = await item.read(limit * 1024**2 + 1)
        if len(data) > limit * 1024**2:
            raise HTTPException(413, f"Tệp PDF vượt quá giới hạn {limit} MB.")
        batch.append((name, data))
    try:
        corpus, added = await run_in_threadpool(deps.store.upload, sid, batch)
    except InvalidPDF as exc:
        raise HTTPException(422, str(exc)) from exc
    return UploadResult(
        added_document=added[0], added_documents=added, session=await deps.state(sid, corpus)
    )
