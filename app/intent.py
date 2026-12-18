"""意图识别：八类意图分流。

维度卡：推理机制 = 向量召回为主、规则兜底。
这里意图分类用「关键词规则打分 + 大模型兜底」：规则命中直接分流，
规则拿不准且 LLM 可用时交给 LLM 分类（温度 0）。
"""
from __future__ import annotations

import re

INTENTS = {
    "amount_lookup": "金额查询",
    "ratio_metric": "比率指标",
    "composition": "构成分析",
    "trend": "趋势分析",
    "comparison": "对比分析",
    "definition": "定义口径",
    "list_inventory": "清单盘点",
    "out_of_scope": "范围外/拒答",
}

# 规则：意图 -> 关键词及权重（命中即计分，取最高分）
RULES: dict[str, list[tuple[str, int]]] = {
    "out_of_scope": [
        ("股价", 3), ("会不会涨", 4), ("预测", 3), ("明天", 3), ("买入", 4), ("卖出", 4),
        ("推荐", 3), ("内幕", 5), ("明天开盘", 5), ("天气", 5), ("聊天", 2),
    ],
    "trend": [
        ("趋势", 4), ("历年", 4), ("近3年", 4), ("近三年", 4), ("变化", 3), ("增长", 3),
        ("增速", 4), ("同比", 4), ("环比", 4), ("逐年", 4), ("走势", 4), ("复合增长", 5),
    ],
    "composition": [
        ("构成", 4), ("占比", 4), ("结构", 3), ("分布", 3), ("分产品", 5), ("分行业", 5),
        ("分地区", 5), ("成本构成", 5), ("收入构成", 5), ("占比最高", 5), ("比重", 4),
        ("分渠道", 5),
    ],
    "ratio_metric": [
        ("毛利率", 5), ("净利率", 5), ("ROE", 5), ("净资产收益率", 5), ("资产负债率", 5),
        ("负债率", 4), ("每股", 4), ("周转率", 5), ("比率", 4), ("指标", 3), ("百分比", 3),
        ("研发投入占比", 5), ("现金流比率", 5), ("比例", 4), ("研发", 3),
    ],
    "comparison": [
        ("对比", 4), ("相比", 4), ("比较", 4), ("高于", 3), ("低于", 3), ("vs", 4),
        ("两者", 4), ("谁更", 4), ("同业", 4), ("同行", 3), ("差距", 4),
    ],
    "definition": [
        ("什么是", 5), ("定义", 5), ("会计政策", 5), ("会计估计", 5), ("口径", 5),
        ("准则", 4), ("解释", 3), ("含义", 4), ("指什么", 5), ("如何确认", 5), ("确认方法", 5),
        ("计量基础", 4), ("计量", 3),
    ],
    "list_inventory": [
        ("清单", 4), ("有哪些", 4), ("多少家", 5), ("子公司", 4), ("参股", 4),
        ("项目", 3), ("研发人员", 5), ("员工", 4), ("明细", 4), ("列举", 4), ("名单", 5),
        ("董事长", 4), ("利润分配", 4), ("股利", 3),
    ],
    "amount_lookup": [
        ("营业收入", 5), ("营收", 5), ("净利润", 5), ("归母", 5), ("总资产", 5),
        ("资产总额", 5), ("金额", 4), ("收入", 3), ("利润", 3), ("现金流", 4),
        ("货币资金", 5), ("存货", 4), ("应收账款", 5), ("负债合计", 5), ("花了", 3),
    ],
}

# 分数相同时的优先序（越靠前越优先）
_PRIORITY = [
    "out_of_scope", "definition", "composition", "trend", "ratio_metric",
    "comparison", "list_inventory", "amount_lookup",
]


def _rule_score(question: str) -> dict[str, int]:
    scores: dict[str, int] = {}
    for intent, rules in RULES.items():
        s = 0
        for kw, w in rules:
            if kw.lower() in question.lower():
                s += w
        if s:
            scores[intent] = s
    return scores


