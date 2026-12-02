import json
import logging
import threading
import time
from collections import defaultdict, deque
from pathlib import Path

from fastapi import (
    BackgroundTasks,
    Depends,
    FastAPI,
    File,
    Header,
    HTTPException,
    Request,
    UploadFile,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app import jobs, usage
from app.config import (
    ALLOWED_ORIGINS,
    API_TOKEN,
    RATE_LIMIT_PER_MINUTE,
    REFUSAL_DISTANCE,
    RERANK_CANDIDATES,
    RERANK_ENABLED,
    RETRIEVAL_MODE,
)
from app.rag import hybrid, store
from app.rag.chat import answer
from app.rag.citations import CitationStreamFilter, assign_citations
from app.rag.embedder import embed_texts
from app.rag.ingest import build_chunks
from app.rag.policy import REFUSAL_MESSAGE, should_refuse
from app.rag.rerank import rerank_contexts
from app.rag.retriever import retrieve
from app.rag.rewrite import rewrite_query

logger = logging.getLogger(__name__)

app = FastAPI(title="DocuMind")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type", "Authorization"],
)

DOCS_DIR = Path("data/docs")
DOCS_DIR.mkdir(parents=True, exist_ok=True)

PENDING_DIR = Path("data/pending")
PENDING_DIR.mkdir(parents=True, exist_ok=True)

# 进程重启后清掉没处理完的临时文件
for _stale in PENDING_DIR.glob("*"):
    try:
        _stale.unlink()
    except OSError:
        pass

jobs.fail_stale()

MAX_UPLOAD_BYTES = 20 * 1024 * 1024
MAX_QUESTION_CHARS = 2000

_rate_hits = defaultdict(deque)
_rate_lock = threading.Lock()


@app.middleware("http")
async def security_headers(request: Request, call_next):
    started = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - started) * 1000

    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault(
        "X-Process-Time-Ms",
        f"{elapsed_ms:.1f}",
    )
    return response


def require_token(authorization: str | None = Header(default=None)):
    """API_TOKEN 非空时要求 Bearer Token；本地 demo 留空即关闭。"""
    if not API_TOKEN:
        return
    if authorization != f"Bearer {API_TOKEN}":
        raise HTTPException(401, "需要有效的访问令牌")


def rate_limit(request: Request):
    if RATE_LIMIT_PER_MINUTE <= 0:
        return

    client_ip = request.client.host if request.client else "unknown"
    now = time.monotonic()

    with _rate_lock:
        hits = _rate_hits[client_ip]
        while hits and now - hits[0] >= 60:
            hits.popleft()

        if len(hits) >= RATE_LIMIT_PER_MINUTE:
            raise HTTPException(429, "请求过于频繁，请稍后再试")

        hits.append(now)

        # 防止 IP 无限增长；只保留最近一分钟有请求的 IP
        if len(_rate_hits) > 10000:
            stale = [
                ip for ip, values in _rate_hits.items()
                if not values or now - values[-1] > 60
            ]
            for ip in stale:
                del _rate_hits[ip]


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    question: str
    history: list[ChatMessage] = Field(default_factory=list)


@app.get("/api/health")
def health():
    return {"ok": True, "chunks": store.count()}


@app.get("/api/stats")
def stats(_token: None = Depends(require_token)):
    return usage.snapshot()


@app.get("/api/documents")
def list_documents(
    _token: None = Depends(require_token),
    _rate: None = Depends(rate_limit),
):
    files = []
    for path in DOCS_DIR.iterdir():
        if (
            path.is_file()
            and path.suffix.lower() in (".pdf", ".md", ".txt")
            and not path.name.startswith(".")
        ):
            files.append({"name": path.name, "size": path.stat().st_size})
    return {"documents": files}


def process_upload(job_id: str, tmp_path: Path, filename: str):
    started = time.perf_counter()
    jobs.update(job_id, status="running")

    try:
        ids, texts, metas = build_chunks(
            tmp_path,
            source=filename,
        )
        if not texts:
            raise ValueError("没有从文档中解析到文本")

        embeddings = embed_texts(texts)
        old_ids = store.get_source_ids(filename)

        tmp_path.replace(DOCS_DIR / filename)
        store.upsert_chunks(ids, texts, embeddings, metas)

        new_ids = set(ids)
        stale_ids = [old_id for old_id in old_ids if old_id not in new_ids]
        store.delete_ids(stale_ids)
        hybrid.reset_index()

        elapsed_ms = (time.perf_counter() - started) * 1000
        jobs.update(job_id, status="done", chunks=len(texts))
        logger.info(
            "ingest done file=%s chunks=%d elapsed_ms=%.1f",
            filename,
            len(texts),
            elapsed_ms,
        )
    except ValueError as exc:
        logger.warning("ingest failed file=%s: %s", filename, exc)
        jobs.update(job_id, status="failed", error=str(exc))
    except Exception as exc:
        logger.warning("ingest failed file=%s: %s", filename, exc)
        jobs.update(
            job_id,
            status="failed",
            error="文档解析失败，请检查文件格式",
        )
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


