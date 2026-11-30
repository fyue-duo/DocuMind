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
