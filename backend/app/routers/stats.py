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
    violations = db.query(models.RuleViolation).all()

    rule_counter = Counter(v.rule_code for v in violations)

    return schemas.DashboardStats(
        total_documents=len(docs),
        clean_documents=sum(1 for d in docs if d.status == "clean"),
        anomalous_documents=sum(
            1 for d in docs if d.status in {"analyzing", "auto_resolved", "hitl_pending", "resolved"}
        ),
        auto_resolved=sum(1 for d in docs if d.status == "auto_resolved"),
        hitl_pending=sum(1 for d in docs if d.status == "hitl_pending"),
        hitl_reviewed=sum(1 for d in docs if d.status == "resolved"),
        llm_enabled=settings.llm_enabled,
        violations_by_rule=dict(sorted(rule_counter.items())),
    )
