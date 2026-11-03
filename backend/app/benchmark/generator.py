"""Synthetic business-document corpus with injected inconsistencies.

Each document is a plain-text invoice: header, parties, a line-item table, a
totals block, payment section, free-text notes that restate some facts in
prose, and optional terms-and-conditions boilerplate to make it long. A
consistent invoice is generated first; then 0-2 inconsistencies are injected,
each recorded with its type and the line numbers that constitute it.

Documents also carry **distractors** -- statements that look suspicious but are
consistent (an early-payment discount "within 10 days" next to "net 30", an
old framework-agreement date, a complaint window in days). They measure false
positives, which is where whole-document LLM prompting tends to over-report.

Phrasing, date formats and section order vary per document so neither arm can
win by matching one template.
"""

from __future__ import annotations

import datetime as dt
import json
import random
from dataclasses import asdict, dataclass, field

INCONSISTENCY_TYPES = ("arithmetic", "temporal", "value_conflict", "count", "semantic")

VENDORS = [
    ("Acme Industrial Supply GmbH", "DE123456789", "DE89 3704 0044 0532 0130 00"),
    ("Nordwind Logistics AG", "DE987654321", "DE12 5001 0517 0648 4898 90"),
    ("Blue Harbor Consulting Ltd", "GB123456789", "GB33 BUKB 2020 1555 5555 55"),
    ("Pinnacle Manufacturing Co", "DE111222333", "DE44 5001 0517 5407 3249 31"),
    ("Rheinland Facility Services", "DE444555666", "DE02 1203 0000 0000 2020 51"),
    ("Atlas Freight Partners", "GB987654321", "GB94 BARC 1020 1530 0934 59"),
]
BUYERS = ["Kestrel Retail Group", "Hanse Medical Devices GmbH", "Orchid Hospitality Ltd", "Vantage Robotics AG"]
ITEMS = [
    ("Steel bolts M8 (box of 100)", 4.5, 60.0),
    ("Industrial fasteners kit", 38.0, 95.0),
    ("Consulting hours", 95.0, 160.0),
    ("Pallet transport, regional", 140.0, 320.0),
    ("Hydraulic hose assembly", 22.0, 75.0),
    ("Facility cleaning (monthly)", 450.0, 1200.0),
    ("Safety gloves (pack of 12)", 18.0, 32.0),
    ("On-site installation", 600.0, 1500.0),
    ("Software licence, annual", 900.0, 2400.0),
    ("Spare parts set B", 55.0, 140.0),
]
CURRENCIES = [("EUR", 19.0), ("EUR", 7.0), ("GBP", 20.0), ("USD", 10.0)]

BOILERPLATE = [
    "1. Scope. These terms apply to all deliveries and services provided by the supplier.",
    "2. Offers. Offers are non-binding unless expressly designated as binding in writing.",
    "3. Retention of title. Goods remain the property of the supplier until paid in full.",
    "4. Liability. The supplier is liable only for intent and gross negligence.",
    "5. Warranty. The warranty period is 24 months from the date of handover.",
    "6. Complaints. Obvious defects must be notified in writing within 8 days of receipt.",
    "7. Late payment. Interest of 9 percentage points above the base rate applies to overdue amounts.",
    "8. Force majeure. Neither party is liable for delays caused by events beyond its control.",
    "9. Confidentiality. Both parties shall keep confidential all non-public information.",
    "10. Data protection. Personal data is processed in accordance with applicable law.",
    "11. Assignment. Claims against the supplier may not be assigned without written consent.",
    "12. Place of performance. The place of performance is the supplier's registered office.",
    "13. Jurisdiction. The courts at the supplier's registered office have jurisdiction.",
    "14. Severability. Should any provision be invalid, the remaining provisions remain valid.",
    "15. Returns. Returns are accepted within 14 days in original packaging only.",
]


@dataclass
class GroundTruth:
    type: str
    lines: list[int]
    description: str


