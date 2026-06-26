# Galbot 二次开发智能助手

基于本地中文 Markdown 文档的多产品 RAG 助手（目前 g1、s1）。后端使用 FastAPI、SQLite 与 SSE，前端使用 React、TypeScript 和 Vite。

## 结构

```text
backend/app/
  main.py               HTTP、SSE 接口与提示构造
  rag.py                文档检索与目录生成（按 product 逻辑分库）
  db.py                 会话、消息与索引存储（chunks/conversations 都带 product 列）
  chunker.py            Markdown 切片
  dashscope.py          模型服务客户端（DashScope 兼容模式）
  sensitive_words.txt   本地敏感词库（2310 词，政治+色情+暴恐）

frontend/src/
  main.tsx              应用入口
  App.tsx               会话与流式消息状态
  Login.tsx             登录/注册页
  api.ts                API 与 SSE 客户端
  Markdown.tsx          Markdown、代码高亮和文档链接
  styles.css            单一界面主题
```

## 多产品知识库

`KNOWLEDGE_DIR` 指向的目录下，每个子目录是一个产品线（如 `g1`、`s1`），每个产品线下要有 `zh/` 子目录放 Markdown 文档：

```text
chatbot_knowledge_md/
  g1/zh/*.md
  s1/zh/*.md
```

产品名单不写在代码里，启动时自动扫描 `KNOWLEDGE_DIR` 下符合这个结构的子目录（见 `config.py` 的 `discover_products`）。新增产品只需加目录、放文档，重启服务即可；首次对该产品提问时自动建索引。检索、系统提示词、会话归属都按 product 隔离，不会跨产品混召回。

`POST /api/chat/stream` 的 `product` 字段用于选择产品线（可选值见 `GET /api/products`）；不传时退到第一个产品。

文档里 `![alt](./image/xxx.png)` 相对路径图片，原图托管在后端（`GET /api/products` 的 `image_base_url`），模型在回答里会原样保留图片 Markdown 语法，路径解析、渲染成 `<img>` 是前端职责。

## 模型配置

| 用途 | 默认模型 | 说明 |
|------|----------|------|
| 主回答 | `deepseek-v4-flash` | 流式输出，DashScope TTFT ~920ms |
| 检索改写 | `qwen-flash` | 有历史时把跟进问题改写成完整检索句，DashScope TTFT ~375ms |
| 向量嵌入 | `text-embedding-v4` | 建索引 + 检索时用 |
| 重排序 | `qwen3-rerank` | 默认关闭，`ENABLE_RERANK=true` 启用 |

敏感词检测不走模型，用本地词库（`sensitive_words.txt`）做字符串匹配，延迟 <1ms。

## 配置（.env）

```bash
cp .env.example .env
# 填写 DASHSCOPE_API_KEY 和 KNOWLEDGE_DIR，其余均有默认值
```

主要变量：

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `DASHSCOPE_API_KEY` | — | 必填 |
| `KNOWLEDGE_DIR` | — | 必填，知识库根目录 |
| `LLM_MODEL` | `deepseek-v4-flash` | 主模型 |
| `HELPER_MODEL` | `qwen-flash` | 检索改写用轻量模型 |
| `EMBEDDING_MODEL` | `text-embedding-v4` | 向量嵌入 |
| `RERANK_MODEL` | `qwen3-rerank` | 重排序（需 `ENABLE_RERANK=true`）|
| `ENABLE_RERANK` | `false` | 开启重排序 |
| `RAG_RECALL` | `10` | 向量召回数 |
| `RAG_TOP_N` | `5` | 最终送入模型的片段数 |
| `DATABASE_URL` | SQLite | 换 PostgreSQL 改 URL 即可，代码不用改 |
| `CORS_ALLOW_ORIGINS` | localhost:5173 | 部署时填前端域名 |

## 启动

```bash
cd backend
python3 -m pip install --target .deps -r requirements.txt
PYTHONPATH=.deps python3 -m uvicorn app.main:app --reload --port 8000
```

```bash
cd frontend
npm install
npm run dev
```

访问 `http://localhost:5173`。首次提问会创建文档向量索引，耗时取决于知识库规模和 API 响应速度。

## 测试

```bash
cd backend && PYTHONPATH=.deps python3 -m pytest
cd frontend && npm run build
```
