"""Rule & ML Detector Agent.

Runs the deterministic logical rules engine (cheap, always-on) and the
Isolation Forest statistical baseline before any LLM is invoked, matching
the agenda's directive to filter documents through strict logical
constraints "before invoking computationally expensive LLM agents".
"""

from __future__ import annotations

from app import models
from app.config import settings

from . import rules_engine
from .base import AgentContext
from .ml_model import ml_model

AGENT_NAME = "Rule & ML Detector Agent"


def detect(ctx: AgentContext, doc: models.Document) -> list[models.RuleViolation]:
    vendors = ctx.db.query(models.Vendor).all()
    vendor_names = [v.name for v in vendors]
    vendor_record = next((v for v in vendors if v.name.lower() == doc.vendor_name.lower()), None)
    historical_avg = vendor_record.historical_avg_amount if vendor_record else None

    violations = rules_engine.run_all_rules(
        doc,
        sla_hours=settings.sla_hours,
        variance_threshold=settings.variance_threshold,
        historical_avg=historical_avg,
        master_vendors=vendor_names,
    )

    ctx.trace.log(
        AGENT_NAME,
        "rules_engine",
        f"Evaluated 9 deterministic rules (A1-A3, B1-B3, C1-C3), found {len(violations)} violation(s).",
        {"violations": [v.rule_code for v in violations]},
    )

    score, is_outlier = ml_model.score(doc, historical_avg)
    doc.ml_anomaly_score = score
    doc.is_ml_outlier = is_outlier

    ctx.trace.log(
        AGENT_NAME,
        "ml_baseline",
        f"Isolation Forest anomaly score: {score:.3f} ({'outlier' if is_outlier else 'within normal range'}).",
        {"score": score, "is_outlier": is_outlier},
    )

    return [
        models.RuleViolation(
            rule_code=v.rule_code,
            category=v.category,
            rule_name=v.rule_name,
            message=v.message,
            severity=v.severity,
        )
        for v in violations
    ]
