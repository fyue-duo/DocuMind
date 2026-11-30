from app.rag.prompt import build_messages


def test_prompt_contains_question_and_source():
    messages = build_messages(
        "DocuMind 支持哪些格式？",
        [
            {
                "source": "demo.md",
                "page": 2,
                "text": "支持 PDF、Markdown 和 TXT。",
            }
        ],
    )

    assert messages[0]["role"] == "system"
    assert "只根据提供的资料回答" in messages[0]["content"]
    assert "DocuMind 支持哪些格式？" in messages[1]["content"]
    assert "demo.md" in messages[1]["content"]
    assert "第 2 页" in messages[1]["content"]
