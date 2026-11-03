from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import models
from app.config import settings
from app.database import Base, SessionLocal, engine
from app.routers import benchmark, documents, inconsistencies, stats
from app.seed_data import seed

app = FastAPI(
    title="Neurosymbolic Document Consistency Checker",
    description=(
        "Finds inconsistencies in business documents: an LLM extracts typed facts, a Z3-based reasoner "
        "proves which statements contradict each other under accounting and date axioms, and an LLM "
        "verifier filters extraction errors. Includes a benchmark against plain LLM prompting."
    ),
    version="0.2.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(documents.router)
app.include_router(inconsistencies.router)
app.include_router(stats.router)
app.include_router(benchmark.router)


@app.on_event("startup")
def on_startup() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if db.query(models.Document).count() == 0:
            seed(db)
    finally:
        db.close()


@app.get("/health")
def health():
    return {"status": "ok", "llm_enabled": settings.llm_enabled, "model": settings.llm_model}
