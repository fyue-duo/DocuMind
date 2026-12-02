"""SQLite 入库任务表：单机持久化，重启后任务状态还在。"""

import sqlite3
import threading
import time
import uuid
from pathlib import Path

from app.config import JOBS_DB

DB_PATH = JOBS_DB
MAX_JOBS = 100

_lock = threading.Lock()

_SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    job_id TEXT PRIMARY KEY,
    filename TEXT NOT NULL,
    status TEXT NOT NULL,
    chunks INTEGER NOT NULL DEFAULT 0,
    error TEXT NOT NULL DEFAULT '',
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
)
"""


def _connect():
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=5)
    conn.row_factory = sqlite3.Row
    conn.execute(_SCHEMA)
    conn.commit()
    return conn


def _row_to_dict(row):
    return dict(row) if row else None


def create(filename: str) -> dict:
    job_id = uuid.uuid4().hex
    now = time.time()

    with _lock:
        conn = _connect()
        try:
            conn.execute(
                "INSERT INTO jobs "
                "(job_id, filename, status, chunks, error, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (job_id, filename, "queued", 0, "", now, now),
            )
            conn.execute(
                "DELETE FROM jobs WHERE job_id IN ("
                "SELECT job_id FROM jobs ORDER BY created_at DESC "
                "LIMIT -1 OFFSET ?)",
                (MAX_JOBS,),
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM jobs WHERE job_id = ?",
                (job_id,),
            ).fetchone()
            return _row_to_dict(row)
        finally:
            conn.close()


def update(job_id: str, **fields):
    allowed = {"status", "chunks", "error"}
    values = {
        key: value for key, value in fields.items()
        if key in allowed
    }
    values["updated_at"] = time.time()

    assignments = ", ".join(f"{key} = ?" for key in values)
    params = list(values.values()) + [job_id]

    with _lock:
        conn = _connect()
        try:
            conn.execute(
                f"UPDATE jobs SET {assignments} WHERE job_id = ?",
                params,
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM jobs WHERE job_id = ?",
                (job_id,),
            ).fetchone()
            return _row_to_dict(row)
        finally:
            conn.close()


def get(job_id: str):
    with _lock:
        conn = _connect()
        try:
            row = conn.execute(
                "SELECT * FROM jobs WHERE job_id = ?",
                (job_id,),
            ).fetchone()
            return _row_to_dict(row)
        finally:
            conn.close()


def fail_stale():
    with _lock:
        conn = _connect()
        try:
            conn.execute(
                "UPDATE jobs SET status = ?, error = ?, updated_at = ? "
                "WHERE status IN ('queued', 'running')",
                ("failed", "服务重启，任务中断", time.time()),
            )
            conn.commit()
        finally:
            conn.close()


def reset():
    with _lock:
        conn = _connect()
        try:
            conn.execute("DELETE FROM jobs")
            conn.commit()
        finally:
            conn.close()