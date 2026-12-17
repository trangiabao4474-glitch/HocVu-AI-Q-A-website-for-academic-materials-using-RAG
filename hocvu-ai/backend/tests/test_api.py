from concurrent.futures import ThreadPoolExecutor
from time import monotonic

import pytest

from app.config import Settings
from app.services.session_store import SessionStore


async def test_health_and_validation(client):
    assert (await client.get("/docs")).status_code == 200
    assert "/api/upload" in ((await client.get("/openapi.json")).json())["paths"]
    assert ((await client.get("/api/health")).json())["ollamaStatus"]["reason"] == "offline"
    assert (await client.post("/api/query", json={"question": " "})).status_code == 400
    assert (await client.post("/api/query", json={"method": "bad"})).status_code == 422
    res = await client.post("/api/query", json={"question": "abc"})
    assert res.status_code == 409 and res.json()["code"] == "EMPTY_SESSION"
    assert (await client.get("/api/session", headers={"x-session-id": "a/b"})).status_code == 400


async def test_upload_isolation_and_atomicity(client, pdf):
    headers = {"x-session-id": "first"}
    path = "/api/upload"
    assert (await client.post(path)).status_code == 400
    assert (await client.post(path, files={"file": ("x.txt", pdf)})).status_code == 422
    assert (
        await client.post(path, files={"file": ("x.pdf", b"x" * (15 * 1024**2 + 1))})
    ).status_code == 413
    res = await client.post(path, headers=headers, files=[("file", ("Bảo lưu.pdf", pdf))] * 2)
    docs = res.json()["addedDocuments"]
    assert docs[0]["docId"] != docs[1]["docId"]
    assert docs[0]["docName"] == "Bảo lưu.pdf"
    assert ((await client.get("/api/session?sessionId=other")).json())["documents"] == []
    trial = await client.post(
        path,
        headers=headers,
        files=[("file", ("valid.pdf", pdf)), ("file", ("bad.pdf", b"%PDF-bad"))],
    )
    assert trial.status_code == 422
    assert (
        (
            await client.post("/api/session/sample", headers=headers, json={"onlyIfEmpty": True})
        ).json()
    )["documents"] == docs
    assert (
        len(
            (
                (
                    await client.delete(
                        "/api/session/documents/" + docs[0]["docId"], headers=headers
                    )
                ).json()
            )["documents"]
        )
        == 1
    )
    assert ((await client.delete("/api/session", headers=headers)).json())["totalChunks"] == 0


def test_concurrent_upload_and_expiry(settings, model, pdf):
    store = SessionStore(settings, model)
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(lambda i: store.upload("a", [(f"{i}.pdf", pdf)]), range(3)))
    assert len(store.read("a").documents) == 3
    store._sessions["a"].last_used = monotonic() - settings.session_ttl_seconds - 1
    store.cleanup()
    assert not store.read("a").documents


def test_failed_reindex_preserves_snapshot(settings, model, pdf, monkeypatch):
    store = SessionStore(settings, model)
    original = store.activate("x")

    def fail(*args):
        raise RuntimeError("Mock index failure")

    monkeypatch.setattr(store, "_index", fail)
    with pytest.raises(RuntimeError):
        store.upload("x", [("new.pdf", pdf)])
    assert store.read("x") is original


def test_settings():
    assert Settings(_env_file=None).ollama_timeout_seconds == 120
    assert Settings(_env_file=None, ollama_timeout_ms=25000).ollama_timeout_seconds == 25
    assert (
        Settings(
            _env_file=None, ollama_timeout_ms=25000, ollama_timeout_seconds=30
        ).ollama_timeout_seconds
        == 30
    )
    with pytest.raises(ValueError):
        Settings(_env_file=None, chunk_size=40, chunk_overlap=40)
