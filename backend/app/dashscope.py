import json
from collections.abc import AsyncIterator

import httpx


class DashScopeClient:
    """阿里云 DashScope（百炼）客户端。chat/embeddings 走 OpenAI 兼容模式；
    rerank 是 DashScope 自己的原生接口，路径和返回结构都不一样，单独处理。"""

    def __init__(self, api_key: str, llm_model: str, embedding_model: str, rerank_model: str):
        self.llm_model = llm_model
        self.embedding_model, self.rerank_model = embedding_model, rerank_model
        self._client = httpx.AsyncClient(
            base_url="https://dashscope.aliyuncs.com",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        )

    async def aclose(self):
        await self._client.aclose()

    async def complete(self, messages: list[dict], temperature: float = 0.0, model: str | None = None) -> str:
        payload = {"model": model or self.llm_model, "messages": messages, "temperature": temperature}
        response = await self._client.post("/compatible-mode/v1/chat/completions", json=payload, timeout=25)
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"].strip()

    async def chat(self, messages: list[dict]) -> AsyncIterator[str]:
        payload = {"model": self.llm_model, "messages": messages, "stream": True, "temperature": 0.2}
        async with self._client.stream(
            "POST", "/compatible-mode/v1/chat/completions", json=payload, timeout=180
        ) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                if not line.startswith("data: "):
                    continue
                data = line[6:]
                if data == "[DONE]":
                    break
                # 有些模型流式输出的最后一块只带 usage 统计，choices 是空列表（不是缺省 key），
                # 不能假定 choices 非空。
                choices = json.loads(data).get("choices") or [{}]
                delta = choices[0].get("delta", {}).get("content")
                if delta:
                    yield delta

    async def embeddings(self, texts: list[str]) -> list[list[float]]:
        response = await self._client.post(
            "/compatible-mode/v1/embeddings",
            json={"model": self.embedding_model, "input": texts},
            timeout=120,
        )
        response.raise_for_status()
        return [item["embedding"] for item in sorted(response.json()["data"], key=lambda x: x["index"])]

    async def rerank(self, query: str, documents: list[str], top_n: int) -> list[int]:
        response = await self._client.post(
            "/api/v1/services/rerank/text-rerank/text-rerank",
            json={
                "model": self.rerank_model,
                "input": {"query": query, "documents": documents},
                "parameters": {"top_n": top_n, "return_documents": False},
            },
            timeout=60,
        )
        response.raise_for_status()
        return [item["index"] for item in response.json()["output"]["results"]]
