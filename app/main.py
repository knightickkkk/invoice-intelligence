from __future__ import annotations

from hashlib import sha256
from secrets import compare_digest
from pathlib import Path

from fastapi import Depends, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from starlette.concurrency import run_in_threadpool

from app.ai_client import AIServiceError, analyze_invoice, ask_about_invoice
from app.config import settings
from app.schemas import (
    AnalyzeRequest, ChatRequest, ChatResponse,
    DocumentResponse, AnalysisResult,
)
from app.sessions import store

ROOT = Path(__file__).resolve().parent.parent
MAX_BYTES = settings.max_upload_bytes
security = HTTPBasic(auto_error=False)


def require_login(credentials: HTTPBasicCredentials | None = Depends(security)) -> str:
    if not settings.username or not settings.password:
        raise HTTPException(503, "Workspace authentication is not configured on the server.")
    if credentials is None:
        raise HTTPException(401, "Authentication required.", headers={"WWW-Authenticate": 'Basic realm="Invoice Intelligence"'})
    user_ok = compare_digest(sha256(credentials.username.encode()).digest(), sha256(settings.username.encode()).digest())
    pass_ok = compare_digest(sha256(credentials.password.encode()).digest(), sha256(settings.password.encode()).digest())
    if not (user_ok and pass_ok):
        raise HTTPException(401, "Invalid credentials.", headers={"WWW-Authenticate": 'Basic realm="Invoice Intelligence"'})
    return credentials.username


app = FastAPI(title="Invoice Intelligence", docs_url=None, redoc_url=None, openapi_url=None, dependencies=[Depends(require_login)])


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; connect-src 'self'; frame-ancestors 'none'"
    return response


@app.on_event("shutdown")
def cleanup_sessions() -> None:
    store.close()


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(ROOT / "web/index.html", media_type="text/html")


@app.get("/assets/app.css", include_in_schema=False)
def css():
    return FileResponse(ROOT / "web/app.css", media_type="text/css")


@app.get("/assets/app.js", include_in_schema=False)
def js():
    return FileResponse(ROOT / "web/app.js", media_type="text/javascript")


@app.get("/api/health")
def health():
    return {"status": "ok", "model_configured": settings.model_ready, "mode": "ai-only"}


@app.post("/api/documents", response_model=DocumentResponse)
async def create_document(file: UploadFile = File(...)):
    filename = (file.filename or "invoice.pdf").replace("\\", "/").split("/")[-1][:180]
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(415, "Upload a PDF file.")
    pdf_bytes = await file.read(MAX_BYTES + 1)
    if len(pdf_bytes) > MAX_BYTES:
        raise HTTPException(413, f"The PDF must be {settings.max_upload_mb} MiB or smaller.")
    if not pdf_bytes.startswith(b"%PDF-"):
        raise HTTPException(415, "The uploaded file is not a valid PDF.")
    try:
        session = store.create(filename, pdf_bytes)
    except RuntimeError as error:
        raise HTTPException(429, str(error)) from error
    return DocumentResponse(
        id=session.id,
        filename=session.filename,
        created_at=session.created_at.isoformat(),
    )


@app.post("/api/documents/{document_id}/analyze", response_model=DocumentResponse)
async def analyze_document(document_id: str, payload: AnalyzeRequest):
    session = store.get(document_id)
    if not session:
        raise HTTPException(404, "Document session not found or expired. Upload the PDF again.")
    if not settings.model_ready:
        raise HTTPException(503, "Claude is not configured on the server. Set the server-side credentials and model.")
    fields = [field.strip() for field in payload.fields if field.strip()]
    if not fields:
        raise HTTPException(422, "Request at least one field to extract.")
    if len(fields) > 40:
        raise HTTPException(422, "Request no more than 40 fields at once.")
    try:
        analysis = await run_in_threadpool(
            analyze_invoice, session.read_pdf(), session.filename, fields, payload.instructions.strip()
        )
    except AIServiceError as error:
        raise HTTPException(502, str(error)) from error
    session.analysis = analysis.model_dump()
    session.history.clear()
    return DocumentResponse(
        id=session.id,
        filename=session.filename,
        created_at=session.created_at.isoformat(),
        analysis=analysis,
    )


@app.post("/api/documents/{document_id}/chat", response_model=ChatResponse)
async def chat(document_id: str, payload: ChatRequest):
    session = store.get(document_id)
    if not session:
        raise HTTPException(404, "Document session not found or expired. Upload the PDF again.")
    if not settings.model_ready:
        raise HTTPException(503, "Claude is not configured on the server.")
    try:
        answer = await run_in_threadpool(
            ask_about_invoice, session.read_pdf(), session.history[-12:], payload.message.strip()
        )
    except AIServiceError as error:
        raise HTTPException(502, str(error)) from error
    session.history.extend([
        {"role": "user", "content": payload.message.strip()},
        {"role": "assistant", "content": answer},
    ])
    session.history = session.history[-12:]
    return ChatResponse(answer=answer)


@app.get("/api/documents/{document_id}", response_model=DocumentResponse)
def get_document(document_id: str):
    session = store.get(document_id)
    if not session:
        raise HTTPException(404, "Document session not found or expired.")
    analysis = AnalysisResult.model_validate(session.analysis) if session.analysis else None
    return DocumentResponse(
        id=session.id,
        filename=session.filename,
        created_at=session.created_at.isoformat(),
        analysis=analysis,
    )


@app.delete("/api/documents/{document_id}")
def delete_document(document_id: str):
    if not store.delete(document_id):
        raise HTTPException(404, "Document session not found or already deleted.")
    return {"deleted": True}
