import React from "react";

export function RiskBadge({ tier, score }) {
  const norm = (tier || "low").toLowerCase();
  const styles = {
    high: "bg-rose-500/15 text-rose-300 border-rose-500/40",
    medium: "bg-amber-500/15 text-amber-300 border-amber-500/40",
    low: "bg-emerald-500/15 text-emerald-300 border-emerald-500/40",
  };
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold border ${
        styles[norm] || styles.low
      }`}
    >
      <span className="uppercase">{norm}</span>
      {score !== undefined && score !== null && (
        <span className="font-mono opacity-90">{Number(score).toFixed(1)}</span>
      )}
    </span>
  );
}

export function StatusBadge({ status }) {
  const s = (status || "open").toLowerCase();
  const map = {
    open: "bg-sky-500/15 text-sky-300 border-sky-500/40",
    under_review: "bg-amber-500/15 text-amber-300 border-amber-500/40",
    escalated: "bg-purple-500/15 text-purple-300 border-purple-500/40",
    confirmed_fraud: "bg-rose-500/15 text-rose-300 border-rose-500/40",
    false_positive: "bg-emerald-500/15 text-emerald-300 border-emerald-500/40",
    dismissed: "bg-slate-600/20 text-slate-300 border-slate-600/40",
    completed: "bg-emerald-500/15 text-emerald-300 border-emerald-500/40",
    reprocessed: "bg-emerald-500/15 text-emerald-300 border-emerald-500/40",
    pending_retry: "bg-amber-500/15 text-amber-300 border-amber-500/40",
    failed: "bg-rose-500/15 text-rose-300 border-rose-500/40",
    dead_letter: "bg-rose-500/15 text-rose-300 border-rose-500/40",
  };
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-md text-xs font-medium border ${
        map[s] || "bg-slate-800 text-slate-300 border-slate-700"
      }`}
    >
      {s.replace(/_/g, " ")}
    </span>
  );
}
