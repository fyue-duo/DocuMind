from app.rag.citations import (
    CitationStreamFilter,
    assign_citations,
    extract_citation_ids,
    sanitize_citations,
)


def test_same_page_shares_one_citation_index():
    contexts = [
        {"source": "a.md", "page": 1, "text": "第一段"},
        {"source": "a.md", "page": 1, "text": "第二段"},
        {"source": "b.md", "page": 2, "text": "第三段"},
    ]

    annotated, sources = assign_citations(contexts)

    assert [item["cite_id"] for item in annotated] == [1, 1, 2]
    assert sources == [
        {"index": 1, "source": "a.md", "page": 1},
        {"index": 2, "source": "b.md", "page": 2},
    ]


def test_assign_citations_does_not_mutate_input():
    contexts = [{"source": "a.md", "page": 1, "text": "x"}]

    assign_citations(contexts)

    assert "cite_id" not in contexts[0]


def test_extract_citation_ids():
    assert extract_citation_ids("见 [1] 和 [2]，重复 [1]") == [1, 2]
    assert extract_citation_ids("没有引用") == []
    assert extract_citation_ids("[10] 和 [2]") == [2, 10]


def test_sanitize_removes_unknown_ids():
    assert sanitize_citations("见 [0] 和 [1]", {1}) == "见  和 [1]"
    assert sanitize_citations("[2] 是唯一来源", {2}) == "[2] 是唯一来源"


def test_stream_filter_handles_split_citations():
    citation_filter = CitationStreamFilter({1})

    output = "".join(
        citation_filter.feed(token)
        for token in ["见 [", "0", "]，和 [", "1", "]"]
    )
    output += citation_filter.flush()

    assert output == "见 ，和 [1]"


def test_stream_filter_flushes_incomplete_tail():
    citation_filter = CitationStreamFilter({1})
    citation_filter.feed("结尾 [")

    assert citation_filter.flush() == "["