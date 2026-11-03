"""Surface-string -> typed value normalization (numbers, money, dates, IDs, booleans)."""

from __future__ import annotations

import datetime as dt
import re

CURRENCY_SYMBOLS = {"€": "EUR", "$": "USD", "£": "GBP"}
CURRENCY_CODES = {"EUR", "USD", "GBP", "CHF", "JPY"}
CURRENCY_WORDS = {"euro": "EUR", "euros": "EUR", "dollar": "USD", "dollars": "USD", "pound": "GBP", "pounds": "GBP"}

MONTHS = {
    m: i
    for i, names in enumerate(
        [
            ("jan", "january"), ("feb", "february"), ("mar", "march"), ("apr", "april"),
            ("may",), ("jun", "june"), ("jul", "july"), ("aug", "august"),
            ("sep", "sept", "september"), ("oct", "october"), ("nov", "november"), ("dec", "december"),
        ],
        start=1,
    )
    for m in names
}

NUMBER_RE = r"-?\d[\d,.' ]*\d|-?\d"

# Month names (longest first so 'september' wins over 'sep'), for date regexes.
MONTH_RE = "(?:" + "|".join(sorted(MONTHS, key=len, reverse=True)) + ")"


def parse_number(raw: str) -> float | None:
    """Parse '1,234.56', '1.234,56', '1 234', '45' -> float."""
    if raw is None:
        return None
    s = str(raw).strip()
    s = re.sub(r"[^\d,.\-' ]", "", s).replace("'", "").replace(" ", "")
    if not s or not re.search(r"\d", s):
        return None
    if "," in s and "." in s:
        # whichever separator comes last is the decimal separator
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        head, _, tail = s.rpartition(",")
        s = s.replace(",", "") if len(tail) == 3 and head else head.replace(",", "") + "." + tail
    elif s.count(".") > 1:
        s = s.replace(".", "")
    try:
        return float(s)
    except ValueError:
        return None


def parse_currency(raw: str) -> str | None:
    if not raw:
        return None
    for sym, code in CURRENCY_SYMBOLS.items():
        if sym in raw:
            return code
    m = re.search(r"\b([A-Z]{3})\b", raw.upper())
    if m and m.group(1) in CURRENCY_CODES:
        return m.group(1)
    for word, code in CURRENCY_WORDS.items():
        if re.search(rf"\b{word}\b", raw.lower()):
            return code
    return None


def parse_date(raw: str) -> dt.date | None:
    if not raw:
        return None
    s = str(raw).strip()
    m = re.search(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", s)
    if m:
        y, mo, d = map(int, m.groups())
        return _safe_date(y, mo, d)
    m = re.search(r"\b(\d{1,2})[./](\d{1,2})[./](\d{4})\b", s)
    if m:  # European day-first convention
        d, mo, y = map(int, m.groups())
        return _safe_date(y, mo, d)
    m = re.search(r"\b([A-Za-z]{3,9})\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b", s)
    if m and m.group(1).lower() in MONTHS:
        return _safe_date(int(m.group(3)), MONTHS[m.group(1).lower()], int(m.group(2)))
    m = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?\.?\s+([A-Za-z]{3,9})\.?,?\s+(\d{4})\b", s)
    if m and m.group(2).lower() in MONTHS:
        return _safe_date(int(m.group(3)), MONTHS[m.group(2).lower()], int(m.group(1)))
    return None


def _safe_date(y: int, mo: int, d: int) -> dt.date | None:
    try:
        return dt.date(y, mo, d)
    except ValueError:
        return None


def parse_bool(raw) -> bool | None:
    if isinstance(raw, bool):
        return raw
    s = str(raw).strip().lower()
    if s in {"true", "yes", "y", "1"}:
        return True
    if s in {"false", "no", "n", "0"}:
        return False
    return None


def normalize_id(raw: str) -> str:
    """'PO 4471', 'po-4471' -> 'PO4471'; 'DE89 3704 ...' -> 'DE893704...'."""
    return re.sub(r"[^0-9A-Za-z]", "", str(raw)).upper()


def normalize_text(raw: str) -> str:
    s = re.sub(r"[^\w\s&]", " ", str(raw).lower())
    return re.sub(r"\s+", " ", s).strip()
