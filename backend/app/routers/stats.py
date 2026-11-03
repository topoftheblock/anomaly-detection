from collections import Counter

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import models, schemas
from app.config import settings
from app.database import get_db

router = APIRouter(prefix="/stats", tags=["stats"])


@router.get("/dashboard", response_model=schemas.DashboardStats)
def dashboard_stats(db: Session = Depends(get_db)):
    docs = db.query(models.Document).all()
    items = db.query(models.Inconsistency).all()
    live = [i for i in items if i.review_status != "dismissed"]

    return schemas.DashboardStats(
        total_documents=len(docs),
        consistent_documents=sum(1 for d in docs if d.status == "consistent"),
        inconsistent_documents=sum(1 for d in docs if d.status in {"inconsistent", "reviewed"}),
        pending_review=sum(1 for i in items if i.review_status == "pending"),
        confirmed=sum(1 for i in items if i.review_status == "confirmed"),
        dismissed=sum(1 for i in items if i.review_status == "dismissed"),
        llm_enabled=settings.llm_enabled,
        model=settings.llm_model,
        inconsistencies_by_kind=dict(sorted(Counter(i.kind for i in live).items())),
    )
