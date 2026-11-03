import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import { StatusBadge } from "../components/StatusBadge";

export function ReviewQueue() {
  const [pendingOnly, setPendingOnly] = useState(true);
  const { data: docs, isLoading } = useQuery({ queryKey: ["documents"], queryFn: () => api.documents() });
  const shown = docs?.filter((d) => !pendingOnly || d.pending_count > 0);

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-semibold text-slate-100">Review Queue</h2>
        <label className="flex items-center gap-2 text-sm text-slate-400">
          <input
            type="checkbox"
            checked={pendingOnly}
            onChange={(e) => setPendingOnly(e.target.checked)}
            className="h-4 w-4 rounded border-slate-600 bg-slate-800"
          />
          Only documents with findings to review
        </label>
      </div>

      {isLoading && <p className="text-slate-400">Loading…</p>}
      {!isLoading && shown?.length === 0 && (
        <p className="rounded-lg border border-slate-800 bg-slate-900/60 p-6 text-slate-400">
          Nothing to review. Uncheck the filter or analyze a new document.
        </p>
      )}

      {!!shown?.length && (
        <div className="overflow-x-auto rounded-xl border border-slate-800">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-900/80 text-xs uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">Document</th>
                <th className="px-4 py-3">Mode</th>
                <th className="px-4 py-3">Lines</th>
                <th className="px-4 py-3">Findings</th>
                <th className="px-4 py-3">To review</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Analyzed</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800">
              {shown.map((d) => (
                <tr key={d.id} className="bg-slate-900/40 hover:bg-slate-900">
                  <td className="px-4 py-3">
                    <Link to={`/documents/${d.id}`} className="font-medium text-violet-300 hover:underline">
                      {d.filename ?? `Document #${d.id}`}
                    </Link>
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-400">{d.mode}</td>
                  <td className="px-4 py-3 text-slate-300">{d.line_count}</td>
                  <td className="px-4 py-3 text-slate-300">{d.inconsistency_count}</td>
                  <td className="px-4 py-3 text-orange-300">{d.pending_count || "—"}</td>
                  <td className="px-4 py-3">
                    <StatusBadge status={d.status} />
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-500">{new Date(d.created_at).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