@app.post("/api/documents", status_code=202)
def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    _token: None = Depends(require_token),
    _rate: None = Depends(rate_limit),
):
    filename = Path(file.filename or "").name
    suffix = Path(filename).suffix.lower()

    if not filename or Path(filename).name != filename:
        raise HTTPException(400, "文件名不合法")
    if suffix not in (".pdf", ".md", ".txt"):
        raise HTTPException(400, "只支持 PDF / Markdown / TXT")

    job = jobs.create(filename)
    job_id = job["job_id"]
    tmp_path = PENDING_DIR / f"{job_id}{suffix}"

    try:
        size = 0
        with tmp_path.open("wb") as f:
            while chunk := file.file.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_UPLOAD_BYTES:
                    raise HTTPException(413, "文件不能超过 20MB")
                f.write(chunk)
    except HTTPException as exc:
        jobs.update(job_id, status="failed", error=str(exc.detail))
        if tmp_path.exists():
            tmp_path.unlink()
        raise
    except Exception as exc:
        logger.warning("保存上传文件失败 %s: %s", filename, exc)
        jobs.update(job_id, status="failed", error="保存上传文件失败")
        if tmp_path.exists():
            tmp_path.unlink()
        raise HTTPException(400, "保存上传文件失败") from exc

    background_tasks.add_task(
        process_upload,
        job_id,
        tmp_path,
        filename,
    )

    return JSONResponse(
        status_code=202,
        content={
            "job_id": job_id,
            "status": "queued",
            "filename": filename,
        },
    )


@app.get("/api/jobs/{job_id}")
def get_job(
    job_id: str,
    _token: None = Depends(require_token),
):
    job = jobs.get(job_id)
    if job is None:
        raise HTTPException(404, "任务不存在")
    return job


@app.delete("/api/documents/{filename}")
def delete_document(
    filename: str,
    _token: None = Depends(require_token),
    _rate: None = Depends(rate_limit),
):
    if Path(filename).name != filename:
        raise HTTPException(400, "文件名不合法")

    path = DOCS_DIR / filename
    if not path.exists():
        raise HTTPException(404, "文件不存在")

    path.unlink()
    store.delete_source(filename)
    hybrid.reset_index()
    return {"deleted": filename}


@app.post("/api/chat")
def chat(
    req: ChatRequest,
    _token: None = Depends(require_token),
    _rate: None = Depends(rate_limit),
):
    question = req.question.strip()
    if not question:
        raise HTTPException(400, "问题不能为空")
    if len(question) > MAX_QUESTION_CHARS:
        raise HTTPException(400, f"问题不能超过 {MAX_QUESTION_CHARS} 字")

    history = [item.model_dump() for item in req.history][-12:]
    search_query = (
        rewrite_query(question, history) if history else question
    )[:MAX_QUESTION_CHARS]

    candidate_k = RERANK_CANDIDATES if RERANK_ENABLED else 5
    retrieval_started = time.perf_counter()

    if RETRIEVAL_MODE == "hybrid":
        contexts = hybrid.hybrid_retrieve(search_query, top_k=candidate_k)
    else:
        contexts = retrieve(search_query, top_k=candidate_k)

    if RERANK_ENABLED:
        contexts = rerank_contexts(search_query, contexts, top_k=5)

    refused = should_refuse(contexts, REFUSAL_DISTANCE)

    logger.info(
        "chat retrieval mode=%s rerank=%s contexts=%d refused=%s "
        "history=%d retrieval_ms=%.1f",
        RETRIEVAL_MODE,
        RERANK_ENABLED,
        len(contexts),
        refused,
        len(history),
        (time.perf_counter() - retrieval_started) * 1000,
    )

    if refused:
        contexts, sources = [], []
    else:
        contexts, sources = assign_citations(contexts)

    def event_stream():
        llm_started = time.perf_counter()
        try:
            if sources:
                yield f"data: {json.dumps({'type': 'sources', 'sources': sources}, ensure_ascii=False)}\n\n"

            if refused:
                yield f"data: {json.dumps({'type': 'token', 'content': REFUSAL_MESSAGE}, ensure_ascii=False)}\n\n"
                yield "data: [DONE]\n\n"
                return

            citation_filter = CitationStreamFilter(
                {source["index"] for source in sources}
            )

            for token in answer(
                question,
                contexts,
                stream=True,
                history=history,
            ):
                cleaned = citation_filter.feed(token)
                if cleaned:
                    yield f"data: {json.dumps({'type': 'token', 'content': cleaned}, ensure_ascii=False)}\n\n"

            tail = citation_filter.flush()
            if tail:
                yield f"data: {json.dumps({'type': 'token', 'content': tail}, ensure_ascii=False)}\n\n"

            yield "data: [DONE]\n\n"
        finally:
            logger.info(
                "chat stream done llm_ms=%.1f",
                (time.perf_counter() - llm_started) * 1000,
            )

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


app.mount("/", StaticFiles(directory="frontend", html=True), name="frontend")
