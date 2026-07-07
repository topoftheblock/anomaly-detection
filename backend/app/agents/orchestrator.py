"""Orchestrator Agent.

Receives ingested documents, routes them through the rest of the agent
swarm in sequence, and compiles the final decision. Owns the DB commit --
individual agents are pure/side-effect-light and only mutate the ORM
objects handed to them.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app import models, schemas

from . import detector_agent, investigator_agent, parsing_agent, resolution_agent
from .base import AgentContext, Trace

AGENT_NAME = "Orchestrator Agent"


def run_pipeline(db: Session, payload: schemas.DocumentIngest) -> models.Document:
    trace = Trace()
    ctx = AgentContext(db=db, trace=trace)

    trace.log(AGENT_NAME, "receive", f"Received document from vendor '{payload.vendor_name}'.")

    doc = parsing_agent.parse(ctx, payload)
    db.add(doc)
    db.flush()  # assign doc.id without committing

    violations = detector_agent.detect(ctx, doc)
    for v in violations:
        v.document_id = doc.id
        db.add(v)

    has_anomaly = bool(violations) or doc.is_ml_outlier

    if not has_anomaly:
        doc.status = "clean"
        trace.log(AGENT_NAME, "route", "No rule violations or ML outlier signal; routing to clean archive.")
    else:
        trace.log(
            AGENT_NAME,
            "route",
            f"Anomaly signal detected ({len(violations)} rule violation(s), ML outlier={doc.is_ml_outlier}); "
            "routing to Investigator Agent.",
        )
        doc.status = "analyzing"

        investigation = investigator_agent.investigate(ctx, doc, violations)
        investigation.document_id = doc.id
        db.add(investigation)

        resolution = resolution_agent.resolve(ctx, doc, investigation)
        resolution.document_id = doc.id
        db.add(resolution)

    for event in trace.events:
        event.document_id = doc.id
        db.add(event)

    db.commit()
    db.refresh(doc)
    return doc
