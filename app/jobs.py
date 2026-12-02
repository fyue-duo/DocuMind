"""轻量入库任务表：单进程内存实现，够 demo 和单机部署使用。"""

import threading
import time
import uuid
from collections import OrderedDict

MAX_JOBS = 100

_jobs = OrderedDict()
_lock = threading.Lock()


def _prune():
    while len(_jobs) > MAX_JOBS:
        _jobs.popitem(last=False)


def create(filename: str) -> dict:
    job_id = uuid.uuid4().hex
    now = time.time()
    job = {
        "job_id": job_id,
        "filename": filename,
        "status": "queued",
        "chunks": 0,
        "error": "",
        "created_at": now,
        "updated_at": now,
    }
    with _lock:
        _jobs[job_id] = job
        _prune()
        return dict(job)


def update(job_id: str, **fields):
    with _lock:
        job = _jobs.get(job_id)
        if job is None:
            return None
        job.update(fields)
        job["updated_at"] = time.time()
        return dict(job)


def get(job_id: str):
    with _lock:
        job = _jobs.get(job_id)
        return dict(job) if job else None


def reset():
    with _lock:
        _jobs.clear()