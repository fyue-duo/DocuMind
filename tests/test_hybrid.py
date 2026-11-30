from app.rag import hybrid
from app.rag.hybrid import BM25Index, rrf_fuse, tokenize


def test_tokenize_keeps_ascii_and_chinese_bigrams():
    tokens = tokenize("存储 v2 迁移")

    assert "v2" in tokens
    assert "存储" in tokens
    assert "迁移" in tokens
    # 单字噪声太大，只保留 bigram
    assert "存" not in tokens


def test_bm25_ranks_matching_document_first():
    index = BM25Index([
        "存储 v2 迁移顺序",
        "日历 42 格",
        "AI 云函数配额",
    ])

    scores = index.scores("迁移顺序")

    assert scores[0] > scores[1]
    assert scores[0] > scores[2]


def test_rrf_fuse_prefers_documents_in_both_lists():
    fused = rrf_fuse([["a", "b", "c"], ["c", "a", "d"]])

    assert fused[:2] == ["a", "c"]


def test_rrf_fuse_handles_empty_lists():
    assert rrf_fuse([[], []]) == []


def test_rrf_fuse_respects_weights():
    # 权重为 0 时，BM25 列表不应影响排序
    fused = rrf_fuse([["a", "b"], ["b", "a"]], weights=[1.0, 0.0])

    assert fused == ["a", "b"]


def test_hybrid_retrieve_maps_bm25_only_result(monkeypatch):
    vector_context = {
        "id": "v1",
        "text": "向量结果",
        "source": "a.md",
        "page": 1,
        "distance": 0.2,
    }

    monkeypatch.setattr(
        hybrid, "retrieve", lambda question, top_k=20: [vector_context]
    )
    monkeypatch.setattr(
        hybrid, "bm25_search", lambda question, top_k=20: [("b1", 3.0)]
    )
    monkeypatch.setattr(hybrid, "_records", {
        "b1": {
            "id": "b1",
            "text": "BM25 结果",
            "source": "b.md",
            "page": 2,
        }
    })

    results = hybrid.hybrid_retrieve("问题", top_k=2)

    assert [item["id"] for item in results] == ["v1", "b1"]
    assert results[1]["distance"] is None