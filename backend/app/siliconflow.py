import json
from collections.abc import AsyncIterator

import httpx


class SiliconFlowClient:
    def __init__(
        self,
        base_url: str,
        api_key: str,
        llm_model: str,
        embedding_model: str,
        rerank_model: str,
    ):
        self.base_url, self.llm_model = base_url, llm_model
        self.embedding_model, self.rerank_model = embedding_model, rerank_model
        self.headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}

    async def embeddings(self, texts: list[str]) -> list[list[float]]:
        async with httpx.AsyncClient(timeout=120) as client:
            response = await client.post(
                f"{self.base_url}/embeddings",
                headers=self.headers,
                json={"model": self.embedding_model, "input": texts},
            )
            response.raise_for_status()
            return [item["embedding"] for item in sorted(response.json()["data"], key=lambda x: x["index"])]

    async def rerank(self, query: str, documents: list[str], top_n: int) -> list[int]:
        async with httpx.AsyncClient(timeout=120) as client:
            response = await client.post(
                f"{self.base_url}/rerank",
                headers=self.headers,
                json={
                    "model": self.rerank_model,
                    "query": query,
                    "documents": documents,
                    "top_n": top_n,
                    "return_documents": False,
                },
            )
            response.raise_for_status()
            return [item["index"] for item in response.json()["results"]]

    async def complete(self, messages: list[dict], temperature: float = 0.0, model: str | None = None) -> str:
        payload = {"model": model or self.llm_model, "messages": messages, "temperature": temperature}
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(
                f"{self.base_url}/chat/completions",
                headers=self.headers,
                json=payload,
            )
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"].strip()

    async def chat(self, messages: list[dict]) -> AsyncIterator[str]:
        payload = {"model": self.llm_model, "messages": messages, "stream": True, "temperature": 0.2}
        async with httpx.AsyncClient(timeout=180) as client:
            async with client.stream(
                "POST",
                f"{self.base_url}/chat/completions",
                headers=self.headers,
                json=payload,
            ) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if not line.startswith("data: "):
                        continue
                    data = line[6:]
                    if data == "[DONE]":
                        break
                    delta = json.loads(data).get("choices", [{}])[0].get("delta", {}).get("content")
                    if delta:
                        yield delta
