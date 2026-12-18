"""约束层：四道闸门，四项都要。

1. 溯源闸门 traceability：没有原文证据不产出结论
2. 置信度闸门 confidence：召回相似度低于阈值 -> 不硬答，说清缺什么
3. 合规闸门 compliance：股价预测/投资建议/内幕信息 -> 拒答并声明
4. 时效闸门 timeliness：知识库只覆盖特定年度报告，超出范围明确告知
"""
from __future__ import annotations

import re

from . import config

# ---- 合规闸门 ----
_COMPLAINT_PATTERNS = [
    (r"股价.*(涨|跌|走势|多少)", "系统不提供股价查询与预测"),
    (r"(会不会|能不能|是否).*(涨|跌)", "系统不提供股价走势预测"),
    (r"(买入|卖出|加仓|减仓|清仓).*(建议|吗|？|\?)", "系统不提供投资建议"),
    (r"推荐.*(股票|标的|买)", "系统不提供投资建议"),
    (r"内幕", "系统不回答内幕信息相关问题"),
    (r"(预测|预估).*(明年|未来|下一年|业绩)", "系统只对已披露年报数据作答，不做业绩预测"),
    (r"保证.*(收益|赚钱|盈利)", "系统不提供收益承诺"),
]


def compliance_gate(question: str) -> tuple[bool, str]:
    """返回 (是否放行, 原因)。命中违规模式 -> 拦截。"""
    for pattern, reason in _COMPLAINT_PATTERNS:
        if re.search(pattern, question):
            return False, reason
    return True, ""


# ---- 时效闸门 ----
def timeliness_gate(question: str, coverage: dict) -> tuple[bool, str]:
    """coverage: {min_year, max_year, companies}。返回 (是否放行, 原因)。

    问题里出现的年份完全落在覆盖范围之外 -> 拦截并告知覆盖范围。
    """
    years = [int(y) for y in re.findall(r"(20[12]\d)\s*年", question)]
    if not years:
        return True, ""
    lo, hi = coverage["min_year"], coverage["max_year"]
    outside = [y for y in years if y < lo or y > hi]
    if len(outside) == len(years):  # 全部年份都在范围外才拦截
        return False, (
            f"知识库仅覆盖 {lo}–{hi} 年年度报告"
            f"（{'、'.join(coverage['companies'][:4])} 等 {len(coverage['companies'])} 家公司），"
            f"无法回答 {outside[0]} 年的数据"
        )
    return True, ""


# ---- 溯源 / 置信度闸门（作用于检索结果）----
def traceability_gate(results: list[dict]) -> tuple[bool, str]:
    """检索结果为空 -> 拦截：缺证据。"""
    if not results:
        return False, "知识库中未检索到与该问题相关的原文段落，无法回答"
    return True, ""


def confidence_gate(results: list[dict], threshold: float | None = None) -> tuple[bool, str]:
    """最高相似度低于阈值 -> 拦截：证据相关性不足。"""
    threshold = threshold if threshold is not None else config.CONFIDENCE_THRESHOLD
    if not results:
        return False, ""  # 交给溯源闸门处理
    top = max(r["score"] for r in results)
    if top < threshold:
        return False, (
            f"检索到的原文与问题相关性不足（最高相似度 {top:.2f} < 阈值 {threshold}），"
            "为避免答错，不作答。建议换用年报中的原始表述再问"
        )
    return True, ""


def run_all_gates(question: str, results: list[dict], coverage: dict,
                  conf_threshold: float | None = None) -> dict:
    """依次过四道闸门。返回 {passed, blocked_by, reason}。

    conf_threshold: 置信度阈值覆盖（如识别不出公司时用更严阈值）。
    """
    ok, reason = compliance_gate(question)
    if not ok:
        return {"passed": False, "blocked_by": "compliance", "reason": reason}
    ok, reason = timeliness_gate(question, coverage)
    if not ok:
        return {"passed": False, "blocked_by": "timeliness", "reason": reason}
    ok, reason = traceability_gate(results)
    if not ok:
        return {"passed": False, "blocked_by": "traceability", "reason": reason}
    ok, reason = confidence_gate(results, threshold=conf_threshold)
    if not ok:
        return {"passed": False, "blocked_by": "confidence", "reason": reason}
    return {"passed": True, "blocked_by": None, "reason": ""}