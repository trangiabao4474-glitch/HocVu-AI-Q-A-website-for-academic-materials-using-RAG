"""ASGI entry point with shared HTTP connection pool and model lifecycle."""

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .api import chat, documents, evaluation, health, sessions
from .api.common import Services
from .config import ROOT, Settings
from .services.embedding_service import Embeddings
from .services.ollama_client import Ollama
from .services.session_store import SessionStore

log = logging.getLogger(__name__)


def create_app(
    settings: Settings | None = None,
    *,
    warmup: bool = True,
    transport: httpx.AsyncBaseTransport | None = None,
) -> FastAPI:
    cfg = settings or Settings()
    logging.basicConfig(
        level=cfg.log_level, format="%(asctime)s %(levelname)s %(name)s %(message)s"
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        model = await asyncio.to_thread(Embeddings, cfg)
        store = SessionStore(cfg, model)

        async def cleanup() -> None:
            while True:
                await asyncio.sleep(min(60, cfg.session_ttl_seconds))
                store.cleanup()

        async with httpx.AsyncClient(transport=transport, trust_env=False) as http:
            app.state.services = Services(cfg, store, Ollama(cfg, http))
            tasks = [asyncio.create_task(cleanup())]
            if warmup:
                tasks.append(asyncio.create_task(asyncio.to_thread(model.load)))
            else:
                model.status.status = "unavailable"
            try:
                yield
            finally:
                for task in tasks:
                    task.cancel()
                    with suppress(asyncio.CancelledError):
                        await task

    app = FastAPI(title=cfg.app_name, version="2.0.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list({cfg.frontend_url, "http://localhost:5173", "http://127.0.0.1:5173"}),
        allow_credentials=True,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["content-type", "x-session-id"],
    )
    for module in (health, sessions, documents, chat, evaluation):
        app.include_router(module.router, prefix="/api")

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException) -> JSONResponse:
        detail = exc.detail if isinstance(exc.detail, dict) else {"error": exc.detail}
        return JSONResponse(detail, status_code=exc.status_code)

    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse({"error": "Dữ liệu gửi lên không hợp lệ."}, status_code=422)

    @app.exception_handler(Exception)
    async def unexpected(request: Request, exc: Exception) -> JSONResponse:
        log.exception("event=request_failed path=%s", request.url.path)
        return JSONResponse(
            {"error": "Không thể xử lý yêu cầu. Vui lòng thử lại."}, status_code=500
        )

    dist = ROOT / "frontend" / "dist"
    if (dist / "index.html").exists():
        app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn

    config = Settings()
    uvicorn.run(
        app, host=config.backend_host, port=config.backend_port, log_level=config.log_level.lower()
    )
