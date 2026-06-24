import asyncio
import json
import math

from .chunker import load_chunks


def cosine(a: list[float], b: list[float]) -> float:
    denominator = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(x * x for x in b))
    return sum(x * y for x, y in zip(a, b)) / denominator if denominator else 0.0


class RAGService:
    def __init__(self, db, client, docs_dir, enable_rerank=False, recall=5, top_n=5):
        self.db, self.client, self.docs_dir = db, client, docs_dir
        self.enable_rerank = enable_rerank
        self.recall = recall
        self.top_n = top_n
        self._lock = asyncio.Lock()

    async def ensure_index(self):
        if await self._index_matches_current_model():
            return
        async with self._lock:
            if await self._index_matches_current_model():
                return
            chunks = load_chunks(self.docs_dir)
            rows = []
            # 10：实测 DashScope text-embedding-v4 的批量上限会波动（同一次重建里见过 20 和 10
            # 两种报错阈值），10 是测试中能稳定跑完全部 chunk 的安全值。
            for offset in range(0, len(chunks), 10):
                batch = chunks[offset:offset + 10]
                vectors = await self.client.embeddings([f"{c.heading}\n{c.content}" for c in batch])
                rows.extend(
                    (chunk.source, chunk.heading, chunk.content, chunk.digest, json.dumps(vector), self.client.embedding_model)
                    for chunk, vector in zip(batch, vectors)
                )
            await self.db.replace_chunks(rows)

    async def _index_matches_current_model(self) -> bool:
        # 换了 embedding 供应商/模型后，旧向量和新查询向量不在同一个向量空间，
        # 必须重建索引，不能只看"表里有没有数据"。
        if not await self.db.chunk_count():
            return False
        return await self.db.chunk_embedding_model() == self.client.embedding_model

    async def retrieve(self, query: str):
        await self.ensure_index()
        query_vector = (await self.client.embeddings([query]))[0]
        chunks = await self.db.chunks()
        # 给每个候选片段附上相似度分数（score），供调用方判断检索置信度，
        # 比如 main.py 里用最高分判断问题是否超出知识库范围。
        scored = [
            {**chunk, "score": cosine(query_vector, json.loads(chunk["embedding"]))}
            for chunk in chunks
        ]
        candidates = sorted(scored, key=lambda chunk: chunk["score"], reverse=True)[:self.recall]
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

    async def document_catalog(self) -> str:
        return "\n".join(
            f"- [{doc['heading'].split(' > ', 1)[0]}]({doc['source']})"
            for doc in await self.db.document_catalog()
        )
