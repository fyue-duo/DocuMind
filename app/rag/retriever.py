from app.rag.embedder import embed_texts
from app.rag import store


def retrieve(question: str, top_k: int = 5):
    vector = embed_texts([question])[0]
    result = store.query(vector, n_results=top_k)

    ids = result.get("ids", [[]])[0]
    docs = result.get("documents", [[]])[0]
    metas = result.get("metadatas", [[]])[0]
    distances = result.get("distances", [[]])[0]

    contexts = []

    for chunk_id, text, meta, distance in zip(ids, docs, metas, distances):
        contexts.append({
            "id": chunk_id,
            "text": text,
            "source": meta.get("source", ""),
            "page": meta.get("page", 1),
            "distance": distance,
        })

    return contexts
