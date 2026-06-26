# Galbot 二次开发智能助手

基于本地中文 Markdown 文档的多产品 RAG 助手（目前 g1、s1）。后端使用 FastAPI、SQLite 与 SSE，前端使用 React、TypeScript 和 Vite。

## 结构

```text
backend/app/
  main.py         HTTP、SSE 接口与提示构造
  rag.py          文档检索与目录生成（按 product 逻辑分库）
  db.py           会话、消息与索引存储（chunks/conversations 都带 product 列）
  chunker.py      Markdown 切片
  dashscope.py    模型服务客户端（DashScope）

frontend/src/
  main.tsx        应用入口
  App.tsx         会话与流式消息状态
  api.ts          API 与 SSE 客户端
  Markdown.tsx    Markdown、代码高亮和文档链接
  styles.css      单一界面主题
```

## 多产品知识库（后端接口）

`KNOWLEDGE_DIR` 指向的目录下，每个子目录是一个产品线（如 `g1`、`s1`），每个产品线下要有 `zh/` 子目录放 Markdown 文档：

```text
chatbot_knowledge_md/
  g1/zh/*.md
  s1/zh/*.md
```

产品名单不写在代码里，启动时自动扫描 `KNOWLEDGE_DIR` 下符合这个结构的子目录（见 `config.py` 的 `discover_products`）。新增产品只需要加目录、放文档，重启服务即可；首次对该产品提问时会自动建索引。检索、系统提示词、会话归属都按 product 隔离，不会跨产品混召回。

`POST /api/chat/stream` 新增 `product` 字段用于选择产品线（可选值见 `GET /api/products`）；不传时退到第一个产品（目前是 `g1`），现有前端不用改就能继续用。前端尚未加产品切换 UI，文档链接仍按原样统一转换为 1.9.0 G1 中文开发文档地址；来源文件保存在后端用于追踪，不发送到界面。

文档里 `![alt](./image/xxx.png)` 这种相对路径引用的图片，原图托管在后端本机（`GET /api/products` 的 `image_base_url`，详见 `API.md`），不依赖公开文档站是否也有这些图。模型在回答里会原样保留检索到的图片 Markdown 语法，路径解析、渲染成 `<img>` 是前端职责。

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
