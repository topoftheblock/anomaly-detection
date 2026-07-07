import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../api/client";

const RULE_NAMES: Record<string, string> = {
  A1: "Date Causality",
  A2: "Expiration Check",
  A3: "SLA Violation",
  B1: "Reconciliation Equation",
  B2: "Variance Threshold",
  B3: "Negative Value Check",
  C1: "Mandatory Field Completeness",
  C2: "Cross-Reference Validation",
  C3: "Format Compliance",
};

function StatCard({ label, value, accent }: { label: string; value: number | string; accent?: string }) {
  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5">
      <p className="text-xs uppercase tracking-wide text-slate-500">{label}</p>
      <p className={`mt-2 text-3xl font-semibold ${accent ?? "text-slate-100"}`}>{value}</p>
    </div>
  );
}

export function Dashboard() {
  const { data: stats, isLoading } = useQuery({ queryKey: ["stats"], queryFn: api.stats });
  const { data: vendors } = useQuery({ queryKey: ["vendors"], queryFn: api.vendors });

  if (isLoading || !stats) {
    return <p className="text-slate-400">Loading dashboard…</p>;
  }

  const maxRuleCount = Math.max(1, ...Object.values(stats.violations_by_rule));

  return (
    <div className="space-y-8">
      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        <StatCard label="Total documents" value={stats.total_documents} />
        <StatCard label="Clean" value={stats.clean_documents} accent="text-emerald-400" />
        <StatCard label="Anomalous" value={stats.anomalous_documents} accent="text-amber-400" />
        <StatCard label="Pending HITL review" value={stats.hitl_pending} accent="text-orange-400" />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5">
          <h2 className="mb-4 text-sm font-semibold text-slate-100">Rule violations by category</h2>
          <div className="space-y-2">
            {Object.entries(stats.violations_by_rule).length === 0 && (
              <p className="text-sm text-slate-500">No violations recorded yet.</p>
            )}
            {Object.entries(stats.violations_by_rule).map(([code, count]) => (
              <div key={code} className="flex items-center gap-3">
                <span className="w-10 shrink-0 font-mono text-xs text-slate-400">{code}</span>
                <div className="h-2 flex-1 overflow-hidden rounded-full bg-slate-800">
                  <div
                    className="h-full rounded-full bg-amber-500"
                    style={{ width: `${(count / maxRuleCount) * 100}%` }}
                  />
                </div>
                <span className="w-6 shrink-0 text-right text-xs text-slate-400">{count}</span>
                <span className="w-44 shrink-0 truncate text-xs text-slate-500">{RULE_NAMES[code]}</span>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5">
          <h2 className="mb-4 text-sm font-semibold text-slate-100">Resolution pipeline</h2>
          <ul className="space-y-3 text-sm">
            <li className="flex justify-between">
              <span className="text-slate-400">Auto-resolved by Resolution Agent</span>
              <span className="font-medium text-sky-300">{stats.auto_resolved}</span>
            </li>
            <li className="flex justify-between">
              <span className="text-slate-400">Awaiting human-in-the-loop review</span>
              <span className="font-medium text-orange-300">{stats.hitl_pending}</span>
            </li>
            <li className="flex justify-between">
              <span className="text-slate-400">Reviewed by human analyst</span>
              <span className="font-medium text-violet-300">{stats.hitl_reviewed}</span>
            </li>
          </ul>
          <Link
            to="/anomalies"
            className="mt-5 inline-block rounded-md bg-violet-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-violet-500"
          >
            Go to anomaly queue →
          </Link>
        </div>
      </div>

      <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5">
        <h2 className="mb-4 text-sm font-semibold text-slate-100">Master vendor database</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="text-xs uppercase tracking-wide text-slate-500">
                <th className="pb-2">Vendor</th>
                <th className="pb-2">Tax ID</th>
                <th className="pb-2">Historical avg. invoice</th>
              </tr>
            </thead>
            <tbody>
              {vendors?.map((v) => (
                <tr key={v.id} className="border-t border-slate-800">
                  <td className="py-2 text-slate-200">{v.name}</td>
                  <td className="py-2 font-mono text-xs text-slate-400">{v.tax_id}</td>
                  <td className="py-2 text-slate-300">€{v.historical_avg_amount.toFixed(2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
