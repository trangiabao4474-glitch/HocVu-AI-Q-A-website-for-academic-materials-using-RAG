from time import perf_counter

from starlette.concurrency import run_in_threadpool

from ..schemas.chat import NO_ANSWER, Answer, Query
from .hybrid_retriever import Retriever
from .ollama_client import MESSAGES, Ollama
from .text_preprocessing import normalize


async def answer_query(query: Query, retriever: Retriever, llm: Ollama) -> Answer:
    """RAG over a stable session snapshot. Never label a fallback as generation."""
    start = perf_counter()
    question = normalize(query.question)
    result = await run_in_threadpool(retriever.search, question, query.method)
    answer = NO_ANSWER
    used_llm = False
    sources = []
    if not result.relevant:
        reason = "out_of_scope" if result.coverage < 0.15 else "insufficient_evidence"
    else:
        completion = await llm.generate(question, result.hits)
        reason = completion.reason
        used_llm = completion.answer is not None
        if used_llm:
            sources = completion.sources or []
            answer = completion.answer
        else:
            sources = result.hits
            answer = sources[0].content
    if used_llm:
        label = f"Ollama · {llm.name}"
    elif sources:
        label = "Trích đoạn từ tài liệu"
    else:
        label = "Chưa tìm thấy căn cứ"
    return Answer(
        mode="ollama" if used_llm else "extractive",
        mode_label=label,
        model_name=llm.name if used_llm else None,
        requested_method=query.method,
        retrieval_method=result.method,
        embedding_status=retriever.model.status,
        answer=answer,
        insufficient_evidence=not sources,
        sources=sources,
        latency_ms=round((perf_counter() - start) * 1000),
        reason=reason,
        message=MESSAGES[reason],
    )
