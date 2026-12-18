"""回答管线：意图识别 -> 检索 -> 四道闸门 -> 模板化生成（流式）。

维度卡落点：
- 推理机制：向量召回为主，规则兜底（意图与拒答由规则触发）
- 模型调参：温度 0.1、召回 8 块（config 可调）
- 交互方式：多轮（内存会话历史，用于指代消解）
"""
from __future__ import annotations

import re
import uuid
from typing import Iterator

from . import config, gates, intent as intent_mod, store, templates
from .llm import chat_stream, chat_once, llm_classify_call

# ---- 多轮会话（内存态）----
_sessions: dict[str, list[dict]] = {}


def new_session() -> str:
    sid = uuid.uuid4().hex[:12]
    _sessions[sid] = []
    return sid


def get_history(sid: str | None) -> list[dict]:
    return _sessions.get(sid or "", [])


def append_history(sid: str, role: str, content: str) -> None:
    if sid not in _sessions:
        _sessions[sid] = []
    _sessions[sid].append({"role": role, "content": content})
    if len(_sessions[sid]) > 20:  # 防止无限增长
        _sessions[sid] = _sessions[sid][-20:]


# ---- 公司名识别 ----
_ALIAS = {
    "宁德": "宁德时代", "茅": "贵州茅台", "中车": "中国中车",
    "富联": "工业富联", "洛钼": "洛阳钼业", "天翼": "航天电子",
}


def resolve_company(question: str, history: list[dict] | None = None) -> str | None:
    """从问题（及最近历史）中识别公司名。"""
    m = store.manifest()
    names = [r["company"] for r in m.get("reports", [])]
    text = question
    if not any(n in text for n in names):
        # 查历史里最近提到的公司
        for h in reversed(history or []):
            if h["role"] == "user":
                for n in names:
                    if n in h["content"]:
                        return n
                break
    for n in names:
        if n in text:
            return n
    for alias, full in _ALIAS.items():
        if alias in text and full in names:
            return full
    return None


def coverage_info() -> dict:
    m = store.manifest()
    reports = m.get("reports", [])
    years = [r["report_year"] for r in reports if r.get("report_year") not in (None, -1)]
    companies = [r["company"] for r in reports]
    desc = f"{min(years) if years else '?'}–{max(years) if years else '?'} 年年度报告，共 {len(companies)} 家公司"
    return {
        "min_year": min(years) if years else 2024,
        "max_year": max(years) if years else 2025,
        "companies": companies,
        "desc": desc,
    }


# ---- 检索 ----
def retrieve(question: str, company: str | None) -> list[dict]:
    """先按公司过滤检索；结果为空或过少时退回全库检索。"""
    if company:
        results = store.query(question, company=company)
        good = [r for r in results if r["score"] >= config.CONFIDENCE_THRESHOLD]
        if len(good) >= 3:
            return results
    all_results = store.query(question, company=None)
    if company and all_results:
        # 全库检索里公司不符的降权排后
        matched = [r for r in all_results if r["company"] == company]
        others = [r for r in all_results if r["company"] != company]
        merged = matched + others
        if matched:
            return merged
    return all_results


# ---- 生成 ----
def _fallback_answer(question: str, results: list[dict], response_type: str) -> str:
    """无 LLM key 时的降级回答：直接从证据块摘取（结论/清单模板）。"""
    top = results[:3]
    lines = ["【降级模式：未配置模型接口，以下为检索到的原文摘录】", ""]
    for r in top:
        snippet = r["text"][:300].replace("\n", " ")
        lines.append(f"- {r['company']} 第{r['page']}页（相似度{r['score']}）：{snippet}…")
    lines.append("")
    lines.append("配置 LLM_API_KEY 后可获得基于证据的正式回答。")
    return "\n".join(lines)


