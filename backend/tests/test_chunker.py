from pathlib import Path

from app.chunker import Chunk, load_chunks, split_markdown


def write(root: Path, relpath: str, content: str) -> Path:
    path = root / relpath
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def write_png(root: Path, relpath: str, width: int, height: int) -> Path:
    path = root / relpath
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + b"\x00\x00\x00\rIHDR"
        + width.to_bytes(4, "big")
        + height.to_bytes(4, "big")
        + b"\x08\x02\x00\x00\x00\x00\x00\x00\x00"
    )
    return path


def test_splits_on_headings_and_tracks_nesting(tmp_path: Path):
    path = write(
        tmp_path,
        "guide.md",
        "# Title\n\ncontent\n\n## Section A\n\ncontent a\n\n## Section B\n\ncontent b\n",
    )

    chunks = split_markdown(path, tmp_path, "g1")

    assert [c.heading for c in chunks] == ["Title", "Title > Section A", "Title > Section B"]
    assert all(c.source == "guide.md" and c.product == "g1" for c in chunks)
    assert "content a" in chunks[1].content
    assert "content b" in chunks[2].content


def test_heading_marker_inside_fenced_code_block_is_ignored(tmp_path: Path):
    path = write(
        tmp_path,
        "guide.md",
        "# Title\n\n```python\n# not a heading\nprint('hi')\n```\n\nmore content\n",
    )

    chunks = split_markdown(path, tmp_path, "g1")

    assert len(chunks) == 1
    assert chunks[0].heading == "Title"
    assert "# not a heading" in chunks[0].content


def test_does_not_split_mid_list(tmp_path: Path):
    path = write(
        tmp_path,
        "guide.md",
        "# T\n- item one is long enough\n- item two also long enough\nplain line after list\n",
    )

    chunks = split_markdown(path, tmp_path, "g1", max_chars=10)

    assert len(chunks) == 1
    assert "item one is long enough" in chunks[0].content
    assert "item two also long enough" in chunks[0].content
    assert "plain line after list" in chunks[0].content


def test_max_chars_splits_plain_paragraphs(tmp_path: Path):
    path = write(
        tmp_path,
        "guide.md",
        "# T\nfirst paragraph text here\nsecond paragraph text here\n",
    )

    chunks = split_markdown(path, tmp_path, "g1", max_chars=10)

    assert len(chunks) == 2
    assert all(c.heading == "T" for c in chunks)
    assert "first paragraph" in chunks[0].content
    assert "second paragraph" in chunks[1].content


def test_digest_is_stable_and_product_scoped():
    a = Chunk("g1", "overview.md", "Title", "same content")
    b = Chunk("s1", "overview.md", "Title", "same content")
    c = Chunk("g1", "overview.md", "Title", "same content")

    assert a.digest != b.digest
    assert a.digest == c.digest


def test_load_chunks_walks_directory_recursively(tmp_path: Path):
    write(tmp_path, "a.md", "# A\ncontent a\n")
    write(tmp_path, "nested/b.md", "# B\ncontent b\n")

    chunks = load_chunks("g1", tmp_path)

    assert sorted(c.source for c in chunks) == ["a.md", "nested/b.md"]
    assert all(c.product == "g1" for c in chunks)


def test_source_under_zh_is_relative_to_zh_not_product_root(tmp_path: Path):
    # zh/ 下的 SDK 文档要跟官网文档站路径对齐（见 config.py 的 docs_base_url），
    # source 不能带 "zh/" 前缀；产品根目录下其他文件夹（说明书）没有官网地址，
    # source 相对产品根算，自然带上自己的文件夹名。
    write(tmp_path, "zh/overview.md", "# Overview\ncontent\n")
    write(tmp_path, "说明书/manual.md", "# Manual\ncontent\n")

    chunks = load_chunks("g1", tmp_path)

    assert sorted(c.source for c in chunks) == ["overview.md", "说明书/manual.md"]


def test_image_paths_are_normalized_relative_to_product_root(tmp_path: Path):
    write(tmp_path, "zh/overview.md", "# T\n![core](./image/core.png \"core\")\n")
    write(tmp_path, "说明书/manual.md", "# T\n![](assets/x.jpg)\n")

    zh_chunks = load_chunks("g1", tmp_path)
    by_source = {c.source: c.content for c in zh_chunks}

    assert "<zh/image/core.png>" in by_source["overview.md"]
    assert "<说明书/assets/x.jpg>" in by_source["说明书/manual.md"]


def test_image_normalization_leaves_external_and_anchor_refs_untouched(tmp_path: Path):
    path = write(
        tmp_path,
        "zh/overview.md",
        "# T\n![ext](https://example.com/a.png)\n![anchor](#section)\n",
    )

    chunks = split_markdown(path, tmp_path, "g1")

    assert "https://example.com/a.png" in chunks[0].content
    assert "(#section)" in chunks[0].content


def test_qr_placeholder_image_is_removed_but_regular_images_stay(tmp_path: Path):
    path = write(
        tmp_path,
        "manual/guide.md",
        "# T\n"
        "![](assets/step.jpg)\n\n"
        "正常步骤图说明\n\n"
        "![](assets/question.jpg)\n\n"
        "设备安装、启动视频演示，可扫描二维码查看。\n",
    )

    chunks = split_markdown(path, tmp_path, "g1")

    assert "<manual/assets/step.jpg>" in chunks[0].content
    assert "question.jpg" not in chunks[0].content
    assert "设备安装、启动视频演示" in chunks[0].content


def test_small_standalone_manual_icons_are_removed(tmp_path: Path):
    write_png(tmp_path, "manual/assets/warn.png", 97, 103)
    write_png(tmp_path, "manual/assets/diagram.png", 500, 300)
    path = write(
        tmp_path,
        "manual/guide.md",
        "# T\n"
        "![](assets/warn.png)\n\n"
        "注意：保持安全距离。\n\n"
        "![](assets/diagram.png)\n\n"
        "连接图说明。\n",
    )

    chunks = split_markdown(path, tmp_path, "g1")

    assert "warn.png" not in chunks[0].content
    assert "<manual/assets/diagram.png>" in chunks[0].content
    assert "注意：保持安全距离。" in chunks[0].content
