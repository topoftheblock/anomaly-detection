import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api/client";
import type { DocumentDetail, Mode, SampleDocument } from "../types";

export function AnalyzeDocument() {
  const { data: health } = useQuery({ queryKey: ["health"], queryFn: api.health, retry: false });
  const [text, setText] = useState("");
  const [filename, setFilename] = useState<string | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [mode, setMode] = useState<Mode>("neurosymbolic");
  const [sample, setSample] = useState<SampleDocument | null>(null);
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const onDone = (doc: DocumentDetail) => {
    queryClient.invalidateQueries({ queryKey: ["documents"] });
    queryClient.invalidateQueries({ queryKey: ["stats"] });
    navigate(`/documents/${doc.id}`);
  };

  const analyze = useMutation({
    mutationFn: () => (file ? api.uploadFile(file, mode) : api.submitText(text, filename, mode)),
    onSuccess: onDone,
  });

  const loadSample = useMutation({
    mutationFn: (injections: number) => api.sample(injections),
    onSuccess: (s) => {
      setSample(s);
      setText(s.text);
      setFilename(s.filename);
      setFile(null);
    },
  });

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-xl font-semibold text-slate-100">Analyze a document</h2>
        <p className="mt-1 max-w-3xl text-sm text-slate-400">
          Paste text or upload a .txt, .md, .csv or .pdf. The Extraction Agent turns every value and claim into a typed
          fact, the Reasoner Agent proves contradictions with Z3, and the Verifier Agent explains each finding.
        </p>
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <label className="cursor-pointer rounded-md border border-slate-700 bg-slate-900 px-3 py-1.5 text-sm text-slate-200 hover:border-slate-500">
          Upload file…
          <input
            type="file"
            accept=".txt,.md,.csv,.pdf"
            className="hidden"
            onChange={(e) => {
              const f = e.target.files?.[0] ?? null;
              setFile(f);
              setSample(null);
              if (f && !f.name.toLowerCase().endsWith(".pdf")) {
                f.text().then(setText);
                setFilename(f.name);
              }
            }}
          />
        </label>
        <span className="text-sm text-slate-500">or load a generated invoice:</span>
        {[0, 1, 2].map((n) => (
          <button
            key={n}
            onClick={() => loadSample.mutate(n)}
            className="rounded-md border border-slate-700 px-3 py-1.5 text-sm text-slate-300 hover:border-slate-500"
          >
            {n === 0 ? "clean" : `${n} injected`}
          </button>
        ))}
      </div>

      {file?.name.toLowerCase().endsWith(".pdf") ? (
        <p className="rounded-lg border border-slate-800 bg-slate-900/60 p-4 text-sm text-slate-300">
          {file.name} — text will be extracted on the server.
        </p>
      ) : (
        <textarea
          value={text}
          onChange={(e) => {
            setText(e.target.value);
            setFile(null);
          }}
          rows={22}
          spellCheck={false}
          placeholder="Paste an invoice, purchase order, contract summary…"
          className="w-full rounded-lg border border-slate-800 bg-slate-950 p-4 font-mono text-sm text-slate-200"
        />
      )}

      {sample && sample.ground_truth.length > 0 && (
        <details className="rounded-lg border border-slate-800 bg-slate-900/60 p-3 text-sm text-slate-400">
          <summary className="cursor-pointer text-slate-300">Injected inconsistencies (answer key)</summary>
          <ul className="mt-2 list-disc pl-5">
            {sample.ground_truth.map((g, i) => (
              <li key={i}>
                {g.type} on lines {g.lines.join(", ")} — {g.description}
              </li>
            ))}
          </ul>
        </details>
      )}

      <div className="flex flex-wrap items-center gap-4">
        <div className="flex gap-1 rounded-lg border border-slate-800 bg-slate-900/60 p-1 text-sm">
          {(["neurosymbolic", "symbolic"] as const).map((m) => (
            <button
              key={m}
              onClick={() => setMode(m)}
              className={`rounded-md px-3 py-1.5 font-medium ${
                mode === m ? "bg-violet-600 text-white" : "text-slate-400 hover:text-slate-100"
              }`}
            >
              {m}
            </button>
          ))}
        </div>
        {mode === "neurosymbolic" && health && !health.llm_enabled && (
          <span className="text-xs text-amber-300">No API key configured: this will run symbolic-only.</span>
        )}
        <button
          onClick={() => analyze.mutate()}
          disabled={analyze.isPending || (!file && !text.trim())}
          className="rounded-md bg-violet-600 px-4 py-2 text-sm font-medium text-white hover:bg-violet-500 disabled:opacity-50"
        >
          {analyze.isPending ? "Analyzing…" : "Analyze"}
        </button>
      </div>

      {analyze.isError && <p className="text-sm text-red-400">{(analyze.error as Error).message}</p>}
    </div>
  );
}
