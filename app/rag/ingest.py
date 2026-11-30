from pathlib import Path

import pymupdf

from app.rag.chunker import split_text


def parse_file(path: Path):
    """返回 [(page_no, text), ...]"""
    suffix = path.suffix.lower()

    if suffix == ".pdf":
        pages = []
        with pymupdf.open(path) as doc:
            for i, page in enumerate(doc, start=1):
                text = page.get_text("text")
                if text.strip():
                    pages.append((i, text))
        return pages

    if suffix in (".md", ".txt"):
        return [(1, path.read_text(encoding="utf-8", errors="ignore"))]

    return []


def build_chunks(path: Path, source: str | None = None):
    source = source or path.name
    ids, texts, metas = [], [], []

    for page_no, page_text in parse_file(path):
        for idx, chunk in enumerate(split_text(page_text)):
            ids.append(f"{source}#p{page_no}#c{idx}")
            texts.append(chunk)
            metas.append({
                "source": source,
                "page": page_no,
                "chunk": idx,
            })

    return ids, texts, metas
