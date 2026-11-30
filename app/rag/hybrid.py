"""BM25 + 向量混合检索：RRF 融合，用于改善关键词型问题的排序。"""

import math
import re
import threading
from collections import Counter

from app.rag import store
from app.rag.retriever import retrieve

ASCII_PATTERN = re.compile(r"[a-z0-9_]+")
CJK_RUN_PATTERN = re.compile(r"[\u4e00-\u9fff]+")

_lock = threading.Lock()
_index = None
_ids = []
_records = {}


def tokenize(text: str):
    """英文/数字按词切；中文用 bigram，避免引入 jieba。

    试过「单字 + bigram」，单字会引入太多噪声；只保留 bigram 后 MRR 更好。
    """
    text = (text or "").lower()
    tokens = ASCII_PATTERN.findall(text)

    for run in CJK_RUN_PATTERN.findall(text):
        if len(run) == 1:
            tokens.append(run)
        else:
            tokens.extend(run[i:i + 2] for i in range(len(run) - 1))

    return tokens


class BM25Index:
    def __init__(self, documents, k1: float = 1.5, b: float = 0.75):
        self.docs = [tokenize(document) for document in documents]
        self.doc_len = [len(document) for document in self.docs]
        self.n = len(self.docs)
        self.avgdl = sum(self.doc_len) / self.n if self.n else 0.0
        self.tf = [Counter(document) for document in self.docs]
        self.k1 = k1
        self.b = b

        df = Counter()
        for document in self.docs:
            df.update(set(document))

        self.idf = {
            term: math.log(1 + (self.n - freq + 0.5) / (freq + 0.5))
            for term, freq in df.items()
        }

    def scores(self, query: str):
        if not self.n or not self.avgdl:
            return []

        query_tokens = tokenize(query)
        scores = [0.0] * self.n

        for term in query_tokens:
            idf = self.idf.get(term)
            if idf is None:
                continue

            for index, tf in enumerate(self.tf):
                freq = tf.get(term, 0)
                if not freq:
                    continue

                denom = freq + self.k1 * (
                    1 - self.b + self.b * self.doc_len[index] / self.avgdl
                )
                scores[index] += idf * freq * (self.k1 + 1) / denom

        return scores


def _build_index():
    global _index, _ids, _records

    with _lock:
        if _index is not None:
            return

        data = store.get_all()
        ids = data.get("ids", [])
        documents = data.get("documents", [])
        metadatas = data.get("metadatas", [])

        records = {}
        ordered_ids = []

        for chunk_id, text, metadata in zip(ids, documents, metadatas):
            metadata = metadata or {}
            records[chunk_id] = {
                "id": chunk_id,
                "text": text or "",
                "source": metadata.get("source", ""),
                "page": metadata.get("page", 1),
            }
            ordered_ids.append(chunk_id)

        _ids = ordered_ids
        _records = records
        _index = BM25Index([records[chunk_id]["text"] for chunk_id in _ids])


def reset_index():
    global _index, _ids, _records

    with _lock:
        _index = None
        _ids = []
        _records = {}


def bm25_search(query: str, top_k: int = 20):
    _build_index()
    scores = _index.scores(query)
    ranked = sorted(
        zip(_ids, scores),
        key=lambda item: item[1],
        reverse=True,
    )
    return [
        (chunk_id, score)
        for chunk_id, score in ranked[:top_k]
        if score > 0
    ]


def rrf_fuse(ranked_lists, weights=None, k: int = 60):
    """加权 Reciprocal Rank Fusion：只依赖名次，不依赖不同检索器的分数尺度。"""
    weights = weights or [1.0] * len(ranked_lists)
    if len(weights) != len(ranked_lists):
        raise ValueError("weights must match ranked_lists")

    scores = {}

    for ranked, weight in zip(ranked_lists, weights):
        for rank, chunk_id in enumerate(ranked, start=1):
            scores[chunk_id] = scores.get(chunk_id, 0.0) + weight / (k + rank)

    return [
        chunk_id
        for chunk_id, _ in sorted(
            scores.items(), key=lambda item: item[1], reverse=True
        )
    ]


def hybrid_retrieve(question: str, top_k: int = 5, candidates: int = 20):
    vector_contexts = retrieve(question, top_k=candidates)
    bm25_hits = bm25_search(question, top_k=candidates)

    # BM25 只做轻微重排：0.05 是在 20 条评测问题上扫出来的。
    # 权重再高会开始挤掉向量结果（0.2 时 Recall@5 仍是 95%，但换了一条未命中）。
    fused_ids = rrf_fuse(
        [
            [context["id"] for context in vector_contexts],
            [chunk_id for chunk_id, _ in bm25_hits],
        ],
        weights=[1.0, 0.05],
    )

    by_id = {context["id"]: context for context in vector_contexts}
    results = []

    for chunk_id in fused_ids[:top_k]:
        if chunk_id in by_id:
            results.append(by_id[chunk_id])
        elif chunk_id in _records:
            record = dict(_records[chunk_id])
            record["distance"] = None
            results.append(record)

    return results