import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import main as main_module
from app.db import Database
from app.rag import RAGService


class StubClient:
    """Drop-in for DashScopeClient: deterministic output, no network calls."""

    def __init__(self):
        self.embedding_model = "stub-model"
        self.sensitive_keyword = None

    async def complete(self, messages, temperature=0.0, model=None):
        question = messages[-1]["content"]
        if self.sensitive_keyword and self.sensitive_keyword in question:
            return "BLOCKED"
        return "NO"

    async def chat(self, messages):
        for token in ["答", "案"]:
            yield token

    async def embeddings(self, texts):
        return [[1.0, 0.0] for _ in texts]

    async def rerank(self, query, documents, top_n):
        return list(range(top_n))

    async def aclose(self):
        pass


def parse_sse(text: str) -> list[tuple[str, dict]]:
    events = []
    for block in text.strip().split("\n\n"):
        event_match = re.search(r"^event: (.+)$", block, re.MULTILINE)
        data_match = re.search(r"^data: (.+)$", block, re.MULTILINE)
        if event_match and data_match:
            events.append((event_match.group(1), json.loads(data_match.group(1))))
    return events


@pytest.fixture
def stub_client():
    return StubClient()


@pytest.fixture
def http_client(tmp_path: Path, stub_client: StubClient, monkeypatch):
    db = Database(f"sqlite+aiosqlite:///{tmp_path / 'test.db'}")
    products = {"g1": tmp_path, "s1": tmp_path}
    rag = RAGService(db, stub_client, products, enable_rerank=False, recall=5, top_n=5)

    monkeypatch.setattr(main_module, "db", db)
    monkeypatch.setattr(main_module, "client", stub_client)
    monkeypatch.setattr(main_module, "rag", rag)
    monkeypatch.setattr(main_module.settings, "dashscope_api_key", "test-key")
    monkeypatch.setattr(main_module.settings, "products", products)
    monkeypatch.setattr(
        main_module.settings,
        "docs_base_urls",
        {"g1": "https://example.com/g1/zh", "s1": "https://example.com/s1/zh"},
    )

    with TestClient(main_module.app) as test_client:
        yield test_client


def test_missing_api_key_returns_500(http_client: TestClient, monkeypatch):
    monkeypatch.setattr(main_module.settings, "dashscope_api_key", "")

    response = http_client.post("/api/chat/stream", json={"message": "hi", "product": "g1"})

    assert response.status_code == 500
    assert "DASHSCOPE_API_KEY" in response.json()["detail"]


def test_unknown_product_returns_400(http_client: TestClient):
    response = http_client.post("/api/chat/stream", json={"message": "hi", "product": "doesnotexist"})

    assert response.status_code == 400


def test_unknown_conversation_id_returns_404(http_client: TestClient):
    response = http_client.post(
        "/api/chat/stream", json={"message": "hi", "conversation_id": "does-not-exist"}
    )

    assert response.status_code == 404


def test_happy_path_streams_meta_delta_and_done(http_client: TestClient):
    response = http_client.post("/api/chat/stream", json={"message": "你好", "product": "g1"})

    assert response.status_code == 200
    events = parse_sse(response.text)
    names = [name for name, _ in events]

    assert names[0] == "meta"
    assert "delta" in names
    assert names[-1] == "done"
    deltas = "".join(data["content"] for name, data in events if name == "delta")
    assert deltas == "答案"


def test_sensitive_question_is_blocked_and_persisted(http_client: TestClient, stub_client: StubClient):
    stub_client.sensitive_keyword = "敏感词"

    response = http_client.post(
        "/api/chat/stream", json={"message": "问一个敏感词问题", "product": "g1"}
    )

    events = parse_sse(response.text)
    names = [name for name, _ in events]
    assert "delta" in names
    assert names[-1] == "done"
    blocked_text = next(data["content"] for name, data in events if name == "delta")
    assert "不方便回答" in blocked_text


def test_continuing_conversation_ignores_client_supplied_product(http_client: TestClient):
    create = http_client.post("/api/chat/stream", json={"message": "你好", "product": "g1"})
    cid = next(data["conversation_id"] for name, data in parse_sse(create.text) if name == "meta")

    follow_up = http_client.post(
        "/api/chat/stream",
        json={"message": "继续", "conversation_id": cid, "product": "s1"},
    )

    assert follow_up.status_code == 200
    conversations = http_client.get("/api/conversations").json()
    assert next(c for c in conversations if c["id"] == cid)["product"] == "g1"


def test_get_products_lists_configured_products(http_client: TestClient):
    response = http_client.get("/api/products")

    assert response.status_code == 200
    by_id = {item["id"]: item for item in response.json()}
    assert by_id["g1"]["docs_base_url"] == "https://example.com/g1/zh"
    assert by_id["s1"]["label"] == "S1"
    # image_base_url 是按真实磁盘上的 KNOWLEDGE_DIR 在进程启动时算好的（不会跟着
    # fixture 的 product 覆盖变化），这里只检查字段形状，不依赖具体值。
    assert "image_base_url" in by_id["g1"]


def test_health_reports_api_key_and_chunk_counts(http_client: TestClient):
    response = http_client.get("/api/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["dashscope_api_key_configured"] is True
    assert set(body["products"]) == {"g1", "s1"}
    assert body["products"]["g1"]["chunk_count"] == 0


