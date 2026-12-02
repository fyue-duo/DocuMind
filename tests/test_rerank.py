from app.rag import rerank


def contexts():
    return [
        {"id": "a", "text": "文档 A", "source": "a.md", "page": 1, "distance": 0.2},
        {"id": "b", "text": "文档 B", "source": "a.md", "page": 1, "distance": 0.2},
        {"id": "c", "text": "文档 C", "source": "a.md", "page": 1, "distance": 0.2},
    ]


def test_rerank_orders_by_relevance(monkeypatch):
    class FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {
                "output": {
                    "results": [
                        {"index": 2, "relevance_score": 0.9},
                        {"index": 0, "relevance_score": 0.5},
                        {"index": 1, "relevance_score": 0.1},
                    ]
                }
            }

    monkeypatch.setattr(rerank.httpx, "post", lambda *args, **kwargs: FakeResponse())
    monkeypatch.setattr(rerank, "DASHSCOPE_API_KEY", "test-key")

    result = rerank.rerank_contexts("问题", contexts(), top_k=2)

    assert [item["id"] for item in result] == ["c", "a"]


def test_rerank_falls_back_on_error(monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("rerank down")

    monkeypatch.setattr(rerank.httpx, "post", boom)
    monkeypatch.setattr(rerank, "DASHSCOPE_API_KEY", "test-key")

    result = rerank.rerank_contexts("问题", contexts(), top_k=2)

    assert [item["id"] for item in result] == ["a", "b"]


def test_rerank_returns_empty_for_empty_contexts():
    assert rerank.rerank_contexts("问题", []) == []


def test_rerank_without_key_keeps_original(monkeypatch):
    monkeypatch.setattr(rerank, "DASHSCOPE_API_KEY", "")

    result = rerank.rerank_contexts("问题", contexts(), top_k=2)

    assert [item["id"] for item in result] == ["a", "b"]