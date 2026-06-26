import asyncio
import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from datetime import datetime, timedelta, timezone
from typing import Literal

import bcrypt
import jwt
from fastapi import Depends, FastAPI, HTTPException, Security
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .config import settings
from .dashscope import DashScopeClient
from .db import Database, User
from .prompts import BLOCKED_MESSAGE, HELPER_SYSTEM, rewrite_user, system_prompt, user_prompt
from .rag import RAGService

logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("app")

security = HTTPBearer(auto_error=False)



def _load_sensitive_words() -> frozenset[str]:
    path = Path(__file__).parent / "sensitive_words.txt"
    return frozenset(w for w in path.read_text(encoding="utf-8").splitlines() if w.strip())


_SENSITIVE_WORDS = _load_sensitive_words()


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
    password: str = Field(min_length=6, max_length=72)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=8000)
    conversation_id: str | None = None
    product: str | None = None


class FeedbackRequest(BaseModel):
    vote: Literal["up", "down", "clear"]


# ── Prompt helpers ────────────────────────────────────────────────────────────

def _is_sensitive_keyword(question: str) -> bool:
    return any(word in question for word in _SENSITIVE_WORDS)


async def _rewrite_with_history(question: str, history: list[dict], product: str) -> str:
    messages = [{"role": x["role"], "content": x["content"]} for x in history]
    for attempt in range(2):
        try:
            rewritten = await client.complete(
                [
                    {"role": "system", "content": HELPER_SYSTEM},
                    *messages,
                    {"role": "user", "content": rewrite_user(question, product)},
                ],
                model=settings.helper_model,
            )
            return (rewritten or question).strip()
        except Exception:
            if attempt == 1:
                return question
    return question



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
    docs_base_urls=settings.docs_base_urls,
    manual_base_urls=settings.manual_base_urls,
)


async def _warmup(product: str):
    try:
        await rag.ensure_index(product)
        await rag._vectors(product)
        logger.info("cache warmed product=%s", product)
    except Exception:
        logger.exception("warmup failed product=%s", product)


@asynccontextmanager
async def lifespan(_: FastAPI):
    await db.init()
    await asyncio.gather(*[_warmup(p) for p in settings.products])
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
product_manuals: dict[str, dict[str, str]] = {}
for _product, _root in settings.products.items():
    app.mount(f"/api/static/{_product}", StaticFiles(directory=_root))
    image_base_urls[_product] = f"/api/static/{_product}"
    product_manuals[_product] = {
        entry.name: settings.manual_base_urls[entry.name]
        for entry in _root.iterdir()
        if entry.is_dir() and entry.name in settings.manual_base_urls
    }


def event(name: str, data: dict) -> str:
    return f"event: {name}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


# ── Auth endpoints ────────────────────────────────────────────────────────────

@app.post("/api/auth/register")
async def register(request: AuthRequest):
    password_hash = await asyncio.to_thread(bcrypt.hashpw, request.password.encode(), bcrypt.gensalt())
    user = await db.create_user(request.username, password_hash.decode())
    if not user:
        raise HTTPException(400, "用户名已存在")
    token = create_token(user.id)
    return {"token": token, "username": user.username}


@app.post("/api/auth/login")
async def login(request: AuthRequest):
    user = await db.get_user_by_username(request.username)
    if not user or not await asyncio.to_thread(bcrypt.checkpw, request.password.encode(), user.password_hash.encode()):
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
            "manual_base_urls": product_manuals.get(product, {}),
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
        msg_saved = False
        try:
            yield event("meta", {"conversation_id": cid})

            if _is_sensitive_keyword(request.message):
                answer = BLOCKED_MESSAGE
                yield event("delta", {"content": answer})
                msg_id = await db.add_message(cid, "assistant", answer, sources)
                msg_saved = True
                yield event("done", {"message_id": msg_id})
                return

            if history:
                yield event("status", {"content": "正在理解问题..."})
                search_query = await _rewrite_with_history(request.message, history[-6:], product)
            else:
                search_query = request.message

            yield event("status", {"content": "正在查找文档..."})
            chunks, catalog = await asyncio.gather(
                rag.retrieve(product, search_query),
                rag.document_catalog(product),
            )
            sources = list(dict.fromkeys(c["source"] for c in chunks))
            yield event("status", {"content": "正在整理答案..."})
            prompt = user_prompt(request.message, catalog, rag.context(chunks))
            chat_history = [{"role": x["role"], "content": x["content"]} for x in history[-8:]]
            messages_list = [
                {"role": "system", "content": system_prompt(product)},
                *chat_history,
                {"role": "user", "content": prompt},
            ]
            async for token in client.chat(messages_list):
                answer += token
                yield event("delta", {"content": token})
            msg_id = await db.add_message(cid, "assistant", answer, sources)
            msg_saved = True
            yield event("done", {"message_id": msg_id})
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.exception("chat_stream failed conversation_id=%s product=%s", cid, product)
            yield event("error", {"message": f"请求失败：{type(exc).__name__}"})
        finally:
            if not msg_saved and answer:
                await db.add_message(cid, "assistant", answer, sources)

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


_frontend_dist = Path(__file__).parent.parent.parent / "frontend" / "dist"
if _frontend_dist.exists():
    app.mount("/", StaticFiles(directory=_frontend_dist, html=True), name="frontend")
