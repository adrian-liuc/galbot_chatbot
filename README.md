# G1 二次开发智能助手

基于本地 G1 中文 Markdown 文档的 RAG 助手。后端使用 FastAPI、SQLite 与 SSE，前端使用 React、TypeScript 和 Vite。

## 结构

```text
backend/app/
  main.py         HTTP、SSE 接口与提示构造
  rag.py          文档检索与目录生成
  db.py           会话、消息与索引存储
  dashscope.py    模型服务客户端（DashScope）

frontend/src/
  main.tsx        应用入口
  App.tsx         会话与流式消息状态
  api.ts          API 与 SSE 客户端
  Markdown.tsx    Markdown、代码高亮和文档链接
  styles.css      单一界面主题
```

文档链接由模型输出相对 `.md` 路径，前端统一转换为 1.9.0 G1 中文开发文档地址。来源文件保存在后端用于追踪，不发送到界面。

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
