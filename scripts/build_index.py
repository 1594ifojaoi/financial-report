"""建库脚本：扫描年报 PDF -> 切块 -> 写入 Chroma 向量库。

用法:  uv run python scripts/build_index.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import config, ingest, store  # noqa: E402


def main() -> None:
    print(f"年报目录: {config.REPORTS_DIR}")
    pdfs = sorted(config.REPORTS_DIR.glob("*.pdf"))
    print(f"发现 {len(pdfs)} 份 PDF:")
    for p in pdfs:
        meta = ingest.parse_report_name(p)
        print(f"  - {p.name}  ->  公司={meta['company']} 年度={meta['report_year']}")
    if len(pdfs) != 12:
        print(f"[警告] 期望 12 份年报，实际 {len(pdfs)} 份，请检查目录。")

    print("解析并切块中（首次运行需下载 fastembed 嵌入模型）...")
    chunks = ingest.build_chunks()
    print(f"共 {len(chunks)} 个原文块，写入向量库...")
    n = store.build_index(chunks)
    print(f"完成：{n} 块已入库 -> {config.CHROMA_DIR}")

    m = store.manifest()
    print(f"\n知识库清单（{m['total_chunks']} 块）:")
    for r in m["reports"]:
        print(f"  {r['company']}（{r['report_year']}年报）: {r['chunks']} 块, 页码 {r['page_min']}–{r['page_max']}")


if __name__ == "__main__":
    main()