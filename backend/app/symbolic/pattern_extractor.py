"""Deterministic pattern extractor.

A no-LLM extractor for the most common labeled fields of business documents
(totals, tax, dates, payment terms, references, line-item tables). It has two
jobs:

* fallback when no API key is configured, so the pipeline still runs end to end;
* the "symbolic-only" arm of the benchmark: same reasoner, no neural
  extraction. It cannot read free-form claims (e.g. "item 2 is on
  backorder"), which is exactly the gap the LLM extractor is there to close.
"""

from __future__ import annotations

import re

from . import normalize
from .facts import Fact, FactBuilder

CUR = r"(?:EUR|USD|GBP|CHF|€|\$|£)"
AMOUNT = r"-?\d{1,3}(?:,\d{3})+(?:\.\d{1,2})?|-?\d+(?:\.\d{1,2})?"
MONEY = rf"(?P<cur1>{CUR})?\s*(?P<num>{AMOUNT})(?!\s*%)(?:\s*(?P<cur2>{CUR}))?"
DATE = (
    r"(?P<date>\d{4}-\d{1,2}-\d{1,2}|\d{1,2}[./]\d{1,2}[./]\d{4}"
    rf"|{normalize.MONTH_RE}\.? \d{{1,2}}(?:st|nd|rd|th)?,? \d{{4}}"
    rf"|\d{{1,2}}(?:st|nd|rd|th)?\.? {normalize.MONTH_RE}\.?,? \d{{4}})"
)
SEP = r"\s*[:=]?\s*"

WORD_NUMBERS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve".split()
)}

EARLY_PAYMENT_CTX = re.compile(r"early|skonto|cash discount|prompt payment|discount of", re.I)
NON_PAYMENT_DAYS_CTX = re.compile(r"complain|claim|defect|notif|return|warrant|deliver|ship|cancel", re.I)
PAYMENT_CTX = re.compile(r"pay|due|terms|net\b|transfer|settle", re.I)

# (slot, compiled regex, value kind). Order matters only for readability;
# every pattern is applied to every line.
MONEY_PATTERNS = [
    ("subtotal", rf"\b(?:sub-?\s?total|net\s+total|net\s+amount|total\s+net)(?:\s*\(net\))?{SEP}{MONEY}"),
    ("discount_amount", rf"\bdiscount(?:\s*\(\s*\d+(?:\.\d+)?\s*%\s*\))?{SEP}-?\s*{MONEY}"),
    ("tax_amount", rf"\b(?:VAT|sales\s+tax|tax|MwSt\.?|USt\.?)(?:\s*\(?\s*\d{{1,2}}(?:\.\d+)?\s*%\s*\)?)?\s*[:=]\s*{MONEY}"),
    (
        "total_amount",
        rf"(?<!sub)(?<!sub-)(?<!sub )(?<!net )\b(?:grand\s+total|invoice\s+total|total\s+amount(?:\s+due|\s+payable)?"
        rf"|total\s+(?:due|payable)|total(?:\s+\(gross\))?)(?:\s+of)?{SEP}{MONEY}",
    ),
    ("amount_paid", rf"\b(?:amount\s+paid|paid\s+to\s+date|less\s+(?:deposit|prepayment)|deposit\s+(?:paid|received)|prepayment(?:\s+received)?){SEP}-?\s*{MONEY}"),
    ("balance_due", rf"\b(?:balance\s+due|amount\s+due|outstanding\s+balance|remaining\s+balance|amount\s+payable)(?:\s+of)?{SEP}{MONEY}"),
]

DATE_PATTERNS = [
    ("issue_date", rf"\b(?:invoice\s+date|date\s+of\s+issue|issue\s+date|issued(?:\s+on)?){SEP}{DATE}", None),
    ("order_date", rf"\b(?:order\s+date|date\s+of\s+order|ordered(?:\s+on)?){SEP}{DATE}", None),
    ("delivery_date", rf"\b(?:delivery\s+date|date\s+of\s+delivery|delivered(?:\s+[a-z]+){{0,4}}?\s+on|shipped\s+on){SEP}{DATE}", None),
    ("due_date", rf"\b(?:due\s+date|payment\s+due(?:\s+(?:on|by|date))?|payable\s+(?:by|until|no\s+later\s+than)|due\s+(?:on|by)){SEP}{DATE}", None),
    ("due_date", rf"\bby\s+{DATE}", PAYMENT_CTX),
]

DAYS_PATTERNS = [
    r"\bnet\s*(?P<d>\d{1,3})\b",
    r"\b(?P<d>\d{1,3})\s+days\s+net\b",
    r"\bpayment\s+terms?\s*:?\s*(?P<d>\d{1,3})\s+days\b",
    r"\b(?:within|in)\s+(?P<d>\d{1,3})\s+(?:calendar\s+)?days\b",
]

ID_PATTERNS = [
    ("document", "invoice_number", r"\binvoice\s*(?:no\.?|number|#)\s*[:#]?\s*(?P<v>(?=[A-Z\-/]*\d)[A-Z0-9][A-Z0-9\-/]{2,})"),
    ("document", "po_number", r"\b(?:purchase\s+order|P\.?O\.?)(?:\s*(?:no\.?|number|#|ref(?:erence)?))?\s*[:#]?\s*(?:PO)?[-\s]?(?P<v>\d{3,}[\d-]*)"),
    ("vendor", "tax_id", r"\b(?:VAT\s*(?:ID|Reg\.?\s*No\.?|number|no\.?)|Tax\s*(?:ID|No\.?|number)|USt-?IdNr\.?|EIN)\s*:?\s*(?P<v>[A-Z]{2}\s?[0-9A-Z]{8,12}|\d{2}-\d{7})"),
    ("vendor", "iban", r"\bIBAN\s*:?\s*(?P<v>[A-Z]{2}\d{2}(?:\s?[0-9A-Z]{4}){2,7}(?:\s?[0-9A-Z]{1,3})?)"),
]

