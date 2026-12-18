"""大模型接口封装：OpenAI 兼容（chat + stream）。

维度卡：模型调参 = 温度 0.1（config.LLM_TEMPERATURE）。
"""
from __future__ import annotations

from typing import Iterator

from openai import OpenAI

from . import config

_client: OpenAI | None = None


def get_client() -> OpenAI:
    global _client
    if _client is None:
        if not config.LLM_API_KEY:
            raise RuntimeError("未配置 LLM_API_KEY（复制 .env.example 为 .env 并填写）")
        _client = OpenAI(base_url=config.LLM_BASE_URL, api_key=config.LLM_API_KEY)
    return _client


def chat_once(prompt: str, max_tokens: int = 1024, system: str | None = None) -> str:
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    resp = get_client().chat.completions.create(
        model=config.LLM_MODEL,
        messages=messages,
        temperature=config.LLM_TEMPERATURE,
        max_tokens=max_tokens,
    )
    return resp.choices[0].content or ""


def chat_stream(system: str, user: str) -> Iterator[str]:
    resp = get_client().chat.completions.create(
        model=config.LLM_MODEL,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        temperature=config.LLM_TEMPERATURE,
        max_tokens=1500,
        stream=True,
    )
    for chunk in resp:
        delta = chunk.choices[0].delta.content if chunk.choices else None
        if delta:
            yield delta


def llm_classify_call(prompt: str, max_tokens: int = 16) -> str:
    return chat_once(prompt, max_tokens=max_tokens)