from fastapi import APIRouter
from starlette.concurrency import run_in_threadpool

from ..schemas.document import SampleRequest, SessionState
from .common import Client, Deps

router = APIRouter(prefix="/session")


@router.get("")
async def session(client: Client, deps: Deps) -> SessionState:
    sid = client.resolve()
    return await deps.state(sid, await run_in_threadpool(deps.store.read, sid))


@router.post("/sample")
async def sample(client: Client, deps: Deps, body: SampleRequest | None = None) -> SessionState:
    data = body or SampleRequest()
    sid = client.resolve(data.session_id)
    corpus = await run_in_threadpool(deps.store.activate, sid, data.only_if_empty)
    return await deps.state(sid, corpus)


@router.delete("")
async def clear(client: Client, deps: Deps) -> SessionState:
    sid = client.resolve()
    return await deps.state(sid, await run_in_threadpool(deps.store.clear, sid))


@router.delete("/documents/{doc_id}")
async def remove(doc_id: str, client: Client, deps: Deps) -> SessionState:
    sid = client.resolve()
    return await deps.state(sid, await run_in_threadpool(deps.store.remove, sid, doc_id))
