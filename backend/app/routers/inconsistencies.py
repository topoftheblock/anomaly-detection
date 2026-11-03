import datetime as dt

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app import models, schemas
from app.database import get_db

router = APIRouter(prefix="/inconsistencies", tags=["inconsistencies"])


@router.post("/{inconsistency_id}/review", response_model=schemas.InconsistencyOut)
def review(inconsistency_id: int, payload: schemas.ReviewDecision, db: Session = Depends(get_db)):
    if payload.decision not in {"confirmed", "dismissed"}:
        raise HTTPException(status_code=422, detail="decision must be 'confirmed' or 'dismissed'")
    item = db.get(models.Inconsistency, inconsistency_id)
    if not item:
        raise HTTPException(status_code=404, detail="Inconsistency not found")

    item.review_status = payload.decision
    item.reviewer_note = payload.note
    item.reviewed_at = dt.datetime.now(dt.timezone.utc)

    doc = item.document
    db.add(
        models.PipelineEvent(
            document_id=doc.id,
            agent_name="Human Reviewer",
            step="review",
            message=f"Marked finding on lines {item.lines} as {payload.decision}"
            + (f': "{payload.note}"' if payload.note else "."),
        )
    )
    db.flush()
    if all(i.review_status != "pending" for i in doc.inconsistencies):
        live = [i for i in doc.inconsistencies if i.review_status == "confirmed"]
        doc.status = "reviewed" if live else "consistent"

    db.commit()
    db.refresh(item)
    return item
