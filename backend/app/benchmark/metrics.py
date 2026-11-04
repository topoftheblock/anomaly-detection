"""Scoring predictions against injected ground truth.

Matching is by line overlap: a prediction matches a ground-truth
inconsistency if they cite at least one common line. Matching is one-to-one
(greedy by overlap size). An unmatched prediction that still overlaps a
ground-truth item is a *duplicate* (the same problem reported twice) and is
neither rewarded nor penalized; any other unmatched prediction is a false
positive. The same rule applies to every system.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import asdict, dataclass, field

from .generator import INCONSISTENCY_TYPES, GroundTruth


@dataclass
class Prediction:
    lines: list[int]
    type: str
    description: str = ""


@dataclass
class DocScore:
    tp: int = 0
    fp: int = 0
    fn: int = 0
    duplicates: int = 0
    found_types: list[str] = field(default_factory=list)  # GT types that were matched
    missed_types: list[str] = field(default_factory=list)
    type_correct: int = 0  # matched predictions whose type label equals the GT type
    false_positives: list[dict] = field(default_factory=list)


def score_doc(gt: list[GroundTruth], preds: list[Prediction]) -> DocScore:
    pairs = []
    for gi, g in enumerate(gt):
        for pi, p in enumerate(preds):
            overlap = len(set(g.lines) & set(p.lines))
            if overlap:
                pairs.append((overlap, gi, pi))
    pairs.sort(reverse=True)

    s = DocScore()
    gt_done: set[int] = set()
    pred_done: set[int] = set()
    for _, gi, pi in pairs:
        if gi in gt_done or pi in pred_done:
            continue
        gt_done.add(gi)
        pred_done.add(pi)
        s.tp += 1
        s.found_types.append(gt[gi].type)
        s.type_correct += preds[pi].type == gt[gi].type

    gt_lines = {n for g in gt for n in g.lines}
    for pi, p in enumerate(preds):
        if pi in pred_done:
            continue
        if set(p.lines) & gt_lines:
            s.duplicates += 1
        else:
            s.fp += 1
            s.false_positives.append(asdict(p))

    for gi, g in enumerate(gt):
        if gi not in gt_done:
            s.fn += 1
            s.missed_types.append(g.type)
    return s


def _prf(tp: int, fp: int, fn: int) -> dict:
    p = tp / (tp + fp) if tp + fp else 1.0
    r = tp / (tp + fn) if tp + fn else 1.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    return {"precision": round(p, 3), "recall": round(r, 3), "f1": round(f1, 3)}


def aggregate(scores: list[DocScore], clean_flags: list[bool]) -> dict:
    tp = sum(s.tp for s in scores)
    fp = sum(s.fp for s in scores)
    fn = sum(s.fn for s in scores)

    found = defaultdict(int)
    total = defaultdict(int)
    for s in scores:
        for t in s.found_types:
            found[t] += 1
            total[t] += 1
        for t in s.missed_types:
            total[t] += 1

    clean = [s for s, c in zip(scores, clean_flags, strict=True) if c]
    return {
        **_prf(tp, fp, fn),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "duplicates": sum(s.duplicates for s in scores),
        "type_accuracy": round(sum(s.type_correct for s in scores) / tp, 3) if tp else None,
        "recall_by_type": {
            t: {"found": found[t], "total": total[t], "recall": round(found[t] / total[t], 3)}
            for t in INCONSISTENCY_TYPES
            if total[t]
        },
        "clean_docs": len(clean),
        "clean_docs_with_false_alarm": sum(1 for s in clean if s.fp),
        "exact_docs": sum(1 for s in scores if s.fp == 0 and s.fn == 0),
    }
