import React, { useEffect, useState } from "react";
import { Plus, Shield, Trash2 } from "lucide-react";
import api from "../api/client";
import { useAuth } from "../context/AuthContext";

export default function SettingsPage() {
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";

  const [rules, setRules] = useState([]);
  const [users, setUsers] = useState([]);
  const [newRule, setNewRule] = useState({
    rule_code: "",
    name: "",
    description: "",
    condition_field: "amount",
    operator: "gt",
    threshold_value: "7500",
    risk_weight: 20,
    severity: "medium",
  });
  const [msg, setMsg] = useState("");

  const loadSettings = async () => {
    const rRes = await api.get("/rules");
    setRules(rRes.data);
    if (user?.role === "admin" || user?.role === "analyst") {
      const uRes = await api.get("/users");
      setUsers(uRes.data);
    }
  };

  useEffect(() => {
    loadSettings();
  }, []);

  const toggleRule = async (rule) => {
    await api.patch(`/rules/${rule.id}`, { is_active: !rule.is_active });
    await loadSettings();
  };

  const deleteRule = async (id) => {
    await api.delete(`/rules/${id}`);
    await loadSettings();
  };

  const handleCreateRule = async (e) => {
    e.preventDefault();
    setMsg("");
    try {
      await api.post("/rules", { ...newRule, risk_weight: Number(newRule.risk_weight) });
      setNewRule({
        rule_code: "",
        name: "",
        description: "",
        condition_field: "amount",
        operator: "gt",
        threshold_value: "7500",
        risk_weight: 20,
        severity: "medium",
      });
      setMsg("Created new fraud detection rule.");
      await loadSettings();
    } catch (err) {
      setMsg(err.response?.data?.detail || "Failed to create rule.");
    }
  };

  const changeUserRole = async (userId, role) => {
    await api.patch(`/users/${userId}/role`, { role });
    await loadSettings();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">System Settings &amp; Rule Engine</h1>
        <p className="text-sm text-slate-400">
          Manage configurable threshold rules and Role-Based Access Control (RBAC).
        </p>
      </div>

      {msg && (
        <div className="p-3 rounded-lg bg-cyan-500/10 border border-cyan-500/30 text-cyan-200 text-sm">
          {msg}
        </div>
      )}

      {/* Configurable Rules */}
      <div className="card space-y-4">
        <h2 className="text-sm font-semibold text-white flex items-center gap-2">
          <Shield className="w-4 h-4 text-cyan-400" />
          Active Fraud Detection Rules
        </h2>
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="text-xs uppercase text-slate-400 border-b border-slate-800">
              <tr>
                <th className="py-2 pr-4">Code</th>
                <th className="py-2 pr-4">Rule Name</th>
                <th className="py-2 pr-4">Condition</th>
                <th className="py-2 pr-4">Weight</th>
                <th className="py-2 pr-4">State</th>
                {isAdmin && <th className="py-2">Actions</th>}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {rules.map((r) => (
                <tr key={r.id}>
                  <td className="py-2.5 pr-4 font-mono text-xs text-cyan-300">{r.rule_code}</td>
                  <td className="py-2.5 pr-4">
                    <div className="font-medium text-white">{r.name}</div>
                    <div className="text-xs text-slate-400">{r.description}</div>
                  </td>
                  <td className="py-2.5 pr-4 font-mono text-xs">
                    {r.condition_field} {r.operator} {r.threshold_value}
                  </td>
                  <td className="py-2.5 pr-4 font-mono">+{r.risk_weight}</td>
                  <td className="py-2.5 pr-4">
                    <span
                      className={`text-xs px-2 py-0.5 rounded ${
                        r.is_active ? "bg-emerald-500/15 text-emerald-300" : "bg-slate-800 text-slate-400"
                      }`}
                    >
                      {r.is_active ? "Enabled" : "Disabled"}
                    </span>
                  </td>
                  {isAdmin && (
                    <td className="py-2.5">
                      <div className="flex items-center gap-2">
                        <button
                          onClick={() => toggleRule(r)}
                          className="text-xs px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-200"
                        >
                          {r.is_active ? "Disable" : "Enable"}
                        </button>
                        <button
                          onClick={() => deleteRule(r.id)}
                          className="p-1.5 rounded bg-rose-500/10 text-rose-400 hover:bg-rose-500/20"
                          title="Delete Rule"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {isAdmin && (
        <form onSubmit={handleCreateRule} className="card grid grid-cols-1 md:grid-cols-3 gap-3">
          <h3 className="md:col-span-3 text-sm font-semibold text-white flex items-center gap-2">
            <Plus className="w-4 h-4 text-emerald-400" />
            Add Custom Rule
          </h3>
          <input
            required
            placeholder="RULE_CODE"
            value={newRule.rule_code}
            onChange={(e) => setNewRule({ ...newRule, rule_code: e.target.value.toUpperCase() })}
            className="px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-sm text-white"
          />
          <input
            required
            placeholder="Rule Name"
            value={newRule.name}
            onChange={(e) => setNewRule({ ...newRule, name: e.target.value })}
            className="px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-sm text-white"
          />
          <input
            required
            placeholder="Description"
            value={newRule.description}
            onChange={(e) => setNewRule({ ...newRule, description: e.target.value })}
            className="px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-sm text-white"
          />
          <select
            value={newRule.condition_field}
            onChange={(e) => setNewRule({ ...newRule, condition_field: e.target.value })}
            className="px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-sm text-white"
          >
            <option value="amount">amount</option>
            <option value="amount_to_avg_ratio">amount_to_avg_ratio</option>
            <option value="tx_count_1h">tx_count_1h</option>
            <option value="balance_drain_ratio">balance_drain_ratio</option>
            <option value="country_mismatch">country_mismatch</option>
            <option value="new_device_flag">new_device_flag</option>
          </select>
          <select
            value={newRule.operator}
            onChange={(e) => setNewRule({ ...newRule, operator: e.target.value })}
            className="px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-sm text-white"
          >
            <option value="gt">gt (&gt;)</option>
            <option value="gte">gte (&ge;)</option>
            <option value="eq">eq (=)</option>
            <option value="lt">lt (&lt;)</option>
          </select>
          <input
            required
            placeholder="Threshold"
            value={newRule.threshold_value}
            onChange={(e) => setNewRule({ ...newRule, threshold_value: e.target.value })}
            className="px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-sm text-white"
          />
          <input
            type="number"
            min={1}
            max={100}
            value={newRule.risk_weight}
            onChange={(e) => setNewRule({ ...newRule, risk_weight: e.target.value })}
            className="px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-sm text-white"
          />
          <select
            value={newRule.severity}
            onChange={(e) => setNewRule({ ...newRule, severity: e.target.value })}
            className="px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-sm text-white"
          >
            <option value="low">Low</option>
            <option value="medium">Medium</option>
            <option value="high">High</option>
          </select>
          <button
            type="submit"
            className="px-4 py-2 rounded-lg bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-semibold text-sm"
          >
            Create Rule
          </button>
        </form>
      )}

      {users.length > 0 && (
        <div className="card overflow-x-auto">
          <h2 className="text-sm font-semibold text-white mb-4">Platform Users &amp; RBAC Roles</h2>
          <table className="w-full text-sm text-left">
            <thead className="text-xs uppercase text-slate-400 border-b border-slate-800">
              <tr>
                <th className="py-2 pr-4">Name</th>
                <th className="py-2 pr-4">Email</th>
                <th className="py-2 pr-4">Role</th>
                <th className="py-2">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {users.map((u) => (
                <tr key={u.id}>
                  <td className="py-2.5 pr-4 text-white">{u.full_name}</td>
                  <td className="py-2.5 pr-4 font-mono text-xs text-slate-300">{u.email}</td>
                  <td className="py-2.5 pr-4">
                    {isAdmin ? (
                      <select
                        value={u.role}
                        onChange={(e) => changeUserRole(u.id, e.target.value)}
                        className="px-2 py-1 bg-slate-950 border border-slate-800 rounded text-xs text-cyan-300"
                      >
                        <option value="admin">admin</option>
                        <option value="analyst">analyst</option>
                        <option value="viewer">viewer</option>
                      </select>
                    ) : (
                      <span className="text-xs uppercase text-cyan-300">{u.role}</span>
                    )}
                  </td>
                  <td className="py-2.5 text-xs text-emerald-400">
                    {u.is_active ? "Active" : "Inactive"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
