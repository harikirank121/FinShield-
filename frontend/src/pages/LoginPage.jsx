import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Lock, Mail, ShieldAlert } from "lucide-react";
import { useAuth } from "../context/AuthContext";

export default function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("analyst@finshield.io");
  const [password, setPassword] = useState("ChangeMeAnalyst123!");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await login(email, password);
      navigate("/");
    } catch (err) {
      setError(err.response?.data?.detail || "Authentication failed. Check credentials.");
    } finally {
      setSubmitting(false);
    }
  };

  const quickFill = (roleEmail, rolePwd) => {
    setEmail(roleEmail);
    setPassword(rolePwd);
  };

  return (
    <div className="min-h-screen bg-slate-950 flex items-center justify-center p-4">
      <div className="w-full max-w-md card bg-slate-900 border-slate-800 p-8">
        <div className="flex items-center gap-3 mb-6">
          <div className="p-2.5 rounded-xl bg-cyan-500/15 border border-cyan-500/30">
            <ShieldAlert className="w-7 h-7 text-cyan-400" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-white">FinShield</h1>
            <p className="text-xs text-slate-400">Real-Time Financial Fraud &amp; Risk Intelligence</p>
          </div>
        </div>

        {error && (
          <div className="mb-4 p-3 rounded-lg bg-rose-500/15 border border-rose-500/40 text-rose-300 text-sm">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">Email Address</label>
            <div className="relative">
              <Mail className="w-4 h-4 text-slate-500 absolute left-3 top-3" />
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full pl-9 pr-3 py-2.5 bg-slate-950 border border-slate-800 rounded-lg text-sm text-white focus:outline-none focus:border-cyan-500"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">Password</label>
            <div className="relative">
              <Lock className="w-4 h-4 text-slate-500 absolute left-3 top-3" />
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full pl-9 pr-3 py-2.5 bg-slate-950 border border-slate-800 rounded-lg text-sm text-white focus:outline-none focus:border-cyan-500"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full py-2.5 rounded-lg bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-semibold text-sm transition-colors disabled:opacity-60"
          >
            {submitting ? "Signing in..." : "Sign In to Workspace"}
          </button>
        </form>

        <div className="mt-6 pt-5 border-t border-slate-800">
          <div className="text-[11px] uppercase tracking-wider text-slate-500 mb-2">
            Local Demo Roles
          </div>
          <div className="grid grid-cols-3 gap-2">
            <button
              type="button"
              onClick={() => quickFill("admin@finshield.io", "ChangeMeAdmin123!")}
              className="text-xs py-1.5 px-2 rounded bg-slate-800 hover:bg-slate-700 text-slate-200"
            >
              Admin
            </button>
            <button
              type="button"
              onClick={() => quickFill("analyst@finshield.io", "ChangeMeAnalyst123!")}
              className="text-xs py-1.5 px-2 rounded bg-slate-800 hover:bg-slate-700 text-slate-200"
            >
              Analyst
            </button>
            <button
              type="button"
              onClick={() => quickFill("viewer@finshield.io", "ChangeMeViewer123!")}
              className="text-xs py-1.5 px-2 rounded bg-slate-800 hover:bg-slate-700 text-slate-200"
            >
              Viewer
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
