"""Parsing & Extraction Agent.

In a production system this agent would run OCR/LayoutLM/computer-vision
over raw PDFs to produce structured JSON. This portfolio project scopes the
document pipeline to start from already-extracted structured input (see
`DocumentIngest`) so the implementation effort concentrates on the
downstream reasoning swarm; this function is still a distinct pipeline
step with its own validation/normalization responsibilities and trace
output, matching the agent's role in the architecture table.
"""

from __future__ import annotations

from app import models, schemas

from .base import AgentContext

AGENT_NAME = "Parsing & Extraction Agent"


def parse(ctx: AgentContext, payload: schemas.DocumentIngest) -> models.Document:
    line_items = [item.model_dump() for item in payload.line_items]

    doc = models.Document(
        source_filename=payload.source_filename,
        vendor_name=payload.vendor_name.strip(),
        tax_id=(payload.tax_id or "").strip() or None,
        po_number=(payload.po_number or "").strip() or None,
        currency=payload.currency,
        document_creation_date=payload.document_creation_date,
        transaction_date=payload.transaction_date,
        delivery_date=payload.delivery_date,
        contract_end_date=payload.contract_end_date,
        submission_date=payload.submission_date,
        processing_date=payload.processing_date,
        line_items=line_items,
        tax_amount=payload.tax_amount,
        discount_amount=payload.discount_amount,
        total_amount=payload.total_amount,
        raw_payload=payload.model_dump(mode="json"),
        status="ingested",
    )

    ctx.trace.log(
        AGENT_NAME,
        "extract",
        f"Normalized {len(line_items)} line item(s) for vendor '{doc.vendor_name}'.",
        {"vendor_name": doc.vendor_name, "line_item_count": len(line_items)},
    )

    return doc
