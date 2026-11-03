"""Deterministic grounding of LLM-extracted facts.

Before an LLM fact reaches the solver, its value must literally appear on the
line it cites: the number, date, ID or currency must be readable from that
line, and a claim's quote must match it. Small models sometimes cite a
neighbouring line, so the check also looks up to `WINDOW` lines away and
re-anchors the fact there. Facts whose value appears nowhere nearby are
dropped as hallucinated or misread.
"""

from __future__ import annotations

import re

from . import normalize
from .facts import Fact

WINDOW = 3
NUMBER_TOKEN = re.compile(r"\d[\d,.]*\d|\d")
DATE_TOKEN = re.compile(
    r"\d{4}-\d{1,2}-\d{1,2}|\d{1,2}[./]\d{1,2}[./]\d{4}"
    rf"|\b{normalize.MONTH_RE}\.? \d{{1,2}}(?:st|nd|rd|th)?,? \d{{4}}"
    rf"|\b\d{{1,2}}(?:st|nd|rd|th)?\.? {normalize.MONTH_RE}\.?,? \d{{4}}",
    re.I,
)
WORD_NUMBERS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve".split())}


def _numbers(line: str) -> list[float]:
    out = [n for n in (normalize.parse_number(t) for t in NUMBER_TOKEN.findall(line)) if n is not None]
    out += [float(WORD_NUMBERS[w]) for w in re.findall(r"[a-z]+", line.lower()) if w in WORD_NUMBERS]
    return out


def value_on_line(fact: Fact, line: str) -> bool:
    t, v = fact.value_type, fact.value
    if not line.strip():
        return False
    if t in {"money", "number", "percent", "days"}:
        return any(abs(abs(n) - abs(float(v))) < 0.006 for n in _numbers(line))
    if t == "date":
        return any(normalize.parse_date(m) == v for m in DATE_TOKEN.findall(line))
    if t == "id":
        return str(v) in normalize.normalize_id(line)
    if t == "currency":
        return str(v) in line.upper() or normalize.parse_currency(line) == v
    # boolean claims and free text: the quote must match the line
    return _quote_matches(fact.quote, line)


def _quote_matches(quote: str, line: str) -> bool:
    words = [w for w in normalize.normalize_text(quote).split() if len(w) > 2]
    if not words:
        return True  # nothing to check against
    line_words = set(normalize.normalize_text(line).split())
    return sum(w in line_words for w in words) / len(words) >= 0.6


def ground(fact: Fact, lines: list[str]) -> Fact | None:
    """Return the fact anchored to the line(s) that actually state it, or None."""
    anchored: list[int] = []
    for n in fact.lines:
        for offset in (0, -1, 1, -2, 2, -3, 3)[: 2 * WINDOW + 1]:
            m = n + offset
            if 1 <= m <= len(lines) and value_on_line(fact, lines[m - 1]):
                anchored.append(m)
                break
    if not anchored:
        return None
    fact.lines = sorted(set(anchored))
    return fact
