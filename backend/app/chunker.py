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
IMAGE_ONLY = re.compile(r'^\s*!\[[^\]]*\]\((?:<([^>]+)>|([^)\s]+))(?:\s+"[^"]*")?\)\s*$')
QR_HINT = re.compile(r"二维码|视频演示")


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


def _image_size(path: Path) -> tuple[int, int] | None:
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if data.startswith(b"\x89PNG\r\n\x1a\n") and len(data) >= 24:
        return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
    if data.startswith(b"\xff\xd8"):
        index = 2
        while index + 9 < len(data):
            if data[index] != 0xFF:
                index += 1
                continue
            marker = data[index + 1]
            index += 2
            if marker in {0xD8, 0xD9}:
                continue
            length = int.from_bytes(data[index:index + 2], "big")
            if marker in range(0xC0, 0xC4):
                return int.from_bytes(data[index + 5:index + 7], "big"), int.from_bytes(data[index + 3:index + 5], "big")
            index += length
    return None


def _is_small_local_image(line: str, root: Path) -> bool:
    match = IMAGE_ONLY.match(line)
    if not match:
        return False
    image_path = root / (match.group(1) or match.group(2))
    size = _image_size(image_path)
    return bool(size and size[0] <= 180 and size[1] <= 180)


def _drop_decorative_manual_images(lines: list[str], root: Path, manual: bool) -> list[str]:
    result: list[str] = []
    for index, line in enumerate(lines):
        if not IMAGE_ONLY.match(line):
            result.append(line)
            continue

        following = "".join(lines[index + 1:index + 4])
        if QR_HINT.search(following) or (manual and _is_small_local_image(line, root)):
            continue
        result.append(line)
    return result


def split_markdown(path: Path, root: Path, product: str, max_chars: int = 3000) -> list[Chunk]:
    source = _doc_source(path, root)
    lines = _normalize_images(path.read_text(encoding="utf-8"), path, root).splitlines(keepends=True)
    lines = _drop_decorative_manual_images(lines, root, manual=not path.is_relative_to(root / "zh"))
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
        if (buffer_chars >= max_chars and can_split) or buffer_chars >= max_chars * 2:
            flush()
    flush()
    return chunks


def load_chunks(product: str, root: Path) -> list[Chunk]:
    result = []
    for path in sorted(root.rglob("*.md")):
        result.extend(split_markdown(path, root, product))
    return result