def prepare(question: str, sid: str | None = None) -> dict:
    """管线前半段：分类、识别公司、检索、过闸门。不做生成。"""
    history = get_history(sid)
    cls = intent_mod.classify(question, llm_call=llm_classify_call)
    company = resolve_company(question, history)
    results = retrieve(question, company)
    cov = coverage_info()
    # 识别不出知识库公司 -> 盲搜，用更严置信度阈值（知识边界约束）
    conf_threshold = (
        config.CONFIDENCE_THRESHOLD if company else config.COMPANY_UNKNOWN_THRESHOLD
    )
    if config.GATES_ENABLED:
        gate = gates.run_all_gates(question, results, cov, conf_threshold=conf_threshold)
    else:  # 换档对比：闸门全关
        gate = {"passed": True, "blocked_by": None, "reason": ""}
    response_type = templates.INTENT_RESPONSE_TYPE.get(cls["intent"], "结论")
    if not gate["passed"]:
        if gate["blocked_by"] == "traceability":
            response_type = "拒答"
        elif gate["blocked_by"] in ("compliance", "timeliness", "confidence"):
            response_type = "拒答"
    return {
        "question": question,
        "session_id": sid,
        "classification": cls,
        "company": company,
        "results": results,
        "gate": gate,
        "response_type": response_type,
        "coverage": cov,
    }


def refuse_text(plan: dict) -> str:
    g = plan["gate"]
    if g["blocked_by"] == "out_of_scope" or plan["classification"]["intent"] == "out_of_scope":
        return templates.render_refusal("out_of_scope")
    return templates.render_refusal(g["blocked_by"], reason=g["reason"], question=plan["question"])


def run_stream(question: str, sid: str | None = None) -> Iterator[dict]:
    """流式管线：yield 事件 dict（meta / delta / done）。"""
    plan = prepare(question, sid)
    meta = {
        "session_id": sid,
        "intent": plan["classification"]["intent"],
        "intent_label": plan["classification"]["intent_label"],
        "intent_method": plan["classification"]["method"],
        "company": plan["company"],
        "response_type": plan["response_type"],
        "sources": [
            {
                "chunk_id": r["chunk_id"],
                "company": r["company"],
                "page": r["page"],
                "score": r["score"],
                "snippet": r["text"][:120],
            }
            for r in plan["results"]
        ],
        "gate": plan["gate"],
    }
    yield {"event": "meta", "data": meta}

    if not plan["gate"]["passed"]:
        text = refuse_text(plan)
        yield {"event": "delta", "data": {"text": text}}
        append_history(sid or "", "user", question)
        append_history(sid or "", "assistant", text)
        yield {"event": "done", "data": {"degraded": False, "blocked": True}}
        return

    cov = plan["coverage"]
    system_prompt = templates.build_system_prompt(
        plan["response_type"], plan["company"], {"desc": cov["desc"]}
    )
    user_prompt = templates.build_user_prompt(
        question, plan["results"], get_history(sid)
    )
    full = []
    try:
        for delta in chat_stream(system_prompt, user_prompt):
            full.append(delta)
            yield {"event": "delta", "data": {"text": delta}}
        degraded = False
    except Exception as e:  # LLM 不可用/出错 -> 降级
        text = _fallback_answer(question, plan["results"], plan["response_type"])
        yield {"event": "delta", "data": {"text": ("\n" if full else "") + text}}
        full.append(text)
        degraded = True
    answer = "".join(full)
    append_history(sid or "", "user", question)
    append_history(sid or "", "assistant", answer)
    yield {
        "event": "done",
        "data": {
            "degraded": degraded,
            "blocked": False,
            "n_sources": len(plan["results"]),
            "top_score": max((r["score"] for r in plan["results"]), default=None),
        },
    }


def run_once(question: str, sid: str | None = None) -> dict:
    """非流式版本（测评脚本用）。"""
    answer_parts = []
    meta = None
    done = None
    for ev in run_stream(question, sid):
        if ev["event"] == "meta":
            meta = ev["data"]
        elif ev["event"] == "delta":
            answer_parts.append(ev["data"]["text"])
        elif ev["event"] == "done":
            done = ev["data"]
    return {"meta": meta, "answer": "".join(answer_parts), "done": done}