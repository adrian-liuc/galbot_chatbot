from pathlib import Path
import os

from dotenv import load_dotenv

PROJECT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_DIR / ".env")


def env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.lower() in {"1", "true", "yes", "on"}


class Settings:
    project_dir = PROJECT_DIR
    docs_dir = Path(os.getenv("DOCS_DIR", "/home/galbot/下载/g1/zh"))
    # 数据库连接地址（"数据库口子"）：
    # 默认指向本地 SQLite，免安装即可跑；以后要换成生产用的 PostgreSQL，
    # 只需要把这个值改成 postgresql+asyncpg://user:password@host:5432/dbname
    # （并在 requirements.txt 里加上 asyncpg），db.py 不用改一行代码。
    database_url = os.getenv(
        "DATABASE_URL",
        f"sqlite+aiosqlite:///{PROJECT_DIR / 'data' / 'assistant.db'}",
    )
    dashscope_api_key = os.getenv("DASHSCOPE_API_KEY", "")
    llm_model = os.getenv("LLM_MODEL", "deepseek-v4-flash")
    embedding_model = os.getenv("EMBEDDING_MODEL", "text-embedding-v4")
    rerank_model = os.getenv("RERANK_MODEL", "qwen3-rerank")
    enable_rerank = env_bool("ENABLE_RERANK", False)
    rag_recall = int(os.getenv("RAG_RECALL", "5"))
    rag_top_n = int(os.getenv("RAG_TOP_N", "5"))


settings = Settings()
