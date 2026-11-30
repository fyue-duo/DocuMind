"""引用编号：同一页的多个片段共享一个编号，保证 Prompt 和前端展示一致。"""

import re

CITATION_PATTERN = re.compile(r"\[(\d+)\]")
PARTIAL_CITATION_PATTERN = re.compile(r"\[(\d*)$")


def extract_citation_ids(text: str):
    """从回答里提取 [1] [2] 这样的引用编号，去重并排序。"""
    return sorted({int(value) for value in CITATION_PATTERN.findall(text or "")})


def sanitize_citations(text: str, valid_ids) -> str:
    """删除不在来源列表里的引用编号，例如模型编造的 [0]。"""
    valid = set(valid_ids)
    return CITATION_PATTERN.sub(
        lambda match: (
            match.group(0) if int(match.group(1)) in valid else ""
        ),
        text or "",
    )


class CitationStreamFilter:
    """流式过滤越界引用；会缓存末尾不完整的 [n]，等下一个 token。"""

    def __init__(self, valid_ids):
        self.valid = set(valid_ids)
        self.buffer = ""

    def feed(self, text: str) -> str:
        self.buffer += text or ""

        partial = PARTIAL_CITATION_PATTERN.search(self.buffer)
        cut = partial.start() if partial else len(self.buffer)
        ready, self.buffer = self.buffer[:cut], self.buffer[cut:]

        return self._clean(ready)

    def flush(self) -> str:
        ready, self.buffer = self.buffer, ""
        return self._clean(ready)

    def _clean(self, text: str) -> str:
        return CITATION_PATTERN.sub(
            lambda match: (
                match.group(0) if int(match.group(1)) in self.valid else ""
            ),
            text,
        )


def assign_citations(contexts):
    """给每个 chunk 分配稳定的引用编号，并返回去重后的来源列表。

    返回的 sources 顺序与 Prompt 中的编号一致：
    [{"index": 1, "source": "a.md", "page": 1}, ...]
    """
    sources = []
    index_by_key = {}
    annotated = []

    for context in contexts:
        item = dict(context)
        key = (item.get("source", ""), item.get("page", 1))

        if key not in index_by_key:
            index_by_key[key] = len(sources) + 1
            sources.append({
                "index": index_by_key[key],
                "source": key[0],
                "page": key[1],
            })

        item["cite_id"] = index_by_key[key]
        annotated.append(item)

    return annotated, sources