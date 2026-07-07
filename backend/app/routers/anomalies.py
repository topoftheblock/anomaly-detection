import datetime as dt

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app import models, schemas
from app.database import get_db

router = APIRouter(prefix="/anomalies", tags=["anomalies"])

ANOMALY_STATUSES = {"analyzing", "hitl_pending", "auto_resolved"}


@router.get("", response_model=list[schemas.DocumentSummary])
def list_anomalies(pending_only: bool = False, db: Session = Depends(get_db)):
    query = db.query(models.Document)
    if pending_only:
        query = query.filter(models.Document.status == "hitl_pending")
    else:
        query = query.filter(models.Document.status.in_(ANOMALY_STATUSES))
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


@router.post("/{document_id}/review", response_model=schemas.DocumentDetail)
def review_anomaly(document_id: int, decision: schemas.ReviewDecision, db: Session = Depends(get_db)):
    doc = db.get(models.Document, document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    if not doc.resolution:
        raise HTTPException(status_code=400, detail="Document has no pending resolution to review")
    if decision.decision not in {"approved", "rejected"}:
        raise HTTPException(status_code=400, detail="decision must be 'approved' or 'rejected'")

    doc.resolution.reviewer_decision = decision.decision
    doc.resolution.reviewer_note = decision.note
    doc.resolution.reviewed_at = dt.datetime.now(dt.timezone.utc)
    doc.status = "resolved"

    db.add(
        models.PipelineEvent(
            document_id=doc.id,
            agent_name="Human Analyst (HITL)",
            step="review",
            message=f"Human analyst marked this anomaly as '{decision.decision}'."
            + (f" Note: {decision.note}" if decision.note else ""),
            payload={"decision": decision.decision, "note": decision.note},
        )
    )

    db.commit()
    db.refresh(doc)
    return doc
