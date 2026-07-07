"""Resolution/Action Agent (Agenda Section 4, step 4).

Applies the auto-resolve vs. HITL decision rule from the agenda verbatim:
confidence > threshold AND risk is low -> auto-correct and log;
otherwise -> route to a human analyst with a drafted summary.
"""

from __future__ import annotations

from app import models
from app.config import settings

from .base import AgentContext

AGENT_NAME = "Resolution/Action Agent"


def resolve(
    ctx: AgentContext, doc: models.Document, investigation: models.Investigation
) -> models.Resolution:
    can_auto_resolve = (
        investigation.confidence > settings.auto_resolve_confidence and investigation.risk_level == "low"
    )

    if can_auto_resolve:
        decision = "auto_resolved"
        summary = (
            f"Auto-corrected based on high-confidence hypothesis ({investigation.confidence:.2f}): "
            f"{investigation.hypothesis}"
        )
        suggested_correction = {"note": "Auto-applied; see hypothesis for the assumed root cause."}
        doc.status = "auto_resolved"
    else:
        decision = "hitl_pending"
        reason = (
            "confidence at or below threshold"
            if investigation.confidence <= settings.auto_resolve_confidence
            else "risk level is not low"
        )
        summary = (
            f"Routed to human analyst ({reason}). Drafted hypothesis: {investigation.hypothesis} "
            f"(confidence {investigation.confidence:.2f}, risk {investigation.risk_level})."
        )
        suggested_correction = None
        doc.status = "hitl_pending"

    ctx.trace.log(
        AGENT_NAME,
        "resolve",
        summary,
        {"decision": decision, "confidence": investigation.confidence, "risk_level": investigation.risk_level},
    )

    return models.Resolution(
        decision=decision,
        action_summary=summary,
        suggested_correction=suggested_correction,
    )
