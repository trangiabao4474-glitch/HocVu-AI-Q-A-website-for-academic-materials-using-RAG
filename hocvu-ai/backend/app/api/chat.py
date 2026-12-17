from fastapi import APIRouter, HTTPException
from starlette.concurrency import run_in_threadpool

from ..schemas.chat import Answer, Query
from ..services.rag_pipeline import answer_query
from .common import Client, Deps

router = APIRouter()


@router.post("/query")
async def query(body: Query, client: Client, deps: Deps) -> Answer:
    if not body.question.strip():
        raise HTTPException(400, "Vui lòng nhập câu hỏi tiếng Việt.")
    corpus = await run_in_threadpool(deps.store.read, client.resolve(body.session_id))
    if not corpus.retriever:
        raise HTTPException(
            409,
            {
                "error": "Chưa có tài liệu trong phiên. Hãy tải PDF hoặc dùng tài liệu mẫu.",
                "code": "EMPTY_SESSION",
            },
        )
    return await answer_query(body, corpus.retriever, deps.llm)
