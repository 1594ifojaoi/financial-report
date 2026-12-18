"""换档对比实验：建库一次，进程内切换维度档位，跑同一测评集。

温度档位需要 LLM 接口（本脚本在降级模式下跑，跳过温度档）。
用法: uv run python -X utf8 scripts/gear_compare.py
结果追加写入 docs/换档对比表.md 的「实测」部分（打印到 stdout，人工粘贴）。
"""
from __future__ import annotations

import json
import pathlib
import sys
import time

BASE = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))

from app import config, pipeline, store  # noqa: E402

CASES = json.loads((BASE / "eval" / "eval_set.json").read_text(encoding="utf-8"))

# 档位定义：(名称, 维度, 取值, 覆盖的 config 属性)
GEARS = [
    ("基准", "召回块数", "8", {"RECALL_TOP_K": 8, "CONFIDENCE_THRESHOLD": 0.35,
                             "COMPANY_UNKNOWN_THRESHOLD": 0.64, "GATES_ENABLED": True}),
    ("换档2", "召回块数", "4", {"RECALL_TOP_K": 4}),
    ("换档3", "召回块数", "12", {"RECALL_TOP_K": 12}),
    ("换档4", "置信度阈值", "0.25", {"CONFIDENCE_THRESHOLD": 0.25,
                                    "COMPANY_UNKNOWN_THRESHOLD": 0.25}),
    ("换档5", "置信度阈值", "0.45", {"CONFIDENCE_THRESHOLD": 0.45,
                                    "COMPANY_UNKNOWN_THRESHOLD": 0.45}),
    ("换档6", "四道闸门", "全关", {"GATES_ENABLED": False}),
]
BASELINE = {"RECALL_TOP_K": 8, "CONFIDENCE_THRESHOLD": 0.35,
            "COMPANY_UNKNOWN_THRESHOLD": 0.64, "GATES_ENABLED": True}


def run_gear(overrides: dict) -> dict:
    for k, v in BASELINE.items():
        setattr(config, k, v)
    for k, v in overrides.items():
        setattr(config, k, v)

    intent_ok = refuse_ok = 0
    failures = []
    for case in CASES:
        sid = pipeline.new_session()
        r = pipeline.run_once(case["question"], sid)
        meta = r["meta"] or {}
        answer = r["answer"]
        intent_hit = meta.get("intent") == case["intent"]
        refused = (not meta.get("gate", {}).get("passed", True)) or answer.startswith(
            ("【合规闸门】", "【时效闸门】", "【溯源闸门】", "【置信度闸门】", "【范围判定】"))
        refuse_hit = refused if case["expect"] == "refuse" else not refused
        intent_ok += intent_hit
        refuse_ok += refuse_hit
        if not (intent_hit and refuse_hit):
            failures.append(f"{case['id']}({'期望' + case['intent'] + '/实际' + str(meta.get('intent'))})")
    n = len(CASES)
    return {
        "intent_accuracy": round(intent_ok / n, 4),
        "refuse_accuracy": round(refuse_ok / n, 4),
        "failures": failures,
    }


def main() -> None:
    n_chunks = store.ensure_indexed()
    mode = "持久化" if store.is_persistent() else "内存（临时）"
    print(f"知识库就绪: {n_chunks} 块（{mode}模式），共 {len(CASES)} 条测评用例\n")

    rows = []
    for name, dim, value, overrides in GEARS:
        t0 = time.time()
        res = run_gear(overrides)
        el = time.time() - t0
        fails = "、".join(res["failures"][:6]) or "无"
        rows.append(f"| {name} | {dim} | {value} | {res['intent_accuracy']:.1%} "
                    f"| {res['refuse_accuracy']:.1%} | N/A | {fails} | 实测 |")
        print(f"[{name}] {dim}={value}: 意图 {res['intent_accuracy']:.1%}, "
              f"拒答 {res['refuse_accuracy']:.1%}, 耗时 {el:.1f}s")
        print(f"  失败: {fails}")

    print("\n=== Markdown 行（粘贴到 docs/换档对比表.md）===")
    for row in rows:
        print(row)


if __name__ == "__main__":
    main()