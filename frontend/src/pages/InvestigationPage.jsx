import React, { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { MessageSquarePlus } from "lucide-react";
import api from "../api/client";
import { RiskBadge, StatusBadge } from "../components/RiskBadge";
import { useAuth } from "../context/AuthContext";

export default function InvestigationPage() {
  const { user } = useAuth();
  const canMutate = user?.role === "admin" || user?.role === "analyst";
  const [searchParams, setSearchParams] = useSearchParams();

  const [alerts, setAlerts] = useState([]);
  const [selectedId, setSelectedId] = useState(searchParams.get("alertId") || "");
  const [detail, setDetail] = useState(null);
  const [noteText, setNoteText] = useState("");
  const [disposition, setDisposition] = useState("under_review");
  const [resolutionSummary, setResolutionSummary] = useState("");
  const [feedbackMsg, setFeedbackMsg] = useState("");

  useEffect(() => {
    api.get("/alerts", { params: { limit: 50 } }).then((res) => {
      setAlerts(res.data.items);
      if (!selectedId && res.data.items.length > 0) {
        setSelectedId(res.data.items[0].id);
      }
    });
  }, []);

  const loadDetail = async (id) => {
    if (!id) return;
    const res = await api.get(`/alerts/${id}`);
    setDetail(res.data);
    setDisposition(res.data.status);
    setResolutionSummary(res.data.resolution_summary || "");
  };

  useEffect(() => {
    if (selectedId) {
      setSearchParams({ alertId: selectedId });
      loadDetail(selectedId);
    }
  }, [selectedId]);

  const handleSaveDisposition = async (e) => {
    e.preventDefault();
    setFeedbackMsg("");
    const analyst_feedback =
      disposition === "confirmed_fraud" || disposition === "false_positive" ? disposition : undefined;
    await api.patch(`/alerts/${selectedId}`, {
      status: disposition,
      analyst_feedback,
      resolution_summary: resolutionSummary,
    });
    setFeedbackMsg("Disposition & feedback saved to database.");
    await loadDetail(selectedId);
  };

  const handleAddNote = async (e) => {
    e.preventDefault();
    if (!noteText.trim()) return;
    await api.post(`/alerts/${selectedId}/notes`, {
      note: noteText.trim(),
      action_taken: "analyst_review",
    });
    setNoteText("");
    await loadDetail(selectedId);
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Fraud Investigation Workbench</h1>
        <p className="text-sm text-slate-400">
          Review explainable signals, document investigation notes, and submit verified analyst disposition labels.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Alert Queue Selector */}
        <div className="card space-y-2 max-h-[650px] overflow-y-auto">
          <h2 className="text-xs uppercase tracking-wider text-slate-400 mb-2">Alert Queue</h2>
          {alerts.map((a) => (
            <button
              key={a.id}
              onClick={() => setSelectedId(a.id)}
              className={`w-full text-left p-3 rounded-lg border transition-colors ${
                selectedId === a.id
                  ? "bg-cyan-500/15 border-cyan-500/40"
                  : "bg-slate-950 border-slate-800 hover:border-slate-700"
              }`}
            >
              <div className="flex items-center justify-between">
                <span className="font-mono text-xs text-white">{a.alert_code}</span>
                <RiskBadge tier={a.severity} score={a.prediction?.risk_score} />
              </div>
              <div className="flex items-center justify-between mt-2 text-xs text-slate-400">
                <span>${a.transaction?.amount?.toLocaleString()}</span>
                <StatusBadge status={a.status} />
              </div>
            </button>
          ))}
        </div>

        {/* Selected Case Detail */}
        <div className="lg:col-span-2 space-y-6">
          {detail ? (
            <>
              <div className="card space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h2 className="text-lg font-bold text-white font-mono">{detail.alert_code}</h2>
                    <Link
                      to={`/transactions/${detail.transaction?.transaction_id}`}
                      className="text-xs text-cyan-400 hover:underline font-mono"
                    >
                      Inspect Transaction {detail.transaction?.transaction_id} →
                    </Link>
                  </div>
                  <div className="flex items-center gap-2">
                    <RiskBadge tier={detail.severity} score={detail.prediction?.risk_score} />
                    <StatusBadge status={detail.status} />
                  </div>
                </div>

                <p className="text-sm text-slate-300 bg-slate-950 p-3 rounded-lg border border-slate-800">
                  {detail.prediction?.explanation_summary}
                </p>

                {canMutate && (
                  <form onSubmit={handleSaveDisposition} className="space-y-3 pt-2 border-t border-slate-800">
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                      <div>
                        <label className="block text-xs text-slate-400 mb-1">Analyst Disposition</label>
                        <select
                          value={disposition}
                          onChange={(e) => setDisposition(e.target.value)}
                          className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-sm text-white"
                        >
                          <option value="open">Open</option>
                          <option value="under_review">Under Review</option>
                          <option value="escalated">Escalated</option>
                          <option value="confirmed_fraud">Confirmed Fraud (Ground Truth)</option>
                          <option value="false_positive">False Positive (Legitimate)</option>
                          <option value="dismissed">Dismissed</option>
                        </select>
                      </div>
                      <div>
                        <label className="block text-xs text-slate-400 mb-1">Resolution Summary</label>
                        <input
                          type="text"
                          value={resolutionSummary}
                          onChange={(e) => setResolutionSummary(e.target.value)}
                          placeholder="Brief case resolution rationale..."
                          className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-sm text-white"
                        />
                      </div>
                    </div>
                    <div className="flex items-center justify-between">
                      <span className="text-xs text-emerald-400">{feedbackMsg}</span>
                      <button
                        type="submit"
                        className="px-4 py-2 rounded-lg bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-semibold text-sm"
                      >
                        Update Case Disposition
                      </button>
                    </div>
                  </form>
                )}
              </div>

              {/* Notes */}
              <div className="card space-y-4">
                <h3 className="text-sm font-semibold text-white">Investigation Timeline &amp; Notes</h3>
                {canMutate && (
                  <form onSubmit={handleAddNote} className="flex gap-2">
                    <input
                      type="text"
                      value={noteText}
                      onChange={(e) => setNoteText(e.target.value)}
                      placeholder="Add analyst observation or verification note..."
                      className="flex-1 px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-sm text-white"
                    />
                    <button
                      type="submit"
                      className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-sm text-white border border-slate-700"
                    >
                      <MessageSquarePlus className="w-4 h-4" />
                      Add Note
                    </button>
                  </form>
                )}

                <div className="space-y-2.5">
                  {(detail.notes || []).map((n) => (
                    <div key={n.id} className="p-3 rounded-lg bg-slate-950 border border-slate-800 text-sm">
                      <div className="flex items-center justify-between text-xs text-slate-400 mb-1">
                        <span className="font-semibold text-cyan-300">{n.author_name}</span>
                        <span>{new Date(n.created_at).toLocaleString()}</span>
                      </div>
                      <p className="text-slate-200">{n.note}</p>
                    </div>
                  ))}
                  {(!detail.notes || detail.notes.length === 0) && (
                    <div className="text-xs text-slate-500">No investigation notes recorded yet.</div>
                  )}
                </div>
              </div>
            </>
          ) : (
            <div className="card text-sm text-slate-400">Select an alert from the queue to inspect.</div>
          )}
        </div>
      </div>
    </div>
  );
}
