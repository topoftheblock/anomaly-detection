import datetime as dt

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    text: Mapped[str] = mapped_column(Text)
    line_count: Mapped[int] = mapped_column(Integer, default=0)

    mode: Mapped[str] = mapped_column(String(32))  # neurosymbolic | symbolic
    status: Mapped[str] = mapped_column(String(32), default="processing")  # consistent | inconsistent | reviewed
    llm_input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    llm_output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    processing_ms: Mapped[float] = mapped_column(Float, default=0.0)

    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=utcnow)

    facts: Mapped[list["Fact"]] = relationship(back_populates="document", cascade="all, delete-orphan")
    inconsistencies: Mapped[list["Inconsistency"]] = relationship(
        back_populates="document", cascade="all, delete-orphan"
    )
    pipeline_events: Mapped[list["PipelineEvent"]] = relationship(
        back_populates="document", cascade="all, delete-orphan", order_by="PipelineEvent.id"
    )


class Fact(Base):
    """A typed statement extracted from the document (input to the solver)."""

    __tablename__ = "facts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"))
    key: Mapped[str] = mapped_column(String(16))
    entity: Mapped[str] = mapped_column(String(64))
    attribute: Mapped[str] = mapped_column(String(64))
    value: Mapped[str] = mapped_column(Text)
    value_type: Mapped[str] = mapped_column(String(16))
    lines: Mapped[list] = mapped_column(JSON, default=list)
    quote: Mapped[str] = mapped_column(Text, default="")
    source: Mapped[str] = mapped_column(String(16))
    asserted: Mapped[bool] = mapped_column(Boolean, default=True)

    document: Mapped[Document] = relationship(back_populates="facts")


class Inconsistency(Base):
    """One finding: a minimal set of facts that cannot all hold, plus its diagnosis."""

    __tablename__ = "inconsistencies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"))
    kind: Mapped[str] = mapped_column(String(32))
    lines: Mapped[list] = mapped_column(JSON, default=list)
    fact_keys: Mapped[list] = mapped_column(JSON, default=list)
    suspect_fact_key: Mapped[str] = mapped_column(String(16))
    expected_value: Mapped[str | None] = mapped_column(String(128), nullable=True)
    rules: Mapped[list] = mapped_column(JSON, default=list)
    message: Mapped[str] = mapped_column(Text)

    verified: Mapped[bool | None] = mapped_column(Boolean, nullable=True)  # None -> no LLM verifier ran
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)

    review_status: Mapped[str] = mapped_column(String(16), default="pending")  # pending | confirmed | dismissed
    reviewer_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True)

    document: Mapped[Document] = relationship(back_populates="inconsistencies")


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
