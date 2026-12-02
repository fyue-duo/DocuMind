"""多轮对话：把带指代的问题改写成独立检索问题。"""

from functools import lru_cache

from openai import OpenAI

from app.config import (
    API_MAX_RETRIES,
    API_TIMEOUT_SECONDS,
    CHAT_MODEL,
    DASHSCOPE_API_KEY,
    DASHSCOPE_BASE_URL,
)


@lru_cache(maxsize=1)
def _client() -> OpenAI:
    if not DASHSCOPE_API_KEY:
        raise RuntimeError("DASHSCOPE_API_KEY 未配置")
    return OpenAI(
        api_key=DASHSCOPE_API_KEY,
        base_url=DASHSCOPE_BASE_URL,
        timeout=API_TIMEOUT_SECONDS,
        max_retries=API_MAX_RETRIES,
    )


def rewrite_query(question: str, history) -> str:
    """有历史时把最后一问改写成独立问题；失败则退化为原问题。"""
    if not history:
        return question

    lines = []
    for item in history[-6:]:
        role = item.get("role")
        content = str(item.get("content", "")).strip()
        if role in ("user", "assistant") and content:
            lines.append(f"{role}: {content[:500]}")

    if not lines:
        return question

    prompt = (
        "根据下面的对话历史，把用户最后一句话改写成一句独立、完整、"
        "适合文档检索的问题。只输出改写后的问题，不要解释。\n\n"
        "对话历史：\n"
        + "\n".join(lines)
        + f"\n\n最后一句话：{question}"
    )

    try:
        response = _client().chat.completions.create(
            model=CHAT_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": "你是检索问题改写器，只输出一句问题。",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0,
        )
        rewritten = (response.choices[0].message.content or "").strip()
        return rewritten or question
    except Exception:
        return question