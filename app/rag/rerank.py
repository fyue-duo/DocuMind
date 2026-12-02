"""检索后重排：调用百炼 gte-rerank，把更相关的片段排到前面。"""

import logging

import httpx

from app import usage
from app.config import (
    DASHSCOPE_API_KEY,
    RERANK_ENDPOINT,
    RERANK_MODEL,
    RERANK_TIMEOUT_SECONDS,
)

logger = logging.getLogger(__name__)


def rerank_contexts(question: str, contexts, top_k: int = 5):
    if not contexts:
        return []

    if not DASHSCOPE_API_KEY:
        return contexts[:top_k]

    documents = [context["text"] for context in contexts]
    payload = {
        "model": RERANK_MODEL,
        "input": {
            "query": question,
            "documents": documents,
        },
        "parameters": {
            "return_documents": False,
            "top_n": min(top_k, len(documents)),
        },
    }

    try:
        response = httpx.post(
            RERANK_ENDPOINT,
            headers={
                "Authorization": f"Bearer {DASHSCOPE_API_KEY}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=RERANK_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        data = response.json()
        usage.record_rerank(
            data.get("usage", {}).get("total_tokens", 0)
        )
        results = data["output"]["results"]

        ranked = sorted(
            results,
            key=lambda item: float(item.get("relevance_score", 0)),
            reverse=True,
        )

        ordered_contexts = []
        for item in ranked[:top_k]:
            index = int(item["index"])
            if 0 <= index < len(contexts):
                ordered_contexts.append(contexts[index])

        return ordered_contexts or contexts[:top_k]
    except Exception as exc:
        logger.warning("rerank failed, fallback to original order: %s", exc)
        return contexts[:top_k]