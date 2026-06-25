import json
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import ForeignKey, Integer, String, Text, func, select, text
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.pool import NullPool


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
    product: Mapped[str] = mapped_column(String, nullable=False, default="", index=True)
    source: Mapped[str] = mapped_column(String, nullable=False)
    heading: Mapped[str] = mapped_column(String, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    embedding: Mapped[str] = mapped_column(Text, nullable=False)
    embedding_model: Mapped[str] = mapped_column(String, nullable=False, default="")


class Database:
    def __init__(self, database_url: str):
        pool_kwargs = {"poolclass": NullPool} if database_url.startswith("sqlite") else {}
        self.engine: AsyncEngine = create_async_engine(database_url, echo=False, **pool_kwargs)
        self._session_factory = async_sessionmaker(self.engine, expire_on_commit=False)

    async def init(self) -> None:
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
            await self._migrate_product_column(conn)
            await self._migrate_product_index(conn)

    async def _migrate_product_column(self, conn) -> None:
        if conn.engine.dialect.name != "sqlite":
            return
        for table, default in (("conversations", "g1"), ("chunks", "")):
            result = await conn.execute(text(f"PRAGMA table_info({table})"))
            columns = {row[1] for row in result.fetchall()}
            if "product" in columns:
                continue
            await conn.execute(text(f"ALTER TABLE {table} ADD COLUMN product TEXT NOT NULL DEFAULT '{default}'"))
            if table == "chunks":
                await conn.execute(text("DELETE FROM chunks"))

    async def _migrate_product_index(self, conn) -> None:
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
            chapters = await session.execute(
                select(Chunk.source, Chunk.heading)
                .where(Chunk.product == product, Chunk.source.contains("/"))
                .order_by(Chunk.source, Chunk.id)
            )
            return {
                "documents": [{"source": source, "heading": heading} for source, heading in documents.all()],
                "chapters": [{"source": source, "heading": heading} for source, heading in chapters.all()],
            }
