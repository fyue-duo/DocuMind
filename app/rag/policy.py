"""拒答策略：检索结果不够相关时不调用大模型，直接返回固定话术。"""

REFUSAL_MESSAGE = "资料中没有找到相关信息，无法根据现有文档回答。"


def should_refuse(contexts, max_distance: float) -> bool:
    """检索结果的最小距离超过阈值（或没有结果）时拒答。

    Chroma 的 cosine distance 越小越相似；距离为 None 视为不可用。
    """
    if not contexts:
        return True

    distances = [
        float(context["distance"])
        for context in contexts
        if context.get("distance") is not None
    ]
    if not distances:
        return True

    return min(distances) > max_distance