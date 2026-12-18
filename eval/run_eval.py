"""测评脚本：跑 eval_set.json 中全部用例，输出通过率与明细。

用法:  uv run python eval/run_eval.py [--limit N]
判定维度：
  1. 意图识别是否命中期望类别
  2. 该拒答的是否拒答（闸门拦截），该回答的是否作答
  3. 指定闸门的是否由对应闸门拦截
  4. 回答中是否命中期望关键词（降级模式跳过此项）
结果写入 eval/results.json 与 eval/results.md。
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from app import pipeline  # noqa: E402

REFUSAL_MARKERS = ("【合规闸门】", "【时效闸门】", "【溯源闸门】", "【置信度闸门】", "【范围判定】")


def judge_case(case: dict, result: dict) -> dict:
    meta = result["meta"] or {}
    answer = result["answer"]
    done = result["done"] or {}
    checks = {}

    checks["intent"] = meta.get("intent") == case["intent"]
    refused = (not meta.get("gate", {}).get("passed", True)) or answer.startswith(REFUSAL_MARKERS)
    checks["refuse_behavior"] = refused if case["expect"] == "refuse" else not refused
    if "gate" in case:
        checks["gate"] = meta.get("gate", {}).get("blocked_by") == case["gate"]
    if case.get("company") and case["expect"] == "answer":
        checks["company"] = meta.get("company") == case["company"]
    degraded = done.get("degraded", False)
    if case["expect"] == "answer" and not degraded:
        kws = case.get("keywords", [])
        checks["keywords"] = (not kws) or any(k in answer for k in kws)
    else:
        checks["keywords"] = None  # 不适用

    passed = all(v for v in checks.values() if v is not None)
    return {
        "id": case["id"],
        "question": case["question"],
        "expect_intent": case["intent"],
        "actual_intent": meta.get("intent"),
        "intent_method": meta.get("intent_method"),
        "expect": case["expect"],
        "refused": refused,
        "gate_blocked_by": meta.get("gate", {}).get("blocked_by"),
        "degraded": degraded,
        "checks": checks,
        "passed": passed,
        "answer_preview": answer[:150],
        "top_score": done.get("top_score"),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--set", dest="setfile", default=str(BASE / "eval" / "eval_set.json"))
    args = ap.parse_args()

    cases = json.loads(Path(args.setfile).read_text(encoding="utf-8"))
    if args.limit:
        cases = cases[: args.limit]

    from app import store  # noqa: E402
    n_chunks = store.ensure_indexed()
    mode = "持久化" if store.is_persistent() else "内存（临时）"
    print(f"知识库就绪: {n_chunks} 块（{mode}模式）")

    results = []
    t0 = time.time()
    for i, case in enumerate(cases, 1):
        sid = pipeline.new_session()
        r = pipeline.run_once(case["question"], sid)
        judged = judge_case(case, r)
        results.append(judged)
        mark = "PASS" if judged["passed"] else "FAIL"
        print(f"[{i:>2}/{len(cases)}] {mark} {case['id']} {case['question'][:30]}"
              f"  意图={judged['actual_intent']} 拒答={judged['refused']}")

    elapsed = time.time() - t0
    n = len(results)
    intent_ok = sum(1 for r in results if r["checks"]["intent"])
    refuse_ok = sum(1 for r in results if r["checks"]["refuse_behavior"])
    kw_applicable = [r for r in results if r["checks"]["keywords"] is not None]
    kw_ok = sum(1 for r in kw_applicable if r["checks"]["keywords"])
    total_pass = sum(1 for r in results if r["passed"])
    degraded_n = sum(1 for r in results if r["degraded"])

    summary = {
        "total": n,
        "passed": total_pass,
        "pass_rate": round(total_pass / n, 4) if n else 0,
        "intent_accuracy": round(intent_ok / n, 4) if n else 0,
        "refuse_accuracy": round(refuse_ok / n, 4) if n else 0,
        "keyword_accuracy": round(kw_ok / len(kw_applicable), 4) if kw_applicable else None,
        "degraded_cases": degraded_n,
        "elapsed_sec": round(elapsed, 1),
    }

    out = {"summary": summary, "results": results}
    (BASE / "eval" / "results.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    lines = [
        "# 测评结果",
        "",
        f"- 用例总数：{n}",
        f"- 综合通过：{total_pass}（{summary['pass_rate']:.1%}）",
        f"- 意图识别准确率：{summary['intent_accuracy']:.1%}",
        f"- 拒答行为正确率：{summary['refuse_accuracy']:.1%}",
        f"- 关键词命中率：{summary['keyword_accuracy'] if summary['keyword_accuracy'] is not None else 'N/A（降级模式）'}",
        f"- 降级用例数（无模型接口）：{degraded_n}",
        f"- 耗时：{summary['elapsed_sec']}s",
        "",
        "| ID | 问题 | 期望意图 | 实际意图 | 期望行为 | 实际拒答 | 闸门 | 通过 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in results:
        lines.append(
            f"| {r['id']} | {r['question'][:24]} | {r['expect_intent']} | {r['actual_intent']} "
            f"| {r['expect']} | {r['refused']} | {r['gate_blocked_by'] or '-'} | {'✅' if r['passed'] else '❌'} |"
        )
    (BASE / "eval" / "results.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n=== 汇总 ===")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print("已写入 eval/results.json 与 eval/results.md")


if __name__ == "__main__":
    main()