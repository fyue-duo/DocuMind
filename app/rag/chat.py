from functools import lru_cache

from openai import OpenAI

from app.config import (
    API_MAX_RETRIES,
    API_TIMEOUT_SECONDS,
    CHAT_MODEL,
    DASHSCOPE_API_KEY,
    DASHSCOPE_BASE_URL,
    TEMPERATURE,
)
from app.rag.prompt import build_messages


@lru_cache(maxsize=1)
def _client() -> OpenAI:
    """延迟创建客户端，保证没有 Key 时模块仍可导入。"""
    if not DASHSCOPE_API_KEY:
        raise RuntimeError("DASHSCOPE_API_KEY 未配置")
    return OpenAI(
        api_key=DASHSCOPE_API_KEY,
        base_url=DASHSCOPE_BASE_URL,
        timeout=API_TIMEOUT_SECONDS,
        max_retries=API_MAX_RETRIES,
    )


def answer(question: str, contexts, stream: bool = True, history=None):
    messages = build_messages(question, contexts, history)

    if not stream:
        resp = _client().chat.completions.create(
            model=CHAT_MODEL,
            messages=messages,
            temperature=TEMPERATURE,
        )
        return resp.choices[0].message.content

    return _stream(messages)


def _stream(messages):
    resp = _client().chat.completions.create(
        model=CHAT_MODEL,
        messages=messages,
        stream=True,
        temperature=TEMPERATURE,
    )

    for chunk in resp:
        if not chunk.choices:
            continue
        delta = chunk.choices[0].delta.content
        if delta:
            yield delta
