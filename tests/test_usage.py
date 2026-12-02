from app import usage


def test_usage_snapshot_and_cost(monkeypatch):
    usage.reset()
    monkeypatch.setattr(usage, "PRICE_INPUT_PER_M", 2.0)
    monkeypatch.setattr(usage, "PRICE_OUTPUT_PER_M", 4.0)
    monkeypatch.setattr(usage, "PRICE_EMBED_PER_M", 0.5)
    monkeypatch.setattr(usage, "PRICE_RERANK_PER_M", 0.1)

    usage.record_chat(prompt_tokens=1000, completion_tokens=500)
    usage.record_embedding(2000)
    usage.record_rerank(1000)

    snapshot = usage.snapshot()

    assert snapshot["chat_requests"] == 1
    assert snapshot["prompt_tokens"] == 1000
    assert snapshot["completion_tokens"] == 500
    assert snapshot["embedding_tokens"] == 2000
    assert snapshot["rerank_tokens"] == 1000
    assert snapshot["cost_estimate"] == 0.0051

    usage.reset()
    assert usage.snapshot()["prompt_tokens"] == 0