import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import chromadb

from app.config import CHROMA_DIR, COLLECTION_NAME

client = chromadb.PersistentClient(path=CHROMA_DIR)
collection = client.get_collection(COLLECTION_NAME, embedding_function=None)
data = collection.get(include=["documents"])

chunks = list(zip(data["ids"], data["documents"]))

pairs = [
    ("红豆日记的存储 v2 索引 key 叫什么？", "DIARY_INDEX_V2"),
    ("红豆日记为什么要把单 key 存储拆开？", "1MB"),
    ("存储 v2 的迁移顺序是什么？", "写每篇日记"),
    ("日历为什么固定生成 42 个格子？", "42 格"),
    ("今天没写日记，连续天数从哪天开始算？", "今天没记录"),
    ("备份恢复为什么是幂等的？", "幂等"),
    ("云函数如何限制每个用户的调用次数？", "openid"),
    ("图片为什么不能直接保存临时路径？", "USER_DATA_PATH"),
    ("写日记页为什么不做成 tab 页？", "不是 tab"),
    ("导入备份前有哪几层校验？", "10MB"),
    ("AI 云函数的密钥放在哪里？", "DEEPSEEK_API_KEY"),
    ("心情分析如何保证返回 JSON？", "json_object"),
    ("日记列表的置顶排序怎么实现？", "isPinned"),
    ("草稿是怎么保存的？", "saveDraft"),
    ("单元测试用的是什么框架？", "node:test"),
    ("如何防止坏备份污染本地数据？", "sanitizeDiary"),
    ("AI 聊天保留最近多少条上下文？", "最近 12 条"),
    ("备份导入的字段白名单是什么意思？", "字段白名单"),
    ("存储 v2 迁移过程中索引写失败会怎样？", "索引写失败时保留旧数据"),
    ("AI 云函数如何防止角色注入？", "只允许 `user / assistant`"),
]

output = ROOT / "data/eval/questions.jsonl"

existing = []
if output.exists():
    existing = [
        json.loads(line)
        for line in output.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

# 重跑脚本时保留手工维护的 gold_chunk_ids、gold_answer 和负样本
existing_by_question = {
    row["question"]: row for row in existing
}
negatives = [row for row in existing if row.get("type") == "unanswerable"]

rows = []
missing = []

for question, keyword in pairs:
    matched = None

    for chunk_id, text in chunks:
        if keyword.lower() in (text or "").lower():
            matched = chunk_id
            break

    if matched:
        # 已有题目优先保留人工确认过的 gold_chunk_ids
        row = dict(existing_by_question.get(question, {}))
        row["question"] = question
        row["type"] = "answerable"
        row.setdefault("gold_chunk_ids", [matched])
        rows.append(row)
    else:
        missing.append((question, keyword))

# 保留手工补充的 answerable 题目（例如从 candidates.jsonl 合并进来的）
pair_questions = {question for question, _ in pairs}
extras = [
    row for row in existing
    if row.get("type", "answerable") == "answerable"
    and row["question"] not in pair_questions
]
rows.extend(extras)
rows.extend(negatives)

output.write_text(
    "\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n",
    encoding="utf-8",
)

print(f"wrote {len(rows)} questions to {output}")

for question, keyword in missing:
    print("missing:", question, "->", keyword)