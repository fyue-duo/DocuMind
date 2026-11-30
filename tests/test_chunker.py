import pytest

from app.rag.chunker import split_text


def test_empty_text():
    assert split_text("") == []
    assert split_text("   ") == []


def test_chunk_size():
    text = "a" * 1200
    chunks = split_text(text, chunk_size=500, overlap=80)

    assert len(chunks) >= 3
    assert all(len(chunk) <= 500 for chunk in chunks)


def test_short_text():
    chunks = split_text("这是一段足够长的测试文本。" * 10, chunk_size=500, overlap=80)

    assert len(chunks) == 1


def test_overlap_must_be_smaller_than_chunk_size():
    # overlap >= chunk_size 会让起始位置不前进，导致死循环
    with pytest.raises(ValueError):
        split_text("a" * 100, chunk_size=50, overlap=50)


def test_chunk_size_must_be_positive():
    with pytest.raises(ValueError):
        split_text("abc", chunk_size=0)
