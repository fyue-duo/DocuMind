from types import SimpleNamespace

from app.rag import chat


def context():
    return [{"source": "a.md", "page": 1, "text": "内容"}]


def test_non_stream_answer_returns_string(monkeypatch):
    class FakeCompletions:
        def create(self, **kwargs):
            return SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(content="完整回答")
                    )
                ]
            )

    fake_client = SimpleNamespace(
        chat=SimpleNamespace(completions=FakeCompletions())
    )
    monkeypatch.setattr(chat, "_client", lambda: fake_client)

    result = chat.answer("问题", context(), stream=False)

    assert result == "完整回答"


def test_stream_answer_yields_tokens(monkeypatch):
    class FakeCompletions:
        def create(self, **kwargs):
            return iter([
                SimpleNamespace(
                    choices=[SimpleNamespace(delta=SimpleNamespace(content="你"))]
                ),
                SimpleNamespace(
                    choices=[SimpleNamespace(delta=SimpleNamespace(content="好"))]
                ),
                SimpleNamespace(choices=[]),
            ])

    fake_client = SimpleNamespace(
        chat=SimpleNamespace(completions=FakeCompletions())
    )
    monkeypatch.setattr(chat, "_client", lambda: fake_client)

    assert list(chat.answer("问题", context(), stream=True)) == ["你", "好"]