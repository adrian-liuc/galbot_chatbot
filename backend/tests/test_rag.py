import json
from pathlib import Path

import pytest

from app.rag import INDEX_VERSION, RAGService


def index_key(model: str = "text-embedding-v4") -> str:
    return f"{model}:{INDEX_VERSION}"


class FakeDB:
    def __init__(self, chunks_by_product=None, embedding_model_by_product=None):
        self.chunks_by_product = {k: list(v) for k, v in (chunks_by_product or {}).items()}
        self.embedding_model_by_product = dict(embedding_model_by_product or {})
        self.replace_calls: list[tuple[str, list]] = []
        self.chunks_calls: list[str] = []

    async def chunk_count(self, product):
        return len(self.chunks_by_product.get(product, []))

    async def chunk_embedding_model(self, product):
        return self.embedding_model_by_product.get(product)

    async def replace_chunks(self, product, rows):
        rows = list(rows)
        self.replace_calls.append((product, rows))
        self.chunks_by_product[product] = [
            {
                "id": i,
                "source": source,
                "heading": heading,
                "content": content,
                "content_hash": content_hash,
                "embedding": embedding,
            }
            for i, (source, heading, content, content_hash, embedding, _model) in enumerate(rows)
        ]
        if rows:
            self.embedding_model_by_product[product] = rows[0][5]

    async def chunks(self, product):
        self.chunks_calls.append(product)
        return self.chunks_by_product.get(product, [])

    async def document_catalog(self, product):
        chunks = self.chunks_by_product.get(product, [])
        seen: dict[str, str] = {}
        for chunk in chunks:
            seen.setdefault(chunk["source"], chunk["heading"])
        documents = [{"source": source, "heading": heading} for source, heading in seen.items()]
        chapters = [
            {"source": chunk["source"], "heading": chunk["heading"]}
            for chunk in chunks
            if "/" in chunk["source"]
        ]
        return {"documents": documents, "chapters": chapters}


class FakeClient:
    def __init__(self, embedding_model="text-embedding-v4", vectors=None, rerank_indices=None):
        self.embedding_model = embedding_model
        self.vectors = vectors or {}
        self.rerank_indices = rerank_indices or []
        self.embeddings_calls: list[list[str]] = []
        self.rerank_calls: list[tuple] = []

    async def embeddings(self, texts):
        self.embeddings_calls.append(list(texts))
        return [self.vectors[text] for text in texts]

    async def rerank(self, query, documents, top_n):
        self.rerank_calls.append((query, documents, top_n))
        return self.rerank_indices[:top_n]


def chunk_row(source, heading, content, vector):
    return {
        "id": hash((source, heading)),
        "source": source,
        "heading": heading,
        "content": content,
        "content_hash": f"hash-{source}-{heading}",
        "embedding": json.dumps(vector),
    }


@pytest.mark.asyncio
async def test_retrieve_returns_empty_when_product_has_no_chunks():
    db = FakeDB(embedding_model_by_product={"g1": index_key()})
    client = FakeClient(vectors={"query": [1.0, 0.0]})
    rag = RAGService(db, client, {"g1": Path("/unused")})

    assert await rag.retrieve("g1", "query") == []


@pytest.mark.asyncio
async def test_retrieve_uses_cached_vectors_after_first_call():
    db = FakeDB(
        chunks_by_product={
            "g1": [chunk_row("a.md", "A", "content a", [1.0, 0.0])],
        },
        embedding_model_by_product={"g1": index_key()},
    )
    client = FakeClient(vectors={"query": [1.0, 0.0]})
    rag = RAGService(db, client, {"g1": Path("/unused")})

    await rag.retrieve("g1", "query")
    await rag.retrieve("g1", "query")

    # 两次 retrieve 应该只触发一次 db.chunks() —— 第二次走内存缓存
    assert db.chunks_calls == ["g1"]


@pytest.mark.asyncio
async def test_retrieve_ranks_by_cosine_and_respects_top_n():
    db = FakeDB(
        chunks_by_product={
            "g1": [
                chunk_row("a.md", "A", "content a", [1.0, 0.0]),
                chunk_row("b.md", "B", "content b", [0.0, 1.0]),
                chunk_row("c.md", "C", "content c", [0.7, 0.7]),
            ]
        },
        embedding_model_by_product={"g1": index_key()},
    )
    client = FakeClient(vectors={"query": [1.0, 0.0]})
    rag = RAGService(db, client, {"g1": Path("/unused")}, enable_rerank=False, recall=5, top_n=2)

    result = await rag.retrieve("g1", "query")

    assert [c["source"] for c in result] == ["a.md", "c.md"]


@pytest.mark.asyncio
async def test_retrieve_keyword_fallback_rescues_low_vector_score_match():
    # 复现真实问题：长文档里裹着一个简短关键词（比心），整段 embedding 被其余
    # 不相关内容稀释，向量相似度排不进前列；但原文逐字包含这个词，应该被捞回来。
    db = FakeDB(
        chunks_by_product={
            "g1": [
                chunk_row("a.md", "A", "比心动作完整示例代码", [0.01, 0.9999]),
                chunk_row("b.md", "B", "无关内容1", [1.0, 0.0]),
                chunk_row("c.md", "C", "无关内容2", [0.99, 0.01]),
                chunk_row("d.md", "D", "无关内容3", [0.98, 0.02]),
                chunk_row("e.md", "E", "无关内容4", [0.97, 0.03]),
            ]
        },
        embedding_model_by_product={"g1": index_key()},
    )
    client = FakeClient(vectors={"比心怎么实现": [1.0, 0.0]})
    rag = RAGService(db, client, {"g1": Path("/unused")}, enable_rerank=False, recall=5, top_n=1)

    result = await rag.retrieve("g1", "比心怎么实现")

    assert result[0]["source"] == "a.md"


