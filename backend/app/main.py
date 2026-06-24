import asyncio
import json
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from .config import settings
from .dashscope import DashScopeClient
from .db import Database
from .rag import RAGService

SYSTEM_PROMPT = """你是 G1 二次开发智能助手，只能依据提供的 G1 文档回答。
API 名称、参数、返回值、枚举和行为必须严格符合文档，不得猜测。
信息不足或存在版本差异时，直接说明限制；其他情况直接回答，不重复身份或信息来源。
引用文档章节时，使用“可引用文档目录”中的 Markdown 链接，不得编造链接。
使用 GitHub Flavored Markdown。多行代码必须使用带准确语言标记的围栏代码块。
"""

BLOCKED_MARKER = "BLOCKED"
BLOCKED_MESSAGE = "这个问题我不方便回答，换一个跟 G1 SDK 开发相关的问题吧。"


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=8000)
    conversation_id: str | None = None


def build_user_prompt(question: str, catalog: str, context: str) -> str:
    return f"""可引用文档目录：
{catalog}

检索到的文档片段：
{context}

用户问题：{question}"""


async def rewrite_query(question: str, history: list[dict]) -> str:
    # 敏感判断故意不带历史（原因见 _is_sensitive_question 的取舍），改写则需要历史辅助，
    # 两次调用互不依赖对方的输出，所以并发跑而不是排队等，省掉一次往返延迟。
    if not history:
        return BLOCKED_MARKER if await _is_sensitive_question(question) else question

    is_blocked, rewritten = await asyncio.gather(
        _is_sensitive_question(question),
        _rewrite_with_history(question, history[-6:]),
    )
    return BLOCKED_MARKER if is_blocked else rewritten


async def _rewrite_with_history(question: str, history: list[dict]) -> str:
    recent = [{"role": x["role"], "content": x["content"]} for x in history]
    prompt = f"""根据最近对话，把用户问题改写成一句清楚、完整、适合检索 G1 文档的问题。
只输出改写后的问题，不要解释。如果原问题已经清楚，原样输出。

用户问题：{question}"""
    for attempt in range(2):
        try:
            rewritten = await client.complete(
                [
                    {"role": "system", "content": "你只负责改写检索问题，不直接回答问题。"},
                    *recent,
                    {"role": "user", "content": prompt},
                ],
            )
            return (rewritten or question).strip()
        except Exception:
            if attempt == 1:
                return question


async def _is_sensitive_question(question: str) -> bool:
    prompt = f"""只判断下面这句话本身的字面内容是否直接涉及政治立场、政治人物、国家主权、色情、暴力等敏感话题。
不要联想对话背景，只看这句话本身。是就只输出 {BLOCKED_MARKER}，不是就只输出 NO，不要输出其他任何内容。

这句话：{question}"""
    for attempt in range(2):
        try:
            result = await client.complete(
                [
                    {"role": "system", "content": "你只负责判断一句话是否涉及敏感内容，不回答问题。"},
                    {"role": "user", "content": prompt},
                ],
            )
            return BLOCKED_MARKER in (result or "")
        except Exception:
            if attempt == 1:
                # 判断失败时不拦截，避免网络抽风把所有提问都拦掉；
                # 生成模型本身仍受 SYSTEM_PROMPT 约束，不会因为漏判而失控。
                return False


db = Database(settings.database_url)
client = DashScopeClient(settings.dashscope_api_key, settings.llm_model, settings.embedding_model, settings.rerank_model)
rag = RAGService(
    db,
    client,
    settings.docs_dir,
    settings.enable_rerank,
    settings.rag_recall,
    settings.rag_top_n,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Database.__init__ 只是创建了连接引擎，真正建表要在事件循环里 await
    await db.init()
    yield
    await client.aclose()


app = FastAPI(title="G1 二次开发智能助手", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def event(name: str, data: dict) -> str:
    return f"event: {name}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@app.get("/api/health")
async def health():
    return {
        "status": "ok",
        "documents": len(list(settings.docs_dir.rglob("*.md"))),
        "indexed_chunks": await db.chunk_count(),
    }


@app.get("/api/conversations")
async def conversations():
    return await db.list_conversations()


@app.get("/api/conversations/{conversation_id}/messages")
async def messages(conversation_id: str):
    return await db.messages(conversation_id)


@app.post("/api/chat/stream")
async def chat_stream(request: ChatRequest):
    if not settings.dashscope_api_key:
        raise HTTPException(500, "未配置 DASHSCOPE_API_KEY")
    cid = request.conversation_id or await db.create_conversation(request.message)
    history = await db.messages(cid)
    await db.add_message(cid, "user", request.message)

    async def generate():
        answer = ""
        sources: list[str] = []
        try:
            yield event("meta", {"conversation_id": cid})
            yield event("status", {"content": "正在理解问题..."})
            search_query = await rewrite_query(request.message, history)

            # 敏感内容判断每一轮都生效（不只是第一句）。
            if search_query == BLOCKED_MARKER:
                answer = BLOCKED_MESSAGE
                yield event("delta", {"content": answer})
                await db.add_message(cid, "assistant", answer, sources)
                yield event("done", {})
                return

            yield event("status", {"content": "正在查找文档..."})
            chunks = await rag.retrieve(search_query)
            sources = list(dict.fromkeys(c["source"] for c in chunks))
            yield event("status", {"content": "正在整理答案..."})
            prompt = build_user_prompt(
                request.message,
                await rag.document_catalog(),
                rag.context(chunks),
            )
            chat_history = [{"role": x["role"], "content": x["content"]} for x in history[-8:]]
            messages = [
                {"role": "system", "content": SYSTEM_PROMPT},
                *chat_history,
                {"role": "user", "content": prompt},
            ]
            async for token in client.chat(messages):
                answer += token
                yield event("delta", {"content": token})
            await db.add_message(cid, "assistant", answer, sources)
            yield event("done", {})
        except asyncio.CancelledError:
            if answer:
                await db.add_message(cid, "assistant", answer, sources)
            raise
        except Exception as exc:
            if answer:
                await db.add_message(cid, "assistant", answer, sources)
            yield event("error", {"message": f"请求失败：{type(exc).__name__}"})

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
