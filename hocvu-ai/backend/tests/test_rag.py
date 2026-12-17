import pytest

from app.schemas.chat import NO_ANSWER


@pytest.mark.parametrize("method", ["bm25", "embedding", "hybrid"])
async def test_fallback_and_citations(client, method):
    """Offline embedding and mocked Ollama. Retrieval and PDF extraction are real."""
    assert len(((await client.post("/api/session/sample")).json())["documents"]) == 3
    response = (
        await client.post(
            "/api/query",
            json={"method": method, "question": "Mẫu đơn xin bảo lưu kết quả học tập có mã gì?"},
        )
    ).json()
    assert response["requestedMethod"] == method and response["retrievalMethod"] == "bm25"
    assert response["reason"] == "offline" and response["mode"] == "extractive"
    assert response["modeLabel"] == "Trích đoạn từ tài liệu"
    assert "HV-BL01" in response["answer"]
    assert response["sources"][0]["pageNumber"] == 2
    assert response["sources"][0]["docId"] == "sample-bao-luu-ket-qua"
    assert len({s["chunkId"] for s in response["sources"]}) == len(response["sources"])
    outside = (
        await client.post("/api/query", json={"question": "Hôm nay thời tiết Đà Nẵng như thế nào?"})
    ).json()
    assert outside["answer"] == NO_ANSWER and outside["reason"] == "out_of_scope"
    assert outside["sources"] == [] and outside["mode"] != "ollama"
    assert outside["modeLabel"] == "Chưa tìm thấy căn cứ"
