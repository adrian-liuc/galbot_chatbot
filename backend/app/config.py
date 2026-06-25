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
    # 产品名单不写死：谁出现在 KNOWLEDGE_DIR 下、带 zh/ 子目录，谁就是一个产品线。
    # 新增产品只需要在这个目录下加一个文件夹，不用改代码。
    # 值是产品根目录（不是 zh/ 本身）：zh/ 下放 SDK 文档，根目录下其他子文件夹放说明书一类
    # 单独整理的文档，chunker.load_chunks 会把两者都扫到（见 chunker._doc_source 的取舍）。
    if not root.is_dir():
        return {}
    return {
        entry.name: entry
        for entry in sorted(root.iterdir())
        if entry.is_dir() and (entry / "zh").is_dir()
    }


# 已知产品线的公开文档站地址，作为没设环境变量时的默认值；新产品不在这里配置的话
# 前端就拿不到 docs_base_url，文档链接会退化成不可跳转，而不是瞎猜一个地址。
DEFAULT_DOCS_BASE_URLS = {
    "g1": "https://developer.galbot.com/docs/SDK/1.9.0/g1/zh",
    "s1": "https://developer.galbot.com/docs/SDK/1.9.0/s1/zh",
}

# 说明书（PDF 转的，放在 <product>/ 下自己的子目录里，见 chunker._doc_source）官网
# 是单文档 + 锚点目录，跟 SDK 多页文档站结构不一样，要按"文件夹名"单独映射各自的页面地址；
# 没列在这里的说明书文件夹，章节链接会退化成不可跳转，而不是瞎拼一个地址（同上面的取舍）。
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
    # 敏感词判断、检索改写这两个轻量小任务专用的快模型，跟主回答模型分开配置：
    # 实测 qwen-flash 比 deepseek-v4-flash 在这两个任务上快 7~8 倍（0.4s vs 3.3~3.7s，
    # 缩短 prompt 几乎没用），主回答质量要求更高，不跟着一起换；qwen3.6-flash 名字像快模型，
    # 实测反而是测过的几个里最慢的。
    helper_model = os.getenv("HELPER_MODEL", "qwen-flash")
    embedding_model = os.getenv("EMBEDDING_MODEL", "text-embedding-v4")
    rerank_model = os.getenv("RERANK_MODEL", "qwen3-rerank")
    enable_rerank = env_bool("ENABLE_RERANK", False)
    rag_recall = int(os.getenv("RAG_RECALL", "5"))
    rag_top_n = int(os.getenv("RAG_TOP_N", "5"))
    # 部署到非本地环境（前端换了域名/端口）时通过这个变量覆盖，逗号分隔
    cors_allow_origins = [
        origin.strip()
        for origin in os.getenv("CORS_ALLOW_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
        if origin.strip()
    ]
    log_level = os.getenv("LOG_LEVEL", "INFO")


settings = Settings()
