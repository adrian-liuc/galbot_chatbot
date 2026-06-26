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


def discover_products(root: Path) -> dict[str, Path]:
    if not root.is_dir():
        return {}
    return {
        entry.name: entry
        for entry in sorted(root.iterdir())
        if entry.is_dir() and (entry / "zh").is_dir()
    }


DEFAULT_DOCS_BASE_URLS = {
    "g1": "https://developer.galbot.com/docs/SDK/1.9.0/g1/zh",
    "s1": "https://developer.galbot.com/docs/SDK/1.9.0/s1/zh",
}

DEFAULT_MANUAL_BASE_URLS = {
    "G1-遥操主从臂 - TM01说明书  - V1.0 -1226 (1)": "https://developer.galbot.com/docs/tm01/1.4.0/zh/tm01",
    "Galbot G1 _  快速使用手册  _ V2.0_ 充电桩选配  _ 051216": "https://developer.galbot.com/docs/g1/2.2.4/zh/g1",
    "Galbot S1_重载机器人_快速使用手册— v1.0-5": "https://developer.galbot.com/docs/s1/2.0.0/zh/s1",
}


class Settings:
    project_dir = PROJECT_DIR
    knowledge_dir = Path(os.getenv("KNOWLEDGE_DIR", "/home/galbot/下载/chatbot_knowledge_md"))
    products = discover_products(knowledge_dir)
    docs_base_urls = {
        product: os.getenv(f"DOCS_BASE_URL_{product.upper()}", DEFAULT_DOCS_BASE_URLS.get(product, ""))
        for product in products
    }
    manual_base_urls = DEFAULT_MANUAL_BASE_URLS
    database_url = os.getenv(
        "DATABASE_URL",
        f"sqlite+aiosqlite:///{PROJECT_DIR / 'data' / 'assistant.db'}",
    )
    dashscope_api_key = os.getenv("DASHSCOPE_API_KEY", "")
    llm_model = os.getenv("LLM_MODEL", "deepseek-v4-flash")
    helper_model = os.getenv("HELPER_MODEL", "qwen-flash")
    embedding_model = os.getenv("EMBEDDING_MODEL", "text-embedding-v4")
    rerank_model = os.getenv("RERANK_MODEL", "qwen3-rerank")
    enable_rerank = env_bool("ENABLE_RERANK", False)
    rag_recall = int(os.getenv("RAG_RECALL", "5"))
    rag_top_n = int(os.getenv("RAG_TOP_N", "5"))
    cors_allow_origins = [
        origin.strip()
        for origin in os.getenv("CORS_ALLOW_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
        if origin.strip()
    ]
    log_level = os.getenv("LOG_LEVEL", "INFO")
    jwt_secret = os.getenv("JWT_SECRET", "please-change-this-secret-key-before-production")
    jwt_expire_days = int(os.getenv("JWT_EXPIRE_DAYS", "30"))


settings = Settings()
