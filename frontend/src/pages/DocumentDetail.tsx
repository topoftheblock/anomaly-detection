import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api/client";
import { AgentTraceTimeline } from "../components/AgentTraceTimeline";
import { KindBadge, ReviewBadge, StatusBadge } from "../components/StatusBadge";
import type { DocumentDetail as Doc, Fact, Inconsistency } from "../types";

function FindingCard({
  item,
  facts,
  selected,
  onSelect,
}: {
  item: Inconsistency;
  facts: Record<string, Fact>;
  selected: boolean;
  onSelect: () => void;
}) {
  const queryClient = useQueryClient();
  const [note, setNote] = useState("");
  const review = useMutation({
    mutationFn: (decision: "confirmed" | "dismissed") => api.review(item.id, decision, note || undefined),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["document"] });
      queryClient.invalidateQueries({ queryKey: ["documents"] });
      queryClient.invalidateQueries({ queryKey: ["stats"] });
    },
  });
  const suspect = facts[item.suspect_fact_key];
  const dismissed = item.review_status === "dismissed";

  return (
    <div
      onClick={onSelect}
      className={`cursor-pointer rounded-lg border p-4 transition ${
        selected ? "border-violet-500 bg-violet-500/5" : "border-slate-800 bg-slate-900/60 hover:border-slate-700"
      } ${dismissed ? "opacity-60" : ""}`}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <KindBadge kind={item.kind} />
          <span className="font-mono text-xs text-slate-400">{item.lines.map((n) => `L${n}`).join(", ")}</span>
        </div>
        <div className="flex items-center gap-3">
          {item.verified === true && <span className="text-xs text-emerald-300">✓ verified</span>}
          {item.verified === false && <span className="text-xs text-slate-500">✗ rejected by verifier</span>}
          {item.verified === null && <span className="text-xs text-slate-500">unverified</span>}
          <ReviewBadge status={item.review_status} />
        </div>
      </div>

      {item.explanation && <p className="mt-3 text-sm text-slate-100">{item.explanation}</p>}
      <p className={`mt-2 text-sm ${item.explanation ? "text-slate-400" : "text-slate-200"}`}>{item.message}</p>

      {suspect && (
        <p className="mt-3 text-sm">
          <span className="text-slate-500">Most likely wrong: </span>
          <span className="font-mono text-red-300">
            L{suspect.lines.join(",")} {suspect.entity}.{suspect.attribute} = {suspect.value}
          </span>
          {item.expected_value && (
            <>
              <span className="text-slate-500"> → consistent value </span>
              <span className="font-mono text-emerald-300">{item.expected_value}</span>
            </>
          )}
        </p>
      )}
      {item.rules.length > 0 && (
        <p className="mt-1 text-xs text-slate-500">Rules: {item.rules.join(" · ")}</p>
      )}
      {item.reviewer_note && <p className="mt-2 text-xs text-slate-400">Note: “{item.reviewer_note}”</p>}

      {selected && item.review_status === "pending" && (
        <div className="mt-4 space-y-2 border-t border-slate-800 pt-3" onClick={(e) => e.stopPropagation()}>
          <textarea
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="Optional reviewer note…"
            rows={2}
            className="w-full rounded-md border border-slate-700 bg-slate-900 p-2 text-sm text-slate-200 placeholder:text-slate-600"
          />
          <div className="flex gap-2">
            <button
              onClick={() => review.mutate("confirmed")}
              disabled={review.isPending}
              className="rounded-md bg-emerald-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-emerald-500 disabled:opacity-50"
            >
              Confirm inconsistency
            </button>
            <button
              onClick={() => review.mutate("dismissed")}
              disabled={review.isPending}
              className="rounded-md bg-slate-700 px-3 py-1.5 text-sm font-medium text-white hover:bg-slate-600 disabled:opacity-50"
            >
              Dismiss
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

function DocumentText({ doc, selected, facts }: { doc: Doc; selected: Inconsistency | null; facts: Record<string, Fact> }) {
  const lines = doc.text.split("\n");
  const flagged = new Set(
    doc.inconsistencies.filter((i) => i.review_status !== "dismissed").flatMap((i) => i.lines),
  );
  const selectedLines = new Set(selected?.lines ?? []);
  const suspectLines = new Set(selected ? (facts[selected.suspect_fact_key]?.lines ?? []) : []);

  return (
    <div className="max-h-[70vh] overflow-auto rounded-xl border border-slate-800 bg-slate-950 py-2 font-mono text-[13px] leading-6">
      {lines.map((line, i) => {
        const n = i + 1;
        const cls = suspectLines.has(n)
          ? "bg-red-500/20 text-red-100"
          : selectedLines.has(n)
            ? "bg-violet-500/20 text-violet-100"
            : flagged.has(n)
              ? "bg-amber-500/10 text-slate-200"
              : "text-slate-300";
        return (
          <div key={n} className={`flex gap-3 px-3 ${cls}`}>
            <span className="w-8 shrink-0 select-none text-right text-slate-600">{n}</span>
            <span className="whitespace-pre-wrap break-words">{line || " "}</span>
          </div>
        );
      })}
    </div>
  );
}

export function DocumentDetail() {
  const { id } = useParams();
  const documentId = Number(id);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [tab, setTab] = useState<"findings" | "facts" | "trace">("findings");

  const { data: doc, isLoading } = useQuery({
    queryKey: ["document", documentId],
    queryFn: () => api.document(documentId),
    enabled: Number.isFinite(documentId),
  });

  const facts = useMemo(() => Object.fromEntries((doc?.facts ?? []).map((f) => [f.key, f])), [doc]);

  if (isLoading || !doc) {
    return <p className="text-slate-400">Loading…</p>;
  }

  const ordered = [...doc.inconsistencies].sort(
    (a, b) => Number(a.review_status === "dismissed") - Number(b.review_status === "dismissed"),
  );
  const selected = doc.inconsistencies.find((i) => i.id === selectedId) ?? null;
  const live = doc.inconsistencies.filter((i) => i.review_status !== "dismissed").length;

  return (
    <div className="space-y-6">
      <Link to="/documents" className="text-sm text-violet-300 hover:underline">
        ← Back to review queue
      </Link>

      <div className="flex flex-wrap items-start justify-between gap-4 rounded-xl border border-slate-800 bg-slate-900/60 p-5">
        <div>
          <h2 className="text-xl font-semibold text-slate-100">{doc.filename ?? `Document #${doc.id}`}</h2>
          <p className="text-sm text-slate-400">
            {doc.line_count} lines · {doc.facts.length} facts · mode {doc.mode} · {doc.processing_ms.toFixed(0)} ms
            {doc.llm_input_tokens > 0 &&
              ` · ${doc.llm_input_tokens.toLocaleString()} in / ${doc.llm_output_tokens.toLocaleString()} out tokens`}
          </p>
        </div>
        <StatusBadge status={doc.status} />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <DocumentText doc={doc} selected={selected} facts={facts} />

        <div className="space-y-4">
          <div className="flex gap-1 rounded-lg border border-slate-800 bg-slate-900/60 p-1 text-sm">
            {(
              [
                ["findings", `Findings (${live})`],
                ["facts", `Facts (${doc.facts.length})`],
                ["trace", "Agent trace"],
              ] as const
            ).map(([key, label]) => (
              <button
                key={key}
                onClick={() => setTab(key)}
                className={`flex-1 rounded-md px-3 py-1.5 font-medium ${
                  tab === key ? "bg-violet-600 text-white" : "text-slate-400 hover:text-slate-100"
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          {tab === "findings" && (
            <div className="space-y-3">
              {ordered.length === 0 && (
                <p className="rounded-lg border border-emerald-500/30 bg-emerald-500/5 p-4 text-sm text-emerald-200">
                  The extracted facts are jointly satisfiable: no inconsistency could be proven.
                </p>
              )}
              {ordered.map((item) => (
                <FindingCard
                  key={item.id}
                  item={item}
                  facts={facts}
                  selected={item.id === selectedId}
                  onSelect={() => setSelectedId(item.id === selectedId ? null : item.id)}
                />
              ))}
            </div>
          )}

          {tab === "facts" && (
            <div className="max-h-[65vh] overflow-auto rounded-xl border border-slate-800">
              <table className="w-full text-left text-xs">
                <thead className="sticky top-0 bg-slate-900 text-slate-500">
                  <tr>
                    <th className="px-3 py-2">Line</th>
                    <th className="px-3 py-2">Slot</th>
                    <th className="px-3 py-2">Value</th>
                    <th className="px-3 py-2">Source</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800">
                  {doc.facts.map((f) => (
                    <tr key={f.key} className={f.asserted ? "text-slate-300" : "text-slate-600"} title={f.quote}>
                      <td className="px-3 py-1.5 font-mono">{f.lines.join(",")}</td>
                      <td className="px-3 py-1.5 font-mono">
                        {f.entity}.{f.attribute}
                      </td>
                      <td className="px-3 py-1.5 font-mono">{f.value}</td>
                      <td className="px-3 py-1.5">{f.source}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {tab === "trace" && <AgentTraceTimeline events={doc.pipeline_events} />}
        </div>
      </div>
    </div>
  );
}
