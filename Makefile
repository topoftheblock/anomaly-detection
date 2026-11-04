.DEFAULT_GOAL := help
PY := backend/.venv/bin/python

help: ## Show available targets
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

setup: ## Install backend and frontend dependencies
	cd backend && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
	cd backend && [ -f .env ] || cp .env.example .env
	cd frontend && npm install && ([ -f .env ] || cp .env.example .env)

backend: ## Run the API on :8000 with reload
	cd backend && .venv/bin/uvicorn app.main:app --reload --port 8000

frontend: ## Run the UI on :5173
	cd frontend && npm run dev

test: ## Run backend tests
	cd backend && .venv/bin/pytest

lint: ## Lint backend (ruff) and frontend (oxlint)
	cd backend && .venv/bin/ruff check .
	cd frontend && npm run lint

benchmark: ## Run the benchmark on the committed standard corpus
	cd backend && .venv/bin/python -m app.benchmark.run --corpus ../benchmarks/corpus-standard-seed7-n40.json

charts: ## Regenerate README charts from the committed results
	cd backend && .venv/bin/python -m app.benchmark.charts \
		--standard ../benchmarks/results-standard-gpt-4o-mini.json \
		--hard ../benchmarks/results-hard-gpt-4o-mini.json --out ../docs/assets

.PHONY: help setup backend frontend test lint benchmark charts
