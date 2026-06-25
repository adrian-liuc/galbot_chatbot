import asyncio
import json
import logging
import re

import numpy as np

from .chunker import load_chunks

logger = logging.getLogger("app.rag")

RRF_K = 60  # Reciprocal Rank Fusion 的平滑常数，业界常用默认值


def _normalize_rows(matrix: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    return np.divide(matrix, norms, out=np.zeros_like(matrix), where=norms != 0)


def _query_substrings(query: str, min_len: int = 2, max_len: int = 6) -> list[str]:
    # 不依赖分词：直接滑窗截取问题里所有长度 2~6 的连续子串（中文没有空格分词，
    # 关键词往往就是问题里的一段连续字符，比如"比心怎么实现"里的"比心"）。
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
        manual_base_urls: dict[str, str] | None = None,
    ):
        self.db, self.client, self.products = db, client, products
        self.enable_rerank = enable_rerank
        self.recall = recall
        self.top_n = top_n
        # 说明书（文件夹名 -> 官网页面地址，见 config.DEFAULT_MANUAL_BASE_URLS）。
        self.manual_base_urls = manual_base_urls or {}
        # 每个产品一把锁：g1 在重建索引时不应该卡住 s1 的请求，反之亦然。
        self._locks = {product: asyncio.Lock() for product in products}
        # 每个产品缓存一份归一化后的 embedding 矩阵 + 对应元数据，避免每次 retrieve
        # 都要整表读 SQLite、把每条 embedding 的 JSON 文本反序列化一遍。
        # 索引重建（replace_chunks）后会主动清掉对应 product 的缓存。
        self._cache: dict[str, tuple[np.ndarray, list[dict]]] = {}

    async def ensure_index(self, product: str):
        if await self._index_matches_current_model(product):
            return
        async with self._locks[product]:
            if await self._index_matches_current_model(product):
                return
            chunks = load_chunks(product, self.products[product])
            logger.info("rebuilding index product=%s chunks=%d", product, len(chunks))
            rows = []
            # 10：实测 DashScope text-embedding-v4 的批量上限会波动（同一次重建里见过 20 和 10
            # 两种报错阈值），10 是测试中能稳定跑完全部 chunk 的安全值。
            for offset in range(0, len(chunks), 10):
                batch = chunks[offset:offset + 10]
                vectors = await self._embed_with_retry([f"{c.heading}\n{c.content}" for c in batch])
                rows.extend(
                    (chunk.source, chunk.heading, chunk.content, chunk.digest, json.dumps(vector), self.client.embedding_model)
                    for chunk, vector in zip(batch, vectors)
                )
            await self.db.replace_chunks(product, rows)
            self._cache.pop(product, None)
            logger.info("rebuilt index product=%s chunks=%d", product, len(rows))

    async def _embed_with_retry(self, texts: list[str], attempts: int = 3) -> list[list[float]]:
        # DashScope 偶发 429/超时，单批失败不该拖垮整次重建；指数退避给配额恢复留时间。
        for attempt in range(attempts):
            try:
                return await self.client.embeddings(texts)
            except Exception:
                if attempt == attempts - 1:
                    logger.exception("embeddings batch failed after %d attempts", attempts)
                    raise
                await asyncio.sleep(2 ** attempt)

    async def _index_matches_current_model(self, product: str) -> bool:
        # 换了 embedding 供应商/模型后，旧向量和新查询向量不在同一个向量空间，
        # 必须重建索引，不能只看"表里有没有数据"。
        if not await self.db.chunk_count(product):
            return False
        return await self.db.chunk_embedding_model(product) == self.client.embedding_model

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
        # 兜底纯向量检索的盲区：像"比心"这种两三个字的关键词，如果埋在几千字、
        # 大半是代码的教程示例里，整段 embedding 会被代码内容稀释，相似度排不进前列，
        # 但原文逐字包含这个词，理应被捞回来。
        # 用文档频率（doc_freq）压低"实现"之类的通用词权重，只让足够罕见、具体的
        # 子串生效——避免大半文档都命中、变成噪音。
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

        # 一次矩阵乘法拿到全部候选分数，比逐条算 cosine 的 Python 循环快得多。
        # chunks 已经按 product 过滤过，召回不会跨产品混入无关文档。
        scores = matrix @ query_vector
        vector_order = np.argsort(scores)[::-1]
        vector_rank = np.empty(len(metadata), dtype=np.int64)
        vector_rank[vector_order] = np.arange(1, len(metadata) + 1)

        # 向量排名和关键词排名用 RRF（Reciprocal Rank Fusion）融合：两路各自只贡献
        # 1/(RRF_K + rank)，不用对齐两路分数的量纲，关键词没命中的文档这一项就是 0。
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
    def context(chunks) -> str:
        return "\n\n".join(
            f"[参考文件: {chunk['source']} | {chunk['heading']}]\n{chunk['content']}"
            for chunk in chunks
        )

    async def document_catalog(self, product: str) -> str:
        catalog = await self.db.document_catalog(product)
        # source 用 <...> 包起来：说明书的文件夹名一般带空格，CommonMark 的链接目标
        # 不让裸写空格，模型原样抄这个链接到回答里时，不包起来会被当成纯文本退化显示。
        return "\n".join(
            f"- [{doc['heading'].split(' > ', 1)[0]}](<{doc['source']}>)"
            for doc in catalog["documents"]
        )
