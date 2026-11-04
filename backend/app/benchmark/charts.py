"""Render the README's benchmark charts as SVG from saved result files.

    python -m app.benchmark.charts \
        --standard ../benchmarks/results-standard-gpt-4o-mini.json \
        --hard ../benchmarks/results-hard-gpt-4o-mini.json \
        --out ../docs/assets

Standard library only, so the charts can be regenerated anywhere.
"""

from __future__ import annotations

import argparse
import json
from html import escape
from pathlib import Path

FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
INK = "#0f172a"
MUTED = "#64748b"
GRID = "#e2e8f0"
CARD = "#ffffff"
BORDER = "#e2e8f0"

SYSTEMS = [
    ("baseline", "LLM baseline", "#94a3b8"),
    ("symbolic", "Symbolic only", "#c4b5fd"),
    ("neurosymbolic", "Neurosymbolic", "#7c3aed"),
]
KINDS = [
    ("arithmetic", "Arithmetic"),
    ("temporal", "Dates"),
    ("value_conflict", "Conflicting values"),
    ("count", "Item count"),
    ("semantic", "Contradicting claims"),
]


def _text(x, y, s, *, size=13, fill=INK, anchor="start", weight=400) -> str:
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" '
        f'text-anchor="{anchor}" font-weight="{weight}">{escape(str(s))}</text>'
    )


def _rect(x, y, w, h, fill, rx=3) -> str:
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{max(w, 0):.1f}" height="{max(h, 0):.1f}" rx="{rx}" fill="{fill}"/>'


def _svg(width, height, body: list[str], title: str) -> str:
    return "\n".join(
        [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" font-family="{FONT}" role="img" aria-label="{escape(title)}">',
            f"<title>{escape(title)}</title>",
            f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="14" fill="{CARD}" stroke="{BORDER}"/>',
            *body,
            "</svg>",
        ]
    )


def _legend(x, y, entries) -> list[str]:
    out = []
    for label, color in entries:
        out.append(_rect(x, y - 10, 12, 12, color, rx=3))
        out.append(_text(x + 18, y, label, size=12, fill=MUTED))
        x += 30 + 7.2 * len(label)
    return out


def _bar_panel(x0, y0, w, h, title, results, metric, fmt, vmax) -> list[str]:
    """Vertical grouped bars: one group per corpus, one bar per system."""
    out = [_text(x0, y0, title, size=14, weight=600)]
    top, bottom = y0 + 22, y0 + h - 26
    plot_h = bottom - top
    for i in range(5):
        gy = bottom - plot_h * i / 4
        out.append(f'<line x1="{x0}" y1="{gy:.1f}" x2="{x0 + w}" y2="{gy:.1f}" stroke="{GRID}"/>')
    group_w = w / len(results)
    bar_w = min(34, (group_w - 30) / len(SYSTEMS))
    for gi, (corpus, systems) in enumerate(results.items()):
        gx = x0 + gi * group_w + (group_w - bar_w * len(SYSTEMS) - 6 * (len(SYSTEMS) - 1)) / 2
        for si, (key, _, color) in enumerate(SYSTEMS):
            v = metric(systems[key])
            bh = plot_h * v / vmax
            bx = gx + si * (bar_w + 6)
            out.append(_rect(bx, bottom - bh, bar_w, bh, color))
            out.append(_text(bx + bar_w / 2, bottom - bh - 6, fmt(v), size=11, fill=INK, anchor="middle", weight=600))
        out.append(_text(x0 + gi * group_w + group_w / 2, bottom + 18, corpus, size=12, fill=MUTED, anchor="middle"))
    return out


def overview_chart(results: dict[str, dict]) -> str:
    width, height = 960, 400
    body = [
        _text(32, 44, "Same model, different architecture", size=20, weight=700),
        _text(32, 68, "GPT-4o mini on synthetic invoices with injected inconsistencies (standard: 40 docs, hard: 30 long docs)",
              size=13, fill=MUTED),
        *_legend(32, 102, [(label, color) for _, label, color in SYSTEMS]),
    ]
    panel_w, gap, y0, h = 270, 45, 140, 240
    body += _bar_panel(32, y0, panel_w, h, "F1 score  (higher is better)", results,
                       lambda s: s["f1"], lambda v: f"{v:.2f}", 1.0)
    fp_max = max(s["fp"] for systems in results.values() for s in systems.values())
    body += _bar_panel(32 + panel_w + gap, y0, panel_w, h, "False positives  (lower is better)", results,
                       lambda s: s["fp"], lambda v: f"{v:d}", fp_max * 1.15)
    body += _bar_panel(32 + 2 * (panel_w + gap), y0, panel_w, h, "Clean docs falsely flagged", results,
                       lambda s: s["clean_docs_with_false_alarm"] / s["clean_docs"],
                       lambda v: f"{v:.0%}", 1.15)
    return _svg(width, height, body, "Benchmark overview: LLM baseline vs neurosymbolic")


def recall_chart(results: dict[str, dict]) -> str:
    """Horizontal bars of recall per kind, standard and hard corpora pooled."""
    shown = [SYSTEMS[0], SYSTEMS[2]]
    width, row_h = 960, 58
    top = 120
    height = top + row_h * len(KINDS) + 30
    bar_x, bar_w = 32 + 190, 600
    body = [
        _text(32, 44, "Recall by kind of inconsistency", size=20, weight=700),
        _text(32, 68, "Injected inconsistencies found, standard and hard corpora combined", size=13, fill=MUTED),
        *_legend(32, 100, [(label, color) for _, label, color in shown]),
    ]
    for ki, (kind, label) in enumerate(KINDS):
        y = top + ki * row_h
        body.append(_text(32, y + 24, label, size=13, weight=600))
        for si, (key, _, color) in enumerate(shown):
            found = sum(s[key]["recall_by_type"][kind]["found"] for s in results.values())
            total = sum(s[key]["recall_by_type"][kind]["total"] for s in results.values())
            by = y + 6 + si * 22
            body.append(_rect(bar_x, by, bar_w, 16, "#f1f5f9", rx=4))
            body.append(_rect(bar_x, by, bar_w * found / total, 16, color, rx=4))
            body.append(_text(bar_x + bar_w + 12, by + 13, f"{found}/{total}  ({found / total:.0%})",
                              size=12, fill=MUTED))
    return _svg(width, height, body, "Recall by kind of inconsistency")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--standard", type=Path, required=True)
    parser.add_argument("--hard", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=Path("../docs/assets"))
    args = parser.parse_args()

    results = {
        "Standard": json.loads(args.standard.read_text())["systems"],
        "Hard": json.loads(args.hard.read_text())["systems"],
    }
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "benchmark-overview.svg").write_text(overview_chart(results))
    (args.out / "recall-by-kind.svg").write_text(recall_chart(results))
    print(f"Wrote charts to {args.out}")


if __name__ == "__main__":
    main()
