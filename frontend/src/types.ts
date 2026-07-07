export interface LineItem {
  description: string;
  quantity: number;
  unit_price: number;
  amount: number;
}

export interface DocumentIngestPayload {
  source_filename?: string | null;
  vendor_name: string;
  tax_id?: string | null;
  po_number?: string | null;
  currency: string;
  document_creation_date?: string | null;
  transaction_date?: string | null;
  delivery_date?: string | null;
  contract_end_date?: string | null;
  submission_date?: string | null;
  processing_date?: string | null;
  line_items: LineItem[];
  tax_amount: number;
  discount_amount: number;
  total_amount: number;
}

export interface DocumentSummary {
  id: number;
  vendor_name: string;
  total_amount: number;
  currency: string;
  status: string;
  ml_anomaly_score: number | null;
  is_ml_outlier: boolean;
  created_at: string;
  violation_count: number;
}

export interface RuleViolation {
  rule_code: string;
  category: string;
  rule_name: string;
  message: string;
  severity: string;
}

export interface PipelineEvent {
  agent_name: string;
  step: string;
  message: string;
  payload: Record<string, unknown>;
  created_at: string;
}

export interface Investigation {
  reasoning: string;
  hypothesis: string;
  confidence: number;
  risk_level: string;
  llm_used: boolean;
}

export interface Resolution {
  decision: string;
  action_summary: string;
  suggested_correction: Record<string, unknown> | null;
  reviewer_decision: string | null;
  reviewer_note: string | null;
  reviewed_at: string | null;
}

export interface DocumentDetail extends DocumentSummary {
  source_filename: string | null;
  tax_id: string | null;
  po_number: string | null;
  document_creation_date: string | null;
  transaction_date: string | null;
  delivery_date: string | null;
  contract_end_date: string | null;
  submission_date: string | null;
  processing_date: string | null;
  line_items: LineItem[];
  tax_amount: number;
  discount_amount: number;
  rule_violations: RuleViolation[];
  pipeline_events: PipelineEvent[];
  investigation: Investigation | null;
  resolution: Resolution | null;
}

export interface Vendor {
  id: number;
  name: string;
  tax_id: string;
  historical_avg_amount: number;
  is_active: boolean;
}

export interface DashboardStats {
  total_documents: number;
  clean_documents: number;
  anomalous_documents: number;
  auto_resolved: number;
  hitl_pending: number;
  hitl_reviewed: number;
  llm_enabled: boolean;
  violations_by_rule: Record<string, number>;
}
