"""Opt-in live integration through Vite, including Python, E5, FAISS and Ollama."""

import os
from uuid import uuid4

import httpx
import pytest

from app.config import DATA, Settings
from app.schemas.chat import NO_ANSWER
from app.schemas.evaluation import Report

pytestmark = pytest.mark.skipif(
    os.getenv("HOCVU_WEB") != "1", reason="Requires the running website"
)


def test_live_website():
    settings = Settings()
    headers = {"x-session-id": "test-" + uuid4().hex}
    with httpx.Client(
        base_url=settings.frontend_url, headers=headers, timeout=150, trust_env=False
    ) as client:
        assert 'id="root"' in client.get("/").raise_for_status().text
        assert "QaTab" in client.get("/src/App.tsx").raise_for_status().text
        health = client.get("/api/health").raise_for_status().json()
        assert health["embeddingStatus"]["status"] == "ready"
        assert health["ollamaStatus"]["available"]
        docs = client.post("/api/session/sample").raise_for_status().json()["documents"]
        assert len(docs) == 3
        for method in ("bm25", "embedding", "hybrid"):
            query = {"question": "Mẫu đơn xin bảo lưu kết quả học tập có mã gì?", "method": method}
            data = client.post("/api/query", json=query).raise_for_status().json()
            print(method, data["mode"], data["answer"], [s["chunkId"] for s in data["sources"]])
            assert data["retrievalMethod"] == method
            assert data["mode"] == "ollama" and "HV-BL01" in data["answer"]
            assert any(
                s["docId"] == "sample-bao-luu-ket-qua"
                and s["pageNumber"] == 2
                and "HV-BL01" in s["content"]
                for s in data["sources"]
            )
            query["question"] = "Hôm nay thời tiết Đà Nẵng như thế nào?"
            data = client.post("/api/query", json=query).raise_for_status().json()
            assert data["answer"] == NO_ANSWER and not data["sources"] and data["mode"] != "ollama"
            assert data["modeLabel"] == "Chưa tìm thấy căn cứ"
        batch = [
            ("file", (p.name, p.read_bytes(), "application/pdf"))
            for p in sorted((DATA / "samples").glob("quy-dinh-*.pdf"))
        ]
        upload = client.post("/api/upload", files=batch).raise_for_status().json()
        assert len(upload["addedDocuments"]) == 3 and not upload["session"]["usingSampleData"]
        assert client.delete("/api/session").raise_for_status().json()["documents"] == []
        report = Report.model_validate(client.get("/api/eval").raise_for_status().json())
        assert len(report.methods) == 3
        csv = client.get("/api/eval/csv").raise_for_status()
        assert "recallAt5" in csv.text