@dataclass
class GeneratedDoc:
    doc_id: str
    text: str
    ground_truth: list[GroundTruth] = field(default_factory=list)

    @property
    def lines(self) -> list[str]:
        return self.text.split("\n")

    def to_dict(self) -> dict:
        return {"doc_id": self.doc_id, "text": self.text, "ground_truth": [asdict(g) for g in self.ground_truth]}


def _money(x: float) -> str:
    return f"{x:,.2f}"


class _Doc:
    """A consistent invoice as structured data plus its rendering decisions."""

    def __init__(self, rng: random.Random, idx: int, hard: bool = False) -> None:
        self.rng = rng
        self.vendor, self.vat_id, self.iban = rng.choice(VENDORS)
        self.buyer = rng.choice(BUYERS)
        self.currency, self.tax_rate = rng.choice(CURRENCIES)
        self.invoice_no = f"INV-2026-{1000 + idx:04d}"
        self.po = f"PO-{rng.randint(3000, 9999)}"

        self.issue = dt.date(2026, 1, 1) + dt.timedelta(days=rng.randint(0, 270))
        self.order = self.issue - dt.timedelta(days=rng.randint(5, 25))
        self.delivery = self.order + dt.timedelta(days=rng.randint(1, (self.issue - self.order).days))
        self.terms = rng.choice([14, 30, 45, 60])
        self.due = self.issue + dt.timedelta(days=self.terms)

        self.items = []
        if hard:
            picks = [(f"{desc} – lot {rng.randint(10, 99)}", lo, hi) for desc, lo, hi in rng.choices(ITEMS, k=rng.randint(8, 15))]
        else:
            picks = rng.sample(ITEMS, rng.randint(2, 5))
        for desc, lo, hi in picks:
            qty = rng.randint(1, 40) if lo < 100 else rng.randint(1, 6)
            price = round(rng.uniform(lo, hi), 2)
            self.items.append({"desc": desc, "qty": qty, "price": price, "amount": round(qty * price, 2)})

        self.subtotal = round(sum(i["amount"] for i in self.items), 2)
        self.discount = round(self.subtotal * rng.choice([0.03, 0.05]), 2) if rng.random() < 0.3 else 0.0
        self.tax = round((self.subtotal - self.discount) * self.tax_rate / 100, 2)
        self.total = round(self.subtotal - self.discount + self.tax, 2)
        self.paid = round(self.total * rng.choice([0.2, 0.3, 0.5]), 2) if rng.random() < 0.25 else 0.0
        self.balance = round(self.total - self.paid, 2)

        # Rendering choices -- and per-occurrence overrides that injections edit.
        self.date_fmt = rng.choice(["iso", "dot", "long"])
        self.total_line_value = self.total
        self.prose_total = self.total
        self.prose_currency = self.currency
        self.prose_po = self.po
        self.prose_terms = self.terms
        self.stated_count = len(self.items)
        self.show_prose_total = rng.random() < 0.7
        self.show_count = rng.random() < 0.6
        self.show_delivery_claim = rng.random() < 0.5
        self.extra_notes: list[tuple[str, str]] = []  # (role, text)
        self.distractors = rng.sample(
            ["early_discount", "framework", "complaints", "partial_history", "rounding_note"], k=rng.randint(1, 3)
        )
        self.boilerplate = list(BOILERPLATE) if hard else rng.sample(BOILERPLATE, k=rng.choice([0, 0, 6, 10, 15]))
        self.boilerplate.sort(key=lambda s: int(s.split(".")[0]))

    def fmt_date(self, d: dt.date) -> str:
        if self.date_fmt == "iso":
            return d.isoformat()
        if self.date_fmt == "dot":
            return d.strftime("%d.%m.%Y")
        return d.strftime("%B %-d, %Y")

    def c(self, x: float, cur: str | None = None) -> str:
        return f"{cur or self.currency} {_money(x)}"

    def render(self) -> tuple[list[str], dict[str, int]]:
        """Return the document lines and a role -> line-number map."""
        rng = self.rng
        out: list[tuple[str | None, str]] = []

        def add(text: str, role: str | None = None) -> None:
            out.append((role, text))

        add("INVOICE")
        add(self.vendor, "vendor")
        add(rng.choice(["Industriestrasse 12, 40210 Duesseldorf", "14 Quay Street, Bristol BS1 4DB", "Hafenweg 3, 20457 Hamburg"]))
        add(f"{rng.choice(['VAT ID', 'VAT Reg. No.', 'Tax ID'])}: {self.vat_id}", "vat_id")
        add("")
        add(f"Bill to: {self.buyer}", "buyer")
        add("")
        add(f"{rng.choice(['Invoice No', 'Invoice Number', 'Invoice #'])}: {self.invoice_no}", "invoice_no")
        add(f"{rng.choice(['Invoice Date', 'Date of issue', 'Issue date'])}: {self.fmt_date(self.issue)}", "issue")
        add(f"{rng.choice(['Order Date', 'Date of order'])}: {self.fmt_date(self.order)}", "order")
        add(f"{rng.choice(['Delivery Date', 'Date of delivery'])}: {self.fmt_date(self.delivery)}", "delivery")
        add(f"{rng.choice(['Purchase Order', 'PO Number', 'Your PO'])}: {self.po}", "po")
        add(f"Currency: {self.currency}", "currency")
        add("")
        add("Pos | Description | Qty | Unit Price | Amount")
        for i, it in enumerate(self.items, start=1):
            add(f"{i} | {it['desc']} | {it['qty']} | {_money(it['price'])} | {_money(it['amount'])}", f"item{i}")
        add("")
        add(f"{rng.choice(['Subtotal', 'Net total', 'Subtotal (net)'])}: {_money(self.subtotal)}", "subtotal")
        if self.discount:
            add(f"Discount: -{_money(self.discount)}", "discount")
        tax_label = "Sales tax" if self.currency == "USD" else "VAT"
        add(f"{tax_label} {self.tax_rate:g}%: {_money(self.tax)}", "tax")
        add(f"{rng.choice(['Total', 'Total due', 'Grand total', 'Total amount'])}: {self.c(self.total_line_value)}", "total")
        if self.paid:
            add(f"{rng.choice(['Amount paid', 'Less deposit'])}: {_money(self.paid)}", "paid")
            add(f"{rng.choice(['Balance due', 'Amount due'])}: {self.c(self.balance)}", "balance")
        add("")
        terms_line = rng.choice(
            [f"Payment terms: net {self.terms} days", f"Terms: payable within {self.terms} days", f"Payment due {self.terms} days net"]
        )
        add(terms_line, "terms")
        add(f"{rng.choice(['Due Date', 'Payment due by'])}: {self.fmt_date(self.due)}", "due")
        add(f"IBAN: {self.iban}", "iban")
        add("")
        add("Notes:")

        notes: list[tuple[str | None, str]] = []
        if self.show_count:
            notes.append(("count", f"This invoice covers {self.stated_count} items delivered under purchase order {self.prose_po}."))
        elif self.prose_po != self.po:
            notes.append(("prose_po", f"Delivered under purchase order {self.prose_po}."))
        if self.show_prose_total or self.prose_total != self.total or self.prose_currency != self.currency:
            amount = self.balance if self.paid and self.prose_total == self.total else self.prose_total
            what = "the remaining balance" if self.paid and self.prose_total == self.total else "the total amount"
            notes.append(
                ("prose_total", f"Please transfer {what} of {self.c(amount, self.prose_currency)} to the account above by {self.fmt_date(self.due)}.")
            )
        if self.prose_terms != self.terms:
            notes.append(("prose_terms", f"As agreed, invoices are payable within {self.prose_terms} days of the invoice date."))
        if self.show_delivery_claim:
            notes.append(("delivery_claim", f"All goods were delivered in full on {self.fmt_date(self.delivery)}."))
        notes.append((None, rng.choice(["Prices are stated exclusive of VAT.", "Thank you for your business.", "Please quote the invoice number with your payment."])))

        for d in self.distractors:
            if d == "early_discount":
                notes.append((None, f"An early payment discount of 2% applies if paid within {rng.choice([7, 10])} days."))
            elif d == "framework":
                notes.append((None, f"This delivery is governed by our framework agreement FA-2019-07 dated {self.fmt_date(dt.date(2019, 5, 12))}."))
            elif d == "complaints":
                notes.append((None, "Complaints regarding visible damage must be raised within 5 days of delivery."))
            elif d == "partial_history":
                notes.append((None, "An earlier partial shipment under a previous order was invoiced separately last year."))
            elif d == "rounding_note":
                notes.append((None, "Amounts are rounded to the nearest cent."))
        notes.extend(self.extra_notes)
        rng.shuffle(notes)
        for role, text in notes:
            add(text, role)

        if self.boilerplate:
            add("")
            add("General Terms and Conditions")
            for b in self.boilerplate:
                add(b)

        lines = [t for _, t in out]
        roles = {role: i for i, (role, _) in enumerate(out, start=1) if role}
        return lines, roles


