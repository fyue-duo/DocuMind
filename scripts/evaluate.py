"""检索评测：Recall@k、MRR、top-1 距离分布与拒答阈值扫描。

用法：
    python scripts/evaluate.py
    python scripts/evaluate.py --k 5 --limit 5
    python scripts/evaluate.py --json-out data/eval/report.json
"""

import argparse
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from app.config import REFUSAL_DISTANCE, RETRIEVAL_MODE  # noqa: E402
from app.rag.eval_metrics import recall_at_k, reciprocal_rank  # noqa: E402
from app.rag.hybrid import hybrid_retrieve  # noqa: E402
from app.rag.retriever import retrieve  # noqa: E402

DEFAULT_FILE = ROOT / "data/eval/questions.jsonl"
DEFAULT_THRESHOLDS = [0.35, 0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70]


def load_rows(path: Path):
    rows = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    for row in rows:
        row.setdefault("type", "answerable")
        row.setdefault("gold_chunk_ids", [])
    return rows


def is_unanswerable(row) -> bool:
    return row.get("type") in ("unanswerable", "negative", "no_answer")


def distance_stats(values):
    if not values:
        return {"count": 0, "mean": None, "min": None, "max": None}
    return {
        "count": len(values),
        "mean": round(statistics.mean(values), 4),
        "min": round(min(values), 4),
        "max": round(max(values), 4),
    }


def evaluate(rows, k: int, mode: str = "vector"):
    results = []

    for row in rows:
        if mode == "hybrid":
            contexts = hybrid_retrieve(row["question"], top_k=k)
        else:
            contexts = retrieve(row["question"], top_k=k)
        retrieved_ids = [context["id"] for context in contexts]
        distance = contexts[0]["distance"] if contexts else None
        gold = row.get("gold_chunk_ids", [])
        hit = recall_at_k(retrieved_ids, gold, k)

        results.append({
            "question": row["question"],
            "type": row.get("type", "answerable"),
            "gold": gold,
            "retrieved": retrieved_ids,
            "top1_distance": distance,
            "hit": hit,
            "rr": reciprocal_rank(retrieved_ids, gold),
        })

    answerable = [item for item in results if not is_unanswerable(item)]
    unanswerable = [item for item in results if is_unanswerable(item)]

    hits = sum(item["hit"] for item in answerable)
    recall = hits / len(answerable) if answerable else 0.0
    mrr = (
        sum(item["rr"] for item in answerable) / len(answerable)
        if answerable
        else 0.0
    )

    answerable_distances = [
        item["top1_distance"]
        for item in answerable
        if item["top1_distance"] is not None
    ]
    unanswerable_distances = [
        item["top1_distance"]
        for item in unanswerable
        if item["top1_distance"] is not None
    ]

    return {
        "results": results,
        "answerable": answerable,
        "unanswerable": unanswerable,
        "recall": recall,
        "mrr": mrr,
        "hits": hits,
        "answerable_distances": answerable_distances,
        "unanswerable_distances": unanswerable_distances,
    }


def sweep(report, thresholds):
    answerable = report["answerable"]
    unanswerable = report["unanswerable"]
    rows = []

    for threshold in thresholds:
        refused_answerable = [
            item for item in answerable
            if item["top1_distance"] is None
            or item["top1_distance"] > threshold
        ]
        refused_unanswerable = [
            item for item in unanswerable
            if item["top1_distance"] is None
            or item["top1_distance"] > threshold
        ]
        selective_hits = [
            item for item in answerable
            if item["hit"]
            and item["top1_distance"] is not None
            and item["top1_distance"] <= threshold
        ]

        rows.append({
            "threshold": threshold,
            "answerable_refused": (
                len(refused_answerable) / len(answerable)
                if answerable else None
            ),
            "unanswerable_refused": (
                len(refused_unanswerable) / len(unanswerable)
                if unanswerable else None
            ),
            "selective_recall": (
                len(selective_hits) / len(answerable)
                if answerable else None
            ),
        })

    return rows


def format_percent(value):
    return "-" if value is None else f"{value:.1%}"


def print_report(path, k, report, thresholds, mode):
    answerable = report["answerable"]
    unanswerable = report["unanswerable"]

    print(f"数据集：{path}")
    print(
        f"问题数：{len(answerable) + len(unanswerable)}"
        f"（answerable={len(answerable)}, unanswerable={len(unanswerable)}）"
    )
    print()

    print(f"== 检索（answerable, k={k}, mode={mode}）==")
    print(f"Recall@{k}：{report['recall']:.2%} ({report['hits']}/{len(answerable)})")
    print(f"MRR：{report['mrr']:.3f}")

    misses = [item for item in answerable if not item["hit"]]
    if misses:
        print(f"未命中 {len(misses)} 条：")
        for item in misses:
            print(f"  x {item['question']}")
            print(f"    retrieved: {item['retrieved']}")
            print(f"    gold:      {item['gold']}")
    print()

    print("== top-1 距离 ==")
    print(f"answerable   : {distance_stats(report['answerable_distances'])}")
    print(f"unanswerable : {distance_stats(report['unanswerable_distances'])}")
    print()

    print("== 拒答阈值扫描 ==")
    if not unanswerable:
        print("没有 unanswerable 样本，跳过拒答指标。")
        return

    print("thr    answerable_refused  unanswerable_refused  selective_recall")
    for row in thresholds:
        mark = " *" if abs(row["threshold"] - REFUSAL_DISTANCE) < 1e-9 else ""
        print(
            f"{row['threshold']:.2f}   "
            f"{format_percent(row['answerable_refused']):>18}  "
            f"{format_percent(row['unanswerable_refused']):>20}  "
            f"{format_percent(row['selective_recall']):>16}{mark}"
        )
    print(f"\n* 当前 .env 的 REFUSAL_DISTANCE = {REFUSAL_DISTANCE}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument(
        "--mode",
        choices=["vector", "hybrid"],
        default=RETRIEVAL_MODE,
    )
    parser.add_argument("--json-out", type=Path, default=None)
    args = parser.parse_args()

    rows = load_rows(args.file)
    if args.limit:
        rows = rows[: args.limit]

    report = evaluate(rows, args.k, args.mode)
    thresholds = sweep(report, DEFAULT_THRESHOLDS)

    print_report(args.file, args.k, report, thresholds, args.mode)

    if args.json_out:
        payload = {
            "config": {
                "k": args.k,
                "mode": args.mode,
                "refusal_distance": REFUSAL_DISTANCE,
            },
            "dataset": {
                "file": str(args.file),
                "total": len(rows),
                "answerable": len(report["answerable"]),
                "unanswerable": len(report["unanswerable"]),
            },
            "retrieval": {
                "recall_at_k": report["recall"],
                "mrr": report["mrr"],
                "hits": report["hits"],
            },
            "distances": {
                "answerable": distance_stats(report["answerable_distances"]),
                "unanswerable": distance_stats(report["unanswerable_distances"]),
            },
            "sweep": thresholds,
            "results": report["results"],
        }
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"\nJSON 报告已写入：{args.json_out}")


if __name__ == "__main__":
    main()