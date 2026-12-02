"""进程内 token / 成本统计，供 /api/stats 和日志使用。"""

import threading

from app.config import (
    PRICE_EMBED_PER_M,
    PRICE_INPUT_PER_M,
    PRICE_OUTPUT_PER_M,
    PRICE_RERANK_PER_M,
)

_lock = threading.Lock()
_totals = {
    "chat_requests": 0,
    "prompt_tokens": 0,
    "completion_tokens": 0,
    "embedding_tokens": 0,
    "rerank_tokens": 0,
}


def _add(**fields):
    with _lock:
        for key, value in fields.items():
            _totals[key] += int(value or 0)


def record_chat(prompt_tokens=0, completion_tokens=0):
    with _lock:
        _totals["chat_requests"] += 1
        _totals["prompt_tokens"] += int(prompt_tokens or 0)
        _totals["completion_tokens"] += int(completion_tokens or 0)


def record_embedding(tokens=0):
    _add(embedding_tokens=tokens)


def record_rerank(tokens=0):
    _add(rerank_tokens=tokens)


def snapshot():
    with _lock:
        data = dict(_totals)

    data["cost_estimate"] = round(
        data["prompt_tokens"] / 1_000_000 * PRICE_INPUT_PER_M
        + data["completion_tokens"] / 1_000_000 * PRICE_OUTPUT_PER_M
        + data["embedding_tokens"] / 1_000_000 * PRICE_EMBED_PER_M
        + data["rerank_tokens"] / 1_000_000 * PRICE_RERANK_PER_M,
        6,
    )
    return data


def reset():
    with _lock:
        for key in _totals:
            _totals[key] = 0