# ---------------------------------------------------------------------------
# Injections. Each mutates the document and returns (type, roles, description).
# ---------------------------------------------------------------------------


def _inj_line_math(d: _Doc):
    i = d.rng.randrange(len(d.items))
    it = d.items[i]
    it["price"] = round(it["price"] * d.rng.choice([1.1, 0.9, 1.25]), 2)  # amount column left unchanged
    return "arithmetic", [f"item{i + 1}"], f"Line {i + 1}: quantity × unit price ≠ line amount."


def _inj_total(d: _Doc):
    s = f"{d.total:.2f}"
    digits = [j for j, ch in enumerate(s) if ch.isdigit()]
    j = d.rng.choice(digits[:-3]) if len(digits) > 3 else digits[0]
    new = s[:j] + str((int(s[j]) + d.rng.randint(1, 8)) % 10) + s[j + 1 :]
    d.total_line_value = float(new)
    return "arithmetic", ["total"], "Stated total does not equal subtotal − discount + tax."


def _inj_tax(d: _Doc):
    delta = round(d.tax * d.rng.choice([0.1, -0.1, 0.5]), 2) or 1.0
    d.tax = round(d.tax + delta, 2)
    d.total = round(d.subtotal - d.discount + d.tax, 2)
    d.total_line_value = d.prose_total = d.total
    d.balance = round(d.total - d.paid, 2)
    return "arithmetic", ["tax"], "Tax amount does not match the stated tax rate."


