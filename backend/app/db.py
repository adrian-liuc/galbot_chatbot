import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Database:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        self.init()

    @contextmanager
    def connect(self):
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def init(self):
        with self.connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY, title TEXT NOT NULL,
                    created_at TEXT NOT NULL, updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    conversation_id TEXT NOT NULL, role TEXT NOT NULL,
                    content TEXT NOT NULL, sources TEXT NOT NULL DEFAULT '[]',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(conversation_id) REFERENCES conversations(id)
                );
                CREATE TABLE IF NOT EXISTS chunks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source TEXT NOT NULL, heading TEXT NOT NULL,
                    content TEXT NOT NULL, content_hash TEXT NOT NULL UNIQUE,
                    embedding TEXT NOT NULL
                );
                """
            )

    def create_conversation(self, title: str) -> str:
        cid, timestamp = str(uuid4()), now()
        with self.connect() as conn:
            conn.execute("INSERT INTO conversations VALUES (?, ?, ?, ?)", (cid, title[:50], timestamp, timestamp))
        return cid

    def add_message(
        self,
        cid: str,
        role: str,
        content: str,
        sources: list[str] | None = None,
    ):
        with self.connect() as conn:
            conn.execute(
                "INSERT INTO messages(conversation_id, role, content, sources, created_at) VALUES(?,?,?,?,?)",
                (cid, role, content, json.dumps(sources or [], ensure_ascii=False), now()),
            )
            conn.execute("UPDATE conversations SET updated_at=? WHERE id=?", (now(), cid))

    def list_conversations(self):
        with self.connect() as conn:
            rows = conn.execute("SELECT * FROM conversations ORDER BY updated_at DESC")
            return [dict(row) for row in rows]

    def messages(self, cid: str):
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT id, role, content, created_at
                FROM messages
                WHERE conversation_id = ?
                ORDER BY id
                """,
                (cid,),
            )
            return [dict(row) for row in rows]

    def chunk_count(self) -> int:
        with self.connect() as conn:
            return conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]

    def replace_chunks(self, chunks):
        with self.connect() as conn:
            conn.execute("DELETE FROM chunks")
            conn.executemany(
                "INSERT INTO chunks(source, heading, content, content_hash, embedding) VALUES(?,?,?,?,?)", chunks
            )

    def chunks(self):
        with self.connect() as conn:
            return [dict(row) for row in conn.execute("SELECT * FROM chunks")]

    def document_catalog(self):
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT chunks.source, chunks.heading
                FROM chunks
                JOIN (
                    SELECT source, MIN(id) AS first_id
                    FROM chunks
                    GROUP BY source
                ) first_chunk ON chunks.id = first_chunk.first_id
                ORDER BY chunks.source
                """
            )
            return [dict(row) for row in rows]
