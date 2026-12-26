import React, { useEffect, useState } from "react";
import { CheckCircle2, Cpu, Play } from "lucide-react";
import api from "../api/client";
import { useAuth } from "../context/AuthContext";

export default function ModelPerformancePage() {
  const { user } = useAuth();
  const canTrain = user?.role === "admin" || user?.role === "analyst";
  const isAdmin = user?.role === "admin";

  const [models, setModels] = useState([]);
  const [algorithm, setAlgorithm] = useState("random_forest");
  const [useSmote, setUseSmote] = useState(true);
  const [training, setTraining] = useState(false);
  const [msg, setMsg] = useState("");

  const loadModels = async () => {
    const res = await api.get("/models");
    setModels(res.data);
  };

  useEffect(() => {
    loadModels();
  }, []);

  const handleTrain = async () => {
    setTraining(true);
    setMsg("");
    try {
      const res = await api.post("/models/train", {
        algorithm,
        use_smote: useSmote,
        test_size: 0.25,
        activate: true,
      });
      setMsg(`Trained & activated ${res.data.version_tag} (PR-AUC: ${res.data.pr_auc}, ROC-AUC: ${res.data.roc_auc}).`);
      await loadModels();
    } catch (err) {
      setMsg(err.response?.data?.detail || "Training failed.");
    } finally {
      setTraining(false);
    }
  };

  const handleActivate = async (id) => {
    await api.post(`/models/${id}/activate`);
    await loadModels();
  };

  const activeModel = models.find((m) => m.is_active) || models[0];
  const cm = activeModel?.confusion_matrix || {};

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Model Performance &amp; Versioning</h1>
          <p className="text-sm text-slate-400">
            Leakage-free temporal holdout evaluation with PR-AUC, ROC-AUC, F1, and SMOTE imbalance handling.
          </p>
        </div>

        {canTrain && (
          <div className="flex flex-wrap items-center gap-2.5">
            <select
              value={algorithm}
              onChange={(e) => setAlgorithm(e.target.value)}
              className="px-3 py-2 bg-slate-900 border border-slate-800 rounded-lg text-sm text-white"
            >
              <option value="random_forest">Random Forest</option>
              <option value="gradient_boosting">Gradient Boosting</option>
              <option value="logistic_regression">Logistic Regression</option>
            </select>
            <label className="inline-flex items-center gap-1.5 text-xs text-slate-300 bg-slate-900 border border-slate-800 px-3 py-2 rounded-lg">
              <input
                type="checkbox"
                checked={useSmote}
                onChange={(e) => setUseSmote(e.target.checked)}
                className="accent-cyan-400"
              />
              Train-Only SMOTE
            </label>
            <button
              onClick={handleTrain}
              disabled={training}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-semibold text-sm disabled:opacity-60"
            >
              <Play className="w-4 h-4" />
              {training ? "Training..." : "Train New Version"}
            </button>
          </div>
        )}
      </div>

      {msg && (
        <div className="p-3 rounded-lg bg-cyan-500/10 border border-cyan-500/30 text-cyan-200 text-sm">
          {msg}
        </div>
      )}

      {activeModel && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="card lg:col-span-2 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-white flex items-center gap-2">
                <Cpu className="w-4 h-4 text-cyan-400" />
                Active Production Model: <span className="font-mono text-cyan-300">{activeModel.version_tag}</span>
              </h2>
              <span className="text-xs px-2.5 py-0.5 rounded-full bg-emerald-500/15 text-emerald-300 border border-emerald-500/40">
                {activeModel.algorithm}
              </span>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
              {[
                ["PR-AUC", activeModel.pr_auc],
                ["ROC-AUC", activeModel.roc_auc],
                ["F1 Score", activeModel.f1_score],
                ["Precision", activeModel.precision_score],
                ["Recall", activeModel.recall_score],
              ].map(([label, val]) => (
                <div key={label} className="p-3 rounded-lg bg-slate-950 border border-slate-800">
                  <div className="text-[11px] text-slate-400">{label}</div>
                  <div className="text-lg font-bold font-mono text-white mt-1">{val}</div>
                </div>
              ))}
            </div>

            <div className="text-xs text-slate-400 flex flex-wrap gap-6">
              <span>Train Samples: <strong className="text-slate-200 font-mono">{activeModel.train_samples}</strong></span>
              <span>Test Samples (Untouched): <strong className="text-slate-200 font-mono">{activeModel.test_samples}</strong></span>
              <span>Test Fraud Rate: <strong className="text-amber-300 font-mono">{(activeModel.fraud_rate_test * 100).toFixed(2)}%</strong></span>
            </div>
          </div>

          <div className="card">
            <h2 className="text-sm font-semibold text-white mb-4">Holdout Confusion Matrix</h2>
            <div className="grid grid-cols-2 gap-3 text-center">
              <div className="p-3 rounded-lg bg-emerald-500/10 border border-emerald-500/30">
                <div className="text-[11px] text-slate-400">True Negative (TN)</div>
                <div className="text-xl font-bold font-mono text-emerald-300 mt-1">{cm.tn ?? 0}</div>
              </div>
              <div className="p-3 rounded-lg bg-amber-500/10 border border-amber-500/30">
                <div className="text-[11px] text-slate-400">False Positive (FP)</div>
                <div className="text-xl font-bold font-mono text-amber-300 mt-1">{cm.fp ?? 0}</div>
              </div>
              <div className="p-3 rounded-lg bg-rose-500/10 border border-rose-500/30">
                <div className="text-[11px] text-slate-400">False Negative (FN)</div>
                <div className="text-xl font-bold font-mono text-rose-300 mt-1">{cm.fn ?? 0}</div>
              </div>
              <div className="p-3 rounded-lg bg-cyan-500/10 border border-cyan-500/30">
                <div className="text-[11px] text-slate-400">True Positive (TP)</div>
                <div className="text-xl font-bold font-mono text-cyan-300 mt-1">{cm.tp ?? 0}</div>
              </div>
            </div>
          </div>
        </div>
      )}

      <div className="card overflow-x-auto">
        <h2 className="text-sm font-semibold text-white mb-4">Model Version Registry</h2>
        <table className="w-full text-sm text-left">
          <thead className="text-xs uppercase text-slate-400 border-b border-slate-800">
            <tr>
              <th className="py-2.5 pr-4">Version</th>
              <th className="py-2.5 pr-4">Algorithm</th>
              <th className="py-2.5 pr-4">PR-AUC</th>
              <th className="py-2.5 pr-4">ROC-AUC</th>
              <th className="py-2.5 pr-4">F1</th>
              <th className="py-2.5 pr-4">Trained</th>
              <th className="py-2.5">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70">
            {models.map((m) => (
              <tr key={m.id}>
                <td className="py-3 pr-4 font-mono text-xs text-white">{m.version_tag}</td>
                <td className="py-3 pr-4 text-xs text-slate-300">{m.algorithm}</td>
                <td className="py-3 pr-4 font-mono text-cyan-300">{m.pr_auc}</td>
                <td className="py-3 pr-4 font-mono">{m.roc_auc}</td>
                <td className="py-3 pr-4 font-mono">{m.f1_score}</td>
                <td className="py-3 pr-4 text-xs text-slate-400 font-mono">
                  {new Date(m.trained_at).toLocaleString()}
                </td>
                <td className="py-3">
                  {m.is_active ? (
                    <span className="inline-flex items-center gap-1 text-xs text-emerald-300 font-semibold">
                      <CheckCircle2 className="w-3.5 h-3.5" /> Active
                    </span>
                  ) : isAdmin ? (
                    <button
                      onClick={() => handleActivate(m.id)}
                      className="text-xs px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-200"
                    >
                      Activate
                    </button>
                  ) : (
                    <span className="text-xs text-slate-500">Archived</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
