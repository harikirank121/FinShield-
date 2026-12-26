import React, { useEffect, useState } from "react";
import { Download } from "lucide-react";
import api from "../api/client";
import { RiskBadge, StatusBadge } from "../components/RiskBadge";

export default function ReportsPage() {
  const [riskTier, setRiskTier] = useState("");
  const [summary, setSummary] = useState(null);

  const loadSummary = async () => {
    const params = riskTier ? { risk_tier: riskTier } : {};
    const res = await api.get("/reports/summary", { params });
    setSummary(res.data);
  };

  useEffect(() => {
    loadSummary();
  }, [riskTier]);

  const handleDownload = async (format) => {
    const params = { format };
    if (riskTier) params.risk_tier = riskTier;
    const res = await api.get("/reports/export", { params, responseType: "blob" });
    const url = window.URL.createObjectURL(new Blob([res.data]));
    const link = document.createElement("a");
    link.href = url;
    link.setAttribute("download", `finshield_risk_report.${format}`);
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Compliance &amp; Risk Report Generation</h1>
          <p className="text-sm text-slate-400">
            Export live risk scores, alert dispositions, and audit-ready transaction ledgers in CSV or JSON.
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          <select
            value={riskTier}
            onChange={(e) => setRiskTier(e.target.value)}
            className="px-3 py-2 bg-slate-900 border border-slate-800 rounded-lg text-sm text-white"
          >
            <option value="">All Risk Tiers</option>
            <option value="high">High Risk Only</option>
            <option value="medium">Medium Risk Only</option>
            <option value="low">Low Risk Only</option>
          </select>
          <button
            onClick={() => handleDownload("csv")}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-semibold text-sm"
          >
            <Download className="w-4 h-4" />
            Export CSV
          </button>
          <button
            onClick={() => handleDownload("json")}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-sm border border-slate-700"
          >
            <Download className="w-4 h-4" />
            Export JSON
          </button>
        </div>
      </div>

      {summary && (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div className="card">
              <div className="text-xs uppercase text-slate-400">Filtered Transactions</div>
              <div className="text-2xl font-bold font-mono text-white mt-1">{summary.record_count}</div>
            </div>
            <div className="card">
              <div className="text-xs uppercase text-slate-400">Total Exposure Volume</div>
              <div className="text-2xl font-bold font-mono text-white mt-1">
                ${summary.total_amount_usd.toLocaleString()}
              </div>
            </div>
            <div className="card">
              <div className="text-xs uppercase text-slate-400">Average Risk Score</div>
              <div className="text-2xl font-bold font-mono text-cyan-300 mt-1">
                {summary.average_risk_score}
              </div>
            </div>
          </div>

          <div className="card overflow-x-auto">
            <h2 className="text-sm font-semibold text-white mb-4">Report Preview (Top 25 Rows)</h2>
            <table className="w-full text-sm text-left">
              <thead className="text-xs uppercase text-slate-400 border-b border-slate-800">
                <tr>
                  <th className="py-2 pr-4">Transaction ID</th>
                  <th className="py-2 pr-4">Account</th>
                  <th className="py-2 pr-4">Amount</th>
                  <th className="py-2 pr-4">Category</th>
                  <th className="py-2 pr-4">Risk</th>
                  <th className="py-2 pr-4">Alert Status</th>
                  <th className="py-2">Timestamp</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {summary.preview_rows.map((row) => (
                  <tr key={row.transaction_id}>
                    <td className="py-2.5 pr-4 font-mono text-xs text-cyan-300">{row.transaction_id}</td>
                    <td className="py-2.5 pr-4 font-mono text-xs">{row.account_id}</td>
                    <td className="py-2.5 pr-4 font-mono">${row.amount.toLocaleString()}</td>
                    <td className="py-2.5 pr-4 text-xs text-slate-300">{row.merchant_category}</td>
                    <td className="py-2.5 pr-4">
                      <RiskBadge tier={row.risk_tier} score={row.risk_score} />
                    </td>
                    <td className="py-2.5 pr-4">
                      {row.alert_status ? <StatusBadge status={row.alert_status} /> : "—"}
                    </td>
                    <td className="py-2.5 text-xs text-slate-400 font-mono">
                      {new Date(row.timestamp).toLocaleString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
