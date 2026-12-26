import React, { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, Cpu, ShieldAlert } from "lucide-react";
import api from "../api/client";
import { RiskBadge, StatusBadge } from "../components/RiskBadge";

export default function TransactionDetailPage() {
  const { transactionId } = useParams();
  const [tx, setTx] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    setLoading(true);
    api
      .get(`/transactions/${transactionId}`)
      .then((res) => setTx(res.data))
      .catch((err) => setError(err.response?.data?.detail || "Transaction not found."))
      .finally(() => setLoading(false));
  }, [transactionId]);

  if (loading) return <div className="text-slate-400 text-sm">Loading transaction details...</div>;
  if (error) return <div className="text-rose-400 text-sm">{error}</div>;
  if (!tx) return null;

  const pred = tx.prediction;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div>
          <Link to="/live" className="inline-flex items-center gap-1.5 text-xs text-cyan-400 hover:underline mb-2">
            <ArrowLeft className="w-3.5 h-3.5" />
            Back to Live Monitor
          </Link>
          <h1 className="text-2xl font-bold text-white font-mono">{tx.transaction_id}</h1>
          <p className="text-xs text-slate-400 mt-1">
            Ingested {new Date(tx.ingested_at).toLocaleString()} • Source: {tx.data_source}
          </p>
        </div>
        <div className="flex items-center gap-3">
          {pred && <RiskBadge tier={pred.risk_tier} score={pred.risk_score} />}
          {tx.alert_id && (
            <Link
              to={`/investigations?alertId=${tx.alert_id}`}
              className="px-3 py-1.5 rounded-lg bg-cyan-500 hover:bg-cyan-400 text-slate-950 text-xs font-semibold"
            >
              Open Alert ({tx.alert_code})
            </Link>
          )}
        </div>
      </div>

      {/* Explainability Summary */}
      {pred && (
        <div className="card border-cyan-500/30 bg-cyan-950/15">
          <div className="flex items-start gap-3">
            <ShieldAlert className="w-5 h-5 text-cyan-400 shrink-0 mt-0.5" />
            <div>
              <h2 className="text-sm font-semibold text-white">Explainable Risk Summary</h2>
              <p className="text-sm text-slate-300 mt-1">{pred.explanation_summary}</p>
              <div className="flex flex-wrap gap-6 mt-3 text-xs text-slate-400">
                <span>
                  Composite Score: <strong className="text-white font-mono">{pred.risk_score}</strong> / 100
                </span>
                <span>
                  ML Probability:{" "}
                  <strong className="text-cyan-300 font-mono">{(pred.ml_probability * 100).toFixed(1)}%</strong>
                </span>
                <span>
                  Rule Score: <strong className="text-amber-300 font-mono">{pred.rule_score}</strong> / 100
                </span>
              </div>
            </div>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Metadata */}
        <div className="card space-y-3">
          <h2 className="text-sm font-semibold text-white">Transaction Metadata &amp; Lineage</h2>
          <dl className="grid grid-cols-2 gap-y-2.5 text-sm">
            {[
              ["Account ID", tx.account_id],
              ["Amount", `$${tx.amount.toLocaleString()} ${tx.currency}`],
              ["Type / Channel", `${tx.transaction_type} (${tx.channel})`],
              ["Merchant Category", tx.merchant_category],
              ["Location vs Home", `${tx.country} (Home: ${tx.home_country})`],
              ["Device ID", tx.device_id || "—"],
              ["IP Address", tx.ip_address || "—"],
              [
                "Balance Before → After",
                tx.account_balance_before !== null
                  ? `$${tx.account_balance_before} → $${tx.account_balance_after}`
                  : "—",
              ],
              ["Imputed Fields", tx.imputed_fields?.length ? tx.imputed_fields.join(", ") : "None"],
              [
                "Ground Truth / Label",
                tx.is_known_fraud === null ? "Unconfirmed" : tx.is_known_fraud ? "Fraud" : "Legitimate",
              ],
            ].map(([k, v]) => (
              <React.Fragment key={k}>
                <dt className="text-slate-400">{k}</dt>
                <dd className="text-slate-100 font-mono text-xs break-all">{v}</dd>
              </React.Fragment>
            ))}
          </dl>
        </div>

        {/* Triggered Rules & Top Factors */}
        <div className="card space-y-4">
          <h2 className="text-sm font-semibold text-white flex items-center gap-2">
            <Cpu className="w-4 h-4 text-cyan-400" />
            Top ML Feature Attributions &amp; Triggered Rules
          </h2>

          <div className="space-y-2">
            {(pred?.top_risk_factors || []).map((f) => (
              <div key={f.feature} className="p-2.5 rounded-lg bg-slate-950 border border-slate-800">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-medium text-slate-200">{f.label}</span>
                  <span
                    className={`font-mono ${
                      f.direction === "increases_risk" ? "text-rose-400" : "text-emerald-400"
                    }`}
                  >
                    {f.direction === "increases_risk" ? "▲ Increases Risk" : "▼ Decreases Risk"} (
                    {f.contribution >= 0 ? "+" : ""}
                    {f.contribution})
                  </span>
                </div>
                <div className="text-[11px] text-slate-400 mt-1 font-mono">
                  Value: {f.value} | z-score: {f.z_score}
                </div>
              </div>
            ))}
          </div>

          <div>
            <h3 className="text-xs uppercase tracking-wider text-slate-400 mb-2">Triggered Rules</h3>
            {pred?.triggered_rules?.length ? (
              <div className="space-y-2">
                {pred.triggered_rules.map((r) => (
                  <div
                    key={r.rule_code}
                    className="p-2.5 rounded-lg bg-amber-500/10 border border-amber-500/30 text-xs"
                  >
                    <div className="flex items-center justify-between font-semibold text-amber-300">
                      <span>{r.name}</span>
                      <span>+{r.risk_weight} pts</span>
                    </div>
                    <div className="text-slate-300 mt-0.5">{r.description}</div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="text-xs text-slate-500">No threshold rules triggered for this transaction.</div>
            )}
          </div>
        </div>
      </div>

      {/* Engineered Features */}
      {tx.features && (
        <div className="card">
          <h2 className="text-sm font-semibold text-white mb-3">Engineered Behavioral Features</h2>
          <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-5 gap-3">
            {Object.entries(tx.features).map(([k, v]) => (
              <div key={k} className="p-2.5 rounded-lg bg-slate-950 border border-slate-800">
                <div className="text-[11px] text-slate-400 truncate">{k}</div>
                <div className="text-sm font-mono text-white mt-0.5">{v}</div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
