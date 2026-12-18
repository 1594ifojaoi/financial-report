"""探测：无公司名问题的检索分数，用于定 COMPANY_UNKNOWN 阈值。"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from app import pipeline, store

store.ensure_indexed()

QS = [
    "年报中金融工具的计量基础是什么？",
    "年报里合同负债这个科目指什么？",
    "研发支出资本化的会计政策是怎样的？",
    "合并财务报表范围的确定口径是什么？",
    "拼多多贵州分部2024年的营收是多少？",
    "今天北京天气怎么样？",
    "海天味业的董事长是谁？",
    "工业富联2024年的利润分配方案是什么？",
    "中芯国际的研发人员有多少？",
]
for q in QS:
    company = pipeline.resolve_company(q, [])
    results = pipeline.retrieve(q, company)
    top = max((r["score"] for r in results), default=0)
    print(f"top={top:.3f} company={company} | {q}")