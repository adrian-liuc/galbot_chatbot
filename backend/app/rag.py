import asyncio
import json
import logging
import re

import numpy as np

from .chunker import load_chunks

logger = logging.getLogger("app.rag")

RRF_K = 60
CHUNK_FORMAT_VERSION = "chunker-v2"


def _normalize_rows(matrix: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    return np.divide(matrix, norms, out=np.zeros_like(matrix), where=norms != 0)


def _query_substrings(query: str, min_len: int = 2, max_len: int = 6) -> list[str]:
    query = re.sub(r"\s+", "", query)
    return list({
        query[start:start + length]
        for length in range(min_len, min(max_len, len(query)) + 1)
        for start in range(len(query) - length + 1)
    })


class RAGService:
    def __init__(
        self,
        db,
        client,
        products: dict,
        enable_rerank=False,
        recall=5,
        top_n=5,
        docs_base_urls: dict[str, str] | None = None,
        manual_base_urls: dict[str, str] | None = None,
    ):
        self.db, self.client, self.products = db, client, products
        self.enable_rerank = enable_rerank
        self.recall = recall
        self.top_n = top_n
        self.docs_base_urls = docs_base_urls or {}
        self.manual_base_urls = manual_base_urls or {}
        self._locks = {product: asyncio.Lock() for product in products}
        self._cache: dict[str, tuple[np.ndarray, list[dict]]] = {}

    @property
    def _index_key(self) -> str:
        return f"{self.client.embedding_model}:{CHUNK_FORMAT_VERSION}"

    async def ensure_index(self, product: str):
        if await self._index_matches_current_model(product):
            return
        async with self._locks[product]:
            if await self._index_matches_current_model(product):
                return
            chunks = load_chunks(product, self.products[product])
            logger.info("rebuilding index product=%s chunks=%d", product, len(chunks))
            rows = []
            for offset in range(0, len(chunks), 10):
                batch = chunks[offset:offset + 10]
                vectors = await self._embed_with_retry([f"{c.heading}\n{c.content}" for c in batch])
                rows.extend(
                    (chunk.source, chunk.heading, chunk.content, chunk.digest, json.dumps(vector), self._index_key)
                    for chunk, vector in zip(batch, vectors)
                )
            await self.db.replace_chunks(product, rows)
            self._cache.pop(product, None)
            logger.info("rebuilt index product=%s chunks=%d", product, len(rows))

    async def _embed_with_retry(self, texts: list[str], attempts: int = 3) -> list[list[float]]:
        for attempt in range(attempts):
            try:
                return await self.client.embeddings(texts)
            except Exception:
                if attempt == attempts - 1:
                    logger.exception("embeddings batch failed after %d attempts", attempts)
                    raise
                await asyncio.sleep(2 ** attempt)

    async def _index_matches_current_model(self, product: str) -> bool:
        if not await self.db.chunk_count(product):
            return False
        return await self.db.chunk_embedding_model(product) == self._index_key

    async def _vectors(self, product: str) -> tuple[np.ndarray, list[dict]]:
        if product not in self._cache:
            chunks = await self.db.chunks(product)
            if not chunks:
                self._cache[product] = (np.empty((0, 0), dtype=np.float32), [])
            else:
                matrix = np.array(
                    [json.loads(chunk["embedding"]) for chunk in chunks],
                    dtype=np.float32,
                )
                metadata = [{k: v for k, v in chunk.items() if k != "embedding"} for chunk in chunks]
                self._cache[product] = (_normalize_rows(matrix), metadata)
        return self._cache[product]

    @staticmethod
    def _keyword_rank(query: str, metadata: list[dict]) -> dict[int, int]:
        terms = _query_substrings(query)
        if not terms:
            return {}
        texts = [m["heading"] + m["content"] for m in metadata]
        doc_freq = {term: sum(1 for text in texts if term in text) for term in terms}
        weighted = [
            (i, best)
            for i, text in enumerate(texts)
            if (best := max((len(t) ** 2 / doc_freq[t] for t in terms if doc_freq[t] and t in text), default=0.0))
        ]
        weighted.sort(key=lambda pair: pair[1], reverse=True)
        return {i: rank for rank, (i, _) in enumerate(weighted, start=1)}

    async def retrieve(self, product: str, query: str):
        await self.ensure_index(product)
        matrix, metadata = await self._vectors(product)
        if not metadata:
            return []

        query_vector = np.array((await self.client.embeddings([query]))[0], dtype=np.float32)
        query_norm = np.linalg.norm(query_vector)
        if query_norm:
            query_vector /= query_norm

        scores = matrix @ query_vector
        vector_order = np.argsort(scores)[::-1]
        vector_rank = np.empty(len(metadata), dtype=np.int64)
        vector_rank[vector_order] = np.arange(1, len(metadata) + 1)

        rrf = 1.0 / (RRF_K + vector_rank)
        for i, rank in self._keyword_rank(query, metadata).items():
            rrf[i] += 1.0 / (RRF_K + rank)

        k = min(self.recall, len(rrf))
        top = np.argpartition(rrf, -k)[-k:]
        top = top[np.argsort(rrf[top])[::-1]]
        candidates = [{**metadata[i], "score": float(scores[i])} for i in top]
        if not self.enable_rerank:
            return candidates[:self.top_n]

        indices = await self.client.rerank(
            query,
            [chunk["content"] for chunk in candidates],
            min(self.top_n, len(candidates)),
        )
        return [candidates[i] for i in indices]

    @staticmethod
    def context(chunks, max_total_chars: int = 6000) -> str:
        parts, total = [], 0
        for chunk in chunks:
            entry = f"[参考文件: {chunk['source']} | {chunk['heading']}]\n{chunk['content']}"
            if total + len(entry) > max_total_chars and parts:
                break
            parts.append(entry)
            total += len(entry)
        return "\n\n".join(parts)

    async def document_catalog(self, product: str) -> str:
        docs = await self.db.document_catalog(product)
        return "\n".join(
            f"- [{doc['heading'].split(' > ', 1)[0]}](<{self._document_url(product, doc['source'])}>)"
            for doc in docs
        )

    def _document_url(self, product: str, source: str) -> str:
        segments = source.replace("\\", "/").split("/")
        if len(segments) > 1 and (manual_url := self.manual_base_urls.get(segments[0])):
            return manual_url

        docs_base_url = self.docs_base_urls.get(product, "")
        if not docs_base_url:
            return source

        path = re.sub(r"\.md$", "", source, flags=re.IGNORECASE).replace("\\", "/")
        path = re.sub(r"^zh/", "", path, flags=re.IGNORECASE)
        path = re.sub(r"/index$", "", path, flags=re.IGNORECASE)
        if path == "index":
            path = ""
        base_url = docs_base_url.rstrip("/")
        return f"{base_url}/{path}" if path else base_url
