export type Mode = "neurosymbolic" | "symbolic";

export interface Fact {
  key: string;
  entity: string;
  attribute: string;
  value: string;
  value_type: string;
  lines: number[];
  quote: string;
  source: string;
  asserted: boolean;
}

export interface Inconsistency {
  id: number;
  kind: string;
  lines: number[];
  fact_keys: string[];
  suspect_fact_key: string;
  expected_value: string | null;
  rules: string[];
  message: string;
  verified: boolean | null;
  explanation: string | null;
  review_status: "pending" | "confirmed" | "dismissed";
  reviewer_note: string | null;
  reviewed_at: string | null;
}

export interface PipelineEvent {
  agent_name: string;
  step: string;
  message: string;
  payload: Record<string, unknown>;
  created_at: string;
}

export interface DocumentSummary {
  id: number;
  filename: string | null;
  mode: Mode;
  status: string;
  line_count: number;
  inconsistency_count: number;
  pending_count: number;
  created_at: string;
}

export interface DocumentDetail {
  id: number;
  filename: string | null;
  text: string;
  line_count: number;
  mode: Mode;
  status: string;
  llm_input_tokens: number;
  llm_output_tokens: number;
  processing_ms: number;
  created_at: string;
  facts: Fact[];
  inconsistencies: Inconsistency[];
  pipeline_events: PipelineEvent[];
}

export interface DashboardStats {
  total_documents: number;
  consistent_documents: number;
  inconsistent_documents: number;
  pending_review: number;
  confirmed: number;
  dismissed: number;
  llm_enabled: boolean;
  model: string;
  inconsistencies_by_kind: Record<string, number>;
}

export interface SampleDocument {
  filename: string;
  text: string;
  ground_truth: { type: string; lines: number[]; description: string }[];
}

export interface SystemMetrics {
  precision: number;
  recall: number;
  f1: number;
  tp: number;
  fp: number;
  fn: number;
  duplicates: number;
  type_accuracy: number | null;
  recall_by_type: Record<string, { found: number; total: number; recall: number }>;
  clean_docs: number;
  clean_docs_with_false_alarm: number;
  exact_docs: number;
  errors: number;
  avg_input_tokens: number;
  avg_output_tokens: number;
  avg_latency_ms: number;
  est_cost_usd_per_doc: number | null;
}

export interface BenchmarkReport {
  config: {
    timestamp: string;
    model: string;
    effort: string | null;
    docs: number;
    seed: number;
    difficulty: string;
    documents_with_inconsistencies: number;
    injected_inconsistencies: number;
    wall_time_s: number;
  };
  systems: Record<string, SystemMetrics>;
}
