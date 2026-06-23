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
        if self.db.chunk_count():
            return
        async with self._lock:
            if self.db.chunk_count():
                return
            chunks = load_chunks(self.docs_dir)
            rows = []
            for offset in range(0, len(chunks), 24):
                batch = chunks[offset:offset + 24]
                vectors = await self.client.embeddings([f"{c.heading}\n{c.content}" for c in batch])
                rows.extend(
                    (chunk.source, chunk.heading, chunk.content, chunk.digest, json.dumps(vector))
                    for chunk, vector in zip(batch, vectors)
                )
            self.db.replace_chunks(rows)

    async def retrieve(self, query: str):
        await self.ensure_index()
        query_vector = (await self.client.embeddings([query]))[0]
        chunks = self.db.chunks()
        candidates = sorted(
            chunks,
            key=lambda chunk: cosine(query_vector, json.loads(chunk["embedding"])),
            reverse=True,
        )[:self.recall]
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

    def document_catalog(self) -> str:
        return "\n".join(
            f"- [{doc['heading'].split(' > ', 1)[0]}]({doc['source']})"
            for doc in self.db.document_catalog()
        )
