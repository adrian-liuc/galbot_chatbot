from pathlib import Path

import pytest

from app.db import Database


def make_db(tmp_path: Path) -> Database:
    return Database(f"sqlite+aiosqlite:///{tmp_path / 'test.db'}")


@pytest.mark.asyncio
async def test_conversation_and_message_roundtrip(tmp_path: Path):
    db = make_db(tmp_path)
    await db.init()

    cid = await db.create_conversation("你好", "g1")
    await db.add_message(cid, "user", "你好")
    await db.add_message(cid, "assistant", "你好，我是小盖", sources=["a.md"])

    messages = await db.messages(cid)
    assert [m["role"] for m in messages] == ["user", "assistant"]
    assert (await db.list_conversations())[0]["id"] == cid
    assert await db.conversation_product(cid) == "g1"


@pytest.mark.asyncio
async def test_replace_chunks_and_document_catalog(tmp_path: Path):
    db = make_db(tmp_path)
    await db.init()

    await db.replace_chunks("g1", [
        ("guide.md", "Title", "intro", "hash-1", "[0.1, 0.2]", "text-embedding-v4"),
        ("guide.md", "Title > Section A", "content a", "hash-2", "[0.3, 0.4]", "text-embedding-v4"),
    ])

    assert await db.chunk_count("g1") == 2
    catalog = await db.document_catalog("g1")
    assert catalog["documents"] == [{"source": "guide.md", "heading": "Title"}]
    assert catalog["chapters"] == []  # source 不带 "/"，不是说明书类文档


@pytest.mark.asyncio
async def test_document_catalog_lists_manual_chapters_separately(tmp_path: Path):
    db = make_db(tmp_path)
    await db.init()

    await db.replace_chunks("g1", [
        ("guide.md", "Title", "intro", "hash-sdk", "[0.1, 0.2]", "text-embedding-v4"),
        ("手册/手册.md", "手册 > 章节一", "内容一", "hash-1", "[0.3, 0.4]", "text-embedding-v4"),
        ("手册/手册.md", "手册 > 章节二", "内容二", "hash-2", "[0.5, 0.6]", "text-embedding-v4"),
    ])

    catalog = await db.document_catalog("g1")
    assert catalog["documents"] == [
        {"source": "guide.md", "heading": "Title"},
        {"source": "手册/手册.md", "heading": "手册 > 章节一"},
    ]
    assert catalog["chapters"] == [
        {"source": "手册/手册.md", "heading": "手册 > 章节一"},
        {"source": "手册/手册.md", "heading": "手册 > 章节二"},
    ]


@pytest.mark.asyncio
async def test_chunks_are_isolated_per_product(tmp_path: Path):
    db = make_db(tmp_path)
    await db.init()

    # 同名文档、同样的内容在不同产品线下也不能互相覆盖或混召回
    await db.replace_chunks("g1", [
        ("overview.md", "Title", "g1 content", "hash-g1", "[0.1, 0.2]", "text-embedding-v4"),
    ])
    await db.replace_chunks("s1", [
        ("overview.md", "Title", "s1 content", "hash-s1", "[0.3, 0.4]", "text-embedding-v4"),
    ])

    assert await db.chunk_count("g1") == 1
    assert await db.chunk_count("s1") == 1
    g1_chunks = await db.chunks("g1")
    s1_chunks = await db.chunks("s1")
    assert [c["content"] for c in g1_chunks] == ["g1 content"]
    assert [c["content"] for c in s1_chunks] == ["s1 content"]

    # 重建 g1 索引不应该影响 s1 的数据
    await db.replace_chunks("g1", [
        ("overview.md", "Title", "g1 content v2", "hash-g1-v2", "[0.5, 0.6]", "text-embedding-v4"),
    ])
    assert await db.chunk_count("s1") == 1
