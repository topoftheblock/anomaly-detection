import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import { StatusBadge } from "../components/StatusBadge";

export function AnomalyQueue() {
  const [pendingOnly, setPendingOnly] = useState(true);
  const { data: anomalies, isLoading } = useQuery({
    queryKey: ["anomalies", pendingOnly],
    queryFn: () => api.anomalies(pendingOnly),
  });

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-semibold text-slate-100">Anomaly Queue</h2>
        <label className="flex items-center gap-2 text-sm text-slate-400">
          <input
            type="checkbox"
            checked={pendingOnly}
            onChange={(e) => setPendingOnly(e.target.checked)}
            className="h-4 w-4 rounded border-slate-600 bg-slate-800"
          />
          Pending review only
        </label>
      </div>

      {isLoading && <p className="text-slate-400">Loading…</p>}
      {!isLoading && anomalies?.length === 0 && (
        <p className="rounded-lg border border-slate-800 bg-slate-900/60 p-6 text-slate-400">
          No anomalies to show. Try unchecking "Pending review only" or submit a new document.
        </p>
      )}

      <div className="overflow-hidden rounded-xl border border-slate-800">
        <table className="w-full text-left text-sm">
          <thead className="bg-slate-900/80 text-xs uppercase tracking-wide text-slate-500">
            <tr>
              <th className="px-4 py-3">Vendor</th>
              <th className="px-4 py-3">Amount</th>
              <th className="px-4 py-3">Rule violations</th>
              <th className="px-4 py-3">ML score</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Submitted</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800">
            {anomalies?.map((doc) => (
              <tr key={doc.id} className="bg-slate-900/40 hover:bg-slate-900">
                <td className="px-4 py-3">
                  <Link to={`/documents/${doc.id}`} className="font-medium text-violet-300 hover:underline">
                    {doc.vendor_name}
                  </Link>
                </td>
                <td className="px-4 py-3 text-slate-300">
                  {doc.currency} {doc.total_amount.toFixed(2)}
                </td>
                <td className="px-4 py-3 text-slate-300">{doc.violation_count}</td>
                <td className="px-4 py-3 text-slate-300">
                  {doc.ml_anomaly_score !== null ? doc.ml_anomaly_score.toFixed(2) : "—"}
                  {doc.is_ml_outlier && <span className="ml-1 text-amber-400">⚠</span>}
                </td>
                <td className="px-4 py-3">
                  <StatusBadge status={doc.status} />
                </td>
                <td className="px-4 py-3 text-xs text-slate-500">
                  {new Date(doc.created_at).toLocaleString()}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
