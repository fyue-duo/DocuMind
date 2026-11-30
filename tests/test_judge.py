import pytest

from app.rag.judge import build_context_text, parse_judge_output


def test_parse_plain_json():
    result = parse_judge_output(
        '{"score": 4, "verdict": "correct", '
        '"citation_supported": true, "reason": "关键事实一致"}'
    )

    assert result == {
        "score": 4,
        "verdict": "correct",
        "citation_supported": True,
        "reason": "关键事实一致",
    }


def test_parse_fenced_json():
    result = parse_judge_output(
        '```json\n{"score": 2, "verdict": "partial", '
        '"citation_supported": false, "reason": "缺少细节"}\n```'
    )

    assert result["score"] == 2
    assert result["verdict"] == "partial"


def test_rejects_invalid_score():
    with pytest.raises(ValueError):
        parse_judge_output(
            '{"score": 6, "verdict": "correct", "citation_supported": false}'
        )


def test_build_context_text_uses_citation_index():
    text = build_context_text([
        {
            "source": "a.md",
            "page": 1,
            "text": "内容",
            "cite_id": 3,
        }
    ])

    assert "[3] a.md 第 1 页" in text
    assert "内容" in text