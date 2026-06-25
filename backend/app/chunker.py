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
        # product 纳入摘要：不同产品线下可能有同名文档、甚至同样的占位内容
        # （比如 g1/s1 的 overview.md 现在就是逐字相同），content_hash 的唯一约束
        # 是全表级别的，不带 product 会在多产品场景下直接撞键。
        return hashlib.sha256(
            (self.product + self.source + self.heading + self.content).encode()
        ).hexdigest()


HEADING = re.compile(r"^(#{1,6})\s+(.+)$")
IMAGE = re.compile(r'(!\[[^\]]*\]\()([^)\s]+)((?:\s+"[^"]*")?\))')


def _doc_source(path: Path, root: Path) -> str:
    # SDK 文档放在 <product>/zh/ 下，source 相对 zh 算，跟官网文档站路径保持一致
    # （docs_base_url 已经指向 .../zh，见 config.py），否则前端文档链接会多拼一层 zh/。
    # 说明书类文档（PDF 转的）直接放在 <product>/ 下自己的子目录里，没有对应的官网地址，
    # source 相对产品根算，只用于本地去重和展示，不参与跳转。
    zh_root = root / "zh"
    base = zh_root if path.is_relative_to(zh_root) else root
    return str(path.relative_to(base))


def _normalize_images(text: str, path: Path, root: Path) -> str:
    # 图片相对路径是相对各自 md 文件所在目录写的（zh/ 下的文档用 ./image/xxx.png，
    # 说明书用 assets/xxx.jpg），但静态服务是按产品整体挂载的（见 main.py），
    # 入库前统一改写成相对产品根目录的路径，前端就不用关心图片来自哪个子目录。
    def repl(match: re.Match) -> str:
        ref = match.group(2)
        if ref.startswith(("http://", "https://", "data:", "#")):
            return match.group(0)
        try:
            relative = (path.parent / ref).resolve().relative_to(root.resolve())
        except ValueError:
            return match.group(0)
        # 说明书的文件夹名一般带空格，CommonMark 的链接目标不让裸写空格，
        # 不用 <...> 包起来的话这张图整段会被当成纯文本退化显示，不是渲染成 <img>。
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
