import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Play, PlusCircle, RefreshCw, Search } from "lucide-react";
import api from "../api/client";
import { RiskBadge } from "../components/RiskBadge";
import { useAuth } from "../context/AuthContext";

export default function LiveMonitorPage() {
  const { user } = useAuth();
  const canMutate = user?.role === "admin" || user?.role === "analyst";

  const [transactions, setTransactions] = useState([]);
  const [total, setTotal] = useState(0);
  const [riskFilter, setRiskFilter] = useState("");
  const [search, setSearch] = useState("");
  const [autoPoll, setAutoPoll] = useState(true);
  const [simulating, setSimulating] = useState(false);
  const [statusMsg, setStatusMsg] = useState("");

  // Single transaction manual ingest modal/drawer state
  const [showIngest, setShowIngest] = useState(false);
  const [form, setForm] = useState({
    account_id: "ACCT-1008",
    amount: 7450,
    channel: "api",
    transaction_type: "WIRE",
    merchant_category: "crypto_exchange",
    country: "NG",
    home_country: "US",
    device_id: "new_dev_404",
    account_balance_before: 7900,
    account_balance_after: 450,
  });

  const loadTransactions = async () => {
    try {
      const params = { limit: 40 };
      if (riskFilter) params.risk_tier = riskFilter;
      if (search.trim()) params.search = search.trim();
      const res = await api.get("/transactions", { params });
      setTransactions(res.data.items);
      setTotal(res.data.total);
    } catch (err) {
      console.error(err);
    }
  };

  useEffect(() => {
    loadTransactions();
  }, [riskFilter]);

  useEffect(() => {
    if (!autoPoll) return;
    const timer = setInterval(loadTransactions, 4000);
    return () => clearInterval(timer);
  }, [autoPoll, riskFilter, search]);

  const handleSimulateStream = async () => {
    setSimulating(true);
    setStatusMsg("");
    try {
      const res = await api.post("/transactions/stream-simulate", {
        count: 15,
        fraud_rate: 0.2,
        inject_invalid_count: 1,
      });
      setStatusMsg(
        `Streamed ${res.data.records_processed} valid transactions (${res.data.records_dlq} routed to DLQ).`
      );
      await loadTransactions();
    } catch (err) {
      setStatusMsg(err.response?.data?.detail || "Simulation failed.");
    } finally {
      setSimulating(false);
    }
  };

  const handleManualIngest = async (e) => {
    e.preventDefault();
    setStatusMsg("");
    try {
      const res = await api.post("/transactions/ingest", {
        ...form,
        amount: Number(form.amount),
        account_balance_before: Number(form.account_balance_before),
        account_balance_after: Number(form.account_balance_after),
      });
      setStatusMsg(
        `Ingested ${res.data.transaction_id} — Risk Score ${res.data.risk_score} (${res.data.risk_tier.toUpperCase()}).`
      );
      setShowIngest(false);
      await loadTransactions();
    } catch (err) {
      setStatusMsg(err.response?.data?.detail || "Ingestion failed.");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Live Transaction Monitoring</h1>
          <p className="text-sm text-slate-400">
            Showing {transactions.length} of {total} scored transactions in PostgreSQL.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <label className="inline-flex items-center gap-2 text-xs text-slate-300 bg-slate-900 border border-slate-800 px-3 py-2 rounded-lg cursor-pointer">
            <input
              type="checkbox"
              checked={autoPoll}
              onChange={(e) => setAutoPoll(e.target.checked)}
              className="accent-cyan-400"
            />
            Live Auto-Refresh
          </label>

          {canMutate && (
            <>
              <button
                onClick={handleSimulateStream}
                disabled={simulating}
                className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-semibold text-sm disabled:opacity-60"
              >
                <Play className="w-4 h-4" />
                {simulating ? "Streaming..." : "Stream 15 Synthetic Tx"}
              </button>
              <button
                onClick={() => setShowIngest((v) => !v)}
                className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-sm border border-slate-700"
              >
                <PlusCircle className="w-4 h-4" />
                Ingest Transaction
              </button>
            </>
          )}
        </div>
      </div>

      {statusMsg && (
        <div className="p-3 rounded-lg bg-cyan-500/10 border border-cyan-500/30 text-cyan-200 text-sm">
          {statusMsg}
        </div>
      )}

      {showIngest && canMutate && (
        <form onSubmit={handleManualIngest} className="card grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="md:col-span-3 flex items-center justify-between">
            <h3 className="text-sm font-semibold text-white">Submit Real-Time Transaction Event</h3>
            <button
              type="button"
              onClick={() => setShowIngest(false)}
              className="text-xs text-slate-400 hover:text-white"
            >
              Close
            </button>
          </div>
          {[
            ["account_id", "Account ID", "text"],
            ["amount", "Amount (USD)", "number"],
            ["merchant_category", "Merchant Category", "text"],
            ["country", "Tx Country", "text"],
            ["home_country", "Home Country", "text"],
            ["device_id", "Device ID", "text"],
          ].map(([key, label, type]) => (
            <div key={key}>
              <label className="block text-xs text-slate-400 mb-1">{label}</label>
              <input
                type={type}
                value={form[key]}
                onChange={(e) => setForm({ ...form, [key]: e.target.value })}
                className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-sm text-white"
              />
            </div>
          ))}
          <div className="md:col-span-3 flex justify-end">
            <button
              type="submit"
              className="px-4 py-2 rounded-lg bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-semibold text-sm"
            >
              Validate, Score &amp; Persist
            </button>
          </div>
        </form>
      )}

      {/* Filters */}
      <div className="card flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="w-4 h-4 text-slate-500 absolute left-3 top-2.5" />
          <input
            type="text"
            placeholder="Search by Transaction ID or Account ID..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && loadTransactions()}
            className="w-full pl-9 pr-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-sm text-white"
          />
        </div>
        <select
          value={riskFilter}
          onChange={(e) => setRiskFilter(e.target.value)}
          className="px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-sm text-slate-200"
        >
          <option value="">All Risk Tiers</option>
          <option value="high">High Risk (70–100)</option>
          <option value="medium">Medium Risk (40–69)</option>
          <option value="low">Low Risk (0–39)</option>
        </select>
        <button
          onClick={loadTransactions}
          className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-sm text-slate-200"
        >
          <RefreshCw className="w-4 h-4" />
          Filter
        </button>
      </div>

      {/* Table */}
      <div className="card overflow-x-auto">
        <table className="w-full text-sm text-left">
          <thead className="text-xs uppercase text-slate-400 border-b border-slate-800">
            <tr>
              <th className="py-2.5 pr-4">Transaction ID</th>
              <th className="py-2.5 pr-4">Account</th>
              <th className="py-2.5 pr-4">Amount</th>
              <th className="py-2.5 pr-4">Channel / Type</th>
              <th className="py-2.5 pr-4">Category</th>
              <th className="py-2.5 pr-4">Geo</th>
              <th className="py-2.5 pr-4">Risk Score</th>
              <th className="py-2.5">Timestamp</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70">
            {transactions.map((tx) => (
              <tr key={tx.id} className="hover:bg-slate-800/40">
                <td className="py-3 pr-4 font-mono text-xs text-cyan-300">
                  <Link to={`/transactions/${tx.transaction_id}`} className="hover:underline">
                    {tx.transaction_id}
                  </Link>
                </td>
                <td className="py-3 pr-4 font-mono text-xs text-slate-200">{tx.account_id}</td>
                <td className="py-3 pr-4 font-mono font-medium">
                  ${tx.amount.toLocaleString(undefined, { minimumFractionDigits: 2 })}
                </td>
                <td className="py-3 pr-4 text-xs text-slate-300">
                  {tx.channel.toUpperCase()} / {tx.transaction_type}
                </td>
                <td className="py-3 pr-4 text-xs text-slate-300">{tx.merchant_category}</td>
                <td className="py-3 pr-4 text-xs font-mono">
                  {tx.country !== tx.home_country ? (
                    <span className="text-amber-300">
                      {tx.home_country} → {tx.country}
                    </span>
                  ) : (
                    <span className="text-slate-400">{tx.country}</span>
                  )}
                </td>
                <td className="py-3 pr-4">
                  <RiskBadge tier={tx.risk_tier} score={tx.risk_score} />
                </td>
                <td className="py-3 text-xs text-slate-400 font-mono">
                  {new Date(tx.transaction_timestamp).toLocaleString()}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
