"""答案评测：用 LLM judge 对照标准答案打分，并检查引用是否被资料支持。"""

import json
import re
from functools import lru_cache

from openai import OpenAI

from app import usage
from app.config import (
    API_MAX_RETRIES,
    API_TIMEOUT_SECONDS,
    DASHSCOPE_API_KEY,
    DASHSCOPE_BASE_URL,
    JUDGE_MODEL,
)

JUDGE_SYSTEM = """你是严格的 RAG 答案评审员。只输出 JSON，不要输出 Markdown 或解释文字。"""

JUDGE_TEMPLATE = """请根据问题、标准答案、模型答案和检索资料，评估模型答案。

问题：
{question}

标准答案：
{gold_answer}

模型答案：
{model_answer}

检索资料：
{contexts}

评分标准：
5 = 关键事实与标准答案一致，引用能支持结论
4 = 基本正确，缺少次要细节
3 = 部分正确，有明显遗漏或轻微错误
2 = 大部分错误
1 = 错误、答非所问或编造

注意：
- 表达方式不同不扣分，只看关键事实。
- 如果标准答案存在，但模型回答“资料中没有找到”，判 incorrect。
- citation_supported 表示模型答案中的引用是否真的被对应资料支持；没有引用时为 false。

只返回这个 JSON：
{{"score": 1, "verdict": "correct|partial|incorrect", "citation_supported": true, "reason": "一句话理由"}}
"""


@lru_cache(maxsize=1)
def _client() -> OpenAI:
    if not DASHSCOPE_API_KEY:
        raise RuntimeError("DASHSCOPE_API_KEY 未配置")
    return OpenAI(
        api_key=DASHSCOPE_API_KEY,
        base_url=DASHSCOPE_BASE_URL,
        timeout=API_TIMEOUT_SECONDS,
        max_retries=API_MAX_RETRIES,
    )


def parse_judge_output(text: str):
    """解析 judge 的 JSON，容忍 ```json 代码块包裹。"""
    cleaned = (text or "").strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)

    data = json.loads(cleaned)
    score = int(data["score"])
    verdict = str(data["verdict"])

    if not 1 <= score <= 5:
        raise ValueError(f"score out of range: {score}")
    if verdict not in ("correct", "partial", "incorrect"):
        raise ValueError(f"invalid verdict: {verdict}")

    return {
        "score": score,
        "verdict": verdict,
        "citation_supported": bool(data.get("citation_supported", False)),
        "reason": str(data.get("reason", "")),
    }


def build_context_text(contexts):
    return "\n\n".join(
        f"[{context.get('cite_id', index + 1)}] "
        f"{context['source']} 第 {context['page']} 页\n{context['text']}"
        for index, context in enumerate(contexts)
    )


def judge_answer(question, gold_answer, model_answer, contexts):
    prompt = JUDGE_TEMPLATE.format(
        question=question,
        gold_answer=gold_answer,
        model_answer=model_answer,
        contexts=build_context_text(contexts),
    )

    response = _client().chat.completions.create(
        model=JUDGE_MODEL,
        messages=[
            {"role": "system", "content": JUDGE_SYSTEM},
            {"role": "user", "content": prompt},
        ],
        temperature=0,
        response_format={"type": "json_object"},
    )

    if getattr(response, "usage", None):
        usage.record_chat(
            getattr(response.usage, "prompt_tokens", 0),
            getattr(response.usage, "completion_tokens", 0),
        )

    return parse_judge_output(
        response.choices[0].message.content or ""
    )