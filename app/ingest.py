"""PDF 解析与切块：12 份年报 -> 带页码的原文块。

知识形态维度 = 原文块：每个块保留原文文字 + 公司名 + 页码 + 报告年度，
供溯源闸门"翻到原文那一页那一行"使用。
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import pymupdf

from . import config


def parse_report_name(path: Path) -> dict:
    """从文件名提取公司名与报告年度。

    支持两种命名：
      一心堂2024年年度报告.pdf        -> 公司=一心堂
      华胜天成：2024年年度报告.pdf    -> 公司=华胜天成（冒号前）
    """
    stem = path.stem
    year_m = re.search(r"(20\d{2})\s*年", stem)
    year = int(year_m.group(1)) if year_m else None

    if re.search(r"[：:]", stem):
        company = re.split(r"[：:]", stem)[0].strip()
    else:
        company = stem
    # 去掉残留的年度/报告字样与公司后缀
    company = re.sub(r"20\d{2}\s*年*度?报告.*$", "", company)
    company = re.sub(r"(股份有限公司|有限公司|股份公司|集团)$", "", company).strip()
    return {"company": company, "report_year": year}


def extract_pdf_pages(pdf_path: Path) -> list[tuple[int, str]]:
    """逐页抽取文本，返回 [(页码, 文本), ...]，页码从 1 开始。"""
    doc = pymupdf.open(pdf_path)
    pages = []
    try:
        for i, page in enumerate(doc):
            text = page.get_text("text") or ""
            pages.append((i + 1, text))
    finally:
        doc.close()
    return pages


def split_chunks(text: str, size: int, overlap: int) -> list[str]:
    """按段落聚合切块：先按行聚到 size 字符，块间保留 overlap 字符重叠。"""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if not lines:
        return []
    chunks: list[str] = []
    buf: list[str] = []
    buf_len = 0
    for ln in lines:
        buf.append(ln)
        buf_len += len(ln)
        if buf_len >= size:
            chunks.append("\n".join(buf))
            # 重叠：从块尾回取 overlap 字符作为下一块开头
            tail = chunks[-1]
            buf = [tail[-overlap:]] if overlap > 0 else []
            buf_len = len(buf[0]) if buf else 0
    if buf and buf_len > 0:
        chunks.append("\n".join(buf))
    return [c for c in chunks if len(c.strip()) > 20]  # 过滤过碎的块


@dataclass
class Chunk:
    chunk_id: str
    company: str
    report_year: int | None
    page: int
    text: str

    def to_document(self) -> dict:
        return {
            "id": self.chunk_id,
            "text": self.text,
            "metadata": {
                "company": self.company,
                "report_year": self.report_year if self.report_year is not None else -1,
                "page": self.page,
            },
        }


def build_chunks(reports_dir: Path | None = None) -> list[Chunk]:
    """扫描年报目录，生成全部原文块。"""
    reports_dir = reports_dir or config.REPORTS_DIR
    chunks: list[Chunk] = []
    for pdf_path in sorted(reports_dir.glob("*.pdf")):
        meta = parse_report_name(pdf_path)
        for page_no, text in extract_pdf_pages(pdf_path):
            for j, piece in enumerate(split_chunks(text, config.CHUNK_SIZE, config.CHUNK_OVERLAP)):
                cid = f"{pdf_path.stem}#p{page_no}#c{j}"
                chunks.append(Chunk(cid, meta["company"], meta["report_year"], page_no, piece))
    return chunks


if __name__ == "__main__":
    cs = build_chunks()
    companies = sorted({c.company for c in cs})
    print(f"总块数: {len(cs)}")
    print(f"公司数: {len(companies)}")
    for name in companies:
        n = sum(1 for c in cs if c.company == name)
        print(f"  {name}: {n} 块")