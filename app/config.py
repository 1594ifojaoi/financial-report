"""全局配置：从 .env / 环境变量读取，给出默认值。"""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

# ---- 大模型接口（OpenAI 兼容）----
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.deepseek.com/v1")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "deepseek-chat")
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.1"))  # 维度卡：温度 0–0.3

# ---- 检索参数 ----
RECALL_TOP_K = int(os.getenv("RECALL_TOP_K", "8"))  # 维度卡：召回 4–12 块
CONFIDENCE_THRESHOLD = float(os.getenv("CONFIDENCE_THRESHOLD", "0.35"))
# 问题里识别不出知识库公司时，检索是"盲搜"，用更严的置信度阈值防硬答
COMPANY_UNKNOWN_THRESHOLD = float(os.getenv("COMPANY_UNKNOWN_THRESHOLD", "0.64"))
# 四道闸门总开关（换档对比实验用；正常部署保持 on）
GATES_ENABLED = os.getenv("GATES", "on").strip().lower() not in ("off", "0", "false")

# ---- 数据目录 ----
REPORTS_DIR = Path(os.getenv("REPORTS_DIR", str(BASE_DIR / "data" / "reports")))
CHROMA_DIR = Path(os.getenv("CHROMA_DIR", str(BASE_DIR / "data" / "chroma")))
CHROMA_COLLECTION = os.getenv("CHROMA_COLLECTION", "annual_reports")

# ---- 切块参数 ----
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "420"))   # 目标块长度（字符）
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "60"))

# ---- fastembed 模型 ----
EMBED_MODEL = os.getenv("EMBED_MODEL", "BAAI/bge-small-zh-v1.5")


def llm_available() -> bool:
    return bool(LLM_API_KEY)