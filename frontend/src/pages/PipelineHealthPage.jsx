import React, { useEffect, useState } from "react";
import { RefreshCw, RotateCcw } from "lucide-react";
import api from "../api/client";
import { StatusBadge } from "../components/RiskBadge";
import { useAuth } from "../context/AuthContext";

export default function PipelineHealthPage() {
  const { user } = useAuth();
  const canRetry = user?.role === "admin" || user?.role === "analyst";

  const [health, setHealth] = useState(null);
  const [dlq, setDlq] = useState([]);
  const [msg, setMsg] = useState("");

  const loadAll = async () => {
    const [hRes, dRes] = await Promise.all([api.get("/pipeline/health"), api.get("/pipeline/dlq")]);
    setHealth(hRes.data);
    setDlq(dRes.data);
  };

  useEffect(() => {
    loadAll();
  }, []);

  const handleRetry = async (item) => {
    setMsg("");
    // If invalid sample payload, allow user to replay as-is or demonstrate patch if needed
    const res = await api.post(`/pipeline/dlq/${item.id}/retry`, {});
    setMsg(`DLQ replay status: ${res.data.dlq_status} (${res.data.result?.status})`);
    await loadAll();
  };

  if (!health) return <div className="text-sm text-slate-400">Loading pipeline telemetry...</div>;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white">Pipeline Health &amp; Dead-Letter Queue</h1>
          <p className="text-sm text-slate-400">
            Live telemetry for PostgreSQL, Kafka streaming topics, ETL runs, and DLQ recovery.
          </p>
        </div>
        <button
          onClick={loadAll}
          className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-sm text-slate-200 border border-slate-700"
        >
          <RefreshCw className="w-4 h-4" />
          Refresh
        </button>
      </div>

      {msg && (
        <div className="p-3 rounded-lg bg-cyan-500/10 border border-cyan-500/30 text-cyan-200 text-sm">
          {msg}
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="card">
          <div className="text-xs uppercase text-slate-400">PostgreSQL Storage</div>
          <div className="mt-2 text-lg font-bold text-emerald-400">
            {health.database_connected ? "Connected & Healthy" : "Disconnected"}
          </div>
        </div>
        <div className="card">
          <div className="text-xs uppercase text-slate-400">Apache Kafka Broker</div>
          <div className="mt-2 text-lg font-bold text-cyan-300">
            {health.kafka_enabled ? "Streaming Active" : "Local / Direct ETL Mode"}
          </div>
          <div className="text-xs text-slate-400 font-mono mt-1">{health.kafka_bootstrap_servers}</div>
        </div>
        <div className="card">
          <div className="text-xs uppercase text-slate-400">DLQ Queue Summary</div>
          <div className="mt-2 flex gap-4 text-sm font-mono">
            <span className="text-amber-300">Pending: {health.dlq_summary.pending_retry}</span>
            <span className="text-emerald-300">Reprocessed: {health.dlq_summary.reprocessed}</span>
            <span className="text-rose-300">Failed: {health.dlq_summary.dead_letter}</span>
          </div>
        </div>
      </div>

      <div className="card overflow-x-auto">
        <h2 className="text-sm font-semibold text-white mb-4">Recent Pipeline Executions</h2>
        <table className="w-full text-sm text-left">
          <thead className="text-xs uppercase text-slate-400 border-b border-slate-800">
            <tr>
              <th className="py-2 pr-4">Pipeline</th>
              <th className="py-2 pr-4">Type</th>
              <th className="py-2 pr-4">Read</th>
              <th className="py-2 pr-4">Processed</th>
              <th className="py-2 pr-4">Deduped</th>
              <th className="py-2 pr-4">DLQ</th>
              <th className="py-2 pr-4">Avg Latency</th>
              <th className="py-2">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70">
            {health.recent_runs.map((r) => (
              <tr key={r.id}>
                <td className="py-2.5 pr-4 font-mono text-xs text-white">{r.pipeline_name}</td>
                <td className="py-2.5 pr-4 text-xs text-slate-300">{r.pipeline_type}</td>
                <td className="py-2.5 pr-4 font-mono">{r.records_read}</td>
                <td className="py-2.5 pr-4 font-mono text-emerald-300">{r.records_processed}</td>
                <td className="py-2.5 pr-4 font-mono text-slate-400">{r.records_deduplicated}</td>
                <td className="py-2.5 pr-4 font-mono text-amber-300">{r.records_dlq}</td>
                <td className="py-2.5 pr-4 font-mono text-xs">{r.latency_ms_avg} ms</td>
                <td className="py-2.5">
                  <StatusBadge status={r.status} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="card overflow-x-auto">
        <h2 className="text-sm font-semibold text-white mb-4">Dead-Letter Queue Inspector</h2>
        <table className="w-full text-sm text-left">
          <thead className="text-xs uppercase text-slate-400 border-b border-slate-800">
            <tr>
              <th className="py-2 pr-4">Topic</th>
              <th className="py-2 pr-4">Error Type</th>
              <th className="py-2 pr-4">Error Details</th>
              <th className="py-2 pr-4">Retries</th>
              <th className="py-2 pr-4">Status</th>
              <th className="py-2">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70">
            {dlq.map((item) => (
              <tr key={item.id}>
                <td className="py-2.5 pr-4 font-mono text-xs text-slate-300">{item.source_topic}</td>
                <td className="py-2.5 pr-4 font-mono text-xs text-rose-300">{item.error_type}</td>
                <td className="py-2.5 pr-4 text-xs text-slate-400 max-w-md truncate">{item.error_message}</td>
                <td className="py-2.5 pr-4 font-mono">{item.retry_count}</td>
                <td className="py-2.5 pr-4">
                  <StatusBadge status={item.status} />
                </td>
                <td className="py-2.5">
                  {canRetry && item.status !== "reprocessed" && (
                    <button
                      onClick={() => handleRetry(item)}
                      className="inline-flex items-center gap-1 text-xs px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-200"
                    >
                      <RotateCcw className="w-3 h-3" />
                      Retry
                    </button>
                  )}
                </td>
              </tr>
            ))}
            {dlq.length === 0 && (
              <tr>
                <td colSpan={6} className="py-6 text-center text-slate-500">
                  Dead-letter queue is clean.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
