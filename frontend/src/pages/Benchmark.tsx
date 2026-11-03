import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import { KIND_LABELS } from "../labels";

const SYSTEM_LABELS: Record<string, string> = {
  baseline: "LLM baseline (whole doc → “find inconsistencies”)",
  symbolic: "Symbolic only (patterns → Z3)",
  neurosymbolic: "Neurosymbolic (LLM → grounding → Z3)",
  "neurosymbolic+verifier": "Neurosymbolic + LLM verifier filter",
};

const pct = (x: number) => `${(x * 100).toFixed(0)}%`;

export function Benchmark() {
  const { data: report, isLoading, error } = useQuery({ queryKey: ["benchmark"], queryFn: api.benchmark, retry: false });

  if (isLoading) return <p className="text-slate-400">Loading…</p>;
  if (error || !report) {
    return (
      <div className="space-y-3">
        <h2 className="text-xl font-semibold text-slate-100">Benchmark</h2>
        <p className="rounded-lg border border-slate-800 bg-slate-900/60 p-5 text-sm text-slate-400">
          No benchmark results yet. Run{" "}
          <code className="rounded bg-slate-800 px-1.5 py-0.5 text-slate-200">python -m app.benchmark.run --docs 40</code>{" "}
          in <code className="rounded bg-slate-800 px-1.5 py-0.5 text-slate-200">backend/</code>.
        </p>
      </div>
    );
  }

  const systems = Object.entries(report.systems);
  const types = [...new Set(systems.flatMap(([, m]) => Object.keys(m.recall_by_type)))];
  const c = report.config;

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-semibold text-slate-100">Benchmark</h2>
        <p className="mt-1 text-sm text-slate-400">
          {c.docs} {c.difficulty} documents ({c.documents_with_inconsistencies} with {c.injected_inconsistencies} injected
          inconsistencies, {c.docs - c.documents_with_inconsistencies} clean) · seed {c.seed} · {c.model}
          {c.effort ? ` at effort ${c.effort}` : ""} · run {c.timestamp}
        </p>
      </div>

      <div className="overflow-x-auto rounded-xl border border-slate-800">
        <table className="w-full text-left text-sm">
          <thead className="bg-slate-900/80 text-xs uppercase tracking-wide text-slate-500">
            <tr>
              <th className="px-4 py-3">System</th>
              <th className="px-4 py-3">Precision</th>
              <th className="px-4 py-3">Recall</th>
              <th className="px-4 py-3">F1</th>
              <th className="px-4 py-3">False positives</th>
              <th className="px-4 py-3">Clean docs w/ false alarm</th>
              <th className="px-4 py-3">$/doc</th>
              <th className="px-4 py-3">Latency</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800">
            {systems.map(([name, m]) => (
              <tr key={name} className={name === "neurosymbolic" ? "bg-violet-500/5" : "bg-slate-900/40"}>
                <td className="px-4 py-3 text-slate-200">{SYSTEM_LABELS[name] ?? name}</td>
                <td className="px-4 py-3 text-slate-300">{pct(m.precision)}</td>
                <td className="px-4 py-3 text-slate-300">{pct(m.recall)}</td>
                <td className="px-4 py-3 font-semibold text-slate-100">{m.f1.toFixed(2)}</td>
                <td className="px-4 py-3 text-slate-300">{m.fp}</td>
                <td className="px-4 py-3 text-slate-300">
                  {m.clean_docs_with_false_alarm}/{m.clean_docs}
                </td>
                <td className="px-4 py-3 text-slate-300">
                  {m.est_cost_usd_per_doc === null ? "—" : `$${m.est_cost_usd_per_doc.toFixed(3)}`}
                </td>
                <td className="px-4 py-3 text-slate-300">{(m.avg_latency_ms / 1000).toFixed(1)} s</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="overflow-x-auto rounded-xl border border-slate-800">
        <table className="w-full text-left text-sm">
          <thead className="bg-slate-900/80 text-xs uppercase tracking-wide text-slate-500">
            <tr>
              <th className="px-4 py-3">Recall by type</th>
              {types.map((t) => (
                <th key={t} className="px-4 py-3">
                  {KIND_LABELS[t] ?? t}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800">
            {systems.map(([name, m]) => (
              <tr key={name} className="bg-slate-900/40">
                <td className="px-4 py-3 text-slate-200">{SYSTEM_LABELS[name] ?? name}</td>
                {types.map((t) => {
                  const r = m.recall_by_type[t];
                  return (
                    <td key={t} className="px-4 py-3 text-slate-300">
                      {r ? `${r.found}/${r.total}` : "—"}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <p className="max-w-3xl text-xs text-slate-500">
        A prediction matches an injected inconsistency if they share a cited line (one-to-one). Extra predictions on an
        already-matched inconsistency count as duplicates, not false positives. Every system is scored with the same
        rule. Clean documents contain distractors (early-payment discount windows, old agreement dates, complaint
        deadlines) that are consistent but look suspicious.
      </p>
    </div>
  );
}
