import type {
  DashboardStats,
  DocumentDetail,
  DocumentIngestPayload,
  DocumentSummary,
  Vendor,
} from "../types";

const BASE_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE_URL}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`${res.status} ${res.statusText}: ${body}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => request<{ status: string; llm_enabled: boolean }>("/health"),
  stats: () => request<DashboardStats>("/stats/dashboard"),
  vendors: () => request<Vendor[]>("/vendors"),
  documents: (status?: string) =>
    request<DocumentSummary[]>(`/documents${status ? `?status=${status}` : ""}`),
  document: (id: number) => request<DocumentDetail>(`/documents/${id}`),
  ingest: (payload: DocumentIngestPayload) =>
    request<DocumentDetail>("/documents/ingest", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  anomalies: (pendingOnly = false) =>
    request<DocumentSummary[]>(`/anomalies${pendingOnly ? "?pending_only=true" : ""}`),
  review: (id: number, decision: "approved" | "rejected", note?: string) =>
    request<DocumentDetail>(`/anomalies/${id}/review`, {
      method: "POST",
      body: JSON.stringify({ decision, note }),
    }),
};
