import pytest
from fastapi.testclient import TestClient

from app import main


@pytest.fixture
def upload_env(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DOCS_DIR", tmp_path)
    pending = tmp_path / "pending"
    pending.mkdir()
    monkeypatch.setattr(main, "PENDING_DIR", pending)
    monkeypatch.setattr(main.jobs, "DB_PATH", str(tmp_path / "jobs.db"))
    main.jobs.reset()
    monkeypatch.setattr(
        main,
        "embed_texts",
        lambda texts: [[0.1, 0.2] for _ in texts],
    )

    calls = {"old_ids": [], "upsert": [], "delete_ids": []}
    monkeypatch.setattr(
        main.store, "get_source_ids", lambda source: calls["old_ids"]
    )
    monkeypatch.setattr(
        main.store,
        "upsert_chunks",
        lambda ids, texts, embeddings, metas: calls["upsert"].append(ids),
    )
    monkeypatch.setattr(
        main.store, "delete_ids", lambda ids: calls["delete_ids"].append(ids)
    )

    return (
        TestClient(main.app, raise_server_exceptions=False),
        tmp_path,
        pending,
        calls,
    )


def upload(tc, content):
    return tc.post(
        "/api/documents",
        files={"file": ("demo.md", content, "text/markdown")},
    )


def test_upload_writes_file_and_index(upload_env):
    tc, docs_dir, pending, calls = upload_env
    content = ("# 标题\n\n" + "这是正文。" * 100).encode("utf-8")

    res = upload(tc, content)

    assert res.status_code == 202
    job_id = res.json()["job_id"]
    job = tc.get(f"/api/jobs/{job_id}").json()

    assert job["status"] == "done"
    assert job["chunks"] >= 1
    assert (docs_dir / "demo.md").exists()
    assert calls["upsert"]
    assert not list(pending.glob("*"))


def test_upload_deletes_stale_chunks(upload_env):
    tc, docs_dir, pending, calls = upload_env
    calls["old_ids"] = ["demo.md#p1#c0", "demo.md#p1#c99"]
    content = ("# 标题\n\n" + "这是正文。" * 100).encode("utf-8")

    res = upload(tc, content)
    job_id = res.json()["job_id"]
    job = tc.get(f"/api/jobs/{job_id}").json()

    assert res.status_code == 202
    assert job["status"] == "done"
    assert calls["delete_ids"] == [["demo.md#p1#c99"]]


def test_embedding_failure_keeps_old_data(upload_env, monkeypatch):
    tc, docs_dir, pending, calls = upload_env
    old_path = docs_dir / "demo.md"
    old_path.write_text("旧内容", encoding="utf-8")

    def boom(texts):
        raise RuntimeError("embedding service down")

    monkeypatch.setattr(main, "embed_texts", boom)
    content = ("# 新标题\n\n" + "新正文。" * 100).encode("utf-8")

    res = upload(tc, content)
    job_id = res.json()["job_id"]
    job = tc.get(f"/api/jobs/{job_id}").json()

    assert res.status_code == 202
    assert job["status"] == "failed"
    assert old_path.read_text(encoding="utf-8") == "旧内容"
    assert calls["upsert"] == []
    assert not list(pending.glob("*"))


def test_unknown_job_returns_404(tmp_path, monkeypatch):
    monkeypatch.setattr(main.jobs, "DB_PATH", str(tmp_path / "jobs.db"))
    main.jobs.reset()

    client = TestClient(main.app)
    assert client.get("/api/jobs/does-not-exist").status_code == 404