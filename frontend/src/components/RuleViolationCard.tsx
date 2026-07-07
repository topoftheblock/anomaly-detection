import type { RuleViolation } from "../types";
import { SeverityBadge } from "./StatusBadge";

export function RuleViolationCard({ violation }: { violation: RuleViolation }) {
  return (
    <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-3">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-xs text-slate-300">
            {violation.rule_code}
          </span>
          <span className="text-sm font-medium text-slate-100">{violation.rule_name}</span>
        </div>
        <SeverityBadge severity={violation.severity} />
      </div>
      <p className="mt-1 text-xs uppercase tracking-wide text-slate-500">{violation.category}</p>
      <p className="mt-2 text-sm text-slate-300">{violation.message}</p>
    </div>
  );
}
