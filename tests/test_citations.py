from app.rag.citations import assign_citations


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