@pytest.mark.asyncio
async def test_retrieve_is_isolated_per_product():
    db = FakeDB(
        chunks_by_product={
            "g1": [chunk_row("overview.md", "Title", "g1 content", [1.0, 0.0])],
            "s1": [chunk_row("overview.md", "Title", "s1 content", [1.0, 0.0])],
        },
        embedding_model_by_product={"g1": index_key(), "s1": index_key()},
    )
    client = FakeClient(vectors={"query": [1.0, 0.0]})
    rag = RAGService(db, client, {"g1": Path("/unused"), "s1": Path("/unused")}, top_n=5)

    g1_result = await rag.retrieve("g1", "query")
    s1_result = await rag.retrieve("s1", "query")

    assert [c["content"] for c in g1_result] == ["g1 content"]
    assert [c["content"] for c in s1_result] == ["s1 content"]


@pytest.mark.asyncio
async def test_ensure_index_skips_rebuild_when_model_matches():
    db = FakeDB(
        chunks_by_product={"g1": [chunk_row("a.md", "A", "content a", [1.0, 0.0])]},
        embedding_model_by_product={"g1": index_key()},
    )
    client = FakeClient(embedding_model="text-embedding-v4")
    rag = RAGService(db, client, {"g1": Path("/unused")})

    await rag.ensure_index("g1")

    assert db.replace_calls == []
    assert client.embeddings_calls == []


@pytest.mark.asyncio
async def test_ensure_index_rebuilds_on_model_mismatch(tmp_path: Path):
    (tmp_path / "guide.md").write_text("# Title\n\nsome content\n", encoding="utf-8")
    db = FakeDB(
        chunks_by_product={"g1": [chunk_row("guide.md", "Title", "old content", [0.1, 0.1])]},
        embedding_model_by_product={"g1": "old-model"},
    )
    client = FakeClient(
        embedding_model="new-model",
        vectors={"Title\n# Title\n\nsome content": [0.5, 0.5]},
    )
    rag = RAGService(db, client, {"g1": tmp_path})

    await rag.ensure_index("g1")

    assert len(db.replace_calls) == 1
    product, rows = db.replace_calls[0]
    assert product == "g1"
    assert rows[0][5] == index_key("new-model")
    assert await db.chunk_embedding_model("g1") == index_key("new-model")


@pytest.mark.asyncio
async def test_rerank_enabled_uses_client_order_not_cosine_order():
    db = FakeDB(
        chunks_by_product={
            "g1": [
                chunk_row("a.md", "A", "content a", [1.0, 0.0]),
                chunk_row("b.md", "B", "content b", [0.0, 1.0]),
                chunk_row("c.md", "C", "content c", [0.7, 0.7]),
            ]
        },
        embedding_model_by_product={"g1": index_key()},
    )
    # cosine order would be A, C, B - rerank deliberately returns the opposite-ish order
    client = FakeClient(vectors={"query": [1.0, 0.0]}, rerank_indices=[2, 0])
    rag = RAGService(db, client, {"g1": Path("/unused")}, enable_rerank=True, recall=5, top_n=2)

    result = await rag.retrieve("g1", "query")

    assert [c["source"] for c in result] == ["b.md", "a.md"]
    assert client.rerank_calls[0][2] == 2  # top_n passed through


def test_context_includes_source_and_heading():
    text = RAGService.context([{"source": "a.md", "heading": "Title", "content": "hello"}])
    assert text == "[参考文件: a.md | Title]\nhello"


@pytest.mark.asyncio
async def test_document_catalog_uses_top_level_heading_only():
    db = FakeDB(chunks_by_product={"g1": [chunk_row("a.md", "Title > Section", "x", [0, 0])]})
    client = FakeClient()
    rag = RAGService(db, client, {"g1": Path("/unused")})

    catalog = await rag.document_catalog("g1")

    assert catalog == "- [Title](<a.md>)"


@pytest.mark.asyncio
async def test_document_catalog_keeps_manual_links_at_document_level():
    db = FakeDB(chunks_by_product={
        "g1": [
            chunk_row("手册/手册.md", "手册 > 章节一", "x", [0, 0]),
            chunk_row("手册/手册.md", "手册 > 章节二", "y", [0, 0]),
        ],
    })
    client = FakeClient()
    rag = RAGService(
        db, client, {"g1": Path("/unused")},
        manual_base_urls={"手册": "https://developer.galbot.com/docs/m/1.0.0/zh/m"},
    )

    catalog = await rag.document_catalog("g1")

    assert catalog == "- [手册](<手册/手册.md>)"


@pytest.mark.asyncio
async def test_document_catalog_does_not_emit_manual_chapter_links():
    db = FakeDB(chunks_by_product={
        "g1": [chunk_row("手册/手册.md", "手册 > 4注意事项", "x", [0, 0])],
    })
    client = FakeClient()
    rag = RAGService(
        db, client, {"g1": Path("/unused")},
        manual_base_urls={"手册": "https://developer.galbot.com/docs/m/1.0.0/zh/m"},
    )

    catalog = await rag.document_catalog("g1")

    assert catalog == "- [手册](<手册/手册.md>)"
    assert "#" not in catalog


@pytest.mark.asyncio
async def test_document_catalog_skips_manual_chapters_without_configured_url():
    db = FakeDB(chunks_by_product={
        "g1": [chunk_row("手册/手册.md", "手册 > 章节一", "x", [0, 0])],
    })
    client = FakeClient()
    rag = RAGService(db, client, {"g1": Path("/unused")})  # 没传 manual_base_urls

    catalog = await rag.document_catalog("g1")

    assert catalog == "- [手册](<手册/手册.md>)"
