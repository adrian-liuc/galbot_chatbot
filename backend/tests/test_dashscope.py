import json

import httpx
import pytest

from app.dashscope import DashScopeClient


def make_client(handler) -> DashScopeClient:
    client = DashScopeClient("test-key", "llm-model", "embedding-model", "rerank-model")
    client._client = httpx.AsyncClient(
        transport=httpx.MockTransport(handler), base_url="https://dashscope.aliyuncs.com"
    )
    return client


@pytest.mark.asyncio
async def test_complete_returns_stripped_message_content():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/compatible-mode/v1/chat/completions"
        assert json.loads(request.content)["model"] == "llm-model"
        return httpx.Response(200, json={"choices": [{"message": {"content": "  answer  "}}]})

    client = make_client(handler)
    result = await client.complete([{"role": "user", "content": "hi"}])

    assert result == "answer"


@pytest.mark.asyncio
async def test_complete_raises_on_http_error():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"error": "boom"})

    client = make_client(handler)
    with pytest.raises(httpx.HTTPStatusError):
        await client.complete([{"role": "user", "content": "hi"}])


@pytest.mark.asyncio
async def test_chat_streams_deltas_and_stops_at_done():
    body = (
        b'data: {"choices":[{"delta":{"content":"Hello"}}]}\n'
        b'data: {"choices":[{"delta":{"content":" world"}}]}\n'
        b'data: {"choices":[{"delta":{}}]}\n'
        b"data: [DONE]\n"
        b'data: {"choices":[{"delta":{"content":"unreachable"}}]}\n'
    )

    def handler(request: httpx.Request) -> httpx.Response:
        assert json.loads(request.content)["stream"] is True
        return httpx.Response(200, content=body, headers={"content-type": "text/event-stream"})

    client = make_client(handler)
    tokens = [token async for token in client.chat([{"role": "user", "content": "hi"}])]

    assert tokens == ["Hello", " world"]


@pytest.mark.asyncio
async def test_chat_tolerates_empty_choices_chunk():
    # 有些模型最后一块只带 usage 统计，choices 是空列表，不是缺省 key。
    body = (
        b'data: {"choices":[{"delta":{"content":"Hello"}}]}\n'
        b'data: {"choices":[],"usage":{"total_tokens":5}}\n'
        b"data: [DONE]\n"
    )

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=body, headers={"content-type": "text/event-stream"})

    client = make_client(handler)
    tokens = [token async for token in client.chat([{"role": "user", "content": "hi"}])]

    assert tokens == ["Hello"]


@pytest.mark.asyncio
async def test_embeddings_sorted_by_index():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/compatible-mode/v1/embeddings"
        return httpx.Response(
            200, json={"data": [{"index": 1, "embedding": [0.2]}, {"index": 0, "embedding": [0.1]}]}
        )

    client = make_client(handler)
    vectors = await client.embeddings(["a", "b"])

    assert vectors == [[0.1], [0.2]]


@pytest.mark.asyncio
async def test_rerank_returns_indices_in_order():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/v1/services/rerank/text-rerank/text-rerank"
        body = json.loads(request.content)
        assert body["parameters"]["top_n"] == 2
        return httpx.Response(200, json={"output": {"results": [{"index": 2}, {"index": 0}]}})

    client = make_client(handler)
    indices = await client.rerank("query", ["a", "b", "c"], 2)

    assert indices == [2, 0]
