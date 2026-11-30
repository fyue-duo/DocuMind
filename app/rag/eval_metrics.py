"""检索评测的纯函数，便于单测和复用。"""


def first_relevant_rank(retrieved_ids, gold_ids):
    """返回第一个命中的排名（1-based），没有命中返回 None。"""
    gold = set(gold_ids or [])
    for rank, chunk_id in enumerate(retrieved_ids, start=1):
        if chunk_id in gold:
            return rank
    return None


def recall_at_k(retrieved_ids, gold_ids, k: int) -> bool:
    return first_relevant_rank(retrieved_ids[:k], gold_ids) is not None


def reciprocal_rank(retrieved_ids, gold_ids) -> float:
    rank = first_relevant_rank(retrieved_ids, gold_ids)
    return 1.0 / rank if rank else 0.0