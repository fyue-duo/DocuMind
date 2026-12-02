from pathlib import Path

import pymupdf

from app.config import MAX_DOC_CHARS, MAX_PDF_PAGES
from app.rag.chunker import split_text


def parse_file(path: Path):
    """返回 [(page_no, text), ...]"""
    suffix = path.suffix.lower()

    if suffix == ".pdf":
        pages = []
        total_chars = 0

        with pymupdf.open(path) as doc:
            if doc.needs_pass:
                raise ValueError("暂不支持加密 PDF")

            if doc.page_count > MAX_PDF_PAGES:
                raise ValueError(
                    f"PDF 页数不能超过 {MAX_PDF_PAGES} 页"
                )

            for i, page in enumerate(doc, start=1):
                text = page.get_text("text")
                total_chars += len(text)

                if total_chars > MAX_DOC_CHARS:
                    raise ValueError(
                        f"文档文本不能超过 {MAX_DOC_CHARS} 字符"
                    )

                if text.strip():
                    pages.append((i, text))

        return pages

    if suffix in (".md", ".txt"):
        text = path.read_text(encoding="utf-8", errors="ignore")
        if len(text) > MAX_DOC_CHARS:
            raise ValueError(
                f"文档文本不能超过 {MAX_DOC_CHARS} 字符"
            )
        return [(1, text)]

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
