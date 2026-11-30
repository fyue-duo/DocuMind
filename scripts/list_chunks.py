import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import chromadb

from app.config import CHROMA_DIR, COLLECTION_NAME

client = chromadb.PersistentClient(path=CHROMA_DIR)
collection = client.get_collection(COLLECTION_NAME, embedding_function=None)
data = collection.get(include=["documents", "metadatas"])

for chunk_id, document, metadata in zip(
    data["ids"],
    data["documents"],
    data["metadatas"],
):
    preview = (document or "").replace("\n", " ")[:100]
    print(chunk_id, metadata, preview)
