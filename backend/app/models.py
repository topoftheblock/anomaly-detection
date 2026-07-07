import datetime as dt

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


class Vendor(Base):
    """Master vendor database used by Rule C2 (cross-reference validation)."""

    __tablename__ = "vendors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255), unique=True)
    tax_id: Mapped[str] = mapped_column(String(64))
    historical_avg_amount: Mapped[float] = mapped_column(Float, default=0.0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)

    vendor_name: Mapped[str] = mapped_column(String(255))
    tax_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    po_number: Mapped[str | None] = mapped_column(String(64), nullable=True)
    currency: Mapped[str] = mapped_column(String(8), default="EUR")

    document_creation_date: Mapped[dt.date | None] = mapped_column(DateTime, nullable=True)
    transaction_date: Mapped[dt.date | None] = mapped_column(DateTime, nullable=True)
    delivery_date: Mapped[dt.date | None] = mapped_column(DateTime, nullable=True)
    contract_end_date: Mapped[dt.date | None] = mapped_column(DateTime, nullable=True)
    submission_date: Mapped[dt.date | None] = mapped_column(DateTime, nullable=True)
    processing_date: Mapped[dt.date | None] = mapped_column(DateTime, nullable=True)

    line_items: Mapped[list] = mapped_column(JSON, default=list)
    tax_amount: Mapped[float] = mapped_column(Float, default=0.0)
    discount_amount: Mapped[float] = mapped_column(Float, default=0.0)
    total_amount: Mapped[float] = mapped_column(Float, default=0.0)

    raw_payload: Mapped[dict] = mapped_column(JSON, default=dict)

    status: Mapped[str] = mapped_column(String(32), default="ingested")
    ml_anomaly_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_ml_outlier: Mapped[bool] = mapped_column(Boolean, default=False)

    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=utcnow)

    rule_violations: Mapped[list["RuleViolation"]] = relationship(
        back_populates="document", cascade="all, delete-orphan"
    )
    pipeline_events: Mapped[list["PipelineEvent"]] = relationship(
        back_populates="document", cascade="all, delete-orphan", order_by="PipelineEvent.created_at"
    )
    investigation: Mapped["Investigation | None"] = relationship(
        back_populates="document", cascade="all, delete-orphan", uselist=False
    )
    resolution: Mapped["Resolution | None"] = relationship(
        back_populates="document", cascade="all, delete-orphan", uselist=False
    )


class RuleViolation(Base):
    __tablename__ = "rule_violations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"))
    rule_code: Mapped[str] = mapped_column(String(8))
    category: Mapped[str] = mapped_column(String(64))
    rule_name: Mapped[str] = mapped_column(String(128))
    message: Mapped[str] = mapped_column(Text)
    severity: Mapped[str] = mapped_column(String(16), default="medium")

    document: Mapped[Document] = relationship(back_populates="rule_violations")


class PipelineEvent(Base):
    """Agent execution trace, one row per step, for the UI's swarm timeline."""

    __tablename__ = "pipeline_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"))
    agent_name: Mapped[str] = mapped_column(String(64))
    step: Mapped[str] = mapped_column(String(64))
    message: Mapped[str] = mapped_column(Text)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=utcnow)

    document: Mapped[Document] = relationship(back_populates="pipeline_events")


class Investigation(Base):
    """Output of the Investigator/Explainer Agent (Section 4, steps 1-3)."""

    __tablename__ = "investigations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"), unique=True)
    reasoning: Mapped[str] = mapped_column(Text)
    hypothesis: Mapped[str] = mapped_column(Text)
    confidence: Mapped[float] = mapped_column(Float)
    risk_level: Mapped[str] = mapped_column(String(16))
    llm_used: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=utcnow)

    document: Mapped[Document] = relationship(back_populates="investigation")


class Resolution(Base):
    """Output of the Resolution/Action Agent (Section 4, step 4)."""

    __tablename__ = "resolutions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"), unique=True)
    decision: Mapped[str] = mapped_column(String(32))  # auto_resolved | hitl_pending
    action_summary: Mapped[str] = mapped_column(Text)
    suggested_correction: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    reviewer_decision: Mapped[str | None] = mapped_column(String(32), nullable=True)  # approved | rejected
    reviewer_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True)

    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=utcnow)

    document: Mapped[Document] = relationship(back_populates="resolution")
