import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.rag.retriever import retrieve


def evaluate(k: int = 5):
    path = ROOT / "data/eval/questions.jsonl"
    rows = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    hits = 0
    details = []

    for row in rows:
        contexts = retrieve(row["question"], top_k=k)
        retrieved_ids = [c["id"] for c in contexts]
        hit = any(gold in retrieved_ids for gold in row["gold_chunk_ids"])

        hits += int(hit)
        details.append({
            "question": row["question"],
            "retrieved": retrieved_ids,
            "gold": row["gold_chunk_ids"],
            "hit": hit,
        })

    recall = hits / len(rows) if rows else 0
    print(f"Recall@{k}: {recall:.2%} ({hits}/{len(rows)})")

    for item in details:
        print(("✓" if item["hit"] else "✗"), item["question"])
        if not item["hit"]:
            print("  retrieved:", item["retrieved"])
            print("  gold:     ", item["gold"])

    return recall


if __name__ == "__main__":
    evaluate()