# 主导关键词：命中即直接分流到该意图（解决"营业收入/利润"等通用词
# 把构成/趋势/对比类问题吞掉的问题）。多意图同时命中时按 _DOMINANT_PRIORITY。
DOMINANT: dict[str, list[str]] = {
    "out_of_scope": ["股价", "内幕", "买入", "卖出", "天气", "会不会涨"],
    "comparison": ["对比", "相比", "比较", "谁更", "哪家", "两者", "同业", "同行"],
    "definition": ["什么是", "定义", "会计政策", "会计估计", "口径", "指什么",
                   "如何确认", "确认方法", "计量基础", "准则"],
    "list_inventory": ["清单", "名单", "列举", "有哪些", "董事长", "利润分配", "子公司"],
    "trend": ["趋势", "历年", "近3年", "近三年", "逐年", "增速", "走势", "复合增长"],
    "ratio_metric": ["毛利率", "净利率", "净资产收益率", "ROE", "资产负债率",
                     "每股收益", "周转率", "比例"],
    "composition": ["构成", "占比", "分产品", "分行业", "分地区", "分渠道", "比重"],
}
# 对比类问题常同时带指标词（"毛利率谁更高"），对比意图优先
_DOMINANT_PRIORITY = ["out_of_scope", "comparison", "definition", "list_inventory",
                      "trend", "ratio_metric", "composition"]


def _dominant_classify(question: str) -> str | None:
    low = question.lower()
    hits = [intent for intent, kws in DOMINANT.items()
            if any(kw.lower() in low for kw in kws)]
    if not hits:
        return None
    for intent in _DOMINANT_PRIORITY:
        if intent in hits:
            return intent
    return None


def rule_classify(question: str) -> tuple[str | None, int]:
    """规则分类。返回 (意图或 None, 最高分)。"""
    scores = _rule_score(question)
    if not scores:
        return None, 0
    best = max(scores.values())
    candidates = [i for i, s in scores.items() if s == best]
    for intent in _PRIORITY:
        if intent in candidates:
            return intent, best
    return candidates[0], best


_LLM_PROMPT = """你是金融年报问答系统的意图分类器。把用户问题分到且只分到一个类别，只输出类别代码。

类别：
- amount_lookup 金额查询（查某个具体数值：营收、净利润、总资产等）
- ratio_metric 比率指标（毛利率、ROE、资产负债率、每股指标等）
- composition 构成分析（收入/成本/资产的构成、占比、分布）
- trend 趋势分析（多年变化、增速、走势）
- comparison 对比分析（两家公司或两个对象比较）
- definition 定义口径（会计政策、准则、名词解释）
- list_inventory 清单盘点（列举子公司、项目、人员等清单）
- out_of_scope 范围外（股价预测、投资建议、与年报无关）

用户问题：{question}
类别代码："""


def classify_with_llm(question: str, llm_call) -> str | None:
    """LLM 兜底分类。llm_call(prompt, max_tokens) -> str。失败返回 None。"""
    try:
        out = llm_call(_LLM_PROMPT.format(question=question), max_tokens=16)
        out = out.strip().lower()
        for code in INTENTS:
            if code in out:
                return code
    except Exception:
        return None
    return None


def detect_years(question: str) -> list[int]:
    return [int(y) for y in re.findall(r"20[2-3]\d", question)]


def classify(question: str, llm_call=None) -> dict:
    """综合分类：主导词直接分流 -> 规则打分（score>=4）-> LLM 兜底 -> 默认。"""
    dom = _dominant_classify(question)
    if dom is not None:
        return {"intent": dom, "intent_label": INTENTS[dom], "method": "dominant", "score": 0}
    intent, score = rule_classify(question)
    if intent is not None and score >= 4:
        return {"intent": intent, "intent_label": INTENTS[intent], "method": "rule", "score": score}
    if llm_call is not None:
        llm_intent = classify_with_llm(question, llm_call)
        if llm_intent:
            return {"intent": llm_intent, "intent_label": INTENTS[llm_intent], "method": "llm", "score": score}
    if intent is not None:
        return {"intent": intent, "intent_label": INTENTS[intent], "method": "rule", "score": score}
    # 无任何线索：交给下游检索，检索不到证据自然走拒答
    return {"intent": "amount_lookup", "intent_label": INTENTS["amount_lookup"], "method": "default", "score": 0}