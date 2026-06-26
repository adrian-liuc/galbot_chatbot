import asyncio
import json
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import Literal

import jwt
from fastapi import Depends, FastAPI, HTTPException, Security
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from passlib.context import CryptContext
from pydantic import BaseModel, Field

from .config import settings
from .dashscope import DashScopeClient
from .db import Database, User
from .rag import RAGService

logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("app")

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
security = HTTPBearer(auto_error=False)


def build_system_prompt(product: str) -> str:
    name = product.upper()
    return f"""你是 {name} 二次开发智能助手，只能依据提供的 {name} 文档回答。
API 名称、参数、返回值、枚举和行为必须严格符合文档，不得猜测。
信息不足或存在版本差异时，直接说明限制；其他情况直接回答，不重复身份或信息来源。
回答要简洁，不要使用 emoji。
引用文档章节时，必须原样整行复制"可引用文档目录"里对应的 Markdown 链接（文字和网址都不能改写、截取或拼接），
尤其不能把文档级链接和某个章节名自己组合成新地址；目录里没有的章节就不要插链接，直接用文字说明。
检索到的文档片段里，每一张图片（! 开头的 Markdown 图片语法）紧跟在它所说明的那段内容后面；
你的回答只要提到、转述或列出了步骤来自这段内容，就必须把紧跟着的图片原样抄到对应位置之后，禁止只用文字描述、禁止省略、禁止换成文档链接——这是格式要求，不是可选项，逐张检查，不能漏。
使用 GitHub Flavored Markdown。多行代码必须使用带准确语言标记的围栏代码块。
"""


BLOCKED_MARKER = "BLOCKED"
BLOCKED_MESSAGE = "这个问题我不方便回答，换一个跟 SDK 开发相关的问题吧。"


# ── Auth helpers ──────────────────────────────────────────────────────────────

def create_token(user_id: str) -> str:
    payload = {
        "sub": user_id,
        "exp": datetime.now(timezone.utc) + timedelta(days=settings.jwt_expire_days),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Security(security),
) -> User:
    if not credentials:
        raise HTTPException(401, "未登录")
    try:
        payload = jwt.decode(credentials.credentials, settings.jwt_secret, algorithms=["HS256"])
        user_id: str | None = payload.get("sub")
        if not user_id:
            raise HTTPException(401, "无效 token")
    except jwt.ExpiredSignatureError:
        raise HTTPException(401, "登录已过期，请重新登录")
    except jwt.PyJWTError:
        raise HTTPException(401, "无效 token")
    user = await db.get_user_by_id(user_id)
    if not user:
        raise HTTPException(401, "用户不存在")
    return user


# ── Request / Response models ─────────────────────────────────────────────────

class AuthRequest(BaseModel):
    username: str = Field(min_length=2, max_length=40)
    password: str = Field(min_length=6, max_length=100)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=8000)
    conversation_id: str | None = None
    product: str | None = None


class FeedbackRequest(BaseModel):
    vote: Literal["up", "down", "clear"]


# ── Prompt helpers ────────────────────────────────────────────────────────────

def build_user_prompt(question: str, catalog: str, context: str) -> str:
    return f"""可引用文档目录：
{catalog}

检索到的文档片段：
{context}

用户问题：{question}"""


async def rewrite_query(question: str, history: list[dict], product: str) -> str:
    if not history:
        return BLOCKED_MARKER if await _is_sensitive_question(question) else question

    is_blocked, rewritten = await asyncio.gather(
        _is_sensitive_question(question),
        _rewrite_with_history(question, history[-6:], product),
    )
    return BLOCKED_MARKER if is_blocked else rewritten


