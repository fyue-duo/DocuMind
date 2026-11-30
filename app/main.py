import json
import shutil
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.rag import store
from app.rag.chat import answer
from app.rag.embedder import embed_texts
from app.rag.ingest import build_chunks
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
async def upload_document(file: UploadFile = File(...)):
    filename = Path(file.filename or "").name
    suffix = Path(filename).suffix.lower()

    if suffix not in (".pdf", ".md", ".txt"):
        raise HTTPException(400, "只支持 PDF / Markdown / TXT")

    path = DOCS_DIR / filename
    with path.open("wb") as f:
        shutil.copyfileobj(file.file, f)

    store.delete_source(filename)
    ids, texts, metas = build_chunks(path)

    if texts:
        embeddings = embed_texts(texts)
        store.add_chunks(ids, texts, embeddings, metas)

    return {"filename": filename, "chunks": len(texts)}


@app.delete("/api/documents/{filename}")
def delete_document(filename: str):
    path = DOCS_DIR / filename
    if not path.exists():
        raise HTTPException(404, "文件不存在")

    path.unlink()
    store.delete_source(filename)
    return {"deleted": filename}


@app.post("/api/chat")
def chat(req: ChatRequest):
    question = req.question.strip()
    if not question:
        raise HTTPException(400, "问题不能为空")

    contexts = retrieve(question, top_k=5)

    def event_stream():
        sources = []
        seen = set()

        for context in contexts:
            key = (context["source"], context["page"])
            if key in seen:
                continue
            seen.add(key)
            sources.append({
                "source": context["source"],
                "page": context["page"],
            })

        yield f"data: {json.dumps({'type': 'sources', 'sources': sources}, ensure_ascii=False)}\n\n"

        for token in answer(question, contexts, stream=True):
            yield f"data: {json.dumps({'type': 'token', 'content': token}, ensure_ascii=False)}\n\n"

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
