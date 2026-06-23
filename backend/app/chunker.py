import hashlib
import re
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Chunk:
    source: str
    heading: str
    content: str

    @property
    def digest(self):
        return hashlib.sha256((self.source + self.heading + self.content).encode()).hexdigest()


HEADING = re.compile(r"^(#{1,6})\s+(.+)$")


def split_markdown(path: Path, root: Path, max_chars: int = 7000) -> list[Chunk]:
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    chunks, buffer, headings = [], [], []
    buffer_chars = 0
    in_fence = False

    def flush():
        nonlocal buffer, buffer_chars
        text = "".join(buffer).strip()
        if text:
            chunks.append(Chunk(str(path.relative_to(root)), " > ".join(headings) or path.stem, text))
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


def load_chunks(root: Path) -> list[Chunk]:
    result = []
    for path in sorted(root.rglob("*.md")):
        result.extend(split_markdown(path, root))
    return result
