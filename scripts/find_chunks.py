import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import chromadb

from app.config import CHROMA_DIR, COLLECTION_NAME

keywords = sys.argv[1:]

client = chromadb.PersistentClient(path=CHROMA_DIR)
collection = client.get_collection(COLLECTION_NAME, embedding_function=None)
data = collection.get(include=["documents"])

for chunk_id, text in zip(data["ids"], data["documents"]):
    text = text or ""
    if any(keyword in text for keyword in keywords):
        preview = text.replace("\n", " ")[:350]
        print(chunk_id)
        print("   ", preview)