def _inj_due(d: _Doc):
    d.due = d.due + dt.timedelta(days=d.rng.choice([-10, -5, 7, 15]))
    return "temporal", ["due", "terms"], "Due date is not issue date + payment terms."


def _inj_delivery_before_order(d: _Doc):
    d.delivery = d.order - dt.timedelta(days=d.rng.randint(3, 12))
    return "temporal", ["delivery", "order"], "Delivery date precedes the order date."


def _inj_restated(d: _Doc):
    choice = d.rng.choice(["po", "total", "terms"])
    if choice == "po":
        digits = d.po[3:]
        d.prose_po = "PO-" + digits[::-1] if digits[::-1] != digits else "PO-" + str(int(digits) + 11)
        role = "count" if d.show_count else "prose_po"
        return "value_conflict", [role, "po"], "Purchase order number restated differently."
    if choice == "total":
        d.prose_total = round(d.total + d.rng.choice([100, 1000, -50, 10]), 2)
        return "value_conflict", ["prose_total", "total"], "Total amount restated differently in the notes."
    d.prose_terms = d.terms + d.rng.choice([15, 30]) if d.terms < 60 else 30
    return "value_conflict", ["prose_terms", "terms"], "Payment terms restated differently."


def _inj_currency(d: _Doc):
    d.prose_currency = next(c for c in ("USD", "EUR", "GBP") if c != d.currency)
    d.prose_total = d.total if not d.paid else d.balance
    return "value_conflict", ["prose_total", "currency"], "Amount restated in a different currency."


