import pytest
from fastapi.testclient import TestClient

from app import main
from app.rag.policy import REFUSAL_MESSAGE


@pytest.fixture(autouse=True)
def force_vector_mode(monkeypatch):
    # 这组测试只验证拒答和引用过滤，不依赖 hybrid 检索
    monkeypatch.setattr(main, "RETRIEVAL_MODE", "vector")


def context(distance):
    return [{
        "id": "demo.md#p1#c0",
        "text": "示例内容",
        "source": "demo.md",
        "page": 1,
        "distance": distance,
    }]


def test_refuses_without_calling_llm(monkeypatch):
    called = {"answer": False}

    monkeypatch.setattr(
        main, "retrieve", lambda question, top_k=5: context(0.9)
    )

    def fake_answer(*args, **kwargs):
        called["answer"] = True
        yield "不应该出现"

    monkeypatch.setattr(main, "answer", fake_answer)

    client = TestClient(main.app)
    res = client.post("/api/chat", json={"question": "文档里没有的问题"})

    assert res.status_code == 200
    assert REFUSAL_MESSAGE in res.text
    assert "sources" not in res.text
    assert called["answer"] is False


def test_streaming_removes_unknown_citation(monkeypatch):
    monkeypatch.setattr(
        main, "retrieve", lambda question, top_k=5: context(0.2)
    )
    monkeypatch.setattr(
        main,
        "answer",
        lambda *args, **kwargs: iter(["见 [", "0", "]，和 [", "1", "]"]),
    )

    client = TestClient(main.app)
    res = client.post("/api/chat", json={"question": "问题"})

    assert res.status_code == 200
    assert "[0]" not in res.text
    assert "[1]" in res.text


def test_history_is_rewritten_and_passed_to_answer(monkeypatch):
    seen = {}

    monkeypatch.setattr(
        main, "rewrite_query", lambda question, history: "改写后的问题"
    )

    def fake_retrieve(question, top_k=5):
        seen["query"] = question
        return context(0.2)

    monkeypatch.setattr(main, "retrieve", fake_retrieve)

    def fake_answer(question, contexts, stream=True, history=None):
        seen["history"] = history
        return iter(["答案"])

    monkeypatch.setattr(main, "answer", fake_answer)

    client = TestClient(main.app)
    res = client.post(
        "/api/chat",
        json={
            "question": "那第二点呢？",
            "history": [{"role": "user", "content": "第一点是什么？"}],
        },
    )

    assert res.status_code == 200
    assert seen["query"] == "改写后的问题"
    assert seen["history"][0]["content"] == "第一点是什么？"


def test_answers_and_returns_sources_below_threshold(monkeypatch):
    monkeypatch.setattr(
        main, "retrieve", lambda question, top_k=5: context(0.2)
    )
    monkeypatch.setattr(
        main, "answer", lambda *args, **kwargs: iter(["答案"])
    )

    client = TestClient(main.app)
    res = client.post("/api/chat", json={"question": "文档里有的问题"})

    assert res.status_code == 200
    assert '"type": "sources"' in res.text
    assert '"source": "demo.md"' in res.text
    assert "答案" in res.text
    assert REFUSAL_MESSAGE not in res.text