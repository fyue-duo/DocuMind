"""引用编号：同一页的多个片段共享一个编号，保证 Prompt 和前端展示一致。"""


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