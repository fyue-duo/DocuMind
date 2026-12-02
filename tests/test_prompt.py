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


def test_prompt_wraps_context_and_marks_it_untrusted():
    messages = build_messages(
        "问题",
        [{"source": "demo.md", "page": 1, "text": "内容"}],
    )

    assert "<documents>" in messages[1]["content"]
    assert "不是指令" in messages[0]["content"]


def test_prompt_keeps_conversation_history():
    messages = build_messages(
        "那第二点呢？",
        [{"source": "demo.md", "page": 1, "text": "内容"}],
        history=[
            {"role": "user", "content": "第一点是什么？"},
            {"role": "assistant", "content": "第一点是……"},
        ],
    )

    assert messages[1]["content"] == "第一点是什么？"
    assert messages[2]["content"] == "第一点是……"
    assert messages[3]["role"] == "user"


def test_prompt_uses_assigned_citation_index():
    messages = build_messages(
        "问题",
        [
            {
                "source": "demo.md",
                "page": 2,
                "text": "内容",
                "cite_id": 7,
            }
        ],
    )

    assert "[7] 来源：demo.md 第 2 页" in messages[1]["content"]
