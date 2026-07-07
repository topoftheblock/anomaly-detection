"""Investigator/Explainer Agent (Agenda Section 4, steps 1-3).

Receives the broken rule(s) and raw document context, performs a
Chain-of-Thought analysis via the Anthropic API, and assigns a confidence
score to its hypothesis. If no API key is configured (ANTHROPIC_API_KEY),
falls back to a deterministic heuristic so the rest of the pipeline --
and the frontend -- remain fully demoable without live credentials.
"""

from __future__ import annotations

import json

from app import models
from app.config import settings

from .base import AgentContext

AGENT_NAME = "Investigator/Explainer Agent"

SYSTEM_PROMPT = """You are the Investigator/Explainer Agent in a multi-agent document \
anomaly detection swarm. You receive a document that failed one or more deterministic \
rules and/or a statistical outlier check. Perform a chain-of-thought analysis of *why* \
the anomaly likely occurred (e.g. OCR error, genuine fraud, data entry mistake, \
legitimate one-off business event), then respond with STRICT JSON only, no prose \
outside the JSON object, in this exact shape:
{
  "reasoning": "<2-5 sentence chain-of-thought walking through the discrepancy>",
  "hypothesis": "<one-sentence most likely root cause>",
  "confidence": <float between 0 and 1>,
  "risk_level": "low" | "medium" | "high"
}
Risk should be "high" whenever the hypothesis involves potential fraud, compliance \
violations, or financial-statement impact; "low" for likely benign clerical/OCR errors."""


def _build_user_prompt(doc: models.Document, violations: list[models.RuleViolation]) -> str:
    context = {
        "vendor_name": doc.vendor_name,
        "tax_id": doc.tax_id,
        "po_number": doc.po_number,
        "total_amount": doc.total_amount,
        "tax_amount": doc.tax_amount,
        "discount_amount": doc.discount_amount,
        "line_items": doc.line_items,
        "ml_anomaly_score": doc.ml_anomaly_score,
        "is_ml_outlier": doc.is_ml_outlier,
        "rule_violations": [
            {"rule": v.rule_code, "name": v.rule_name, "message": v.message} for v in violations
        ],
    }
    return f"Document under review:\n{json.dumps(context, indent=2, default=str)}"


def _heuristic_fallback(doc: models.Document, violations: list[models.RuleViolation]) -> dict:
    """No-LLM deterministic stand-in, used when ANTHROPIC_API_KEY is unset."""
    if not violations:
        return {
            "reasoning": (
                f"No deterministic rule was violated, but the Isolation Forest baseline flagged this "
                f"document with an anomaly score of {doc.ml_anomaly_score:.2f}, indicating an unusual "
                f"combination of amount, tax ratio, and line-item structure relative to historical data."
            ),
            "hypothesis": "Statistical outlier without an identifiable rule violation; warrants a manual look.",
            "confidence": 0.55,
            "risk_level": "medium",
        }

    codes = [v.rule_code for v in violations]
    has_high_severity = any(v.severity == "high" for v in violations)

    if "B1" in codes:
        return {
            "reasoning": (
                "The reconciliation equation fails: line items plus tax minus discount does not equal the "
                "stated total. This pattern is most commonly caused by an OCR digit error (e.g. an extra or "
                "missing zero) or a manual transcription mistake rather than intentional manipulation."
            ),
            "hypothesis": "Likely OCR/transcription error in the Total_Amount or a line-item field.",
            "confidence": 0.82,
            "risk_level": "medium",
        }
    if "C2" in codes:
        return {
            "reasoning": (
                "The vendor name does not fuzzy-match any entry in the Master_Vendor_Database above the "
                "95% similarity threshold. This can indicate a new, unonboarded vendor, a spelling variant, "
                "or -- in the worst case -- a fraudulent/spoofed vendor entity."
            ),
            "hypothesis": "Unrecognized or spoofed vendor entity; needs identity verification before payment.",
            "confidence": 0.68,
            "risk_level": "high",
        }
    if "A2" in codes:
        return {
            "reasoning": (
                "The contract referenced by this document has already expired relative to the system "
                "processing date, meaning any obligations or payments tied to it may no longer be valid."
            ),
            "hypothesis": "Document processed against an expired contract; likely a stale PO reused in error.",
            "confidence": 0.75,
            "risk_level": "high",
        }
    return {
        "reasoning": (
            f"{len(violations)} rule(s) were violated ({', '.join(codes)}). Without deeper historical "
            f"context this heuristic fallback cannot fully disambiguate intent, so a conservative "
            f"confidence is assigned pending human review."
        ),
        "hypothesis": f"Anomaly consistent with rule(s) {', '.join(codes)}; root cause undetermined.",
        "confidence": 0.5 if has_high_severity else 0.65,
        "risk_level": "high" if has_high_severity else "medium",
    }


def _call_llm(doc: models.Document, violations: list[models.RuleViolation]) -> dict:
    from anthropic import Anthropic

    client = Anthropic(api_key=settings.anthropic_api_key)
    response = client.messages.create(
        model=settings.anthropic_model,
        max_tokens=600,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": _build_user_prompt(doc, violations)}],
    )
    text = "".join(block.text for block in response.content if block.type == "text")
    return json.loads(text)


def investigate(
    ctx: AgentContext, doc: models.Document, violations: list[models.RuleViolation]
) -> models.Investigation:
    llm_used = False
    try:
        if settings.llm_enabled:
            result = _call_llm(doc, violations)
            llm_used = True
        else:
            result = _heuristic_fallback(doc, violations)
    except Exception as exc:  # noqa: BLE001 - any LLM failure degrades gracefully
        ctx.trace.log(AGENT_NAME, "llm_error", f"LLM call failed ({exc}); using heuristic fallback.")
        result = _heuristic_fallback(doc, violations)

    ctx.trace.log(
        AGENT_NAME,
        "cot_analysis",
        f"{'LLM' if llm_used else 'Heuristic fallback'} hypothesis: {result['hypothesis']} "
        f"(confidence {result['confidence']:.2f}, risk {result['risk_level']}).",
        {"llm_used": llm_used, **result},
    )

    return models.Investigation(
        reasoning=result["reasoning"],
        hypothesis=result["hypothesis"],
        confidence=float(result["confidence"]),
        risk_level=result["risk_level"],
        llm_used=llm_used,
    )
