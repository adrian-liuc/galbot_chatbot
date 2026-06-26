# Galbot 二次开发智能助手

基于本地中文 Markdown 文档的多产品 RAG 助手（目前 g1、s1）。后端使用 FastAPI、PostgreSQL 与 SSE，前端使用 React、TypeScript 和 Vite。

## 结构

```text
backend/app/
  main.py               HTTP、SSE 接口与提示构造
  rag.py                文档检索与目录生成（按 product 逻辑分库）
  db.py                 会话、消息与索引存储
  chunker.py            Markdown 切片
  dashscope.py          模型服务客户端（DashScope 兼容模式）
  sensitive_words.txt   本地敏感词库

frontend/src/
  main.tsx              应用入口
  App.tsx               会话与流式消息状态
  Login.tsx             登录/注册页
  api.ts                API 与 SSE 客户端
  Markdown.tsx          Markdown、代码高亮和文档链接
  styles.css            单一界面主题
```

## 知识库

`KNOWLEDGE_DIR`（默认 `chatbot_knowledge_md/`）下每个子目录是一个产品线，需包含 `zh/` 子目录：

```text
chatbot_knowledge_md/
  g1/zh/*.md
  s1/zh/*.md
```

启动时自动扫描，新增产品只需加目录放文档后重启，首次提问时自动建索引。

## 配置（.env）

```bash
cp .env.example .env
```

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `DASHSCOPE_API_KEY` | — | 必填 |
| `DATABASE_URL` | `postgresql+asyncpg://postgres:postgres@localhost:5432/chatbot` | PostgreSQL 连接串 |
| `KNOWLEDGE_DIR` | `chatbot_knowledge_md/` | 知识库根目录 |
| `LLM_MODEL` | `deepseek-v4-flash` | 主模型 |
| `HELPER_MODEL` | `qwen-flash` | 检索改写用轻量模型 |
| `EMBEDDING_MODEL` | `text-embedding-v4` | 向量嵌入 |
| `RERANK_MODEL` | `qwen3-rerank` | 重排序（需 `ENABLE_RERANK=true`）|
| `ENABLE_RERANK` | `false` | 开启重排序 |
| `RAG_RECALL` | `10` | 向量召回数 |
| `RAG_TOP_N` | `5` | 最终送入模型的片段数 |
| `CORS_ALLOW_ORIGINS` | `http://localhost:8998` | 部署时填前端域名 |

## 启动

**后端（端口 8999）：**

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8999
```

**前端开发模式（端口 8998，代理 /api → 8999）：**

```bash
cd frontend
npm install
npm run dev
```

访问 `http://localhost:8998`。

**生产模式（后端托管前端）：**

```bash
cd frontend && npm run build
cd ../backend && uvicorn app.main:app --host 0.0.0.0 --port 8999
```

访问 `http://localhost:8999`。

## 测试

```bash
cd backend && python -m pytest
cd frontend && npm run build
```
