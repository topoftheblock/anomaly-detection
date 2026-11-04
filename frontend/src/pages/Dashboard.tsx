import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import { StatusBadge } from "../components/StatusBadge";
import { KIND_LABELS } from "../labels";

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
  const { data: docs } = useQuery({ queryKey: ["documents"], queryFn: () => api.documents() });

  if (isLoading || !stats) {
    return <p className="text-slate-400">Loading dashboard…</p>;
  }

  const kinds = Object.entries(stats.inconsistencies_by_kind);
  const maxKind = Math.max(1, ...kinds.map(([, n]) => n));

  return (
    <div className="space-y-8">
      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        <StatCard label="Documents analyzed" value={stats.total_documents} />
        <StatCard label="Consistent" value={stats.consistent_documents} accent="text-emerald-400" />
        <StatCard label="With inconsistencies" value={stats.inconsistent_documents} accent="text-orange-400" />
        <StatCard label="Findings to review" value={stats.pending_review} accent="text-violet-300" />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5">
          <h2 className="mb-4 text-sm font-semibold text-slate-100">Findings by kind</h2>
          <div className="space-y-2">
            {kinds.length === 0 && <p className="text-sm text-slate-500">No inconsistencies found yet.</p>}
            {kinds.map(([kind, count]) => (
              <div key={kind} className="flex items-center gap-3">
                <span className="w-40 shrink-0 truncate text-xs text-slate-400">{KIND_LABELS[kind] ?? kind}</span>
                <div className="h-2 flex-1 overflow-hidden rounded-full bg-slate-800">
                  <div className="h-full rounded-full bg-violet-500" style={{ width: `${(count / maxKind) * 100}%` }} />
                </div>
                <span className="w-6 shrink-0 text-right text-xs text-slate-400">{count}</span>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5">
          <h2 className="mb-4 text-sm font-semibold text-slate-100">How it works</h2>
          <ol className="space-y-2 text-sm text-slate-400">
            <li>
              <span className="text-pink-300">Extraction Agent</span> — an LLM reads every value and claim as a typed
              fact tied to its line. It never computes or reconciles.
            </li>
            <li>
              <span className="text-amber-300">Reasoner Agent</span> — Z3 checks the facts against accounting and date
              axioms and proves which minimal sets of statements cannot all be true.
            </li>
            <li>
              <span className="text-emerald-300">Verifier Agent</span> — an LLM explains each proven finding in plain
              language and can optionally filter out misreads.
            </li>
          </ol>
          <div className="mt-4 flex gap-4 text-sm text-slate-400">
            <span>
              Confirmed by reviewers: <span className="text-emerald-300">{stats.confirmed}</span>
            </span>
            <span>
              Dismissed: <span className="text-slate-300">{stats.dismissed}</span>
            </span>
          </div>
        </div>
      </div>

      <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-sm font-semibold text-slate-100">Recent documents</h2>
          <Link to="/analyze" className="text-sm text-violet-300 hover:underline">
            Analyze a document →
          </Link>
        </div>
        <table className="w-full text-left text-sm">
          <tbody>
            {docs?.slice(0, 8).map((d) => (
              <tr key={d.id} className="border-t border-slate-800">
                <td className="py-2">
                  <Link to={`/documents/${d.id}`} className="text-violet-300 hover:underline">
                    {d.filename ?? `Document #${d.id}`}
                  </Link>
                </td>
                <td className="py-2 text-xs text-slate-500">{d.mode}</td>
                <td className="py-2 text-slate-300">
                  {d.inconsistency_count} finding{d.inconsistency_count === 1 ? "" : "s"}
                </td>
                <td className="py-2 text-right">
                  <StatusBadge status={d.status} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
