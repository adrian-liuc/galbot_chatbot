import hashlib
import re
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Chunk:
    product: str
    source: str
    heading: str
    content: str

    @property
    def digest(self):
        return hashlib.sha256(
            (self.product + self.source + self.heading + self.content).encode()
        ).hexdigest()


HEADING = re.compile(r"^(#{1,6})\s+(.+)$")
IMAGE = re.compile(r'(!\[[^\]]*\]\()([^)\s]+)((?:\s+"[^"]*")?\))')


def _doc_source(path: Path, root: Path) -> str:
    zh_root = root / "zh"
    base = zh_root if path.is_relative_to(zh_root) else root
    return str(path.relative_to(base))


def _normalize_images(text: str, path: Path, root: Path) -> str:
    def repl(match: re.Match) -> str:
        ref = match.group(2)
        if ref.startswith(("http://", "https://", "data:", "#")):
            return match.group(0)
        try:
            relative = (path.parent / ref).resolve().relative_to(root.resolve())
        except ValueError:
            return match.group(0)
        return f"{match.group(1)}<{relative.as_posix()}>{match.group(3)}"

    return IMAGE.sub(repl, text)


def split_markdown(path: Path, root: Path, product: str, max_chars: int = 7000) -> list[Chunk]:
    source = _doc_source(path, root)
    lines = _normalize_images(path.read_text(encoding="utf-8"), path, root).splitlines(keepends=True)
    chunks, buffer, headings = [], [], []
    buffer_chars = 0
    in_fence = False

    def flush():
        nonlocal buffer, buffer_chars
        text = "".join(buffer).strip()
        if text:
            chunks.append(Chunk(product, source, " > ".join(headings) or path.stem, text))
        buffer = []
        buffer_chars = 0

    for line in lines:
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
        match = HEADING.match(line) if not in_fence else None
        if match:
            flush()
            level, title = len(match.group(1)), match.group(2).strip()
            headings = headings[: level - 1] + [title]
        buffer.append(line)
        buffer_chars += len(line)
        can_split = not in_fence and not line.lstrip().startswith(("|", "- ", "* ", ">"))
        if buffer_chars >= max_chars and can_split:
            flush()
    flush()
    return chunks


def load_chunks(product: str, root: Path) -> list[Chunk]:
    result = []
    for path in sorted(root.rglob("*.md")):
        result.extend(split_markdown(path, root, product))
    return result
