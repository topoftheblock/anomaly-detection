import { NavLink, Outlet } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", end: true },
  { to: "/documents", label: "Review Queue" },
  { to: "/analyze", label: "Analyze Document" },
  { to: "/benchmark", label: "Benchmark" },
];

export function Layout() {
  const { data: health } = useQuery({ queryKey: ["health"], queryFn: api.health, retry: false });

  return (
    <div className="min-h-screen bg-[#0b0f14] text-slate-200">
      <header className="border-b border-slate-800 bg-slate-950/60">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-6 py-4">
          <div className="flex items-center gap-3">
            <img src="/favicon.svg" alt="" className="h-9 w-9" />
            <div>
              <h1 className="text-lg font-semibold text-slate-50">Document Consistency Checker</h1>
              <p className="text-xs text-slate-500">Neural extraction · Z3 reasoning · neural verification</p>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-4">
            <nav className="flex gap-1 rounded-lg border border-slate-800 bg-slate-900/60 p-1">
              {NAV_ITEMS.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.end}
                  className={({ isActive }) =>
                    `rounded-md px-3 py-1.5 text-sm font-medium transition ${
                      isActive ? "bg-violet-600 text-white" : "text-slate-400 hover:text-slate-100"
                    }`
                  }
                >
                  {item.label}
                </NavLink>
              ))}
            </nav>
            <span
              className={`rounded-full px-2.5 py-1 text-xs font-medium ${
                health?.llm_enabled
                  ? "bg-emerald-500/20 text-emerald-300"
                  : "bg-slate-700 text-slate-300"
              }`}
              title={
                health?.llm_enabled
                  ? `Extraction and Verifier agents use ${health.model}`
                  : "No LLM API key set — documents are analyzed symbolic-only (pattern extraction + Z3)"
              }
            >
              {health?.llm_enabled ? `LLM: ${health.model}` : "LLM: off (symbolic only)"}
            </span>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-6 py-8">
        <Outlet />
      </main>
    </div>
  );
}
