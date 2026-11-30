from app.rag.eval_metrics import (
    first_relevant_rank,
    recall_at_k,
    reciprocal_rank,
)


def test_first_relevant_rank():
    assert first_relevant_rank(["a", "b", "c"], ["b"]) == 2
    assert first_relevant_rank(["a", "b"], ["z"]) is None


def test_recall_at_k_only_looks_at_top_k():
    assert recall_at_k(["a", "b", "c"], ["c"], k=3) is True
    assert recall_at_k(["a", "b", "c"], ["c"], k=2) is False


def test_reciprocal_rank():
    assert reciprocal_rank(["a", "b"], ["b"]) == 0.5
    assert reciprocal_rank(["a", "b"], ["z"]) == 0.0
    assert reciprocal_rank(["a"], []) == 0.0