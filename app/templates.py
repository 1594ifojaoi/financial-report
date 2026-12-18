"""响应类型模板：结论 / 清单 / 构成 / 趋势 / 拒答。

维度卡：响应类型五档全用，按意图分流到对应模板。
"""
from __future__ import annotations

# 意图 -> 响应类型
INTENT_RESPONSE_TYPE = {
    "amount_lookup": "结论",
    "ratio_metric": "结论",
    "composition": "构成",
    "trend": "趋势",
    "comparison": "结论",
    "definition": "结论",
    "list_inventory": "清单",
    "out_of_scope": "拒答",
}

# 生成提示词里对每种响应类型的格式要求
FORMAT_GUIDE = {
    "结论": "先一句话给出结论（含具体数字与单位），再用 2-4 句补充口径与背景。",
    "清单": "用 Markdown 列表逐项列出，每项一行；若原文未穷举，注明'仅列原文披露部分'。",
    "构成": "先给总体，再用 Markdown 表格列出各部分名称、金额/比率与占比；占比合计应约为 100%，如有其他项请单列。",
    "趋势": "按时间顺序列出各年数值（可用表格），再总结变化方向与幅度。",
    "拒答": "明确说明不能回答的原因，并指出缺什么信息、可以怎么改问。",
}

REFUSAL_TEXTS = {
    "compliance": (
        "【合规闸门】{reason}。\n"
        "本系统定位是基于已披露年度报告的专业问答，不提供投资建议与价格预测。"
        "你可以改为询问年报中已披露的财务数据或经营信息。"
    ),
    "timeliness": "【时效闸门】{reason}。",
    "traceability": (
        "【溯源闸门】证据不足，不作答。\n"
        "缺什么：知识库中没有检索到与「{question}」相关的原文段落。\n"
        "可以怎么改：确认公司是否在知识库范围内（目前收录 12 家公司年报），"
        "或换用年报中的原始表述（如用'营业收入'代替'卖了多少'）。"
    ),
    "confidence": "【置信度闸门】{reason}。\n问题：{question}",
    "out_of_scope": (
        "【范围判定】这个问题超出系统范围：本系统只回答 12 家公司已披露年度报告中的内容。\n"
        "你可以询问这些公司的经营数据、财务指标、构成与趋势等。"
    ),
}


def render_refusal(kind: str, reason: str = "", question: str = "") -> str:
    tpl = REFUSAL_TEXTS.get(kind, "【拒答】{reason}")
    return tpl.format(reason=reason, question=question)


def build_system_prompt(response_type: str, company: str | None, coverage: dict) -> str:
    scope = (
        f"你只能依据【证据】块中的年报原文回答。证据块标注了公司、页码。"
        f"知识库覆盖：{coverage['desc']}。"
    )
    if company:
        scope += f"当前问题针对公司：{company}。"
    return (
        "你是专业金融年报问答系统。规则：\n"
        "1. " + scope + "\n"
        "2. 回答中的每个数字必须能在证据块中找到原文依据，并在数字后用方括号标注页码，如：营业收入 125.6 亿元[第45页]。\n"
        "3. 证据块中没有的信息一律说'原文未披露'，禁止用你自己的知识补充数字。\n"
        f"4. 本次回答类型：{response_type}。格式要求：{FORMAT_GUIDE[response_type]}\n"
        "5. 使用简体中文，语言专业、克制，不要空话套话。\n"
        "6. 如果证据块相互矛盾或不足以回答，明确指出缺什么，不要强行作答。"
    )


def build_user_prompt(question: str, evidence: list[dict], history: list[dict] | None = None) -> str:
    parts = []
    if history:
        hist_lines = []
        for h in history[-4:]:
            role = "用户" if h["role"] == "user" else "系统"
            text = h["content"][:200]
            hist_lines.append(f"{role}: {text}")
        parts.append("【对话历史（仅用于理解指代，不作为数据来源）】\n" + "\n".join(hist_lines))
    ev_lines = []
    for i, r in enumerate(evidence, 1):
        ev_lines.append(
            f"[证据{i}] 公司：{r['company']}｜第{r['page']}页｜相似度{r['score']}\n{r['text']}"
        )
    parts.append("【证据】\n" + "\n\n".join(ev_lines))
    parts.append(f"【用户问题】\n{question}")
    return "\n\n".join(parts)