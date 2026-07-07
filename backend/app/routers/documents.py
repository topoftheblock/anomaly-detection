from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app import models, schemas
from app.agents.orchestrator import run_pipeline
from app.database import get_db

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("/ingest", response_model=schemas.DocumentDetail)
def ingest_document(payload: schemas.DocumentIngest, db: Session = Depends(get_db)):
    doc = run_pipeline(db, payload)
    return doc


@router.get("", response_model=list[schemas.DocumentSummary])
def list_documents(status: str | None = None, db: Session = Depends(get_db)):
    query = db.query(models.Document)
    if status:
        query = query.filter(models.Document.status == status)
    docs = query.order_by(models.Document.created_at.desc()).all()
    return [
        schemas.DocumentSummary(
            id=d.id,
            vendor_name=d.vendor_name,
            total_amount=d.total_amount,
            currency=d.currency,
            status=d.status,
            ml_anomaly_score=d.ml_anomaly_score,
            is_ml_outlier=d.is_ml_outlier,
            created_at=d.created_at,
            violation_count=len(d.rule_violations),
        )
        for d in docs
    ]


@router.get("/{document_id}", response_model=schemas.DocumentDetail)
def get_document(document_id: int, db: Session = Depends(get_db)):
    doc = db.get(models.Document, document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc
