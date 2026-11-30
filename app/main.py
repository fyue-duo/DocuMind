import json
import uuid
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.config import REFUSAL_DISTANCE, RETRIEVAL_MODE
from app.rag import hybrid, store
from app.rag.chat import answer
from app.rag.citations import CitationStreamFilter, assign_citations
from app.rag.embedder import embed_texts
from app.rag.ingest import build_chunks
from app.rag.policy import REFUSAL_MESSAGE, should_refuse
from app.rag.retriever import retrieve

app = FastAPI(title="DocuMind")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

DOCS_DIR = Path("data/docs")
DOCS_DIR.mkdir(parents=True, exist_ok=True)

MAX_UPLOAD_BYTES = 20 * 1024 * 1024
MAX_QUESTION_CHARS = 2000


class ChatRequest(BaseModel):
    question: str


@app.get("/api/health")
def health():
    return {"ok": True, "chunks": store.count()}


@app.get("/api/documents")
def list_documents():
    files = []
    for path in DOCS_DIR.iterdir():
        if (
            path.is_file()
            and path.suffix.lower() in (".pdf", ".md", ".txt")
            and not path.name.startswith(".")
        ):
            files.append({"name": path.name, "size": path.stat().st_size})
    return {"documents": files}


@app.post("/api/documents")
def upload_document(file: UploadFile = File(...)):
    filename = Path(file.filename or "").name
    suffix = Path(filename).suffix.lower()

    if not filename or Path(filename).name != filename:
        raise HTTPException(400, "文件名不合法")
    if suffix not in (".pdf", ".md", ".txt"):
        raise HTTPException(400, "只支持 PDF / Markdown / TXT")

    final_path = DOCS_DIR / filename
    tmp_path = DOCS_DIR / f".upload-{uuid.uuid4().hex}{suffix}"

    try:
        size = 0
        with tmp_path.open("wb") as f:
            while chunk := file.file.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_UPLOAD_BYTES:
                    raise HTTPException(413, "文件不能超过 20MB")
                f.write(chunk)

        # 先解析、切分、embedding，全部成功后再动向量库；
        # 中途失败时旧索引保持不变。
        ids, texts, metas = build_chunks(tmp_path, source=filename)
        if not texts:
            raise HTTPException(400, "没有从文档中解析到文本")

        embeddings = embed_texts(texts)
        old_ids = store.get_source_ids(filename)

        tmp_path.replace(final_path)
        store.upsert_chunks(ids, texts, embeddings, metas)

        new_ids = set(ids)
        stale_ids = [old_id for old_id in old_ids if old_id not in new_ids]
        store.delete_ids(stale_ids)
        hybrid.reset_index()
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass

    return {"filename": filename, "chunks": len(texts)}


@app.delete("/api/documents/{filename}")
def delete_document(filename: str):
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
def chat(req: ChatRequest):
    question = req.question.strip()
    if not question:
        raise HTTPException(400, "问题不能为空")
    if len(question) > MAX_QUESTION_CHARS:
        raise HTTPException(400, f"问题不能超过 {MAX_QUESTION_CHARS} 字")

    if RETRIEVAL_MODE == "hybrid":
        contexts = hybrid.hybrid_retrieve(question, top_k=5)
    else:
        contexts = retrieve(question, top_k=5)

    refused = should_refuse(contexts, REFUSAL_DISTANCE)

    if refused:
        contexts, sources = [], []
    else:
        contexts, sources = assign_citations(contexts)

    def event_stream():
        if sources:
            yield f"data: {json.dumps({'type': 'sources', 'sources': sources}, ensure_ascii=False)}\n\n"

        if refused:
            yield f"data: {json.dumps({'type': 'token', 'content': REFUSAL_MESSAGE}, ensure_ascii=False)}\n\n"
            yield "data: [DONE]\n\n"
            return

        citation_filter = CitationStreamFilter(
            {source["index"] for source in sources}
        )

        for token in answer(question, contexts, stream=True):
            cleaned = citation_filter.feed(token)
            if cleaned:
                yield f"data: {json.dumps({'type': 'token', 'content': cleaned}, ensure_ascii=False)}\n\n"

        tail = citation_filter.flush()
        if tail:
            yield f"data: {json.dumps({'type': 'token', 'content': tail}, ensure_ascii=False)}\n\n"

        yield "data: [DONE]\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


app.mount("/", StaticFiles(directory="frontend", html=True), name="frontend")
