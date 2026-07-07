# Agentic AI Anomaly Detection

A full-stack implementation of the multi-agent document anomaly detection system
described in [`Agentic_AI_Anomaly_Detection_Agenda.md`](./Agentic_AI_Anomaly_Detection_Agenda.md):
a swarm of specialized agents that fuses deterministic rules, a classical ML
baseline, and LLM-driven reasoning to detect, explain, and resolve anomalies
in invoice-style documents, with human-in-the-loop (HITL) review.

## Architecture

| Agent (agenda §2) | Implementation |
| :--- | :--- |
| **Orchestrator Agent** | [`backend/app/agents/orchestrator.py`](backend/app/agents/orchestrator.py) — runs the pipeline, routes documents, compiles the final decision, and commits the full trace to the DB. |
| **Parsing & Extraction Agent** | [`backend/app/agents/parsing_agent.py`](backend/app/agents/parsing_agent.py) — normalizes the structured document payload. *(Scoping decision: this project accepts already-extracted structured fields rather than raw PDFs, so it can focus its implementation effort on the reasoning swarm rather than an OCR/LayoutLM pipeline. See "Scope" below.)* |
| **Rule & ML Detector Agent** | [`backend/app/agents/detector_agent.py`](backend/app/agents/detector_agent.py) + [`rules_engine.py`](backend/app/agents/rules_engine.py) + [`ml_model.py`](backend/app/agents/ml_model.py) — runs the 9 deterministic rules (§3) and an Isolation Forest statistical baseline before any LLM call. |
| **Investigator/Explainer Agent** | [`backend/app/agents/investigator_agent.py`](backend/app/agents/investigator_agent.py) — Chain-of-Thought analysis via the Anthropic API, with a deterministic heuristic fallback when no API key is configured. |
| **Resolution/Action Agent** | [`backend/app/agents/resolution_agent.py`](backend/app/agents/resolution_agent.py) — implements the agenda's auto-resolve vs. HITL rule verbatim: `confidence > 0.90 AND risk == low` → auto-resolve, otherwise → route to a human analyst. |

Every agent logs structured events to a `pipeline_events` trace, rendered in
the frontend as a swarm timeline so you can see exactly how each document
moved through the system.

## Logical Rules Engine (agenda §3)

All 9 rules (A1–C3) are implemented as pure functions in
[`rules_engine.py`](backend/app/agents/rules_engine.py) and covered by
[`tests/test_rules_engine.py`](backend/tests/test_rules_engine.py):

- **A1** Date Causality · **A2** Expiration Check · **A3** SLA Violation
- **B1** Reconciliation Equation · **B2** Variance Threshold · **B3** Negative Value Check
- **C1** Mandatory Field Completeness · **C2** Cross-Reference Validation (fuzzy match) · **C3** Format Compliance (jurisdiction-aware Tax ID regex)

## LLM Reasoning & Resolution (agenda §4)

When a document trips a rule or the ML baseline, the Investigator Agent
performs Chain-of-Thought analysis via `claude-sonnet-4-5` and returns a
structured hypothesis, confidence score, and risk level. The Resolution
Agent then applies the agenda's decision rule and either auto-resolves the
document or routes it to the anomaly queue for human review.

**No API key yet?** The system runs a deterministic heuristic fallback
instead of failing — the frontend shows an "LLM: heuristic fallback" badge
so it's always clear which mode is active. Add your key to `backend/.env`
(see `backend/.env.example`) and restart the backend to switch to live
LLM reasoning; no code changes needed.

## Scope decisions (portfolio framing)

The agenda is a full production roadmap (§5: 14+ weeks, OCR/LayoutLM,
production-grade orchestration frameworks). This implementation focuses on
building a working, demoable version of the actual agent swarm and its
reasoning, and makes two explicit scope cuts to do that well rather than
half-implementing everything:

1. **Document input** is structured JSON (what an OCR/LayoutLM stage would
   have already extracted), not raw PDFs — the effort goes into the
   detection/reasoning swarm, not a computer-vision pipeline.
2. **Orchestration** is a plain Python call sequence with an explicit trace
   log, not LangGraph/CrewAI/Autogen — the agent boundaries and
   responsibilities from the agenda are preserved, but without an extra
   framework dependency for a project of this size.

## Project layout

```
backend/    FastAPI + SQLAlchemy + scikit-learn + Anthropic SDK
  app/agents/       the agent swarm (one module per agent + rules engine + ML model)
  app/routers/      REST API (documents, anomalies, vendors, stats)
  app/seed_data.py  synthetic vendor DB + normal/anomalous demo invoices
  tests/            pytest for the rules engine
frontend/   React + TypeScript + Vite + Tailwind + React Query
  src/pages/        Dashboard, Anomaly Queue, Document Detail (HITL), Submit Document
  src/components/   Agent trace timeline, rule violation cards, status badges
```

## Running locally

### Backend
```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # add your ANTHROPIC_API_KEY when you have one
uvicorn app.main:app --reload --port 8000
```
On first startup the backend seeds a master vendor DB, trains the Isolation
Forest on synthetic historical invoices, and ingests ~30 demo documents
(clean + one crafted anomaly per rule) through the full pipeline, so the
UI is populated immediately.

### Frontend
```bash
cd frontend
npm install
cp .env.example .env   # defaults to http://localhost:8000
npm run dev
```
Visit http://localhost:5173.

### Docker Compose
```bash
ANTHROPIC_API_KEY=sk-ant-... docker compose up --build
```

### Tests
```bash
cd backend && source .venv/bin/activate && pytest
```

## API

| Endpoint | Description |
| :--- | :--- |
| `POST /documents/ingest` | Submit a document; runs the full agent swarm synchronously and returns the result. |
| `GET /documents`, `GET /documents/{id}` | List / inspect documents, including rule violations, ML score, investigation, resolution, and full agent trace. |
| `GET /anomalies?pending_only=true` | The HITL review queue. |
| `POST /anomalies/{id}/review` | Human analyst approves/rejects the Resolution Agent's drafted action. |
| `GET /vendors` | Master vendor database (used by Rule C2). |
| `GET /stats/dashboard` | Aggregate stats for the dashboard. |