def _inj_count(d: _Doc):
    d.show_count = True
    d.stated_count = len(d.items) + d.rng.choice([-1, 1, 2])
    return "count", ["count"], "Stated number of items differs from the line-item table."


def _inj_semantic(d: _Doc):
    variant = d.rng.choice(["backorder", "final", "paid", "vat"])
    if variant == "backorder":
        d.show_delivery_claim = True
        i = d.rng.randint(1, len(d.items))
        d.extra_notes.append(("sem", f"Position {i} is currently on backorder and will be shipped separately."))
        return "semantic", ["delivery_claim", "sem"], "Claims full delivery but also a backordered item."
    if variant == "final":
        d.extra_notes.append(("sem_a", "This is the final invoice for this order."))
        d.extra_notes.append(("sem", "A further invoice for the remaining deliveries under this order will follow."))
        return "semantic", ["sem_a", "sem"], "Claims to be the final invoice but announces a further invoice."
    if variant == "paid":
        d.extra_notes.append(("sem", "This invoice has already been settled in full; no payment is required."))
        return "semantic", ["sem", "total"], "Claims to be fully paid while an amount is due."
    d.extra_notes.append(("sem", "All prices shown already include VAT."))
    return "semantic", ["sem", "tax"], "Claims prices include VAT while VAT is added on top."


INJECTORS = {
    "line_math": _inj_line_math,
    "total": _inj_total,
    "tax": _inj_tax,
    "due": _inj_due,
    "delivery_before_order": _inj_delivery_before_order,
    "restated": _inj_restated,
    "currency": _inj_currency,
    "count": _inj_count,
    "semantic": _inj_semantic,
}
# Pairs that would touch the same numbers and blur the ground truth.
INCOMPATIBLE = [{"total", "tax"}, {"restated", "currency"}, {"total", "currency"}, {"tax", "currency"}, {"semantic", "tax"}]


def generate_doc(seed: int, idx: int, n_injections: int | None = None, difficulty: str = "standard") -> GeneratedDoc:
    """`standard`: 2-5 line items, 0-2 injections. `hard`: 8-15 line items, full
    boilerplate, 0-3 injections -- long documents with many numbers."""
    hard = difficulty == "hard"
    rng = random.Random(seed * 100_003 + idx + (500_000 if hard else 0))
    d = _Doc(rng, idx, hard=hard)
    if n_injections is None:
        weights = [0.2, 0.35, 0.3, 0.15] if hard else [0.3, 0.45, 0.25, 0.0]
        n_injections = rng.choices([0, 1, 2, 3], weights=weights)[0]

    chosen: list[str] = []
    while len(chosen) < n_injections:
        name = rng.choice(list(INJECTORS))
        if name in chosen or any({name, c} in INCOMPATIBLE for c in chosen):
            continue
        chosen.append(name)

    pending = [INJECTORS[name](d) for name in chosen]
    lines, roles = d.render()
    gt = [GroundTruth(type=t, lines=sorted(roles[r] for r in rs if r in roles), description=desc) for t, rs, desc in pending]
    return GeneratedDoc(doc_id=f"doc-{seed}-{idx:03d}", text="\n".join(lines), ground_truth=gt)


def generate_corpus(n: int, seed: int = 7, difficulty: str = "standard") -> list[GeneratedDoc]:
    return [generate_doc(seed, i, difficulty=difficulty) for i in range(n)]


def save_corpus(docs: list[GeneratedDoc], path: str) -> None:
    with open(path, "w") as f:
        json.dump([d.to_dict() for d in docs], f, indent=2)


def load_corpus(path: str) -> list[GeneratedDoc]:
    with open(path) as f:
        raw = json.load(f)
    return [
        GeneratedDoc(doc_id=r["doc_id"], text=r["text"], ground_truth=[GroundTruth(**g) for g in r["ground_truth"]])
        for r in raw
    ]
