"""Typed facts: the interface between the neural extractor and the symbolic reasoner.

A fact is one atomic statement the document makes, e.g. "line 14 says the total
is 1,190.00", normalized into (entity, attribute, typed value) and tied back to
the line(s) it came from. Facts are never merged or reconciled at this stage --
if the document states the total twice with different values, that is two
facts, and the reasoner is what notices they cannot both hold.
"""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import asdict, dataclass, field
from typing import Any

from . import normalize
from .ontology import ATTRIBUTES, attribute_type, canonical_attribute, canonical_entity

# value types the solver reasons over
# Amounts the ontology defines as deducted, so their sign is presentational.
MAGNITUDE_ATTRIBUTES = {"discount_amount", "amount_paid"}

ASSERTED_TYPES = {"money", "number", "percent", "days", "date", "id", "currency", "boolean"}


@dataclass
class Fact:
    key: str
    entity: str
    attribute: str
    value: Any
    value_type: str
    lines: list[int]
    quote: str = ""
    source: str = "pattern"  # "pattern" | "llm"
    asserted: bool = True  # False -> informational only, not given to the solver

    @property
    def slot(self) -> tuple[str, str]:
        return (self.entity, self.attribute)

    def display_value(self) -> str:
        return format_value(self.value, self.value_type)

    def describe(self) -> str:
        lines = ", ".join(f"L{n}" for n in self.lines)
        return f"{lines}: {self.entity}.{self.attribute} = {self.display_value()}"

    def to_dict(self) -> dict:
        d = asdict(self)
        d["value"] = self.display_value()
        return d


def format_value(value: Any, value_type: str) -> str:
    if value_type == "money":
        return f"{value:,.2f}"
    if value_type == "percent":
        return f"{value:g}%"
    if value_type == "days":
        return f"{value} days"
    if value_type == "date" and isinstance(value, dt.date):
        return value.isoformat()
    if value_type == "boolean":
        return "true" if value else "false"
    if value_type == "number" and isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


@dataclass
class FactBuilder:
    """Assigns fact keys and normalizes raw (entity, attribute, value) triples."""

    source: str
    facts: list[Fact] = field(default_factory=list)
    _counter: int = 0
    prefix: str = "F"

    def add(
        self,
        entity: str,
        attribute: str,
        raw_value: Any,
        lines: list[int],
        *,
        value_type: str | None = None,
        quote: str = "",
    ) -> Fact | None:
        entity = canonical_entity(entity)
        attribute = canonical_attribute(entity, attribute)
        known_type = attribute_type(entity, attribute)
        vtype = known_type or (value_type or "text")

        value = coerce(raw_value, vtype)
        if value is None:
            return None
        if attribute == "po_number":
            value = re.sub(r"^PO(?=\d)", "", value)  # 'PO-4471' and '4471' are the same reference
        if attribute in MAGNITUDE_ATTRIBUTES:
            value = abs(value)  # 'Discount: -50.00' and 'Discount: 50.00' state the same deduction

        # Free-form attributes outside the ontology are only reasoned over when
        # they are boolean claims ("delivery.complete = false"); anything else
        # is kept for display but not asserted, to avoid conflicts between
        # loosely named slots.
        in_ontology = known_type is not None
        asserted = vtype in ASSERTED_TYPES and (in_ontology or vtype == "boolean")

        for existing in self.facts:
            if existing.slot == (entity, attribute) and existing.value == value and existing.lines == lines:
                return existing  # exact duplicate from the same line(s)

        self._counter += 1
        fact = Fact(
            key=f"{self.prefix}{self._counter}",
            entity=entity,
            attribute=attribute,
            value=value,
            value_type=vtype,
            lines=sorted(set(lines)),
            quote=quote.strip()[:200],
            source=self.source,
            asserted=asserted,
        )
        self.facts.append(fact)
        return fact


def coerce(raw: Any, value_type: str) -> Any:
    if raw is None:
        return None
    if value_type in {"money", "number", "percent"}:
        if isinstance(raw, (int, float)) and not isinstance(raw, bool):
            return round(float(raw), 4)
        n = normalize.parse_number(str(raw).replace("%", ""))
        return None if n is None else round(n, 4)
    if value_type == "days":
        if isinstance(raw, (int, float)) and not isinstance(raw, bool):
            return int(raw)
        m = re.search(r"\d+", str(raw))
        return int(m.group()) if m else None
    if value_type == "date":
        if isinstance(raw, dt.date):
            return raw
        return normalize.parse_date(str(raw))
    if value_type == "boolean":
        return normalize.parse_bool(raw)
    if value_type == "id":
        v = normalize.normalize_id(raw)
        return v or None
    if value_type == "currency":
        return normalize.parse_currency(str(raw)) or (str(raw).strip().upper() or None)
    s = str(raw).strip()
    return s or None


def merge(*fact_lists: list[Fact]) -> list[Fact]:
    """Union of facts from several extractors, dropping exact duplicates
    (same slot, value and lines) and re-keying so keys stay unique."""
    merged: list[Fact] = []
    seen: set[tuple] = set()
    for facts in fact_lists:
        for f in facts:
            sig = (f.entity, f.attribute, str(f.value), tuple(f.lines))
            if sig in seen:
                continue
            seen.add(sig)
            merged.append(f)
    for i, f in enumerate(merged, start=1):
        f.key = f"F{i}"
    return merged


__all__ = ["ATTRIBUTES", "Fact", "FactBuilder", "coerce", "format_value", "merge"]
