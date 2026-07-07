import datetime as dt

from pydantic import BaseModel, Field


class LineItem(BaseModel):
    description: str
    quantity: float
    unit_price: float
    amount: float


class DocumentIngest(BaseModel):
    """Payload accepted by the Parsing & Extraction Agent.

    In production this would be the structured output of an OCR/LayoutLM
    pipeline; here the caller submits the already-extracted fields directly,
    which keeps the portfolio project's scope on the agent swarm rather than
    on document parsing infrastructure.
    """

    source_filename: str | None = None
    vendor_name: str
    tax_id: str | None = None
    po_number: str | None = None
    currency: str = "EUR"

    document_creation_date: dt.date | None = None
    transaction_date: dt.date | None = None
    delivery_date: dt.date | None = None
    contract_end_date: dt.date | None = None
    submission_date: dt.date | None = None
    processing_date: dt.date | None = None

    line_items: list[LineItem] = Field(default_factory=list)
    tax_amount: float = 0.0
    discount_amount: float = 0.0
    total_amount: float = 0.0


class RuleViolationOut(BaseModel):
    rule_code: str
    category: str
    rule_name: str
    message: str
    severity: str

    class Config:
        from_attributes = True


class PipelineEventOut(BaseModel):
    agent_name: str
    step: str
    message: str
    payload: dict
    created_at: dt.datetime

    class Config:
        from_attributes = True


class InvestigationOut(BaseModel):
    reasoning: str
    hypothesis: str
    confidence: float
    risk_level: str
    llm_used: bool

    class Config:
        from_attributes = True


class ResolutionOut(BaseModel):
    decision: str
    action_summary: str
    suggested_correction: dict | None
    reviewer_decision: str | None
    reviewer_note: str | None
    reviewed_at: dt.datetime | None

    class Config:
        from_attributes = True


class DocumentSummary(BaseModel):
    id: int
    vendor_name: str
    total_amount: float
    currency: str
    status: str
    ml_anomaly_score: float | None
    is_ml_outlier: bool
    created_at: dt.datetime
    violation_count: int

    class Config:
        from_attributes = True


class DocumentDetail(BaseModel):
    id: int
    source_filename: str | None
    vendor_name: str
    tax_id: str | None
    po_number: str | None
    currency: str
    document_creation_date: dt.datetime | None
    transaction_date: dt.datetime | None
    delivery_date: dt.datetime | None
    contract_end_date: dt.datetime | None
    submission_date: dt.datetime | None
    processing_date: dt.datetime | None
    line_items: list[dict]
    tax_amount: float
    discount_amount: float
    total_amount: float
    status: str
    ml_anomaly_score: float | None
    is_ml_outlier: bool
    created_at: dt.datetime

    rule_violations: list[RuleViolationOut]
    pipeline_events: list[PipelineEventOut]
    investigation: InvestigationOut | None
    resolution: ResolutionOut | None

    class Config:
        from_attributes = True


class ReviewDecision(BaseModel):
    decision: str  # "approved" | "rejected"
    note: str | None = None


class VendorOut(BaseModel):
    id: int
    name: str
    tax_id: str
    historical_avg_amount: float
    is_active: bool

    class Config:
        from_attributes = True


class DashboardStats(BaseModel):
    total_documents: int
    clean_documents: int
    anomalous_documents: int
    auto_resolved: int
    hitl_pending: int
    hitl_reviewed: int
    llm_enabled: bool
    violations_by_rule: dict[str, int]
