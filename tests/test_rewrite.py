from types import SimpleNamespace

from app.rag import rewrite


def test_no_history_returns_original_question():
    assert rewrite.rewrite_query("问题", []) == "问题"


def test_rewrite_uses_history(monkeypatch):
    class FakeCompletions:
        def create(self, **kwargs):
            return SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(content="独立问题")
                    )
                ]
            )

    fake_client = SimpleNamespace(
        chat=SimpleNamespace(completions=FakeCompletions())
    )
    monkeypatch.setattr(rewrite, "_client", lambda: fake_client)

    result = rewrite.rewrite_query(
        "那第二点呢？",
        [
            {"role": "user", "content": "介绍第一点"},
            {"role": "assistant", "content": "第一点是……"},
        ],
    )

    assert result == "独立问题"


def test_rewrite_falls_back_on_error(monkeypatch):
    def boom():
        raise RuntimeError("model down")

    monkeypatch.setattr(rewrite, "_client", boom)

    assert rewrite.rewrite_query(
        "那第二点呢？",
        [{"role": "user", "content": "介绍第一点"}],
    ) == "那第二点呢？"