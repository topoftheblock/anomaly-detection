from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import models
from app.agents.ml_model import build_feature_rows, ml_model
from app.database import Base, SessionLocal, engine
from app.routers import anomalies, documents, stats, vendors
from app.seed_data import seed

app = FastAPI(
    title="Agentic AI Anomaly Detection",
    description=(
        "Multi-agent document anomaly detection swarm: deterministic rules, an Isolation Forest "
        "ML baseline, and an LLM-driven Investigator/Resolution agent pair with human-in-the-loop review."
    ),
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(documents.router)
app.include_router(anomalies.router)
app.include_router(vendors.router)
app.include_router(stats.router)


@app.on_event("startup")
def on_startup() -> None:
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        vendor_count = db.query(models.Vendor).count()
        if vendor_count == 0:
            seed(db, force=True)
        elif not ml_model.load():
            # DB already populated (e.g. across restarts) but the trained
            # model file is missing -- retrain from the existing documents.
            vendors = {v.name: v.historical_avg_amount for v in db.query(models.Vendor).all()}
            docs = db.query(models.Document).all()
            if docs:
                ml_model.train(build_feature_rows(docs, vendors))
    finally:
        db.close()


@app.get("/health")
def health():
    from app.config import settings

    return {"status": "ok", "llm_enabled": settings.llm_enabled}
