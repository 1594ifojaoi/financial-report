"""冒烟测试：检索 + 意图 + 管线（降级模式）快速验证。

用法:  uv run python scripts/smoke_test.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import intent, pipeline, store  # noqa: E402

QUESTIONS = [
    "中兴通讯2024年营业收入是多少",
    "海天味业毛利率是多少",
    "宁德时代近3年营业收入变化趋势",
    "拼多多贵州分部2024年的营收是多少",  # 知识库外 -> 应拒答
    "你觉得中兴通讯明天的股价会涨吗",      # 合规 -> 应拒答
    "一心堂2020年的营业收入是多少",        # 时效 -> 应拒答
]


def main() -> None:
    n = store.ensure_indexed()
    mode = "持久化" if store.is_persistent() else "内存（临时）"
    print(f"向量库就绪: {n} 块（{mode}模式）")
    for q in QUESTIONS:
        print("=" * 30)
        print("Q:", q)
        cls = intent.classify(q)
        print("意图:", cls["intent"], f"({cls['method']}, score={cls['score']})")
        for r in store.query(q, top_k=3):
            print(f"  [{r['score']}] {r['company']} p{r['page']}: {r['text'][:60]}")
        result = pipeline.run_once(q, pipeline.new_session())
        meta = result["meta"]
        gate = meta["gate"]
        print(f"闸门: passed={gate['passed']} blocked_by={gate['blocked_by']}")
        print("回答:", result["answer"][:200].replace("\n", " "))


if __name__ == "__main__":
    main()