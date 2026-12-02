from functools import lru_cache

from openai import OpenAI

from app import usage
from app.config import (
    API_MAX_RETRIES,
    API_TIMEOUT_SECONDS,
    DASHSCOPE_API_KEY,
    DASHSCOPE_BASE_URL,
    EMBED_MODEL,
)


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


def embed_texts(texts: list[str]) -> list[list[float]]:
    """百炼 embedding，每批 10 条。"""
    if not texts:
        return []

    vectors = []

    for i in range(0, len(texts), 10):
        batch = texts[i:i + 10]
        resp = _client().embeddings.create(
            model=EMBED_MODEL,
            input=batch,
        )
        if getattr(resp, "usage", None):
            usage.record_embedding(
                getattr(resp.usage, "total_tokens", 0)
            )
        data = sorted(resp.data, key=lambda item: item.index)
        vectors.extend([item.embedding for item in data])

    return vectors
