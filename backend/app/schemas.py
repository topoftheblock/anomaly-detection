import datetime as dt

from pydantic import BaseModel, ConfigDict


class DocumentSubmit(BaseModel):
    text: str
    filename: str | None = None
    mode: str = "neurosymbolic"


class FactOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    key: str
    entity: str
    attribute: str
    value: str
    value_type: str
    lines: list[int]
    quote: str
    source: str
    asserted: bool


class InconsistencyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: str
    lines: list[int]
    fact_keys: list[str]
    suspect_fact_key: str
    expected_value: str | None
    rules: list[str]
    message: str
    verified: bool | None
    explanation: str | None
    review_status: str
    reviewer_note: str | None
    reviewed_at: dt.datetime | None


class PipelineEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    agent_name: str
    step: str
    message: str
    payload: dict
    created_at: dt.datetime


class DocumentSummary(BaseModel):
    id: int
    filename: str | None
    mode: str
    status: str
    line_count: int
    inconsistency_count: int
    pending_count: int
    created_at: dt.datetime


class DocumentDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    filename: str | None
    text: str
    line_count: int
    mode: str
    status: str
    llm_input_tokens: int
    llm_output_tokens: int
    processing_ms: float
    created_at: dt.datetime

    facts: list[FactOut]
    inconsistencies: list[InconsistencyOut]
    pipeline_events: list[PipelineEventOut]


class ReviewDecision(BaseModel):
    decision: str  # "confirmed" | "dismissed"
    note: str | None = None


class DashboardStats(BaseModel):
    total_documents: int
    consistent_documents: int
    inconsistent_documents: int
    pending_review: int
    confirmed: int
    dismissed: int
    llm_enabled: bool
    model: str
    inconsistencies_by_kind: dict[str, int]
