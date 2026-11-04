"""Benchmark runner.

    python -m app.benchmark.run --docs 40 --systems baseline,symbolic,neurosymbolic
    python -m app.benchmark.run --docs 30 --difficulty hard

Systems:
  baseline                  whole document -> LLM -> "find the inconsistencies"
  symbolic                  pattern extraction -> Z3 (no LLM)
  neurosymbolic             LLM + pattern extraction -> grounding -> Z3 (verifier explains only)
  neurosymbolic+verifier    same run, verifier rejections dropped (ablation, no extra cost)

Writes benchmark_results/<timestamp>.json and benchmark_results/latest.json.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path

from app.agents.orchestrator import analyze
from app.config import settings

from . import baseline
from .generator import GeneratedDoc, generate_corpus, load_corpus, save_corpus
from .metrics import Prediction, aggregate, score_doc

RESULTS_DIR = "benchmark_results"
LLM_SYSTEMS = {"baseline", "neurosymbolic"}

# USD per million tokens (input, output), for the cost column only.
PRICING = {
    "gpt-4o-mini": (0.15, 0.60),
    "claude-fable-5-1": (10.0, 50.0),
    "claude-opus-5-5": (4.0, 20.0),
    "claude-sonnet-5-5": (2.0, 10.0),
    "claude-haiku-5-5": (0.10, 0.50),
}


def _run_baseline(doc: GeneratedDoc) -> dict:
    start = time.perf_counter()
    result = baseline.run(doc.lines)
    preds = [Prediction(lines=i["lines"], type=i["type"], description=i["description"]) for i in result.data["inconsistencies"]]
    return {
        "baseline": preds,
        "_usage": result.usage,
        "_ms": (time.perf_counter() - start) * 1000,
    }


def _conflict_preds(analysis, verified_only: bool) -> list[Prediction]:
    return [Prediction(lines=c.lines, type=c.kind, description=c.message()) for c, _ in analysis.findings(verified_only=verified_only)]


def _run_pipeline(doc: GeneratedDoc, mode: str) -> dict:
    a = analyze(doc.text, mode)
    out = {"_usage": a.ctx.usage, "_ms": a.elapsed_ms}
    if mode == "symbolic":
        out["symbolic"] = _conflict_preds(a, verified_only=False)
    else:
        out["neurosymbolic"] = _conflict_preds(a, verified_only=False)
        out["neurosymbolic+verifier"] = _conflict_preds(a, verified_only=True)
    return out


RUNNERS = {
    "baseline": _run_baseline,
    "symbolic": lambda d: _run_pipeline(d, "symbolic"),
    "neurosymbolic": lambda d: _run_pipeline(d, "neurosymbolic"),
}


def _safe(runner, doc: GeneratedDoc) -> dict:
    try:
        return runner(doc)
    except Exception as exc:  # noqa: BLE001 - one failed doc must not abort the run
        return {"_error": f"{type(exc).__name__}: {exc}"}


def run(docs: list[GeneratedDoc], systems: list[str], workers: int) -> dict:
    per_doc = [{"doc_id": d.doc_id, "ground_truth": [g.__dict__ for g in d.ground_truth], "systems": {}} for d in docs]
    summary: dict[str, dict] = {}

    for system in systems:
        print(f"Running {system} on {len(docs)} documents...", file=sys.stderr)
        with ThreadPoolExecutor(max_workers=workers if system in LLM_SYSTEMS else 1) as pool:
            outputs = list(pool.map(partial(_safe, RUNNERS[system]), docs))

        variants = ["neurosymbolic", "neurosymbolic+verifier"] if system == "neurosymbolic" else [system]
        errors = [o["_error"] for o in outputs if "_error" in o]
        ok = [o for o in outputs if "_error" not in o]
        in_tok = sum(o["_usage"].input_tokens for o in ok)
        out_tok = sum(o["_usage"].output_tokens for o in ok)
        n_ok = max(len(ok), 1)

        for variant in variants:
            scores = []
            for doc, out, record in zip(docs, outputs, per_doc, strict=True):
                preds = out.get(variant, [])  # a failed doc scores as all misses
                s = score_doc(doc.ground_truth, preds)
                scores.append(s)
                record["systems"][variant] = {
                    "predictions": [p.__dict__ for p in preds],
                    "tp": s.tp,
                    "fp": s.fp,
                    "fn": s.fn,
                    "error": out.get("_error"),
                }
            metrics = aggregate(scores, [not d.ground_truth for d in docs])
            price = PRICING.get(settings.llm_model)
            metrics.update(
                {
                    "errors": len(errors),
                    "error_samples": errors[:3],
                    "avg_input_tokens": round(in_tok / n_ok),
                    "avg_output_tokens": round(out_tok / n_ok),
                    "avg_latency_ms": round(sum(o["_ms"] for o in ok) / n_ok),
                    "est_cost_usd_per_doc": round((in_tok * price[0] + out_tok * price[1]) / 1e6 / n_ok, 4) if price else None,
                }
            )
            summary[variant] = metrics

    return {"systems": summary, "documents": per_doc}


def print_table(report: dict) -> None:
    rows = [
        ("system", "P", "R", "F1", "FP", "FN", "clean FA", "$/doc", "ms/doc"),
    ]
    for name, m in report["systems"].items():
        rows.append(
            (
                name,
                f"{m['precision']:.2f}",
                f"{m['recall']:.2f}",
                f"{m['f1']:.2f}",
                str(m["fp"]),
                str(m["fn"]),
                f"{m['clean_docs_with_false_alarm']}/{m['clean_docs']}",
                "-" if m["est_cost_usd_per_doc"] is None else f"{m['est_cost_usd_per_doc']:.4f}",
                str(m["avg_latency_ms"]),
            )
        )
    widths = [max(len(r[i]) for r in rows) for i in range(len(rows[0]))]
    for r in rows:
        print("  ".join(c.ljust(w) for c, w in zip(r, widths, strict=True)))
    print()
    types = sorted({t for m in report["systems"].values() for t in m["recall_by_type"]})
    print("recall by type: " + "  ".join(types))
    for name, m in report["systems"].items():
        cells = [f"{m['recall_by_type'][t]['found']}/{m['recall_by_type'][t]['total']}" if t in m["recall_by_type"] else "-" for t in types]
        print(f"  {name}: " + "  ".join(cells))
    for name, m in report["systems"].items():
        if m["errors"]:
            print(f"  {name}: {m['errors']} error(s), e.g. {m['error_samples'][0]}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--docs", type=int, default=40)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--difficulty", choices=["standard", "hard"], default="standard")
    parser.add_argument("--corpus", help="Load a saved corpus JSON instead of generating one")
    parser.add_argument("--systems", default="baseline,symbolic,neurosymbolic")
    parser.add_argument("--workers", type=int, default=4, help="Parallel documents for LLM systems")
    args = parser.parse_args(argv)

    systems = [s.strip() for s in args.systems.split(",") if s.strip()]
    unknown = set(systems) - set(RUNNERS)
    if unknown:
        parser.error(f"unknown system(s): {', '.join(sorted(unknown))}")
    if not settings.llm_enabled:
        skipped = [s for s in systems if s in LLM_SYSTEMS]
        if skipped:
            print(f"No API key for provider {settings.llm_provider!r}: skipping {', '.join(skipped)}.", file=sys.stderr)
        systems = [s for s in systems if s not in LLM_SYSTEMS]
        if not systems:
            sys.exit(1)

    docs = load_corpus(args.corpus) if args.corpus else generate_corpus(args.docs, seed=args.seed, difficulty=args.difficulty)

    out_dir = Path(RESULTS_DIR)
    out_dir.mkdir(exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    if not args.corpus:
        save_corpus(docs, str(out_dir / f"corpus-{args.difficulty}-seed{args.seed}-n{args.docs}.json"))

    started = time.perf_counter()
    report = run(docs, systems, args.workers)
    report["config"] = {
        "timestamp": stamp,
        "model": settings.llm_model,
        "effort": settings.anthropic_effort if settings.llm_provider == "anthropic" else None,
        "docs": len(docs),
        "seed": args.seed,
        "difficulty": args.difficulty,
        "corpus": args.corpus,
        "documents_with_inconsistencies": sum(1 for d in docs if d.ground_truth),
        "injected_inconsistencies": sum(len(d.ground_truth) for d in docs),
        "wall_time_s": round(time.perf_counter() - started, 1),
    }

    for path in (out_dir / f"{stamp}.json", out_dir / "latest.json"):
        path.write_text(json.dumps(report, indent=2, default=str))
    print_table(report)
    print(f"\nSaved {out_dir / f'{stamp}.json'}")


if __name__ == "__main__":
    main()
