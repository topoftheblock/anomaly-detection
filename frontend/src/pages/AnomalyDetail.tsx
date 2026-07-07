import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api/client";
import { AgentTraceTimeline } from "../components/AgentTraceTimeline";
import { RuleViolationCard } from "../components/RuleViolationCard";
import { RiskBadge, StatusBadge } from "../components/StatusBadge";

export function AnomalyDetail() {
  const { id } = useParams();
  const documentId = Number(id);
  const queryClient = useQueryClient();
  const [note, setNote] = useState("");

  const { data: doc, isLoading } = useQuery({
    queryKey: ["document", documentId],
    queryFn: () => api.document(documentId),
    enabled: Number.isFinite(documentId),
  });

  const reviewMutation = useMutation({
    mutationFn: (decision: "approved" | "rejected") => api.review(documentId, decision, note || undefined),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["document", documentId] });
      queryClient.invalidateQueries({ queryKey: ["anomalies"] });
      queryClient.invalidateQueries({ queryKey: ["stats"] });
    },
  });

  if (isLoading || !doc) {
    return <p className="text-slate-400">Loading…</p>;
  }

  const canReview = doc.status === "hitl_pending" && doc.resolution && !doc.resolution.reviewer_decision;

  return (
    <div className="space-y-6">
      <Link to="/anomalies" className="text-sm text-violet-300 hover:underline">
        ← Back to anomaly queue
      </Link>

      <div className="flex items-start justify-between rounded-xl border border-slate-800 bg-slate-900/60 p-5">
        <div>
          <h2 className="text-xl font-semibold text-slate-100">{doc.vendor_name}</h2>
          <p className="text-sm text-slate-400">
            {doc.currency} {doc.total_amount.toFixed(2)} · PO {doc.po_number ?? "—"} · Tax ID {doc.tax_id ?? "—"}
          </p>
        </div>
        <StatusBadge status={doc.status} />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="space-y-6 lg:col-span-2">
          <section>
            <h3 className="mb-3 text-sm font-semibold text-slate-100">
              Rule violations ({doc.rule_violations.length})
            </h3>
            {doc.rule_violations.length === 0 ? (
              <p className="text-sm text-slate-500">No deterministic rules were violated.</p>
            ) : (
              <div className="space-y-2">
                {doc.rule_violations.map((v, idx) => (
                  <RuleViolationCard key={idx} violation={v} />
                ))}
              </div>
            )}
          </section>

          {doc.investigation && (
            <section className="rounded-xl border border-pink-500/30 bg-pink-500/5 p-5">
              <div className="mb-2 flex items-center justify-between">
                <h3 className="text-sm font-semibold text-slate-100">Investigator/Explainer Agent</h3>
                <div className="flex items-center gap-2">
                  <span className="text-xs text-slate-400">
                    {doc.investigation.llm_used ? "via Anthropic (LLM)" : "heuristic fallback"}
                  </span>
                  <RiskBadge risk={doc.investigation.risk_level} />
                </div>
              </div>
              <p className="text-sm text-slate-300">{doc.investigation.reasoning}</p>
              <p className="mt-3 text-sm font-medium text-slate-100">{doc.investigation.hypothesis}</p>
              <div className="mt-3 flex items-center gap-2">
                <div className="h-1.5 w-32 overflow-hidden rounded-full bg-slate-800">
                  <div
                    className="h-full rounded-full bg-pink-500"
                    style={{ width: `${doc.investigation.confidence * 100}%` }}
                  />
                </div>
                <span className="text-xs text-slate-400">
                  {(doc.investigation.confidence * 100).toFixed(0)}% confidence
                </span>
              </div>
            </section>
          )}

          {doc.resolution && (
            <section className="rounded-xl border border-emerald-500/30 bg-emerald-500/5 p-5">
              <h3 className="mb-2 text-sm font-semibold text-slate-100">Resolution/Action Agent</h3>
              <p className="text-sm text-slate-300">{doc.resolution.action_summary}</p>

              {doc.resolution.reviewer_decision && (
                <p className="mt-3 text-sm text-slate-400">
                  Human analyst decision:{" "}
                  <span
                    className={
                      doc.resolution.reviewer_decision === "approved" ? "text-emerald-300" : "text-red-300"
                    }
                  >
                    {doc.resolution.reviewer_decision}
                  </span>
                  {doc.resolution.reviewer_note && ` — "${doc.resolution.reviewer_note}"`}
                </p>
              )}

              {canReview && (
                <div className="mt-4 space-y-2 border-t border-slate-800 pt-4">
                  <textarea
                    value={note}
                    onChange={(e) => setNote(e.target.value)}
                    placeholder="Optional reviewer note…"
                    className="w-full rounded-md border border-slate-700 bg-slate-900 p-2 text-sm text-slate-200 placeholder:text-slate-600"
                    rows={2}
                  />
                  <div className="flex gap-2">
                    <button
                      onClick={() => reviewMutation.mutate("approved")}
                      disabled={reviewMutation.isPending}
                      className="rounded-md bg-emerald-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-emerald-500 disabled:opacity-50"
                    >
                      Approve correction
                    </button>
                    <button
                      onClick={() => reviewMutation.mutate("rejected")}
                      disabled={reviewMutation.isPending}
                      className="rounded-md bg-red-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-red-500 disabled:opacity-50"
                    >
                      Reject
                    </button>
                  </div>
                </div>
              )}
            </section>
          )}
        </div>

        <div>
          <h3 className="mb-3 text-sm font-semibold text-slate-100">Agent swarm trace</h3>
          <AgentTraceTimeline events={doc.pipeline_events} />
        </div>
      </div>
    </div>
  );
}
