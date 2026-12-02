"""答案评测：生成回答，用 LLM judge 对照 gold_answer 打分，并检查引用。

用法：
    python scripts/evaluate_answers.py --limit 3
    python scripts/evaluate_answers.py --json-out data/eval/answers.json
    python scripts/evaluate_answers.py --no-judge
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from app.config import (  # noqa: E402
    REFUSAL_DISTANCE,
    RERANK_CANDIDATES,
    RERANK_ENABLED,
    RETRIEVAL_MODE,
)
from app.rag.chat import answer  # noqa: E402
from app.rag.hybrid import hybrid_retrieve  # noqa: E402
from app.rag.rerank import rerank_contexts  # noqa: E402
from app.rag.citations import (  # noqa: E402
    assign_citations,
    extract_citation_ids,
    sanitize_citations,
)
from app.rag.judge import judge_answer  # noqa: E402
from app.rag.policy import REFUSAL_MESSAGE, should_refuse  # noqa: E402
from app.rag.retriever import retrieve  # noqa: E402

DEFAULT_FILE = ROOT / "data/eval/questions.jsonl"


def load_answerable(path: Path):
    rows = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    return [
        row for row in rows
        if row.get("type", "answerable") == "answerable"
        and row.get("gold_answer")
    ]


def evaluate_one(
    row,
    k: int,
    use_judge: bool,
    mode: str = "vector",
    use_rerank: bool = False,
):
    question = row["question"]
    candidate_k = RERANK_CANDIDATES if use_rerank else k

    if mode == "hybrid":
        contexts = hybrid_retrieve(question, top_k=candidate_k)
    else:
        contexts = retrieve(question, top_k=candidate_k)

    if use_rerank:
        contexts = rerank_contexts(question, contexts, top_k=k)

    if should_refuse(contexts, REFUSAL_DISTANCE):
        return {
            "question": question,
            "refused": True,
            "answer": REFUSAL_MESSAGE,
            "citations": [],
            "invalid_citations": [],
            "has_citation": False,
            "score": None,
            "verdict": "refused",
            "citation_supported": False,
            "reason": "检索分数低于阈值，未调用大模型",
        }

    contexts, sources = assign_citations(contexts)
    answer_text = answer(question, contexts, stream=False) or ""
    valid_ids = {source["index"] for source in sources}

    raw_citations = extract_citation_ids(answer_text)
    raw_invalid = sorted(set(raw_citations) - valid_ids)

    # 记录原始越界引用后清掉，保证最终输出只带真实来源编号
    answer_text = sanitize_citations(answer_text, valid_ids)
    citations = extract_citation_ids(answer_text)
    invalid = sorted(set(citations) - valid_ids)

    result = {
        "question": question,
        "refused": False,
        "answer": answer_text,
        "citations": citations,
        "raw_citations": raw_citations,
        "raw_invalid_citations": raw_invalid,
        "invalid_citations": invalid,
        "has_citation": bool(citations),
        "score": None,
        "verdict": None,
        "citation_supported": None,
        "reason": "",
    }

    if use_judge:
        judged = judge_answer(
            question,
            row["gold_answer"],
            answer_text,
            contexts,
        )
        result.update(judged)

    return result


def summarize(results, use_judge):
    answered = [item for item in results if not item.get("error") and not item["refused"]]
    refused = [item for item in results if item.get("refused")]
    errors = [item for item in results if item.get("error")]
    judged = [item for item in answered if item.get("score") is not None]

    def rate(count, total):
        return count / total if total else 0.0

    return {
        "total": len(results),
        "answered": len(answered),
        "refused": len(refused),
        "errors": len(errors),
        "avg_score": (
            sum(item["score"] for item in judged) / len(judged)
            if judged else None
        ),
        "correct_rate": rate(
            sum(item["verdict"] == "correct" for item in answered),
            len(answered),
        ),
        "partial_rate": rate(
            sum(item["verdict"] == "partial" for item in answered),
            len(answered),
        ),
        "incorrect_rate": rate(
            sum(item["verdict"] == "incorrect" for item in answered),
            len(answered),
        ),
        "citation_presence_rate": rate(
            sum(item["has_citation"] for item in answered),
            len(answered),
        ),
        "citation_validity_rate": rate(
            sum(
                item["has_citation"] and not item["invalid_citations"]
                for item in answered
            ),
            len(answered),
        ),
        "raw_invalid_count": sum(
            len(item.get("raw_invalid_citations", []))
            for item in answered
        ),
        "citation_supported_rate": (
            rate(
                sum(bool(item["citation_supported"]) for item in judged),
                len(judged),
            )
            if use_judge and judged else None
        ),
    }


def print_summary(summary, results, use_judge, mode, use_rerank):
    print(
        f"== 答案评测（mode={mode}, rerank={use_rerank}）=="
    )
    print(
        f"总数 {summary['total']}，回答 {summary['answered']}，"
        f"拒答 {summary['refused']}，错误 {summary['errors']}"
    )
    if use_judge:
        avg = summary["avg_score"]
        print(f"平均分：{avg:.2f} / 5" if avg is not None else "平均分：-")
        print(
            f"correct {summary['correct_rate']:.1%}，"
            f"partial {summary['partial_rate']:.1%}，"
            f"incorrect {summary['incorrect_rate']:.1%}"
        )
    print(f"回答包含引用：{summary['citation_presence_rate']:.1%}")
    print(f"引用编号有效（清理后）：{summary['citation_validity_rate']:.1%}")
    if summary["raw_invalid_count"]:
        print(f"原始回答越界引用：{summary['raw_invalid_count']} 处（已清理）")
    if summary["citation_supported_rate"] is not None:
        print(f"引用被资料支持：{summary['citation_supported_rate']:.1%}")
    print()

    print("== 逐条 ==")
    for item in results:
        if item.get("error"):
            print(f"[error] {item['question']}\n        {item['error']}")
            continue

        if item["refused"]:
            print(f"[refused] {item['question']}")
            continue

        score = f"{item['score']}/5" if item["score"] is not None else "-"
        invalid = (
            f" invalid={item['invalid_citations']}"
            if item["invalid_citations"] else ""
        )
        raw_invalid = (
            f" raw_invalid={item['raw_invalid_citations']}"
            if item.get("raw_invalid_citations") else ""
        )
        print(
            f"[{score} {item['verdict']}] {item['question']}"
            f"  citations={item['citations']}{invalid}{raw_invalid}"
        )
        if item.get("reason"):
            print(f"        {item['reason']}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--no-judge", action="store_true")
    parser.add_argument(
        "--mode",
        choices=["vector", "hybrid"],
        default=RETRIEVAL_MODE,
    )
    parser.add_argument("--no-rerank", action="store_true")
    parser.add_argument("--rerank", action="store_true")
    parser.add_argument("--json-out", type=Path, default=None)
    args = parser.parse_args()

    rows = load_answerable(args.file)
    if args.limit:
        rows = rows[: args.limit]

    use_rerank = (RERANK_ENABLED or args.rerank) and not args.no_rerank
    results = []
    for row in rows:
        try:
            results.append(
                evaluate_one(
                    row,
                    args.k,
                    not args.no_judge,
                    args.mode,
                    use_rerank,
                )
            )
        except Exception as exc:  # 单条失败不影响整批
            results.append({
                "question": row["question"],
                "error": f"{type(exc).__name__}: {exc}",
            })

    summary = summarize(results, not args.no_judge)
    print_summary(
        summary,
        results,
        not args.no_judge,
        args.mode,
        use_rerank,
    )

    if args.json_out:
        payload = {
            "config": {
                "k": args.k,
                "mode": args.mode,
                "rerank": use_rerank,
                "refusal_distance": REFUSAL_DISTANCE,
                "judge": not args.no_judge,
            },
            "summary": summary,
            "results": results,
        }
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"\nJSON 报告已写入：{args.json_out}")


if __name__ == "__main__":
    main()