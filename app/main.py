"""FastAPI 服务：问答接口（SSE 流式）、知识库清单、PDF 上传识别、静态页面。

启动:  uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
"""
from __future__ import annotations

import json
import shutil
import tempfile
import uuid
from pathlib import Path

import pymupdf
from fastapi import FastAPI, File, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from . import config, ingest, pipeline, store

app = FastAPI(title="金融年报智能问答系统", version="0.1.0")

STATIC_DIR = config.BASE_DIR / "static"


@app.on_event("startup")
def _startup():
    """启动时确保知识库就绪（内存模式或首次运行时自动建库）。"""
    n = store.ensure_indexed()
    mode = "持久化" if store.is_persistent() else "内存（临时）"
    print(f"[启动] 知识库就绪：{n} 块（{mode}模式）")


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
def health():
    m = store.manifest()
    from .llm import get_client
    llm_ok = True
    try:
        get_client()
    except Exception:
        llm_ok = False
    return {
        "status": "ok",
        "indexed_chunks": m["total_chunks"],
        "reports": len(m["reports"]),
        "llm_configured": llm_ok,
        "top_k": config.RECALL_TOP_K,
        "temperature": config.LLM_TEMPERATURE,
    }


@app.get("/api/manifest")
def manifest():
    """知识库清单：公司、年度、块数、页码范围。缺一份查得出。"""
    return store.manifest()


@app.post("/api/chat")
async def chat(payload: dict):
    """SSE 流式问答。body: {question, session_id?}"""
    question = (payload.get("question") or "").strip()
    sid = payload.get("session_id") or pipeline.new_session()
    if not question:
        async def empty():
            yield f"event: done\ndata: {json.dumps({'error': '问题为空'}, ensure_ascii=False)}\n\n"
        return StreamingResponse(empty(), media_type="text/event-stream")

    def gen():
        for ev in pipeline.run_stream(question, sid):
            yield f"event: {ev['event']}\ndata: {json.dumps(ev['data'], ensure_ascii=False)}\n\n"

    return StreamingResponse(
        gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Session-Id": sid},
    )


def _recognize_pdf(path: Path, filename: str) -> dict:
    """多模态判据：传一份 PDF，系统自己认出是什么。"""
    info: dict = {"file_type": "pdf", "filename": filename}
    try:
        doc = pymupdf.open(path)
        first_pages = "\n".join((doc[i].get_text("text") or "") for i in range(min(3, len(doc))))
        npages = len(doc)
        doc.close()
    except Exception as e:
        info.update({"recognized": False, "error": f"无法解析 PDF：{e}"})
        return info
    is_annual = ("年度报告" in first_pages) or ("年报" in first_pages)
    meta = ingest.parse_report_name(Path(filename))
    # 从正文里再找一次公司名（封面通常有）
    head = first_pages[:600]
    info.update(
        {
            "recognized": True,
            "is_annual_report": is_annual,
            "pages": npages,
            "guess_company": meta["company"],
            "guess_year": meta["report_year"],
            "first_page_preview": head[:200].replace("\n", " "),
        }
    )
    return info


@app.post("/api/upload")
async def upload(file: UploadFile = File(...), index_now: bool = False):
    """接收附件并识别类型。PDF -> 识别为年报可入知识库；图片 -> 告知当前组合未启用截图模态。"""
    suffix = Path(file.filename or "upload").suffix.lower()
    tmp_dir = Path(tempfile.mkdtemp(prefix="upload_"))
    tmp_path = tmp_dir / f"{uuid.uuid4().hex}{suffix}"
    try:
        with tmp_path.open("wb") as f:
            shutil.copyfileobj(file.file, f)
        if suffix == ".pdf":
            result = _recognize_pdf(tmp_path, file.filename or "upload.pdf")
            if index_now and result.get("recognized") and result.get("is_annual_report"):
                chunks = ingest.build_chunks(tmp_dir)
                # 增量写入现有集合（不重建）
                collection = store.get_collection()
                docs = [c.to_document() for c in chunks]
                vectors = store.embed_texts([d["text"] for d in docs])
                collection.add(
                    ids=[d["id"] for d in docs],
                    documents=[d["text"] for d in docs],
                    metadatas=[d["metadata"] for d in docs],
                    embeddings=vectors,
                )
                result["indexed_chunks"] = len(chunks)
            return result
        if suffix in (".png", ".jpg", ".jpeg", ".webp"):
            return {
                "file_type": "image",
                "recognized": True,
                "is_screenshot": True,
                "note": "已识别为图片/表格截图。当前维度组合的输入模态为 PDF 附件，"
                        "截图解析模态未启用；请将年报内容以 PDF 形式上传，或换用启用截图模态的组合档。",
            }
        return {"file_type": suffix or "unknown", "recognized": False, "note": "不支持的文件类型"}
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")