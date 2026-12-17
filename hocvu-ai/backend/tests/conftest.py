"""Default API tests use a mocked offline Ollama and no model download."""

import os

import httpx
import pytest

from app.config import DATA, Settings
from app.main import create_app
from app.services.embedding_service import Embeddings


def pytest_collection_modifyitems(items):
    if os.getenv("HOCVU_LIVE") != "1":
        for item in items:
            if "live" in item.keywords:
                item.add_marker(
                    pytest.mark.skip(reason="Enable real dependencies with HOCVU_LIVE=1")
                )


@pytest.fixture(scope="session")
def settings():
    return Settings(_env_file=None)


@pytest.fixture(scope="session")
def pdf():
    return (DATA / "samples/quy-dinh-bao-luu-ket-qua.pdf").read_bytes()


@pytest.fixture(scope="session")
def model(settings):
    return Embeddings(settings)


@pytest.fixture
async def client(settings):
    def offline(request):
        raise httpx.ConnectError("Mock Ollama offline")

    app = create_app(settings, warmup=False, transport=httpx.MockTransport(offline))
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as session:
            yield session
