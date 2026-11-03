from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app import models, schemas
from app.agents.orchestrator import MODES, run_pipeline
from app.agents.parsing_agent import UnsupportedDocument, file_to_text
from app.database import get_db

router = APIRouter(prefix="/documents", tags=["documents"])

MAX_UPLOAD_BYTES = 5 * 1024 * 1024


def _check_mode(mode: str) -> None:
    if mode not in MODES:
        raise HTTPException(status_code=422, detail=f"mode must be one of {MODES}")


@router.post("", response_model=schemas.DocumentDetail)
def submit_text(payload: schemas.DocumentSubmit, db: Session = Depends(get_db)):
    _check_mode(payload.mode)
    if not payload.text.strip():
        raise HTTPException(status_code=422, detail="Document text is empty.")
    return run_pipeline(db, payload.text, payload.filename, payload.mode)


@router.post("/upload", response_model=schemas.DocumentDetail)
async def upload_file(
    file: UploadFile = File(...),
    mode: str = Form("neurosymbolic"),
    db: Session = Depends(get_db),
):
    _check_mode(mode)
    content = await file.read()
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="File too large (max 5 MB).")
    try:
        text = file_to_text(file.filename or "upload.txt", content)
    except UnsupportedDocument as exc:
        raise HTTPException(status_code=415, detail=str(exc)) from exc
    if not text.strip():
        raise HTTPException(status_code=422, detail="No text could be extracted from the file.")
    return run_pipeline(db, text, file.filename, mode)


@router.get("", response_model=list[schemas.DocumentSummary])
def list_documents(status: str | None = None, db: Session = Depends(get_db)):
    query = db.query(models.Document)
    if status:
        query = query.filter(models.Document.status == status)
    docs = query.order_by(models.Document.created_at.desc()).all()
    return [
        schemas.DocumentSummary(
            id=d.id,
            filename=d.filename,
            mode=d.mode,
            status=d.status,
            line_count=d.line_count,
            inconsistency_count=sum(1 for i in d.inconsistencies if i.review_status != "dismissed"),
            pending_count=sum(1 for i in d.inconsistencies if i.review_status == "pending"),
            created_at=d.created_at,
        )
        for d in docs
    ]


@router.get("/{document_id}", response_model=schemas.DocumentDetail)
def get_document(document_id: int, db: Session = Depends(get_db)):
    doc = db.get(models.Document, document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc
