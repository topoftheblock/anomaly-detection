import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api/client";
import type { DocumentIngestPayload } from "../types";

const SAMPLE_PAYLOAD: DocumentIngestPayload = {
  vendor_name: "Acme Industrial Supply GmbH",
  tax_id: "DE123456789",
  po_number: "PO-9001",
  currency: "EUR",
  document_creation_date: new Date().toISOString().slice(0, 10),
  transaction_date: new Date().toISOString().slice(0, 10),
  delivery_date: new Date().toISOString().slice(0, 10),
  contract_end_date: new Date(Date.now() + 1000 * 60 * 60 * 24 * 180).toISOString().slice(0, 10),
  submission_date: new Date().toISOString().slice(0, 10),
  processing_date: new Date().toISOString().slice(0, 10),
  line_items: [{ description: "Consulting hours", quantity: 10, unit_price: 100, amount: 1000 }],
  tax_amount: 190,
  discount_amount: 0,
  total_amount: 1190,
};

export function DocumentUpload() {
  const [json, setJson] = useState(JSON.stringify(SAMPLE_PAYLOAD, null, 2));
  const [error, setError] = useState<string | null>(null);
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const ingestMutation = useMutation({
    mutationFn: (payload: DocumentIngestPayload) => api.ingest(payload),
    onSuccess: (doc) => {
      queryClient.invalidateQueries({ queryKey: ["documents"] });
      queryClient.invalidateQueries({ queryKey: ["anomalies"] });
      queryClient.invalidateQueries({ queryKey: ["stats"] });
      navigate(`/documents/${doc.id}`);
    },
    onError: (err: Error) => setError(err.message),
  });

  const handleSubmit = () => {
    setError(null);
    try {
      const payload = JSON.parse(json) as DocumentIngestPayload;
      ingestMutation.mutate(payload);
    } catch {
      setError("Invalid JSON — please check the syntax.");
    }
  };

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-xl font-semibold text-slate-100">Submit a document</h2>
        <p className="mt-1 max-w-2xl text-sm text-slate-400">
          Paste the structured fields the Parsing &amp; Extraction Agent would have extracted from a raw
          invoice (PDF/OCR). The Orchestrator Agent will run it through the full swarm: deterministic
          rules, the Isolation Forest ML baseline, and — when an anomaly is flagged — the
          Investigator and Resolution agents.
        </p>
      </div>

      <textarea
        value={json}
        onChange={(e) => setJson(e.target.value)}
        rows={22}
        spellCheck={false}
        className="w-full rounded-lg border border-slate-800 bg-slate-950 p-4 font-mono text-sm text-slate-200"
      />

      {error && <p className="text-sm text-red-400">{error}</p>}
      {ingestMutation.isError && !error && (
        <p className="text-sm text-red-400">{(ingestMutation.error as Error).message}</p>
      )}

      <button
        onClick={handleSubmit}
        disabled={ingestMutation.isPending}
        className="rounded-md bg-violet-600 px-4 py-2 text-sm font-medium text-white hover:bg-violet-500 disabled:opacity-50"
      >
        {ingestMutation.isPending ? "Running agent swarm…" : "Ingest document"}
      </button>
    </div>
  );
}