async def _rewrite_with_history(question: str, history: list[dict], product: str) -> str:
    recent = [{"role": x["role"], "content": x["content"]} for x in history]
    prompt = f"""根据最近对话，把用户问题改写成一句清楚、完整、适合检索 {product.upper()} 文档的问题。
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
                model=settings.helper_model,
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
                model=settings.helper_model,
            )
            return BLOCKED_MARKER in (result or "")
        except Exception:
            if attempt == 1:
                return False


# ── App setup ─────────────────────────────────────────────────────────────────

db = Database(settings.database_url)
client = DashScopeClient(settings.dashscope_api_key, settings.llm_model, settings.embedding_model, settings.rerank_model)
rag = RAGService(
    db,
    client,
    settings.products,
    settings.enable_rerank,
    settings.rag_recall,
    settings.rag_top_n,
    manual_base_urls=settings.manual_base_urls,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    await db.init()
    yield
    await client.aclose()


app = FastAPI(title="Galbot 二次开发智能助手", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allow_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

image_base_urls: dict[str, str] = {}
manual_base_urls: dict[str, dict[str, str]] = {}
for _product, _root in settings.products.items():
    app.mount(f"/api/static/{_product}", StaticFiles(directory=_root))
    image_base_urls[_product] = f"/api/static/{_product}"
    manual_base_urls[_product] = {
        entry.name: settings.manual_base_urls[entry.name]
        for entry in _root.iterdir()
        if entry.is_dir() and entry.name in settings.manual_base_urls
    }


def event(name: str, data: dict) -> str:
    return f"event: {name}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


# ── Auth endpoints ────────────────────────────────────────────────────────────

@app.post("/api/auth/register")
async def register(request: AuthRequest):
    password_hash = pwd_context.hash(request.password)
    user = await db.create_user(request.username, password_hash)
    if not user:
        raise HTTPException(400, "用户名已存在")
    token = create_token(user.id)
    return {"token": token, "username": user.username}


@app.post("/api/auth/login")
async def login(request: AuthRequest):
    user = await db.get_user_by_username(request.username)
    if not user or not pwd_context.verify(request.password, user.password_hash):
        raise HTTPException(401, "用户名或密码错误")
    token = create_token(user.id)
    return {"token": token, "username": user.username}


@app.get("/api/auth/me")
async def me(user: User = Depends(get_current_user)):
    return {"username": user.username}


# ── Product / health endpoints ────────────────────────────────────────────────

@app.get("/api/products")
async def products():
    return [
        {
            "id": product,
            "label": product.upper(),
            "docs_base_url": settings.docs_base_urls[product],
            "image_base_url": image_base_urls.get(product),
            "manual_base_urls": manual_base_urls.get(product, {}),
        }
        for product in settings.products
    ]


@app.get("/api/health")
async def health():
    products_status = {}
    for product in settings.products:
        products_status[product] = {"chunk_count": await db.chunk_count(product)}
    return {
        "status": "ok",
        "dashscope_api_key_configured": bool(settings.dashscope_api_key),
        "products": products_status,
    }


# ── Conversation / message endpoints ──────────────────────────────────────────

@app.get("/api/conversations")
async def conversations(user: User = Depends(get_current_user)):
    return await db.list_conversations(user.id)


@app.get("/api/conversations/{conversation_id}/messages")
async def messages(conversation_id: str, user: User = Depends(get_current_user)):
    msgs = await db.messages(conversation_id)
    assistant_ids = [m["id"] for m in msgs if m.get("id") and m["role"] == "assistant"]
    if assistant_ids:
        feedbacks = await db.message_feedbacks(assistant_ids, user.id)
        for m in msgs:
            if m.get("id") and m["role"] == "assistant":
                fb = feedbacks.get(m["id"])
                if fb is not None:
                    m["feedback"] = fb
    return msgs


# ── Feedback endpoint ─────────────────────────────────────────────────────────

@app.post("/api/messages/{message_id}/feedback")
async def feedback(
    message_id: int,
    request: FeedbackRequest,
    user: User = Depends(get_current_user),
):
    if request.vote == "clear":
        await db.delete_feedback(message_id, user.id)
    else:
        vote = 1 if request.vote == "up" else -1
        await db.upsert_feedback(message_id, user.id, vote)
    return {"ok": True}


# ── Chat stream endpoint ──────────────────────────────────────────────────────

@app.post("/api/chat/stream")
async def chat_stream(request: ChatRequest, user: User = Depends(get_current_user)):
    if not settings.dashscope_api_key:
        raise HTTPException(500, "未配置 DASHSCOPE_API_KEY")

    if request.conversation_id:
        cid = request.conversation_id
        product = await db.conversation_product(cid)
        if product is None:
            raise HTTPException(404, "会话不存在")
    else:
        product = request.product or next(iter(settings.products), None)
        if product not in settings.products:
            raise HTTPException(400, "缺少有效的 product，可选值见 /api/products")
        cid = await db.create_conversation(request.message, product, user.id)

    history = await db.messages(cid)
    await db.add_message(cid, "user", request.message)

    async def generate():
        answer = ""
        sources: list[str] = []
        try:
            yield event("meta", {"conversation_id": cid})
            yield event("status", {"content": "正在理解问题..."})
            search_query = await rewrite_query(request.message, history, product)

            if search_query == BLOCKED_MARKER:
                answer = BLOCKED_MESSAGE
                yield event("delta", {"content": answer})
                msg_id = await db.add_message(cid, "assistant", answer, sources)
                yield event("done", {"message_id": msg_id})
                return

            yield event("status", {"content": "正在查找文档..."})
            chunks = await rag.retrieve(product, search_query)
            sources = list(dict.fromkeys(c["source"] for c in chunks))
            yield event("status", {"content": "正在整理答案..."})
            prompt = build_user_prompt(
                request.message,
                await rag.document_catalog(product),
                rag.context(chunks),
            )
            chat_history = [{"role": x["role"], "content": x["content"]} for x in history[-8:]]
            messages_list = [
                {"role": "system", "content": build_system_prompt(product)},
                *chat_history,
                {"role": "user", "content": prompt},
            ]
            async for token in client.chat(messages_list):
                answer += token
                yield event("delta", {"content": token})
            msg_id = await db.add_message(cid, "assistant", answer, sources)
            yield event("done", {"message_id": msg_id})
        except asyncio.CancelledError:
            if answer:
                await db.add_message(cid, "assistant", answer, sources)
            raise
        except Exception as exc:
            logger.exception("chat_stream failed conversation_id=%s product=%s", cid, product)
            if answer:
                await db.add_message(cid, "assistant", answer, sources)
            yield event("error", {"message": f"请求失败：{type(exc).__name__}"})

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
