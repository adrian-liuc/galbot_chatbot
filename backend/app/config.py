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
    database_path = Path(os.getenv("DATABASE_PATH", PROJECT_DIR / "data" / "assistant.db"))
    base_url = os.getenv("SILICONFLOW_BASE_URL", "https://api.siliconflow.cn/v1").rstrip("/")
    api_key = os.getenv("SILICONFLOW_API_KEY", "")
    llm_model = os.getenv("LLM_MODEL", "deepseek-ai/DeepSeek-V4-Flash")
    rewrite_model = os.getenv("REWRITE_MODEL", "THUDM/GLM-4-9B-0414")
    embedding_model = os.getenv("EMBEDDING_MODEL", "Qwen/Qwen3-Embedding-4B")
    rerank_model = os.getenv("RERANK_MODEL", "Qwen/Qwen3-Reranker-4B")
    enable_rerank = env_bool("ENABLE_RERANK", False)
    rag_recall = int(os.getenv("RAG_RECALL", "5"))
    rag_top_n = int(os.getenv("RAG_TOP_N", "5"))


settings = Settings()
