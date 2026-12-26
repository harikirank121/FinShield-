import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { RefreshCw } from "lucide-react";
import api from "../api/client";
import { RiskBadge, StatusBadge } from "../components/RiskBadge";
import { useAuth } from "../context/AuthContext";

export default function AlertsPage() {
  const { user } = useAuth();
  const canMutate = user?.role === "admin" || user?.role === "analyst";

  const [alerts, setAlerts] = useState([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [severityFilter, setSeverityFilter] = useState("");
  const [loading, setLoading] = useState(true);

  const loadAlerts = async () => {
    setLoading(true);
    try {
      const params = {};
      if (statusFilter) params.status = statusFilter;
      if (severityFilter) params.severity = severityFilter;
      const res = await api.get("/alerts", { params });
      setAlerts(res.data.items);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAlerts();
  }, [statusFilter, severityFilter]);

  const quickUpdateStatus = async (alertId, newStatus) => {
    const feedback =
      newStatus === "confirmed_fraud" || newStatus === "false_positive" ? newStatus : undefined;
    await api.patch(`/alerts/${alertId}`, {
      status: newStatus,
      analyst_feedback: feedback,
    });
    await loadAlerts();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Fraud Alert Management</h1>
          <p className="text-sm text-slate-400">
            Triage Medium and High risk alerts. Automated alerts are advisory until reviewed by an analyst.
          </p>
        </div>
        <button
          onClick={loadAlerts}
          className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-sm text-slate-200 border border-slate-700"
        >
          <RefreshCw className="w-4 h-4" />
          Refresh
        </button>
      </div>

      <div className="card flex flex-wrap gap-3">
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-sm text-slate-200"
        >
          <option value="">All Statuses</option>
          <option value="open">Open</option>
          <option value="under_review">Under Review</option>
          <option value="escalated">Escalated</option>
          <option value="confirmed_fraud">Confirmed Fraud</option>
          <option value="false_positive">False Positive</option>
          <option value="dismissed">Dismissed</option>
        </select>

        <select
          value={severityFilter}
          onChange={(e) => setSeverityFilter(e.target.value)}
          className="px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-sm text-slate-200"
        >
          <option value="">All Severities</option>
          <option value="high">High</option>
          <option value="medium">Medium</option>
        </select>
      </div>

      <div className="card overflow-x-auto">
        {loading ? (
          <div className="text-sm text-slate-400 py-4">Loading alerts...</div>
        ) : (
          <table className="w-full text-sm text-left">
            <thead className="text-xs uppercase text-slate-400 border-b border-slate-800">
              <tr>
                <th className="py-2.5 pr-4">Alert</th>
                <th className="py-2.5 pr-4">Transaction</th>
                <th className="py-2.5 pr-4">Amount</th>
                <th className="py-2.5 pr-4">Risk</th>
                <th className="py-2.5 pr-4">Status</th>
                <th className="py-2.5 pr-4">Explanation</th>
                <th className="py-2.5">Triage Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {alerts.map((a) => (
                <tr key={a.id} className="hover:bg-slate-800/40">
                  <td className="py-3 pr-4 font-mono text-xs text-white">{a.alert_code}</td>
                  <td className="py-3 pr-4 font-mono text-xs text-cyan-300">
                    <Link to={`/transactions/${a.transaction?.transaction_id}`} className="hover:underline">
                      {a.transaction?.transaction_id}
                    </Link>
                  </td>
                  <td className="py-3 pr-4 font-mono">
                    ${a.transaction?.amount?.toLocaleString()}
                  </td>
                  <td className="py-3 pr-4">
                    <RiskBadge tier={a.severity} score={a.prediction?.risk_score} />
                  </td>
                  <td className="py-3 pr-4">
                    <StatusBadge status={a.status} />
                  </td>
                  <td className="py-3 pr-4 text-xs text-slate-400 max-w-xs truncate">
                    {a.prediction?.explanation_summary}
                  </td>
                  <td className="py-3">
                    <div className="flex items-center gap-2">
                      <Link
                        to={`/investigations?alertId=${a.id}`}
                        className="px-2 py-1 rounded bg-cyan-500/15 text-cyan-300 text-xs hover:bg-cyan-500/25"
                      >
                        Investigate
                      </Link>
                      {canMutate && a.status === "open" && (
                        <>
                          <button
                            onClick={() => quickUpdateStatus(a.id, "under_review")}
                            className="px-2 py-1 rounded bg-amber-500/15 text-amber-300 text-xs hover:bg-amber-500/25"
                          >
                            Review
                          </button>
                          <button
                            onClick={() => quickUpdateStatus(a.id, "false_positive")}
                            className="px-2 py-1 rounded bg-emerald-500/15 text-emerald-300 text-xs hover:bg-emerald-500/25"
                          >
                            Clear
                          </button>
                        </>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
              {alerts.length === 0 && (
                <tr>
                  <td colSpan={7} className="py-8 text-center text-slate-500">
                    No alerts match the selected filters.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
