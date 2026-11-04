"""Business-document ontology: canonical slots, their types, and the domain axioms
that must hold between them.

This is the symbolic knowledge the neural extractor does not have to get right:
the LLM only reads values off the page, while arithmetic identities and date
logic are encoded once here and checked exactly by Z3.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field

import z3

# (entity, attribute) -> (value_type, description used in the extraction prompt)
ATTRIBUTES: dict[tuple[str, str], tuple[str, str]] = {
    ("document", "invoice_number"): ("id", "Invoice / document number"),
    ("document", "po_number"): ("id", "Purchase order number the document refers to"),
    ("document", "currency"): ("currency", "Currency of an amount (ISO code). Emit one per explicit currency mention."),
    ("document", "issue_date"): ("date", "Date the document was issued"),
    ("document", "order_date"): ("date", "Date the goods/services were ordered"),
    ("document", "delivery_date"): ("date", "Date goods were delivered / services rendered"),
    ("document", "due_date"): ("date", "Payment due date"),
    ("document", "service_period_start"): ("date", "Start of the billed service period"),
    ("document", "service_period_end"): ("date", "End of the billed service period"),
    ("document", "payment_terms_days"): ("days", "Payment term in days (e.g. 'net 30' -> 30)"),
    ("document", "early_payment_discount_days"): ("days", "Days within which an early-payment discount applies"),
    ("document", "early_payment_discount_rate"): ("percent", "Early-payment (cash) discount percentage"),
    ("document", "subtotal"): ("money", "Net sum of line items before tax and discount"),
    ("document", "discount_amount"): ("money", "Discount deducted from the subtotal"),
    ("document", "tax_rate"): ("percent", "VAT / sales tax rate"),
    ("document", "tax_amount"): ("money", "VAT / sales tax amount"),
    ("document", "total_amount"): ("money", "Gross total (subtotal - discount + tax)"),
    ("document", "amount_paid"): ("money", "Amount already paid (deposit, prepayment)"),
    ("document", "balance_due"): ("money", "Amount still owed (total - amount paid)"),
    ("document", "line_item_count"): ("number", "Number of line items / positions the text says there are"),
    ("vendor", "name"): ("text", "Supplier / seller name"),
    ("vendor", "tax_id"): ("id", "Supplier VAT ID / tax number"),
    ("vendor", "iban"): ("id", "Supplier bank account IBAN"),
    ("buyer", "name"): ("text", "Customer / buyer name"),
    # Canonical claims: qualitative statements the extractor maps onto shared
    # boolean slots so that opposite statements land on the same variable.
    ("delivery", "complete"): (
        "boolean",
        "All goods/services of THIS order delivered (true); anything backordered, outstanding or partially delivered (false)",
    ),
    ("document", "fully_paid"): ("boolean", "Document says it is already paid / settled in full and nothing is owed"),
    ("document", "prices_include_tax"): (
        "boolean",
        "Only from an explicit statement about prices: 'prices include VAT' -> true, 'exclusive of VAT' / "
        "'plus VAT' -> false. A line showing a tax rate or tax amount is NOT such a statement",
    ),
    ("document", "is_final_invoice"): (
        "boolean",
        "This is the final invoice for the order (true); a further invoice for the same order is announced (false)",
    ),
}

LINE_ITEM_ATTRIBUTES: dict[str, tuple[str, str]] = {
    "description": ("text", "Line item description"),
    "quantity": ("number", "Quantity"),
    "unit_price": ("money", "Net price per unit"),
    "amount": ("money", "Line total (net)"),
}

ENTITY_ALIASES = {
    "invoice": "document", "doc": "document", "order": "document", "purchase_order": "document",
    "seller": "vendor", "supplier": "vendor", "issuer": "vendor",
    "customer": "buyer", "client": "buyer", "bill_to": "buyer", "recipient": "buyer",
}

ATTRIBUTE_ALIASES = {
    "total": "total_amount", "grand_total": "total_amount", "amount_due": "balance_due",
    "vat_rate": "tax_rate", "vat": "tax_amount", "vat_amount": "tax_amount", "tax": "tax_amount",
    "net_total": "subtotal", "net_amount": "subtotal", "discount": "discount_amount",
    "invoice_date": "issue_date", "date_of_issue": "issue_date", "payment_terms": "payment_terms_days",
    "po": "po_number", "purchase_order_number": "po_number", "invoice_no": "invoice_number",
    "vat_id": "tax_id", "number_of_items": "line_item_count", "item_count": "line_item_count",
    "price": "unit_price", "qty": "quantity", "line_total": "amount",
}


def _snake(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", s.strip().lower()).strip("_")


def canonical_entity(entity: str) -> str:
    raw = entity.strip().lower()
    m = re.match(r"^(?:line[_ ]?item|item|position|pos)\s*[:#_ ]?\s*(\d+)$", raw)
    if m:
        return f"line_item:{int(m.group(1))}"
    e = _snake(raw)
    return ENTITY_ALIASES.get(e, e)


def canonical_attribute(entity: str, attribute: str) -> str:
    a = _snake(attribute)
    return ATTRIBUTE_ALIASES.get(a, a)


def attribute_type(entity: str, attribute: str) -> str | None:
    if entity.startswith("line_item:"):
        spec = LINE_ITEM_ATTRIBUTES.get(attribute)
    else:
        spec = ATTRIBUTES.get((entity, attribute))
    return spec[0] if spec else None


def line_index(entity: str) -> int:
    return int(entity.split(":")[1])


# ---------------------------------------------------------------------------
# Axioms
# ---------------------------------------------------------------------------

MONEY_TOL = "0.011"  # one cent plus float slack; all money values are rational


@dataclass
class Axiom:
    key: str
    kind: str  # arithmetic | temporal | count | semantic
    description: str
    constraint: z3.BoolRef
    slots: list[tuple[str, str]] = field(default_factory=list)


def approx(a, b, tol: str = MONEY_TOL) -> z3.BoolRef:
    t = z3.RealVal(tol)
    return z3.And(a - b <= t, b - a <= t)


def build_axioms(
    var: Callable[[str, str], z3.ExprRef], present: set[tuple[str, str]], tol: str = MONEY_TOL
) -> list[Axiom]:
    """Instantiate the domain axioms whose slots are mentioned in this document.

    `var(entity, attribute)` returns the Z3 variable for a slot; `present` is the
    set of slots that have at least one asserted fact. An axiom is only added
    when the facts it relates actually exist, so a document that never states a
    subtotal is not penalized for it.
    """

    def ap(a, b):
        return approx(a, b, tol)

    def has(*slots: tuple[str, str]) -> bool:
        return all(s in present for s in slots)

    D = "document"
    axioms: list[Axiom] = []
    line_items = sorted({e for e, _ in present if e.startswith("line_item:")}, key=line_index)

    for li in line_items:
        q, p, a = (li, "quantity"), (li, "unit_price"), (li, "amount")
        if has(q, p, a):
            axioms.append(
                Axiom(
                    f"line_math:{li}",
                    "arithmetic",
                    f"{li}: amount = quantity × unit_price",
                    ap(var(*a), var(*q) * var(*p)),
                    [q, p, a],
                )
            )

    priced = [li for li in line_items if (li, "amount") in present]
    subtotal_known = has((D, "subtotal")) or bool(priced)
    if priced:
        axioms.append(
            Axiom(
                "subtotal_sum",
                "arithmetic",
                "subtotal = sum of line-item amounts",
                ap(var(D, "subtotal"), z3.Sum([var(li, "amount") for li in priced])),
                [(D, "subtotal")] + [(li, "amount") for li in priced],
            )
        )

    discount = var(D, "discount_amount") if has((D, "discount_amount")) else z3.RealVal(0)
    discount_slots = [(D, "discount_amount")] if has((D, "discount_amount")) else []

    if subtotal_known and has((D, "tax_rate"), (D, "tax_amount")):
        sub, rate, tax = var(D, "subtotal"), var(D, "tax_rate"), var(D, "tax_amount")
        axioms.append(
            Axiom(
                "tax_rate",
                "arithmetic",
                "tax_amount = tax_rate × (subtotal − discount)",
                # Accept tax computed before or after the discount.
                z3.Or(ap(tax, (sub - discount) * rate / 100), ap(tax, sub * rate / 100)),
                [(D, "subtotal"), (D, "tax_rate"), (D, "tax_amount")] + discount_slots,
            )
        )

    if subtotal_known and has((D, "total_amount")) and (has((D, "tax_amount")) or has((D, "tax_rate"))):
        sub = var(D, "subtotal")
        if has((D, "tax_amount")):
            tax, tax_slots = var(D, "tax_amount"), [(D, "tax_amount")]
        else:
            tax, tax_slots = (sub - discount) * var(D, "tax_rate") / 100, [(D, "tax_rate")]
        axioms.append(
            Axiom(
                "total_sum",
                "arithmetic",
                "total_amount = subtotal − discount + tax_amount",
                ap(var(D, "total_amount"), sub - discount + tax),
                [(D, "subtotal"), (D, "total_amount")] + tax_slots + discount_slots,
            )
        )

    if has((D, "balance_due"), (D, "total_amount")):
        paid = var(D, "amount_paid") if has((D, "amount_paid")) else z3.RealVal(0)
        axioms.append(
            Axiom(
                "balance",
                "arithmetic",
                "balance_due = total_amount − amount_paid",
                ap(var(D, "balance_due"), var(D, "total_amount") - paid),
                [(D, "balance_due"), (D, "total_amount")] + ([(D, "amount_paid")] if has((D, "amount_paid")) else []),
            )
        )

    if has((D, "issue_date"), (D, "payment_terms_days"), (D, "due_date")):
        axioms.append(
            Axiom(
                "due_date",
                "temporal",
                "due_date = issue_date + payment_terms_days",
                var(D, "due_date") == var(D, "issue_date") + var(D, "payment_terms_days"),
                [(D, "issue_date"), (D, "payment_terms_days"), (D, "due_date")],
            )
        )

    for before, after, desc in (
        ("order_date", "delivery_date", "order_date ≤ delivery_date"),
        ("order_date", "issue_date", "order_date ≤ issue_date"),
        ("issue_date", "due_date", "issue_date ≤ due_date"),
        ("service_period_start", "service_period_end", "service_period_start ≤ service_period_end"),
    ):
        if has((D, before), (D, after)):
            axioms.append(
                Axiom(
                    f"order:{before}<={after}",
                    "temporal",
                    desc,
                    var(D, before) <= var(D, after),
                    [(D, before), (D, after)],
                )
            )

    if has((D, "fully_paid"), (D, "total_amount")):
        if has((D, "balance_due")):
            owed, owed_slots = var(D, "balance_due"), [(D, "balance_due")]
        else:
            paid = var(D, "amount_paid") if has((D, "amount_paid")) else z3.RealVal(0)
            owed = var(D, "total_amount") - paid
            owed_slots = [(D, "total_amount")] + ([(D, "amount_paid")] if has((D, "amount_paid")) else [])
        axioms.append(
            Axiom(
                "fully_paid",
                "semantic",
                "if the document is fully paid, nothing remains owed",
                z3.Implies(var(D, "fully_paid"), owed <= z3.RealVal(tol)),
                [(D, "fully_paid")] + owed_slots,
            )
        )

    if has((D, "prices_include_tax"), (D, "total_amount")) and subtotal_known:
        axioms.append(
            Axiom(
                "tax_inclusive",
                "semantic",
                "if prices include tax, the total equals the (discounted) sum of prices",
                z3.Implies(var(D, "prices_include_tax"), ap(var(D, "total_amount"), var(D, "subtotal") - discount)),
                [(D, "prices_include_tax"), (D, "total_amount"), (D, "subtotal")] + discount_slots,
            )
        )

    if has((D, "line_item_count")) and line_items:
        axioms.append(
            Axiom(
                "line_count",
                "count",
                f"line_item_count = number of listed line items ({len(line_items)})",
                var(D, "line_item_count") == len(line_items),
                [(D, "line_item_count")],
            )
        )

    return axioms


def prompt_vocabulary() -> str:
    """Ontology rendered for the extraction prompt."""
    rows = [f"- {e}.{a} ({t}): {d}" for (e, a), (t, d) in ATTRIBUTES.items()]
    rows += [f"- line_item:<n>.{a} ({t}): {d}" for a, (t, d) in LINE_ITEM_ATTRIBUTES.items()]
    return "\n".join(rows)
