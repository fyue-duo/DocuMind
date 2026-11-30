import logging

import chromadb

from app.config import CHROMA_DIR, COLLECTION_NAME

logger = logging.getLogger(__name__)

_client = chromadb.PersistentClient(path=CHROMA_DIR)
_collection = _client.get_or_create_collection(
    name=COLLECTION_NAME,
    metadata={"hnsw:space": "cosine"},
    embedding_function=None,
)


def add_chunks(ids, texts, embeddings, metadatas):
    _collection.add(
        ids=ids,
        documents=texts,
        embeddings=embeddings,
        metadatas=metadatas,
    )


def upsert_chunks(ids, texts, embeddings, metadatas):
    """覆盖同一 id 的旧片段，避免重新上传时先删后写造成空窗。"""
    _collection.upsert(
        ids=ids,
        documents=texts,
        embeddings=embeddings,
        metadatas=metadatas,
    )


def get_source_ids(source: str):
    """返回某个文档当前所有 chunk id，用于清理重新入库后多余的旧片段。"""
    result = _collection.get(where={"source": source}, include=[])
    return result.get("ids", [])


def get_all():
    """返回全部片段，供 BM25 建索引。"""
    return _collection.get(include=["documents", "metadatas"])


def delete_ids(ids):
    if ids:
        _collection.delete(ids=ids)


def query(query_embedding, n_results=5):
    return _collection.query(
        query_embeddings=[query_embedding],
        n_results=n_results,
        include=["documents", "metadatas", "distances"],
    )


def delete_source(source: str):
    try:
        _collection.delete(where={"source": source})
    except Exception as exc:
        logger.warning("删除文档片段失败 source=%s: %s", source, exc)


def count():
    return _collection.count()


def reset():
    global _collection
    _client.delete_collection(COLLECTION_NAME)
    _collection = _client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
        embedding_function=None,
    )