COUNT_PATTERNS = [
    r"\b(?:covers|comprises|includes|lists|contains|consists\s+of)\s+(?P<n>\d{1,3}|[a-z]+)\s+(?:line\s+)?(?:items|positions)\b",
    r"\bnumber\s+of\s+(?:line\s+)?(?:items|positions)\s*:?\s*(?P<n>\d{1,3})\b",
]

TAX_RATE_PATTERNS = [
    r"\b(?:VAT|sales\s+tax|tax|MwSt\.?|USt\.?)\s*\(?\s*(?P<r>\d{1,2}(?:\.\d+)?)\s*%",
    r"(?P<r>\d{1,2}(?:\.\d+)?)\s*%\s*(?:VAT|sales\s+tax|tax)\b",
]


def extract(lines: list[str]) -> list[Fact]:
    b = FactBuilder(source="pattern")
    item_counter = 0

    for n, line in enumerate(lines, start=1):
        if not line.strip():
            continue

        item = _table_row(line)
        if item:
            item_counter += 1
            pos = item.pop("pos") or item_counter
            for attr, value in item.items():
                b.add(f"line_item:{pos}", attr, value, [n], quote=line)
            continue

        early = bool(EARLY_PAYMENT_CTX.search(line))

        for attr, pattern in MONEY_PATTERNS:
            if early and attr == "discount_amount":
                continue
            for m in re.finditer(pattern, line, re.I):
                b.add("document", attr, m.group("num"), [n], quote=m.group(0))
                cur = m.group("cur1") or m.group("cur2")
                if cur:
                    b.add("document", "currency", normalize.parse_currency(cur), [n], quote=m.group(0))

        for attr, pattern, ctx in DATE_PATTERNS:
            if ctx is not None and not ctx.search(line):
                continue
            for m in re.finditer(pattern, line, re.I):
                b.add("document", attr, m.group("date"), [n], quote=m.group(0))

        m = re.search(rf"\bservice\s+period{SEP}{DATE}\s*(?:-|–|to|until)\s*{DATE.replace('?P<date>', '?P<end>')}", line, re.I)
        if m:
            b.add("document", "service_period_start", m.group("date"), [n], quote=m.group(0))
            b.add("document", "service_period_end", m.group("end"), [n], quote=m.group(0))

        for pattern in DAYS_PATTERNS:
            for m in re.finditer(pattern, line, re.I):
                if early:
                    b.add("document", "early_payment_discount_days", m.group("d"), [n], quote=m.group(0))
                elif pattern.startswith(r"\bnet") or (PAYMENT_CTX.search(line) and not NON_PAYMENT_DAYS_CTX.search(line)):
                    b.add("document", "payment_terms_days", m.group("d"), [n], quote=m.group(0))

        for entity, attr, pattern in ID_PATTERNS:
            for m in re.finditer(pattern, line, re.I):
                b.add(entity, attr, m.group("v"), [n], quote=m.group(0))

        for pattern in COUNT_PATTERNS:
            for m in re.finditer(pattern, line, re.I):
                raw = m.group("n").lower()
                count = WORD_NUMBERS.get(raw, raw if raw.isdigit() else None)
                if count is not None:
                    b.add("document", "line_item_count", count, [n], quote=m.group(0))

        for pattern in TAX_RATE_PATTERNS:
            if early:
                break
            for m in re.finditer(pattern, line, re.I):
                b.add("document", "tax_rate", m.group("r"), [n], quote=m.group(0))
        if early:
            m = re.search(r"(?P<r>\d{1,2}(?:\.\d+)?)\s*%", line)
            if m:
                b.add("document", "early_payment_discount_rate", m.group("r"), [n], quote=m.group(0))

        m = re.search(r"\bcurrency\s*:?\s*(?P<c>[A-Z]{3})\b", line, re.I)
        if m:
            b.add("document", "currency", m.group("c").upper(), [n], quote=m.group(0))

    return b.facts


NUMERIC_CELL = re.compile(rf"^{CUR}?\s*-?[\d.,]+\s*(?:{CUR})?$")


def _table_row(line: str) -> dict | None:
    """`1 | Steel bolts M8 | 12 | 4.50 | 54.00` -> line item fields."""
    if "|" not in line:
        return None
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    numeric = [(i, c) for i, c in enumerate(cells) if NUMERIC_CELL.match(c)]
    texts = [c for c in cells if c and not NUMERIC_CELL.match(c)]
    if len(numeric) < 3 or not texts:
        return None
    pos = None
    if len(numeric) >= 4 and numeric[0][0] == 0 and re.fullmatch(r"\d{1,3}", numeric[0][1]):
        pos = int(numeric[0][1])
    qty, price, amount = (c for _, c in numeric[-3:])
    return {"pos": pos, "description": texts[0], "quantity": qty, "unit_price": price, "amount": amount}
