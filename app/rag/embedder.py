from openai import OpenAI

from app.config import (
    DASHSCOPE_API_KEY,
    DASHSCOPE_BASE_URL,
    EMBED_MODEL,
)

client = OpenAI(
    api_key=DASHSCOPE_API_KEY,
    base_url=DASHSCOPE_BASE_URL,
)


def embed_texts(texts: list[str]) -> list[list[float]]:
    """百炼 embedding，每批 10 条。"""
    if not texts:
        return []

    vectors = []

    for i in range(0, len(texts), 10):
        batch = texts[i:i + 10]
        resp = client.embeddings.create(
            model=EMBED_MODEL,
            input=batch,
        )
        data = sorted(resp.data, key=lambda item: item.index)
        vectors.extend([item.embedding for item in data])

    return vectors
