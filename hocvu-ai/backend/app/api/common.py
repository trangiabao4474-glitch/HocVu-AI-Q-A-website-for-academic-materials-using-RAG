"""Request-scoped access to shared services and a stable client identity."""

import re
from dataclasses import dataclass
from typing import Annotated
from uuid import uuid4

from fastapi import Depends, Header, HTTPException, Request, Response

from ..config import Settings
from ..schemas.document import SessionState
from ..services.ollama_client import Ollama
from ..services.session_store import Corpus, SessionStore


@dataclass
class Services:
    settings: Settings
    store: SessionStore
    llm: Ollama

    async def state(self, sid: str, corpus: Corpus) -> SessionState:
        return SessionState(
            session_id=sid,
            using_sample_data=corpus.sample,
            documents=corpus.documents,
            total_chunks=len(corpus.chunks),
            embedding_status=self.store.model.status,
            ollama_status=await self.llm.status(),
            max_upload_size_mb=self.settings.max_upload_size_mb,
            session_ttl_seconds=self.settings.session_ttl_seconds,
        )


async def services(request: Request) -> Services:
    return request.app.state.services


Deps = Annotated[Services, Depends(services)]


@dataclass
class Identity:
    header: str | None
    query: str | None
    cookie: str | None
    response: Response

    def resolve(self, body: str | None = None) -> str:
        sid = self.header or body or self.query or self.cookie
        if not sid:
            sid = uuid4().hex
            self.response.set_cookie("hocvu_session", sid, httponly=True, samesite="strict")
        if not re.fullmatch(r"[\w-]{1,64}", sid, re.ASCII):
            raise HTTPException(400, "Mã phiên không hợp lệ.")
        return sid


async def identity(
    request: Request, response: Response, x_session_id: Annotated[str | None, Header()] = None
) -> Identity:
    return Identity(
        x_session_id,
        request.query_params.get("sessionId"),
        request.cookies.get("hocvu_session"),
        response,
    )


Client = Annotated[Identity, Depends(identity)]
