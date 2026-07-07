import type { PipelineEvent } from "../types";

const AGENT_COLORS: Record<string, string> = {
  "Orchestrator Agent": "border-violet-500 bg-violet-500/10",
  "Parsing & Extraction Agent": "border-sky-500 bg-sky-500/10",
  "Rule & ML Detector Agent": "border-amber-500 bg-amber-500/10",
  "Investigator/Explainer Agent": "border-pink-500 bg-pink-500/10",
  "Resolution/Action Agent": "border-emerald-500 bg-emerald-500/10",
  "Human Analyst (HITL)": "border-slate-400 bg-slate-400/10",
};

export function AgentTraceTimeline({ events }: { events: PipelineEvent[] }) {
  return (
    <ol className="space-y-3">
      {events.map((event, idx) => (
        <li
          key={idx}
          className={`rounded-lg border-l-4 bg-slate-900/60 p-3 ${
            AGENT_COLORS[event.agent_name] ?? "border-slate-600 bg-slate-800/40"
          }`}
        >
          <div className="flex items-center justify-between gap-2">
            <span className="text-sm font-semibold text-slate-100">{event.agent_name}</span>
            <span className="text-xs text-slate-500">
              {new Date(event.created_at).toLocaleTimeString()}
            </span>
          </div>
          <p className="mt-1 text-xs uppercase tracking-wide text-slate-500">{event.step}</p>
          <p className="mt-1 text-sm text-slate-300">{event.message}</p>
        </li>
      ))}
    </ol>
  );
}
