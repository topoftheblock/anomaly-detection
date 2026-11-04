<p align="center">
  <img src="docs/assets/banner.svg" alt="Document Consistency Checker: an LLM reads the document, a solver proves what can't all be true" width="100%">
</p>

<p align="center">
  <a href="https://github.com/topoftheblock/anomaly-detection/actions/workflows/ci.yml"><img src="https://github.com/topoftheblock/anomaly-detection/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white" alt="Python 3.12">
  <img src="https://img.shields.io/badge/solver-Z3-7c3aed" alt="Z3">
  <img src="https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white" alt="FastAPI">
  <img src="https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black" alt="React 19">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-green" alt="MIT license"></a>
</p>

<p align="center">
  <a href="#why-not-just-ask-an-llm">Why</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#results">Results</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#configuration">Configuration</a> ·
  <a href="#api">API</a>
</p>

---

**Finds inconsistencies in business documents** (invoices, purchase orders and
similar paperwork): totals that don't add up, dates that can't be right, a
value stated one way in the header and another way in the notes, and claims
that contradict each other.

An LLM reads the document; the [Z3](https://github.com/Z3Prover/z3) solver does
the reasoning. Every finding is a **proof**: the exact lines that cannot all be
true, the rule they break, the value that is most likely wrong, and what it
should be.

```text
L22: Subtotal (net): 6,341.99
L23: Discount: -317.10
L24: VAT 20%: 1,204.98
L25: Grand total: GBP 3,229.87        ◀ most likely wrong
L26: Less deposit: 2,168.96
L27: Balance due: GBP 5,060.91

Arithmetic · L25, L26, L27
L25 states total_amount = 3,229.87, which violates [balance_due = total_amount − amount_paid]
given L26 amount_paid = 2,168.96 and L27 balance_due = 5,060.91. Consistent value would be 7,229.87.
```

## Why not just ask an LLM?

The obvious baseline is to paste the document into an LLM and ask it to find
the inconsistencies. We measured exactly that, using the same model as the
pipeline (GPT-4o mini) on synthetic invoices with known, injected
inconsistencies.

<p align="center">
  <img src="docs/assets/benchmark-overview.svg" alt="F1, false positives and false alarms on clean documents: LLM baseline vs symbolic vs neurosymbolic" width="100%">
</p>

| | Standard (40 docs) | Hard (30 long docs) |
| :--- | :---: | :---: |
| **LLM baseline** (whole document → "find all inconsistencies") | F1 0.40 | F1 0.38 |
| **This system** (LLM extraction → grounding → Z3) | **F1 0.99** | **F1 0.97** |
| Clean documents with a false alarm: baseline | 13 of 13 | 7 of 7 |
| Clean documents with a false alarm: this system | **0 of 13** | **0 of 7** |

The baseline isn't blind; it catches many real problems. But it can't stop
"finding" problems that aren't there. It flagged something on every clean
document, and 3 out of 4 of its findings were false. On long documents it also
misses most arithmetic errors (6 of 15), because adding up 15 line items in
its head is exactly what an LLM is bad at.

## How it works

<p align="center">
  <img src="docs/assets/architecture.svg" alt="Pipeline: extraction, grounding, Z3 reasoning, verification, human review" width="100%">
</p>

The design rule: **the neural parts only read and explain; everything that
must be exact is symbolic.**

1. **Extraction (LLM + patterns).** The LLM turns the numbered document into
   typed facts on a small business-document ontology, one fact per statement
   *occurrence*: `L25: document.total_amount = 3229.87`. It is told never to
   compute, infer or reconcile; if two lines disagree, both become facts.
   Qualitative statements go onto shared boolean slots, so opposites land on
   the same variable: "all goods were delivered in full" →
   `delivery.complete = true`, "position 3 is on backorder" →
   `delivery.complete = false`. A deterministic pattern extractor also reads
   labeled fields and tables, and its facts are merged in.

2. **Grounding (deterministic).** Each LLM fact's value must literally appear
   on the line it cites. If the model cited a neighbouring line, the fact is
   re-anchored (within ±3 lines); if the value appears nowhere nearby, the
   fact is dropped as hallucinated. This one step removed every false positive
   the LLM extractor introduced in the benchmark.

3. **Reasoning (Z3).** Facts become constraints and the ontology's axioms
   become hard constraints. The reasoner then
   - enumerates every **minimal unsatisfiable subset** (MARCO), i.e. each
     smallest set of statements that cannot all be true;
   - computes a **minimum diagnosis**, the smallest set of facts whose being
     wrong explains every conflict (a hitting set, after Reiter), so one wrong
     number is reported once, not a dozen times;
   - derives a **repair value**: what the suspect fact would have to be for
     everything else to hold.

4. **Verification (LLM).** The LLM writes a plain-language explanation for
   each finding. It can also reject findings built on a misread fact, but
   that filter is off by default (`VERIFIER_FILTER=false`): once grounding was
   in place, it only removed correct findings in the benchmark.

A human reviewer then confirms or dismisses each finding in the web UI.

<details>
<summary><b>Axioms checked</b></summary>

| Axiom | Notes |
| :--- | :--- |
| `amount = quantity × unit_price` | per line item |
| `subtotal = Σ line amounts` | |
| `tax = rate × (subtotal − discount)` | before or after discount |
| `total = subtotal − discount + tax` | |
| `balance_due = total − amount_paid` | |
| `due_date = issue_date + payment_terms` | |
| `order ≤ delivery`, `order ≤ issue ≤ due` | date ordering |
| `stated item count = number of line items` | |
| `fully_paid ⇒ nothing owed` | claims tied to numbers |
| `prices_include_tax ⇒ total = subtotal − discount` | claims tied to numbers |
| one value per slot | e.g. the PO number or payment terms restated differently |

</details>

## The app

<p align="center">
  <img src="docs/assets/screenshots/document.png" alt="Document view: suspect lines highlighted next to verified findings with repair values" width="100%">
  <br><sub>Document view: involved lines are highlighted, each finding names the suspect fact and its consistent value.</sub>
</p>

<table>
  <tr>
    <td width="50%"><img src="docs/assets/screenshots/dashboard.png" alt="Dashboard"><p align="center"><sub>Dashboard</sub></p></td>
    <td width="50%"><img src="docs/assets/screenshots/benchmark.png" alt="Benchmark page"><p align="center"><sub>Latest benchmark run</sub></p></td>
  </tr>
</table>

Paste text, upload a `.txt`, `.md`, `.csv` or `.pdf`, or load a generated
invoice together with its answer key. Each document keeps its extracted facts,
its findings and the full agent trace, and every finding goes through a
confirm/dismiss review queue.

## Results

Synthetic invoices generated by `app/benchmark/generator.py`, seed 7, with
GPT-4o mini for the baseline and the pipeline alike. Run on 2026-11-03; the
corpora and full per-document results are in [`benchmarks/`](benchmarks/).

**Standard:** 40 documents, 27 with 38 injected inconsistencies, 13 clean.

| System | Precision | Recall | F1 | False positives | Clean docs falsely flagged | Cost / doc |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| LLM baseline | 0.27 | 0.79 | 0.40 | 83 | 13/13 | $0.0002 |
| Symbolic only (patterns → Z3, no LLM) | 1.00 | 0.84 | 0.91 | 0 | 0/13 | $0 |
| **Neurosymbolic** | **1.00** | **0.97** | **0.99** | **0** | **0/13** | $0.0012 |
| Neurosymbolic + verifier filter | 1.00 | 0.90 | 0.94 | 0 | 0/13 | $0.0012 |

**Hard:** 30 long documents (8–15 line items, full terms and conditions, up to
3 injected inconsistencies each): 23 with 40 injected inconsistencies, 7 clean.

| System | Precision | Recall | F1 | False positives | Clean docs falsely flagged | Cost / doc |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| LLM baseline | 0.27 | 0.62 | 0.38 | 67 | 7/7 | $0.0003 |
| Symbolic only | 1.00 | 0.90 | 0.95 | 0 | 0/7 | $0 |
| **Neurosymbolic** | **1.00** | **0.95** | **0.97** | **0** | **0/7** | $0.0024 |
| Neurosymbolic + verifier filter | 1.00 | 0.93 | 0.96 | 0 | 0/7 | $0.0024 |

<p align="center">
  <img src="docs/assets/recall-by-kind.svg" alt="Recall by kind of inconsistency, baseline vs neurosymbolic" width="100%">
</p>

What the numbers say:

- Once facts are read correctly, **numeric and date contradictions are found
  exhaustively**. The solver checks every combination, so document length
  doesn't matter.
- The LLM's job in the pipeline is reading what patterns can't:
  **contradicting claims**. This is the weakest category (7 of 10) and the
  main thing to improve.
- The pipeline costs about 5–8× more per document than the baseline, but at
  GPT-4o mini prices that's still a fraction of a cent.

<details>
<summary><b>How the benchmark works</b></summary>

Each generated invoice has a header, parties, a line-item table, a totals
block, payment terms, free-text notes that restate some facts in prose, and
optionally terms-and-conditions boilerplate. Phrasing, date formats (ISO,
`dd.mm.yyyy`, `March 4, 2026`), currencies, tax rates and section order vary.

Each document gets 0–3 injected inconsistencies of five kinds: arithmetic (a
line's quantity × price, the total, the tax), dates (due date vs. terms,
delivery before order), conflicting restated values (PO number, total, terms,
currency), a wrong item count, and contradicting claims ("final invoice" vs.
"a further invoice will follow", "already settled in full" vs. an amount due,
"prices include VAT" with VAT added on top, "delivered in full" vs. a
backorder).

Every document also carries **distractors** that look suspicious but are
consistent: an early-payment discount "within 10 days" next to "net 30", an
old framework-agreement date, complaint and return deadlines in days. These
measure false alarms.

**Scoring.** A prediction matches an injected inconsistency if they cite at
least one common line (one-to-one, greedy by overlap). A second prediction
about an already-matched inconsistency counts as a duplicate: no reward, no
penalty. Anything else is a false positive. All systems are scored with the
same rule, and the baseline sees the same numbered lines and returns
structured JSON, which only makes it easier to score fairly.

</details>

<details>
<summary><b>Caveats</b></summary>

- These are synthetic documents: a controlled testbed, not proof of
  real-world performance. The next step is a hand-labeled set of real
  invoices; `--corpus` accepts the same JSON format.
- The *symbolic-only* numbers are optimistic, because its patterns and the
  generator were written together. The baseline-vs-neurosymbolic comparison
  doesn't share that bias: both read the documents through the same LLM.
- Latency: GPT-4o mini extraction is slow on long documents (about 17 s per
  standard and 51 s per hard document, against about 3 s for the baseline),
  because it writes one fact per value.

</details>

<details>
<summary><b>Reproducing the results</b></summary>

```bash
cd backend
python -m app.benchmark.run --corpus ../benchmarks/corpus-standard-seed7-n40.json
python -m app.benchmark.run --corpus ../benchmarks/corpus-hard-seed7-n30.json
python -m app.benchmark.run --docs 40 --seed 1                 # a fresh corpus
python -m app.benchmark.run --docs 30 --difficulty hard
python -m app.benchmark.run --systems symbolic                 # no API key needed
```

Each run prints the tables above and writes a full report (every prediction,
per document) to `backend/benchmark_results/`; the most recent run appears on
the UI's **Benchmark** page. A 40-document run with GPT-4o mini costs about
5 cents. The charts in this README are rendered from the committed results
with `make charts`.

</details>

## Quick start

Requirements: Python 3.12, Node 20+, and an OpenAI or Anthropic API key for
the neural parts. Without a key everything runs symbolic-only.

```bash
git clone https://github.com/topoftheblock/anomaly-detection.git
cd anomaly-detection
make setup                  # venv + npm install, copies the .env.example files
# add OPENAI_API_KEY to backend/.env (or LLM_PROVIDER=anthropic + ANTHROPIC_API_KEY)
make backend                # API on http://localhost:8000  (docs at /docs)
make frontend               # UI  on http://localhost:5173  (in a second terminal)
```

On first start the backend seeds six generated invoices so the UI isn't
empty. They are analyzed symbolic-only, so startup never spends API credits.

**Docker:**

```bash
OPENAI_API_KEY=sk-... docker compose up --build
```

**Development:**

| Command | |
| :--- | :--- |
| `make test` | Backend tests: normalization, reasoner (conflicts, diagnosis, repair), pattern extraction and grounding, scoring, API, and the full neurosymbolic path with the LLM stubbed. No test calls an external API. |
| `make lint` | `ruff` for the backend, `oxlint` for the frontend |
| `make benchmark` | Benchmark on the committed standard corpus |
| `make charts` | Regenerate the README charts from `benchmarks/` |

CI runs lint, tests and a production frontend build on every push and pull
request. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Configuration

Set in `backend/.env` (see [`backend/.env.example`](backend/.env.example)):

| Variable | Default | |
| :--- | :--- | :--- |
| `LLM_PROVIDER` | `openai` | `openai` or `anthropic`. Used by the neural agents *and* the benchmark baseline, so comparisons stay like-for-like. |
| `OPENAI_API_KEY`, `OPENAI_MODEL` | unset, `gpt-4o-mini` | |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL`, `ANTHROPIC_EFFORT` | unset, `claude-opus-5-5`, `medium` | |
| `VERIFIER_FILTER` | `false` | Let the verifier drop findings it judges ungrounded (otherwise it only explains). |
| `SOLVER_TIMEOUT_MS` | `10000` | Z3 time budget. A timeout counts as "no contradiction proven", never as a finding. |
| `MAX_CONFLICTS` | `25` | Maximum findings per document. |
| `DATABASE_URL` | `sqlite:///./data/consistency.db` | |

## API

| Endpoint | |
| :--- | :--- |
| `POST /documents` | Analyze text: `{"text": "...", "filename": "...", "mode": "neurosymbolic" \| "symbolic"}` |
| `POST /documents/upload` | Analyze a file (multipart `file`, `mode`): `.txt`, `.md`, `.csv`, `.pdf`, max 5 MB |
| `GET /documents`, `GET /documents/{id}` | Documents with their facts, findings and agent trace |
| `POST /inconsistencies/{id}/review` | `{"decision": "confirmed" \| "dismissed", "note": "..."}` |
| `GET /stats/dashboard` | Counts for the dashboard |
| `GET /benchmark/latest` | Summary of the latest benchmark run |
| `GET /benchmark/sample?injections=n` | A freshly generated invoice with its answer key |

Interactive OpenAPI docs at http://localhost:8000/docs.

## Project layout

```text
backend/
  app/
    agents/       orchestrator, parsing, extraction (LLM), reasoner (Z3), verifier (LLM)
    symbolic/     facts, ontology + axioms, Z3 reasoner (conflicts, diagnosis, repair),
                  pattern extractor, grounding, value normalization
    benchmark/    corpus generator, LLM baseline, scoring, CLI runner, charts
    routers/      REST API
    llm.py        OpenAI / Anthropic structured-output calls
  tests/
frontend/         React 19 + TypeScript + Vite + Tailwind + React Query
  src/pages/      Dashboard, Review Queue, Document view, Analyze, Benchmark
benchmarks/       corpora and full results of the runs reported above
docs/             README graphics, screenshots, original project agenda
```

## Limitations

- **Scope:** the ontology covers invoice-style documents: amounts, tax,
  dates, references, line items and a few common claims. Other document types
  need their own slots and axioms; the reasoner itself is generic.
- **Internal consistency, not truth:** a contradiction is only found if both
  sides are extracted as facts and an axiom relates them. An error consistent
  with everything else in the document (a plausible but wrong price) is out
  of scope.
- **Claims depend on the LLM:** contradicting-claims recall is the weakest
  category and depends on the extraction model's reading.
- **PDF input** uses plain text extraction (`pypdf`). Scanned documents need
  OCR first.

## Background

This repository started as a rule-based invoice anomaly-detection prototype
(original plan in [`docs/project-agenda.md`](docs/project-agenda.md), code
preserved in git history at `f308d8f`) and was rebuilt as a neurosymbolic
system to answer one question: can an LLM-plus-solver pipeline beat simply
asking the LLM?

## License

[MIT](LICENSE)
