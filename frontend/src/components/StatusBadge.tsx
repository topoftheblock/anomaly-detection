import { KIND_LABELS } from "../labels";

const STYLES: Record<string, string> = {
  processing: "bg-amber-500/20 text-amber-300",
  consistent: "bg-emerald-500/20 text-emerald-300",
  inconsistent: "bg-orange-500/20 text-orange-300",
  reviewed: "bg-violet-500/20 text-violet-300",
};

const LABELS: Record<string, string> = {
  processing: "Processing",
  consistent: "Consistent",
  inconsistent: "Inconsistent",
  reviewed: "Reviewed",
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

const KIND_STYLES: Record<string, string> = {
  arithmetic: "bg-sky-500/20 text-sky-300",
  temporal: "bg-amber-500/20 text-amber-300",
  value_conflict: "bg-pink-500/20 text-pink-300",
  count: "bg-teal-500/20 text-teal-300",
  semantic: "bg-violet-500/20 text-violet-300",
};

export function KindBadge({ kind }: { kind: string }) {
  return (
    <span
      className={`inline-flex items-center rounded px-2 py-0.5 text-[11px] font-medium uppercase tracking-wide ${
        KIND_STYLES[kind] ?? "bg-slate-700 text-slate-200"
      }`}
    >
      {KIND_LABELS[kind] ?? kind}
    </span>
  );
}

const REVIEW_STYLES: Record<string, string> = {
  pending: "text-orange-300",
  confirmed: "text-emerald-300",
  dismissed: "text-slate-500",
};

export function ReviewBadge({ status }: { status: string }) {
  return <span className={`text-xs font-medium ${REVIEW_STYLES[status] ?? ""}`}>{status}</span>;
}
