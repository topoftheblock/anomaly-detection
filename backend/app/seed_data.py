"""Demo data: a handful of generated invoices so the UI is populated on first start.

Seeded in symbolic mode on purpose -- startup never spends API credits. Submit
documents through the UI or API to run the full neurosymbolic pipeline.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.agents import orchestrator
from app.benchmark.generator import generate_doc

# (generator index, number of injected inconsistencies)
SEED_DOCS = [(0, 0), (1, 1), (2, 2), (3, 2), (4, 1), (5, 0)]


def seed(db: Session) -> None:
    for idx, n_injections in SEED_DOCS:
        doc = generate_doc(seed=2026, idx=idx, n_injections=n_injections)
        orchestrator.run_pipeline(db, doc.text, filename=f"{doc.doc_id}.txt", mode="symbolic")
