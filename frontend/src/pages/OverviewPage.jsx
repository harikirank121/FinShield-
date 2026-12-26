import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  DollarSign,
  RefreshCw,
  ShieldCheck,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import api from "../api/client";
import { RiskBadge, StatusBadge } from "../components/RiskBadge";

const TIER_COLORS = {
  Low: "#10b981",
  Medium: "#f59e0b",
  High: "#f43f5e",
};

export default function OverviewPage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const fetchOverview = async () => {
    setLoading(true);
    setError("");
    try {
      const res = await api.get("/analytics/overview");
      setData(res.data);
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load overview metrics.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchOverview();
  }, []);

  if (loading && !data) {
    return <div className="text-slate-400 text-sm">Loading live overview metrics...</div>;
  }

  if (error) {
    return <div className="text-rose-400 text-sm">{error}</div>;
  }

  const kpis = data?.kpis || {};

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Risk Intelligence Overview</h1>
          <p className="text-sm text-slate-400">
            Live metrics computed from PostgreSQL transaction ledger and hybrid ML scoring.
          </p>
        </div>
        <button
          onClick={fetchOverview}
          className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-sm text-slate-200 border border-slate-700"
        >
          <RefreshCw className="w-4 h-4" />
          Refresh
        </button>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <div className="card">
          <div className="flex items-center justify-between text-slate-400 text-xs uppercase">
            <span>Total Transactions</span>
            <Activity className="w-4 h-4 text-cyan-400" />
          </div>
          <div className="text-2xl font-bold text-white mt-2 font-mono">
            {kpis.total_transactions?.toLocaleString() ?? 0}
          </div>
          <div className="text-xs text-slate-400 mt-1">
            Avg Risk Score: <span className="text-cyan-300 font-mono">{kpis.avg_risk_score}</span> / 100
          </div>
        </div>

        <div className="card">
          <div className="flex items-center justify-between text-slate-400 text-xs uppercase">
            <span>Total Processed Volume</span>
            <DollarSign className="w-4 h-4 text-emerald-400" />
          </div>
          <div className="text-2xl font-bold text-white mt-2 font-mono">
            ${Number(kpis.total_volume_usd || 0).toLocaleString(undefined, { maximumFractionDigits: 0 })}
          </div>
          <div className="text-xs text-slate-400 mt-1">
            Flagged Rate: <span className="text-amber-300 font-mono">{kpis.flagged_rate_pct}%</span>
          </div>
        </div>

        <div className="card">
          <div className="flex items-center justify-between text-slate-400 text-xs uppercase">
            <span>High-Risk Flagged</span>
            <AlertTriangle className="w-4 h-4 text-rose-400" />
          </div>
          <div className="text-2xl font-bold text-rose-400 mt-2 font-mono">
            {kpis.high_risk_transactions ?? 0}
          </div>
          <div className="text-xs text-slate-400 mt-1">
            Med + High Total: <span className="text-slate-200 font-mono">{kpis.flagged_transactions}</span>
          </div>
        </div>

        <div className="card">
          <div className="flex items-center justify-between text-slate-400 text-xs uppercase">
            <span>Open Investigation Alerts</span>
            <ShieldCheck className="w-4 h-4 text-amber-400" />
          </div>
          <div className="text-2xl font-bold text-amber-300 mt-2 font-mono">
            {kpis.open_alerts ?? 0}
          </div>
          <div className="text-xs text-slate-400 mt-1">
            Analyst Confirmed Fraud:{" "}
            <span className="text-rose-300 font-mono">{kpis.confirmed_fraud_alerts}</span>
          </div>
        </div>
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="card lg:col-span-2">
          <h2 className="text-sm font-semibold text-white mb-4">
            Transaction &amp; Flagged Volume Over Time
          </h2>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={data?.time_series || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="bucket" stroke="#94a3b8" fontSize={11} />
                <YAxis stroke="#94a3b8" fontSize={11} />
                <Tooltip
                  contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155", color: "#f8fafc" }}
                />
                <Area
                  type="monotone"
                  dataKey="total"
                  name="Total Tx"
                  stroke="#06b6d4"
                  fill="#06b6d4"
                  fillOpacity={0.2}
                />
                <Area
                  type="monotone"
                  dataKey="flagged"
                  name="Flagged (Med/High)"
                  stroke="#f43f5e"
                  fill="#f43f5e"
                  fillOpacity={0.3}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card">
          <h2 className="text-sm font-semibold text-white mb-4">Risk Tier Distribution</h2>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data?.tier_distribution || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="tier" stroke="#94a3b8" fontSize={12} />
                <YAxis stroke="#94a3b8" fontSize={12} />
                <Tooltip
                  contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155", color: "#f8fafc" }}
                />
                <Bar dataKey="count" radius={[6, 6, 0, 0]}>
                  {(data?.tier_distribution || []).map((entry) => (
                    <Cell key={entry.tier} fill={TIER_COLORS[entry.tier] || "#38bdf8"} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Recent Alerts */}
      <div className="card">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-sm font-semibold text-white">Recent Flagged Alerts Requiring Review</h2>
          <Link to="/alerts" className="text-xs text-cyan-400 hover:underline">
            View all alerts →
          </Link>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="text-xs uppercase text-slate-400 border-b border-slate-800">
              <tr>
                <th className="py-2.5 pr-4">Alert Code</th>
                <th className="py-2.5 pr-4">Transaction ID</th>
                <th className="py-2.5 pr-4">Amount</th>
                <th className="py-2.5 pr-4">Risk</th>
                <th className="py-2.5 pr-4">Status</th>
                <th className="py-2.5">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {(data?.recent_alerts || []).map((a) => (
                <tr key={a.id} className="hover:bg-slate-800/40">
                  <td className="py-3 pr-4 font-mono text-xs text-slate-200">{a.alert_code}</td>
                  <td className="py-3 pr-4 font-mono text-xs text-cyan-300">
                    <Link to={`/transactions/${a.transaction_id}`} className="hover:underline">
                      {a.transaction_id}
                    </Link>
                  </td>
                  <td className="py-3 pr-4 font-mono">${a.amount.toLocaleString()}</td>
                  <td className="py-3 pr-4">
                    <RiskBadge tier={a.severity} score={a.risk_score} />
                  </td>
                  <td className="py-3 pr-4">
                    <StatusBadge status={a.status} />
                  </td>
                  <td className="py-3">
                    <Link
                      to={`/investigations?alertId=${a.id}`}
                      className="text-xs text-cyan-400 hover:underline"
                    >
                      Investigate
                    </Link>
                  </td>
                </tr>
              ))}
              {(!data?.recent_alerts || data.recent_alerts.length === 0) && (
                <tr>
                  <td colSpan={6} className="py-6 text-center text-slate-500">
                    No alerts recorded yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
