from openai import OpenAI

from app.config import (
    DASHSCOPE_API_KEY,
    DASHSCOPE_BASE_URL,
    CHAT_MODEL,
)
from app.rag.prompt import build_messages

client = OpenAI(
    api_key=DASHSCOPE_API_KEY,
    base_url=DASHSCOPE_BASE_URL,
)


def answer(question: str, contexts, stream: bool = True):
    messages = build_messages(question, contexts)

    if not stream:
        resp = client.chat.completions.create(
            model=CHAT_MODEL,
            messages=messages,
        )
        return resp.choices[0].message.content

    resp = client.chat.completions.create(
        model=CHAT_MODEL,
        messages=messages,
        stream=True,
    )

    for chunk in resp:
        if not chunk.choices:
            continue
        delta = chunk.choices[0].delta.content
        if delta:
            yield delta
