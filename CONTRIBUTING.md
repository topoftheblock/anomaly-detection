# Contributing

Thanks for your interest in improving the Document Consistency Checker.

## Development setup

```bash
make setup      # backend venv + frontend node_modules, copies .env.example files
make backend    # API on http://localhost:8000
make frontend   # UI on http://localhost:5173
```

No API key is needed for development: without one, documents are analyzed
symbolic-only and every test runs offline.

## Before opening a pull request

```bash
make lint       # ruff (backend) + oxlint (frontend)
make test       # pytest, no network access
```

CI runs the same checks plus a production frontend build on every push and
pull request.

## Changing the reasoning

- **New fact slots or axioms** go in `backend/app/symbolic/ontology.py`. Add a
  reasoner test in `backend/tests/test_reasoner.py` that shows the new axiom
  firing on an inconsistent document *and* staying quiet on a consistent one.
- **Extraction or prompt changes** should be judged on the benchmark, not on
  individual examples:

  ```bash
  cd backend
  python -m app.benchmark.run --corpus ../benchmarks/corpus-standard-seed7-n40.json
  ```

  Report precision, recall and false alarms on clean documents before and
  after the change. If you update the committed results in `benchmarks/`,
  regenerate the README charts with `make charts`.

## Never commit secrets

API keys belong in `backend/.env`, which is gitignored. Double-check
`git diff --cached` before committing.
