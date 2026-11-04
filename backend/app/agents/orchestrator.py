"""Orchestrator Agent.

Runs the neurosymbolic pipeline:

    Parsing -> Extraction (neural + pattern) -> Reasoner (Z3) -> Verifier (neural)

`analyze` is pure (no DB) so the benchmark can call it directly;
`run_pipeline` wraps it and persists the result.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app import models
from app.config import settings
from app.symbolic.facts import Fact
from app.symbolic.reasoner import Conflict

from . import extraction_agent, parsing_agent, reasoner_agent, verifier_agent
from .base import AgentContext
from .verifier_agent import Verdict

AGENT_NAME = "Orchestrator Agent"
MODES = ("neurosymbolic", "symbolic")


@dataclass
class Analysis:
    lines: list[str]
    facts: list[Fact]
    conflicts: list[Conflict]
    verdicts: list[Verdict]
    ctx: AgentContext
    elapsed_ms: float

    def findings(self, *, verified_only: bool | None = None) -> list[tuple[Conflict, Verdict]]:
        """Conflicts the system reports; verifier rejections are dropped if filtering is on."""
        pairs = list(zip(self.conflicts, self.verdicts, strict=True))
        if settings.verifier_filter if verified_only is None else verified_only:
            pairs = [(c, v) for c, v in pairs if v.genuine is not False]
        return pairs


def analyze(text: str, mode: str = "neurosymbolic") -> Analysis:
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    use_llm = mode == "neurosymbolic" and settings.llm_enabled

    start = time.perf_counter()
    ctx = AgentContext()
    ctx.trace.log(
        AGENT_NAME,
        "receive",
        f"Received document; mode={mode}" + ("" if use_llm or mode == "symbolic" else " (no API key: running symbolic-only)."),
    )

    lines = parsing_agent.segment(ctx, text)
    facts = extraction_agent.extract(ctx, lines, use_llm=use_llm)
    conflicts = reasoner_agent.reason(ctx, facts)
    verdicts = verifier_agent.verify(ctx, lines, conflicts, use_llm=use_llm)

    analysis = Analysis(lines, facts, conflicts, verdicts, ctx, (time.perf_counter() - start) * 1000)
    reported = len(analysis.findings())
    ctx.trace.log(
        AGENT_NAME,
        "decide",
        f"{reported} inconsistency(ies) reported." if reported else "Document is internally consistent.",
    )
    return analysis


def run_pipeline(db: Session, text: str, filename: str | None = None, mode: str = "neurosymbolic") -> models.Document:
    a = analyze(text, mode)
    effective_mode = mode if (mode == "symbolic" or settings.llm_enabled) else "symbolic"

    doc = models.Document(
        filename=filename,
        text=text,
        line_count=len(a.lines),
        mode=effective_mode,
        llm_input_tokens=a.ctx.usage.input_tokens,
        llm_output_tokens=a.ctx.usage.output_tokens,
        processing_ms=a.elapsed_ms,
    )
    db.add(doc)
    db.flush()

    for f in a.facts:
        d = f.to_dict()
        db.add(
            models.Fact(
                document_id=doc.id,
                key=f.key,
                entity=f.entity,
                attribute=f.attribute,
                value=d["value"],
                value_type=f.value_type,
                lines=f.lines,
                quote=f.quote,
                source=f.source,
                asserted=f.asserted,
            )
        )

    reported = 0
    for c, v in zip(a.conflicts, a.verdicts, strict=True):
        # With filtering on, rejected candidates are kept (for transparency) but pre-dismissed.
        rejected = v.genuine is False and settings.verifier_filter
        reported += not rejected
        db.add(
            models.Inconsistency(
                document_id=doc.id,
                kind=c.kind,
                lines=c.lines,
                fact_keys=[f.key for f in c.facts],
                suspect_fact_key=c.suspect.key,
                expected_value=c.expected,
                rules=[ax.description for ax in c.axioms],
                message=c.message(),
                verified=v.genuine,
                explanation=v.explanation,
                review_status="dismissed" if rejected else "pending",
                reviewer_note="Rejected by Verifier Agent as an extraction error." if rejected else None,
            )
        )

    doc.status = "inconsistent" if reported else "consistent"
    for event in a.ctx.trace.events:
        event.document_id = doc.id
        db.add(event)

    db.commit()
    db.refresh(doc)
    return doc
