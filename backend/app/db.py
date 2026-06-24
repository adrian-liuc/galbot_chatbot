import json
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import ForeignKey, Integer, String, Text, func, select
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

    async def create_conversation(self, title: str) -> str:
        cid, timestamp = str(uuid4()), now()
        async with self._session_factory() as session:
            session.add(Conversation(id=cid, title=title[:50], created_at=timestamp, updated_at=timestamp))
            await session.commit()
        return cid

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
                {"id": c.id, "title": c.title, "created_at": c.created_at, "updated_at": c.updated_at}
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

    async def chunk_count(self) -> int:
        async with self._session_factory() as session:
            result = await session.execute(select(func.count()).select_from(Chunk))
            return result.scalar_one()

    async def chunk_embedding_model(self) -> str | None:
        async with self._session_factory() as session:
            result = await session.execute(select(Chunk.embedding_model).limit(1))
            return result.scalars().first()

    async def replace_chunks(self, chunks) -> None:
        async with self._session_factory() as session:
            await session.execute(Chunk.__table__.delete())
            session.add_all(
                Chunk(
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

    async def chunks(self) -> list[dict]:
        async with self._session_factory() as session:
            result = await session.execute(select(Chunk))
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

    async def document_catalog(self) -> list[dict]:
        async with self._session_factory() as session:
            # 同一个 source 文件取最早出现的 chunk 的标题，作为这篇文档的目录项
            first_chunk_ids = (
                select(Chunk.source, func.min(Chunk.id).label("first_id")).group_by(Chunk.source).subquery()
            )
            result = await session.execute(
                select(Chunk.source, Chunk.heading)
                .join(first_chunk_ids, Chunk.id == first_chunk_ids.c.first_id)
                .order_by(Chunk.source)
            )
            return [{"source": source, "heading": heading} for source, heading in result.all()]
