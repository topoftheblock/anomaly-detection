const STYLES: Record<string, string> = {
  ingested: "bg-slate-700 text-slate-200",
  analyzing: "bg-amber-500/20 text-amber-300",
  clean: "bg-emerald-500/20 text-emerald-300",
  auto_resolved: "bg-sky-500/20 text-sky-300",
  hitl_pending: "bg-orange-500/20 text-orange-300",
  resolved: "bg-violet-500/20 text-violet-300",
};

const LABELS: Record<string, string> = {
  ingested: "Ingested",
  analyzing: "Analyzing",
  clean: "Clean",
  auto_resolved: "Auto-resolved",
  hitl_pending: "Needs review",
  resolved: "Reviewed",
};

export function StatusBadge({ status }: { status: string }) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${
        STYLES[status] ?? "bg-slate-700 text-slate-200"
      }`}
    >
      {LABELS[status] ?? status}
    </span>
  );
}

const SEVERITY_STYLES: Record<string, string> = {
  low: "bg-slate-700 text-slate-200",
  medium: "bg-amber-500/20 text-amber-300",
  high: "bg-red-500/20 text-red-300",
};

export function SeverityBadge({ severity }: { severity: string }) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2 py-0.5 text-[11px] font-medium uppercase tracking-wide ${
        SEVERITY_STYLES[severity] ?? "bg-slate-700 text-slate-200"
      }`}
    >
      {severity}
    </span>
  );
}

const RISK_STYLES: Record<string, string> = {
  low: "text-emerald-300 border-emerald-500/40",
  medium: "text-amber-300 border-amber-500/40",
  high: "text-red-300 border-red-500/40",
};

export function RiskBadge({ risk }: { risk: string }) {
  return (
    <span className={`inline-flex items-center rounded border px-2 py-0.5 text-xs font-medium ${RISK_STYLES[risk] ?? ""}`}>
      {risk} risk
    </span>
  );
}
