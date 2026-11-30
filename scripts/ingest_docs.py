import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.rag.embedder import embed_texts
from app.rag.ingest import build_chunks
from app.rag import store


def ingest_file(path: Path):
    store.delete_source(path.name)
    ids, texts, metas = build_chunks(path)

    if not texts:
        print(f"{path.name}: no text")
        return 0

    embeddings = embed_texts(texts)
    store.add_chunks(ids, texts, embeddings, metas)
    print(f"{path.name}: {len(texts)} chunks")
    return len(texts)


def main():
    docs_dir = Path("data/docs")
    total = 0

    for path in docs_dir.rglob("*"):
        if path.suffix.lower() in (".pdf", ".md", ".txt"):
            total += ingest_file(path)

    print(f"\nTotal chunks: {store.count()}")


if __name__ == "__main__":
    main()
