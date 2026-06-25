import json
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import ForeignKey, Integer, String, Text, func, select, text
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.pool import NullPool

# 数据库口子说明：
# - 这一层完全基于 SQLAlchemy 的异步引擎/会话，没有手写 SQL，也没有绑定具体数据库方言。
# - 默认连接 SQLite（aiosqlite 驱动），本地零配置即可跑。
# - 以后要升级成生产用的 PostgreSQL，只需要把 DATABASE_URL 换成
#   postgresql+asyncpg://user:password@host:5432/dbname（并在 requirements.txt 里加上 asyncpg），


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Base(DeclarativeBase):
    pass


class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    title: Mapped[str] = mapped_column(String, nullable=False)
    product: Mapped[str] = mapped_column(String, nullable=False, default="")
    created_at: Mapped[str] = mapped_column(String, nullable=False)
    updated_at: Mapped[str] = mapped_column(String, nullable=False)


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    conversation_id: Mapped[str] = mapped_column(String, ForeignKey("conversations.id"), nullable=False)
    role: Mapped[str] = mapped_column(String, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    sources: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    created_at: Mapped[str] = mapped_column(String, nullable=False)


class Chunk(Base):
    __tablename__ = "chunks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # index=True：chunk_count/chunks/replace_chunks 等几乎所有查询都按 product 过滤，
    # 不加索引会触发全表扫描——这张表每行还带着一份 JSON 序列化的 embedding（上千字符），
    # 全表扫一遍实测要 ~300ms，比检索本身的计算还慢，加了索引后掉到 <0.1ms。
    product: Mapped[str] = mapped_column(String, nullable=False, default="", index=True)
    source: Mapped[str] = mapped_column(String, nullable=False)
    heading: Mapped[str] = mapped_column(String, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    embedding: Mapped[str] = mapped_column(Text, nullable=False)
    embedding_model: Mapped[str] = mapped_column(String, nullable=False, default="")


class Database:
    def __init__(self, database_url: str):
        # SQLite 用 NullPool：连接不复用、用完即关。
        # 原因：SSE 流式接口的请求经常被客户端中途取消（用户切走/重新提问），
        # 取消发生在 aiosqlite 操作中途时，连接有可能没能正常归还连接池，
        # 池子里的连接被占满后，后续请求会卡在"等连接"上——这正是这次排查到的卡顿之一。
        # NullPool 没有池可占，从根上避免这种攒起来的卡顿；以后换成 PostgreSQL，
        # 真实连接池更稳定，到时候把这个 NullPool 特例去掉即可（直接用默认池）。
        # echo=False：生产环境不需要把每条 SQL 都打到日志里
        pool_kwargs = {"poolclass": NullPool} if database_url.startswith("sqlite") else {}
        self.engine: AsyncEngine = create_async_engine(database_url, echo=False, **pool_kwargs)
        self._session_factory = async_sessionmaker(self.engine, expire_on_commit=False)

    async def init(self) -> None:
        # 启动时自动建表，SQLite/PostgreSQL 通用，不用手写 DDL
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
            await self._migrate_product_column(conn)
            await self._migrate_product_index(conn)

    async def _migrate_product_column(self, conn) -> None:
        # 多产品支持是后加的：旧库里 conversations/chunks 表可能没有 product 列。
        # create_all 只建不存在的表，不会给已存在的表补列，这里手动检测并补上。
        if conn.engine.dialect.name != "sqlite":
            return  # 生产库换成正式迁移工具时再处理，这里只兜底本地 SQLite
        for table, default in (("conversations", "g1"), ("chunks", "")):
            result = await conn.execute(text(f"PRAGMA table_info({table})"))
            columns = {row[1] for row in result.fetchall()}
            if "product" in columns:
                continue
            await conn.execute(text(f"ALTER TABLE {table} ADD COLUMN product TEXT NOT NULL DEFAULT '{default}'"))
            if table == "chunks":
                # 旧索引建自迁移前的单产品 docs_dir（路径已经不存在了），没法补 product，
                # 直接清空让 ensure_index 按产品重建，比硬猜归属更安全。
                await conn.execute(text("DELETE FROM chunks"))

    async def _migrate_product_index(self, conn) -> None:
        # Chunk.product 加 index=True 是后加的：create_all 只给新建表建索引，
        # 不会给已经存在的旧表补索引，这里手动补上（否则按 product 过滤的查询全表扫描，
        # 实测一张 2000 多行、每行带 embedding 大文本的表，扫一次要 ~300ms）。
        if conn.engine.dialect.name != "sqlite":
            return
        await conn.execute(text("CREATE INDEX IF NOT EXISTS ix_chunks_product ON chunks(product)"))

    async def create_conversation(self, title: str, product: str) -> str:
        cid, timestamp = str(uuid4()), now()
        async with self._session_factory() as session:
            session.add(
                Conversation(id=cid, title=title[:50], product=product, created_at=timestamp, updated_at=timestamp)
            )
            await session.commit()
        return cid

    async def conversation_product(self, cid: str) -> str | None:
        async with self._session_factory() as session:
            conversation = await session.get(Conversation, cid)
            return conversation.product if conversation else None

    async def add_message(
        self,
        cid: str,
        role: str,
        content: str,
        sources: list[str] | None = None,
    ) -> None:
        async with self._session_factory() as session:
            session.add(
                Message(
                    conversation_id=cid,
                    role=role,
                    content=content,
                    sources=json.dumps(sources or [], ensure_ascii=False),
                    created_at=now(),
                )
            )
            conversation = await session.get(Conversation, cid)
            if conversation is not None:
                conversation.updated_at = now()
            await session.commit()

    async def list_conversations(self) -> list[dict]:
        async with self._session_factory() as session:
            result = await session.execute(select(Conversation).order_by(Conversation.updated_at.desc()))
            return [
                {
                    "id": c.id,
                    "title": c.title,
                    "product": c.product,
                    "created_at": c.created_at,
                    "updated_at": c.updated_at,
                }
                for c in result.scalars().all()
            ]

    async def messages(self, cid: str) -> list[dict]:
        async with self._session_factory() as session:
            result = await session.execute(
                select(Message).where(Message.conversation_id == cid).order_by(Message.id)
            )
            return [
                {"id": m.id, "role": m.role, "content": m.content, "created_at": m.created_at}
                for m in result.scalars().all()
            ]

    async def chunk_count(self, product: str) -> int:
        async with self._session_factory() as session:
            result = await session.execute(
                select(func.count()).select_from(Chunk).where(Chunk.product == product)
            )
            return result.scalar_one()

    async def chunk_embedding_model(self, product: str) -> str | None:
        async with self._session_factory() as session:
            result = await session.execute(
                select(Chunk.embedding_model).where(Chunk.product == product).limit(1)
            )
            return result.scalars().first()

    async def replace_chunks(self, product: str, chunks) -> None:
        # 按 product 删后插，不动其他产品的 chunk —— 这就是"逻辑分库"的核心：
        # 同一张表，靠 product 列隔离，而不是为每个产品建独立的库/表。
        async with self._session_factory() as session:
            await session.execute(Chunk.__table__.delete().where(Chunk.product == product))
            session.add_all(
                Chunk(
                    product=product,
                    source=source,
                    heading=heading,
                    content=content,
                    content_hash=content_hash,
                    embedding=embedding,
                    embedding_model=embedding_model,
                )
                for source, heading, content, content_hash, embedding, embedding_model in chunks
            )
            await session.commit()

    async def chunks(self, product: str) -> list[dict]:
        async with self._session_factory() as session:
            result = await session.execute(select(Chunk).where(Chunk.product == product))
            return [
                {
                    "id": c.id,
                    "source": c.source,
                    "heading": c.heading,
                    "content": c.content,
                    "content_hash": c.content_hash,
                    "embedding": c.embedding,
                }
                for c in result.scalars().all()
            ]

    async def document_catalog(self, product: str) -> dict:
        async with self._session_factory() as session:
            # 同一个 source 文件取最早出现的 chunk 的标题，作为这篇文档的目录项
            first_chunk_ids = (
                select(Chunk.source, func.min(Chunk.id).label("first_id"))
                .where(Chunk.product == product)
                .group_by(Chunk.source)
                .subquery()
            )
            documents = await session.execute(
                select(Chunk.source, Chunk.heading)
                .join(first_chunk_ids, Chunk.id == first_chunk_ids.c.first_id)
                .order_by(Chunk.source)
            )
            # 说明书类文档（source 带 "/"，见 chunker._doc_source）官网是单页 + 锚点目录，
            # 要把每个章节单独列出来才能精确跳转；SDK 文档走上面 documents 的文档级入口就够。
            chapters = await session.execute(
                select(Chunk.source, Chunk.heading)
                .where(Chunk.product == product, Chunk.source.contains("/"))
                .order_by(Chunk.source, Chunk.id)
            )
            return {
                "documents": [{"source": source, "heading": heading} for source, heading in documents.all()],
                "chapters": [{"source": source, "heading": heading} for source, heading in chapters.all()],
            }
