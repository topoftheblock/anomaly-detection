"""Deterministic Logical Rules Engine (Agenda Section 3).

Pure functions, no side effects, no LLM calls, no DB writes -- everything the
Rule & ML Detector Agent needs to decide whether a document should be
flagged for the Investigator Agent. Cheap and runs before anything
LLM-based.
"""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass

from rapidfuzz import fuzz

PLACEHOLDER_STRINGS = {"tbd", "n/a", "na", "none", "unknown", "-", ""}

# Simplified per-jurisdiction VAT/Tax ID patterns for Rule C3.
TAX_ID_PATTERNS = {
    "DE": r"^DE\d{9}$",
    "US": r"^\d{2}-\d{7}$",
    "GB": r"^GB\d{9}$",
    "FR": r"^FR[0-9A-Z]{2}\d{9}$",
}


@dataclass
class Violation:
    rule_code: str
    category: str
    rule_name: str
    message: str
    severity: str = "medium"


def guess_tax_id_country(tax_id: str) -> str | None:
    tax_id = tax_id.strip()
    if re.match(r"^\d{2}-\d{7}$", tax_id):
        return "US"
    prefix = tax_id[:2].upper()
    if prefix in TAX_ID_PATTERNS:
        return prefix
    return None


def _to_datetime(value) -> dt.datetime | None:
    if value is None:
        return None
    if isinstance(value, dt.datetime):
        return value
    if isinstance(value, dt.date):
        return dt.datetime(value.year, value.month, value.day)
    return None


def check_temporal_rules(doc, *, sla_hours: int, now: dt.datetime | None = None) -> list[Violation]:
    now = now or dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    violations: list[Violation] = []

    creation = _to_datetime(doc.document_creation_date)
    transaction = _to_datetime(doc.transaction_date)
    delivery = _to_datetime(doc.delivery_date)
    contract_end = _to_datetime(doc.contract_end_date)
    submission = _to_datetime(doc.submission_date)
    processing = _to_datetime(doc.processing_date)

    # A1: creation date must be <= transaction date and delivery date.
    if creation and transaction and creation > transaction:
        violations.append(
            Violation(
                "A1",
                "Temporal & Sequential",
                "Date Causality",
                f"Document_Creation_Date ({creation.date()}) is after Transaction_Date ({transaction.date()}).",
                "high",
            )
        )
    if creation and delivery and creation > delivery:
        violations.append(
            Violation(
                "A1",
                "Temporal & Sequential",
                "Date Causality",
                f"Document_Creation_Date ({creation.date()}) is after Delivery_Date ({delivery.date()}).",
                "high",
            )
        )

    # A2: contract end date must be >= current system date.
    if contract_end and contract_end < now:
        violations.append(
            Violation(
                "A2",
                "Temporal & Sequential",
                "Expiration Check",
                f"Contract_End_Date ({contract_end.date()}) has already passed (system date {now.date()}).",
                "high",
            )
        )

    # A3: SLA violation between submission and processing.
    if submission and processing:
        elapsed_hours = (processing - submission).total_seconds() / 3600
        if elapsed_hours > sla_hours:
            violations.append(
                Violation(
                    "A3",
                    "Temporal & Sequential",
                    "SLA Violation Check",
                    f"{elapsed_hours:.1f}h elapsed between Submission_Date and Processing_Date, exceeding the {sla_hours}h SLA.",
                    "medium",
                )
            )

    return violations


def check_financial_rules(doc, *, historical_avg: float | None, variance_threshold: float) -> list[Violation]:
    violations: list[Violation] = []

    line_items = doc.line_items or []
    line_item_sum = sum(float(item.get("amount", 0)) for item in line_items)
    expected_total = round(line_item_sum + doc.tax_amount - doc.discount_amount, 2)
    actual_total = round(doc.total_amount, 2)

    # B1: reconciliation equation.
    if abs(expected_total - actual_total) > 0.01:
        violations.append(
            Violation(
                "B1",
                "Financial & Mathematical",
                "Reconciliation Equation",
                f"Line items ({line_item_sum:.2f}) + Tax ({doc.tax_amount:.2f}) - Discount ({doc.discount_amount:.2f}) "
                f"= {expected_total:.2f}, but Total_Amount is {actual_total:.2f}.",
                "high",
            )
        )

    # B2: variance threshold vs. vendor's historical average.
    if historical_avg and historical_avg > 0:
        deviation = (actual_total - historical_avg) / historical_avg
        if abs(deviation) > variance_threshold:
            violations.append(
                Violation(
                    "B2",
                    "Financial & Mathematical",
                    "Variance Threshold",
                    f"Current_Invoice_Amount ({actual_total:.2f}) deviates {deviation * 100:+.1f}% from this vendor's "
                    f"historical average ({historical_avg:.2f}), exceeding the {variance_threshold * 100:.0f}% threshold.",
                    "medium",
                )
            )

    # B3: negative value check on quantities/unit prices.
    for item in line_items:
        if float(item.get("quantity", 0)) < 0 or float(item.get("unit_price", 0)) < 0:
            violations.append(
                Violation(
                    "B3",
                    "Financial & Mathematical",
                    "Negative Value Check",
                    f"Line item '{item.get('description', '?')}' has a negative quantity or unit price.",
                    "high",
                )
            )
            break

    return violations


def check_entity_rules(doc, *, master_vendors: list[str], vendor_country: str = "DE") -> list[Violation]:
    violations: list[Violation] = []

    # C1: mandatory field completeness.
    for field_name, value in (
        ("Vendor_ID", doc.vendor_name),
        ("Tax_ID", doc.tax_id),
        ("PO_Number", doc.po_number),
    ):
        normalized = (value or "").strip().lower()
        if normalized in PLACEHOLDER_STRINGS:
            violations.append(
                Violation(
                    "C1",
                    "Entity & Compliance",
                    "Mandatory Field Completeness",
                    f"{field_name} is missing or contains a placeholder value ('{value}').",
                    "high",
                )
            )

    # C2: cross-reference validation via fuzzy matching against master vendor DB.
    if doc.vendor_name and master_vendors:
        best_score = max(fuzz.ratio(doc.vendor_name.lower(), v.lower()) for v in master_vendors)
        if best_score < 95:
            violations.append(
                Violation(
                    "C2",
                    "Entity & Compliance",
                    "Cross-Reference Validation",
                    f"Vendor_Name '{doc.vendor_name}' does not match any entry in the Master_Vendor_Database "
                    f"(best fuzzy match: {best_score:.0f}%).",
                    "medium",
                )
            )

    # C3: tax ID format compliance. Jurisdiction is inferred from the Tax_ID's
    # own prefix/shape rather than assumed, since vendors span multiple countries.
    if doc.tax_id:
        country = guess_tax_id_country(doc.tax_id) or vendor_country
        pattern = TAX_ID_PATTERNS.get(country)
        if pattern and not re.match(pattern, doc.tax_id.strip()):
            violations.append(
                Violation(
                    "C3",
                    "Entity & Compliance",
                    "Format Compliance",
                    f"Tax_ID '{doc.tax_id}' does not match the expected {country} format.",
                    "low",
                )
            )

    return violations


def run_all_rules(
    doc,
    *,
    sla_hours: int,
    variance_threshold: float,
    historical_avg: float | None,
    master_vendors: list[str],
    vendor_country: str = "DE",
) -> list[Violation]:
    return [
        *check_temporal_rules(doc, sla_hours=sla_hours),
        *check_financial_rules(doc, historical_avg=historical_avg, variance_threshold=variance_threshold),
        *check_entity_rules(doc, master_vendors=master_vendors, vendor_country=vendor_country),
    ]
