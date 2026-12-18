"""向量库：Chroma(持久化) + fastembed 中文嵌入。

向量库维度判据：换个说法，仍召回同一段原文。
"""
from __future__ import annotations

from pathlib import Path
from typing import Iterable

import chromadb
from fastembed import TextEmbedding

from . import config
from .ingest import Chunk

_embedder: TextEmbedding | None = None
_ephemeral = False  # 持久化不可用时的兜底标记


def get_embedder() -> TextEmbedding:
    global _embedder
    if _embedder is None:
        cache_dir = config.BASE_DIR / "data" / "models"
        cache_dir.mkdir(parents=True, exist_ok=True)
        _embedder = TextEmbedding(model_name=config.EMBED_MODEL, cache_dir=str(cache_dir))
    return _embedder


def embed_texts(texts: Iterable[str]) -> list[list[float]]:
    # numpy tolist() -> 纯 Python float，Chroma 才接受
    return [v.tolist() for v in get_embedder().embed(list(texts))]


_client: chromadb.ClientAPI | None = None


def get_client() -> chromadb.ClientAPI:
    """持久化客户端；若当前环境无法打开/操作文件数据库（如受限沙箱），回退内存模式。客户端缓存复用。"""
    global _client, _ephemeral
    if _client is not None:
        return _client
    try:
        config.CHROMA_DIR.mkdir(parents=True, exist_ok=True)
        client = chromadb.PersistentClient(path=str(config.CHROMA_DIR))
        # 探测：构造成功不代表可用（部分环境在首次读写时才报错）
        probe = client.get_or_create_collection("probe")
        probe.count()
        _client = client
    except Exception as e:  # pragma: no cover
        _ephemeral = True
        print(f"[警告] 向量库持久化不可用（{type(e).__name__}: {e}），本次运行改用内存模式。")
        _client = chromadb.EphemeralClient()
    return _client


def is_persistent() -> bool:
    return not _ephemeral


def get_collection():
    client = get_client()
    return client.get_or_create_collection(
        name=config.CHROMA_COLLECTION,
        metadata={"hnsw:space": "cosine"},
    )


def build_index(chunks: list[Chunk], batch_size: int = 64) -> int:
    """把原文块写入向量库（先清空重建）。"""
    client = get_client()
    try:
        client.delete_collection(config.CHROMA_COLLECTION)
    except Exception:
        pass
    collection = get_collection()
    total = 0
    for start in range(0, len(chunks), batch_size):
        batch = chunks[start : start + batch_size]
        docs = [c.to_document() for c in batch]
        vectors = embed_texts([d["text"] for d in docs])
        collection.add(
            ids=[d["id"] for d in docs],
            documents=[d["text"] for d in docs],
            metadatas=[d["metadata"] for d in docs],
            embeddings=vectors,
        )
        total += len(batch)
    return total


def query(text: str, top_k: int | None = None, company: str | None = None) -> list[dict]:
    """检索：返回 [{text, company, page, chunk_id, score}, ...]，score 为余弦相似度。"""
    top_k = top_k or config.RECALL_TOP_K
    collection = get_collection()
    if collection.count() == 0:
        return []
    vec = embed_texts([text])[0]
    where = {"company": company} if company else None
    res = collection.query(
        query_embeddings=[vec],
        n_results=min(top_k, collection.count()),
        where=where,
        include=["documents", "metadatas", "distances"],
    )
    out = []
    for cid, doc, meta, dist in zip(
        res["ids"][0], res["documents"][0], res["metadatas"][0], res["distances"][0]
    ):
        out.append(
            {
                "chunk_id": cid,
                "text": doc,
                "company": meta.get("company"),
                "page": meta.get("page"),
                "report_year": meta.get("report_year"),
                "score": round(1.0 - dist, 4),  # cosine distance -> similarity
            }
        )
    return out


def ensure_indexed() -> int:
    """确保向量库非空：内存模式（或首次运行）时自动建库。返回块数。"""
    m = manifest()
    if m["total_chunks"] > 0:
        return m["total_chunks"]
    from . import ingest

    chunks = ingest.build_chunks()
    return build_index(chunks)


def manifest() -> dict:
    """知识库清单：每份报告的块数、页码范围、年度。缺一份也查得出。"""
    collection = get_collection()
    if collection.count() == 0:
        return {"total_chunks": 0, "reports": []}
    data = collection.get(include=["metadatas"])
    stats: dict[str, dict] = {}
    for meta in data["metadatas"]:
        key = meta["company"]
        s = stats.setdefault(
            key,
            {"company": key, "report_year": meta.get("report_year"), "chunks": 0, "pages": set()},
        )
        s["chunks"] += 1
        s["pages"].add(meta.get("page"))
    reports = []
    for s in stats.values():
        pages = sorted(p for p in s["pages"] if p is not None)
        reports.append(
            {
                "company": s["company"],
                "report_year": s["report_year"],
                "chunks": s["chunks"],
                "page_min": pages[0] if pages else None,
                "page_max": pages[-1] if pages else None,
            }
        )
    reports.sort(key=lambda r: r["company"])
    return {"total_chunks": collection.count(), "reports": reports}