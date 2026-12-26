import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./context/AuthContext";
import Layout from "./components/Layout";
import LoginPage from "./pages/LoginPage";
import OverviewPage from "./pages/OverviewPage";
import LiveMonitorPage from "./pages/LiveMonitorPage";
import TransactionDetailPage from "./pages/TransactionDetailPage";
import AlertsPage from "./pages/AlertsPage";
import RiskAnalysisPage from "./pages/RiskAnalysisPage";
import InvestigationPage from "./pages/InvestigationPage";
import DatasetsPage from "./pages/DatasetsPage";
import ModelPerformancePage from "./pages/ModelPerformancePage";
import PipelineHealthPage from "./pages/PipelineHealthPage";
import ReportsPage from "./pages/ReportsPage";
import SettingsPage from "./pages/SettingsPage";

function ProtectedRoute({ children }) {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen bg-slate-950 flex items-center justify-center text-slate-400 text-sm">
        Verifying session...
      </div>
    );
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  return children;
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route
            path="/"
            element={
              <ProtectedRoute>
                <Layout />
              </ProtectedRoute>
            }
          >
            <Route index element={<OverviewPage />} />
            <Route path="live" element={<LiveMonitorPage />} />
            <Route path="transactions/:transactionId" element={<TransactionDetailPage />} />
            <Route path="alerts" element={<AlertsPage />} />
            <Route path="risk-analysis" element={<RiskAnalysisPage />} />
            <Route path="investigations" element={<InvestigationPage />} />
            <Route path="datasets" element={<DatasetsPage />} />
            <Route path="models" element={<ModelPerformancePage />} />
            <Route path="pipeline-health" element={<PipelineHealthPage />} />
            <Route path="reports" element={<ReportsPage />} />
            <Route path="settings" element={<SettingsPage />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
