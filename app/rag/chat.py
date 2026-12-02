from functools import lru_cache

from openai import OpenAI

from app import usage
from app.config import (
    API_MAX_RETRIES,
    API_TIMEOUT_SECONDS,
    CHAT_MODEL,
    DASHSCOPE_API_KEY,
    DASHSCOPE_BASE_URL,
    STREAM_INCLUDE_USAGE,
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
        if getattr(resp, "usage", None):
            usage.record_chat(
                getattr(resp.usage, "prompt_tokens", 0),
                getattr(resp.usage, "completion_tokens", 0),
            )
        return resp.choices[0].message.content

    return _stream(messages)


def _stream(messages):
    kwargs = {
        "model": CHAT_MODEL,
        "messages": messages,
        "stream": True,
        "temperature": TEMPERATURE,
    }

    if STREAM_INCLUDE_USAGE:
        try:
            resp = _client().chat.completions.create(
                **kwargs,
                stream_options={"include_usage": True},
            )
        except Exception:
            resp = _client().chat.completions.create(**kwargs)
    else:
        resp = _client().chat.completions.create(**kwargs)

    for chunk in resp:
        if getattr(chunk, "usage", None):
            usage.record_chat(
                getattr(chunk.usage, "prompt_tokens", 0),
                getattr(chunk.usage, "completion_tokens", 0),
            )

        if not chunk.choices:
            continue

        delta = chunk.choices[0].delta.content
        if delta:
            yield delta
