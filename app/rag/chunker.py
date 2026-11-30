def split_text(text: str, chunk_size: int = 500, overlap: int = 80) -> list[str]:
    """按字符切分，适合中文 MVP。"""
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must be in [0, chunk_size)")

    text = (text or "").strip()
    if not text:
        return []

    chunks = []
    start = 0

    while start < len(text):
        end = min(start + chunk_size, len(text))
        chunk = text[start:end].strip()

        if len(chunk) >= 30:
            chunks.append(chunk)

        if end == len(text):
            break

        start = end - overlap

    return chunks
