import React, { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import api from "../api/client";

export default function RiskAnalysisPage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .get("/analytics/risk-distribution")
      .then((res) => setData(res.data))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="text-sm text-slate-400">Loading risk distribution analytics...</div>;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Risk Score &amp; Exposure Analysis</h1>
        <p className="text-sm text-slate-400">
          Histogram of 0–100 hybrid risk scores, channel/merchant category risk exposure, and rule triggers.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="card">
          <h2 className="text-sm font-semibold text-white mb-4">Risk Score Distribution (0–100)</h2>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data?.score_histogram || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="range" stroke="#94a3b8" fontSize={11} />
                <YAxis stroke="#94a3b8" fontSize={11} />
                <Tooltip
                  contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155", color: "#f8fafc" }}
                />
                <Bar dataKey="count" name="Transactions" fill="#06b6d4" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card">
          <h2 className="text-sm font-semibold text-white mb-4">Average Risk by Channel</h2>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data?.by_channel || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="channel" stroke="#94a3b8" fontSize={12} />
                <YAxis stroke="#94a3b8" fontSize={11} />
                <Tooltip
                  contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155", color: "#f8fafc" }}
                />
                <Bar dataKey="avg_risk" name="Avg Risk Score" fill="#f59e0b" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="card">
          <h2 className="text-sm font-semibold text-white mb-4">Exposure by Merchant Category</h2>
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="text-xs uppercase text-slate-400 border-b border-slate-800">
                <tr>
                  <th className="py-2 pr-4">Category</th>
                  <th className="py-2 pr-4">Total Tx</th>
                  <th className="py-2 pr-4">Flagged</th>
                  <th className="py-2">Avg Risk</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {(data?.by_merchant_category || []).map((row) => (
                  <tr key={row.category}>
                    <td className="py-2.5 pr-4 text-slate-200">{row.category}</td>
                    <td className="py-2.5 pr-4 font-mono">{row.count}</td>
                    <td className="py-2.5 pr-4 font-mono text-rose-300">{row.flagged}</td>
                    <td className="py-2.5 font-mono text-cyan-300">{row.avg_risk}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="card">
          <h2 className="text-sm font-semibold text-white mb-4">Top Triggered Fraud Rules</h2>
          <div className="space-y-3">
            {(data?.top_triggered_rules || []).map((r) => (
              <div
                key={r.rule}
                className="flex items-center justify-between p-3 rounded-lg bg-slate-950 border border-slate-800"
              >
                <span className="text-sm text-slate-200">{r.rule}</span>
                <span className="font-mono text-xs px-2.5 py-1 rounded bg-amber-500/15 text-amber-300">
                  {r.hits} triggers
                </span>
              </div>
            ))}
            {(!data?.top_triggered_rules || data.top_triggered_rules.length === 0) && (
              <div className="text-sm text-slate-500">No rules triggered yet.</div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
