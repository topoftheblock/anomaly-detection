import type {
  BenchmarkReport,
  DashboardStats,
  DocumentDetail,
  DocumentSummary,
  Inconsistency,
  Mode,
  SampleDocument,
} from "../types";

const BASE_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const isForm = init?.body instanceof FormData;
  const res = await fetch(`${BASE_URL}${path}`, {
    ...init,
    headers: isForm ? init?.headers : { "Content-Type": "application/json", ...init?.headers },
  });
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`${res.status} ${res.statusText}: ${body}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => request<{ status: string; llm_enabled: boolean; model: string }>("/health"),
  stats: () => request<DashboardStats>("/stats/dashboard"),
  documents: (status?: string) =>
    request<DocumentSummary[]>(`/documents${status ? `?status=${status}` : ""}`),
  document: (id: number) => request<DocumentDetail>(`/documents/${id}`),
  submitText: (text: string, filename: string | null, mode: Mode) =>
    request<DocumentDetail>("/documents", {
      method: "POST",
      body: JSON.stringify({ text, filename, mode }),
    }),
  uploadFile: (file: File, mode: Mode) => {
    const form = new FormData();
    form.append("file", file);
    form.append("mode", mode);
    return request<DocumentDetail>("/documents/upload", { method: "POST", body: form });
  },
  review: (id: number, decision: "confirmed" | "dismissed", note?: string) =>
    request<Inconsistency>(`/inconsistencies/${id}/review`, {
      method: "POST",
      body: JSON.stringify({ decision, note }),
    }),
  sample: (injections: number) => request<SampleDocument>(`/benchmark/sample?injections=${injections}`),
  benchmark: () => request<BenchmarkReport>("/benchmark/latest"),
};
