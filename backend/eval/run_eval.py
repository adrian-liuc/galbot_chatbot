"""检索质量评测：用真实数据库 + 真实 DashScope API 跑一遍常问问题，检查该召回的文档是否召回了。
跟 tests/ 下的单测分开放——这里要联网、要花真实 API 调用，不进常规 pytest 流程。

用法：cd backend && PYTHONPATH=.deps python3 eval/run_eval.py [questions.json]
"""
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import settings  # noqa: E402
from app.dashscope import DashScopeClient  # noqa: E402
from app.db import Database  # noqa: E402
from app.rag import RAGService  # noqa: E402

DEFAULT_CASES = Path(__file__).parent / "g1_questions.json"


async def main(cases_path: Path) -> None:
    cases = json.loads(cases_path.read_text(encoding="utf-8"))
    db = Database(settings.database_url)
    await db.init()
    client = DashScopeClient(
        settings.dashscope_api_key, settings.llm_model, settings.embedding_model, settings.rerank_model
    )
    rag = RAGService(db, client, settings.products, settings.enable_rerank, settings.rag_recall, settings.rag_top_n)

    hits, total = 0, 0
    for case in cases:
        result = await rag.retrieve(case["product"], case["query"])
        sources = [c["source"] for c in result]
        expected = case.get("expected_sources")

        if expected is None:
            print(f"⚠️  [无标准答案，人工检查] {case['query']}")
            for c in result:
                print(f"      {c['score']:.3f}  {c['source']} | {c['heading'][:40]}")
            continue

        total += 1
        hit_source = next((s for s in sources if s in expected), None)
        if hit_source:
            hits += 1
            print(f"✅ [第{sources.index(hit_source) + 1}/{len(sources)}名] {case['query']}")
        else:
            print(f"❌ [未命中] {case['query']}  期望: {expected}  实际: {sources}")

    await client.aclose()
    if total:
        print(f"\nRecall@top_n: {hits}/{total} = {hits / total:.0%}")


if __name__ == "__main__":
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_CASES
    asyncio.run(main(path))
