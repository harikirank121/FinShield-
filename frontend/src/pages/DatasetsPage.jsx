import React, { useEffect, useState } from "react";
import { Database, Upload } from "lucide-react";
import api from "../api/client";
import { StatusBadge } from "../components/RiskBadge";
import { useAuth } from "../context/AuthContext";

export default function DatasetsPage() {
  const { user } = useAuth();
  const canMutate = user?.role === "admin" || user?.role === "analyst";

  const [datasets, setDatasets] = useState([]);
  const [batchName, setBatchName] = useState("Synthetic Stress Test");
  const [count, setCount] = useState(120);
  const [fraudRate, setFraudRate] = useState(0.08);
  const [invalidCount, setInvalidCount] = useState(2);
  const [csvName, setCsvName] = useState("Public Benchmark Upload");
  const [csvFile, setCsvFile] = useState(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");

  const loadDatasets = async () => {
    const res = await api.get("/datasets");
    setDatasets(res.data);
  };

  useEffect(() => {
    loadDatasets();
  }, []);

  const handleGenerate = async (e) => {
    e.preventDefault();
    setBusy(true);
    setMessage("");
    try {
      const res = await api.post("/datasets/generate-synthetic", {
        name: batchName,
        count: Number(count),
        fraud_rate: Number(fraudRate),
        seed: Math.floor(Math.random() * 10000),
        inject_invalid_count: Number(invalidCount),
      });
      setMessage(
        `Generated & scored ${res.data.records_processed} rows (${res.data.records_dlq} DLQ, ${res.data.records_deduplicated} duplicates).`
      );
      await loadDatasets();
    } catch (err) {
      setMessage(err.response?.data?.detail || "Generation failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleCsvUpload = async (e) => {
    e.preventDefault();
    if (!csvFile) return;
    setBusy(true);
    setMessage("");
    try {
      const formData = new FormData();
      formData.append("name", csvName);
      formData.append("file", csvFile);
      const res = await api.post("/datasets/upload-csv", formData);
      setMessage(
        `Ingested ${res.data.records_processed} CSV rows (${res.data.records_dlq} invalid routed to DLQ).`
      );
      setCsvFile(null);
      await loadDatasets();
    } catch (err) {
      setMessage(err.response?.data?.detail || "CSV upload failed.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Dataset Management &amp; Ingestion</h1>
        <p className="text-sm text-slate-400">
          Generate synthetic fraud batches or ingest public CSV benchmarks (FinShield, PaySim, ULB Credit Card).
        </p>
      </div>

      {message && (
        <div className="p-3 rounded-lg bg-cyan-500/10 border border-cyan-500/30 text-cyan-200 text-sm">
          {message}
        </div>
      )}

      {canMutate && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <form onSubmit={handleGenerate} className="card space-y-4">
            <h2 className="text-sm font-semibold text-white flex items-center gap-2">
              <Database className="w-4 h-4 text-cyan-400" />
              Synthetic Transaction Batch Generator
            </h2>
            <div className="grid grid-cols-2 gap-3">
              <div className="col-span-2">
                <label className="block text-xs text-slate-400 mb-1">Batch Name</label>
                <input
                  type="text"
                  value={batchName}
                  onChange={(e) => setBatchName(e.target.value)}
                  className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-sm text-white"
                />
              </div>
              <div>
                <label className="block text-xs text-slate-400 mb-1">Transaction Count</label>
                <input
                  type="number"
                  min={20}
                  max={2000}
                  value={count}
                  onChange={(e) => setCount(e.target.value)}
                  className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-sm text-white"
                />
              </div>
              <div>
                <label className="block text-xs text-slate-400 mb-1">Fraud Rate (0.01–0.40)</label>
                <input
                  type="number"
                  step="0.01"
                  min={0.01}
                  max={0.4}
                  value={fraudRate}
                  onChange={(e) => setFraudRate(e.target.value)}
                  className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-sm text-white"
                />
              </div>
              <div>
                <label className="block text-xs text-slate-400 mb-1">Inject Malformed Rows (DLQ)</label>
                <input
                  type="number"
                  min={0}
                  max={20}
                  value={invalidCount}
                  onChange={(e) => setInvalidCount(e.target.value)}
                  className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-sm text-white"
                />
              </div>
            </div>
            <button
              type="submit"
              disabled={busy}
              className="px-4 py-2 rounded-lg bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-semibold text-sm disabled:opacity-60"
            >
              {busy ? "Processing..." : "Generate & Run ETL"}
            </button>
          </form>

          <form onSubmit={handleCsvUpload} className="card space-y-4">
            <h2 className="text-sm font-semibold text-white flex items-center gap-2">
              <Upload className="w-4 h-4 text-emerald-400" />
              Public CSV Dataset Upload
            </h2>
            <div>
              <label className="block text-xs text-slate-400 mb-1">Dataset Label</label>
              <input
                type="text"
                value={csvName}
                onChange={(e) => setCsvName(e.target.value)}
                className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-sm text-white"
              />
            </div>
            <div>
              <label className="block text-xs text-slate-400 mb-1">
                CSV File (Standard, PaySim, or ULB Credit Card schema)
              </label>
              <input
                type="file"
                accept=".csv"
                onChange={(e) => setCsvFile(e.target.files?.[0] || null)}
                className="w-full text-sm text-slate-300 file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:bg-slate-800 file:text-slate-200 hover:file:bg-slate-700"
              />
            </div>
            <button
              type="submit"
              disabled={busy || !csvFile}
              className="px-4 py-2 rounded-lg bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-semibold text-sm disabled:opacity-60"
            >
              {busy ? "Uploading..." : "Ingest Public CSV"}
            </button>
          </form>
        </div>
      )}

      <div className="card overflow-x-auto">
        <h2 className="text-sm font-semibold text-white mb-4">Ingested Dataset Lineage History</h2>
        <table className="w-full text-sm text-left">
          <thead className="text-xs uppercase text-slate-400 border-b border-slate-800">
            <tr>
              <th className="py-2.5 pr-4">Name</th>
              <th className="py-2.5 pr-4">Source</th>
              <th className="py-2.5 pr-4">Total</th>
              <th className="py-2.5 pr-4">Valid</th>
              <th className="py-2.5 pr-4">DLQ Invalid</th>
              <th className="py-2.5 pr-4">Deduped</th>
              <th className="py-2.5 pr-4">Status</th>
              <th className="py-2.5">Created</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70">
            {datasets.map((d) => (
              <tr key={d.id}>
                <td className="py-3 pr-4 font-medium text-white">{d.name}</td>
                <td className="py-3 pr-4 text-xs text-slate-300">{d.source_type}</td>
                <td className="py-3 pr-4 font-mono">{d.total_rows}</td>
                <td className="py-3 pr-4 font-mono text-emerald-300">{d.valid_rows}</td>
                <td className="py-3 pr-4 font-mono text-amber-300">{d.invalid_rows}</td>
                <td className="py-3 pr-4 font-mono text-slate-400">{d.duplicate_rows}</td>
                <td className="py-3 pr-4">
                  <StatusBadge status={d.status} />
                </td>
                <td className="py-3 text-xs text-slate-400 font-mono">
                  {new Date(d.created_at).toLocaleString()}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
