import json
import random
from pathlib import Path

from fastapi import APIRouter, HTTPException

from app.benchmark.generator import generate_doc
from app.benchmark.run import RESULTS_DIR

router = APIRouter(prefix="/benchmark", tags=["benchmark"])


@router.get("/latest")
def latest_results():
    path = Path(RESULTS_DIR) / "latest.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="No benchmark has been run yet (python -m app.benchmark.run).")
    report = json.loads(path.read_text())
    report.pop("documents", None)  # per-document detail stays on disk
    return report


@router.get("/sample")
def sample_document(injections: int = 1):
    """A freshly generated synthetic invoice, for trying the pipeline in the UI."""
    doc = generate_doc(seed=random.randint(1, 10_000), idx=random.randint(0, 999), n_injections=max(0, min(injections, 2)))
    return {"filename": f"{doc.doc_id}.txt", "text": doc.text, "ground_truth": [g.__dict__ for g in doc.ground_truth]}
