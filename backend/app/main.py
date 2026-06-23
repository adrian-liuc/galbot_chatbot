import asyncio
import json

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from .config import settings
from .db import Database
from .rag import RAGService
from .siliconflow import SiliconFlowClient

SYSTEM_PROMPT = """你是 G1 二次开发智能助手，只能依据提供的 G1 文档回答。
API 名称、参数、返回值、枚举和行为必须严格符合文档，不得猜测。
信息不足或存在版本差异时，直接说明限制；其他情况直接回答，不重复身份或信息来源。
引用文档章节时，使用“可引用文档目录”中的 Markdown 链接，不得编造链接。
使用 GitHub Flavored Markdown。多行代码必须使用带准确语言标记的围栏代码块。
"""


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
    if not history:
        return question

    recent = [{"role": x["role"], "content": x["content"]} for x in history[-6:]]
    prompt = f"""根据最近对话，把用户问题改写成一句清楚、完整、适合检索 G1 文档的问题。
只输出改写后的问题，不要解释。
如果原问题已经清楚，原样输出。

用户问题：{question}"""
    try:
        rewritten = await client.complete(
            [
                {"role": "system", "content": "你只负责改写检索问题，不回答问题。"},
                *recent,
                {"role": "user", "content": prompt},
            ],
            model=settings.rewrite_model,
        )
    except Exception:
        return question

    return rewritten or question


app = FastAPI(title="G1 二次开发智能助手", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)
db = Database(settings.database_path)
client = SiliconFlowClient(
    settings.base_url,
    settings.api_key,
    settings.llm_model,
    settings.embedding_model,
    settings.rerank_model,
)
rag = RAGService(
    db,
    client,
    settings.docs_dir,
    settings.enable_rerank,
    settings.rag_recall,
    settings.rag_top_n,
)


def event(name: str, data: dict) -> str:
    return f"event: {name}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@app.get("/api/health")
async def health():
    return {
        "status": "ok",
        "documents": len(list(settings.docs_dir.rglob("*.md"))),
        "indexed_chunks": db.chunk_count(),
    }


@app.get("/api/conversations")
async def conversations():
    return db.list_conversations()


@app.get("/api/conversations/{conversation_id}/messages")
async def messages(conversation_id: str):
    return db.messages(conversation_id)


@app.post("/api/chat/stream")
async def chat_stream(request: ChatRequest):
    if not settings.api_key:
        raise HTTPException(500, "未配置 SILICONFLOW_API_KEY")
    cid = request.conversation_id or db.create_conversation(request.message)
    history = db.messages(cid)
    db.add_message(cid, "user", request.message)

    async def generate():
        answer = ""
        try:
            yield event("meta", {"conversation_id": cid})
            yield event("status", {"content": "正在理解问题..."})
            search_query = await rewrite_query(request.message, history)
            yield event("status", {"content": "正在查找文档..."})
            chunks = await rag.retrieve(search_query)
            sources = list(dict.fromkeys(c["source"] for c in chunks))
            yield event("status", {"content": "正在整理答案..."})
            prompt = build_user_prompt(
                request.message,
                rag.document_catalog(),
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
            db.add_message(cid, "assistant", answer, sources)
            yield event("done", {})
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            yield event("error", {"message": f"请求失败：{type(exc).__name__}"})

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
