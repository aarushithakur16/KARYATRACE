import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./lib/auth";
import { AppShell } from "./components/AppShell";
import { LandingPage } from "./pages/LandingPage";
import { LoginPage } from "./pages/LoginPage";
import { RegisterPage } from "./pages/RegisterPage";
import { DashboardPage } from "./pages/DashboardPage";
import { ChallansPage } from "./pages/ChallansPage";
import { ChallanDetailPage } from "./pages/ChallanDetailPage";
import { WorkersPage } from "./pages/WorkersPage";
import { MaterialsPage } from "./pages/MaterialsPage";
import { ReconciliationPage } from "./pages/ReconciliationPage";
import { DisputesPage } from "./pages/DisputesPage";
import { EvidenceAuditPage } from "./pages/EvidenceAuditPage";
import { ReportsPage } from "./pages/ReportsPage";
import { SettingsPage } from "./pages/SettingsPage";
import { WorkerPortalPage } from "./pages/WorkerPortalPage";
import { MaterialVerificationPage } from "./pages/MaterialVerificationPage";
import { MaterialGenealogyPage } from "./pages/MaterialGenealogyPage";
import { DelayPredictionPage } from "./pages/DelayPredictionPage";
import { IntelligentDisputesPage } from "./pages/IntelligentDisputesPage";
import { WorkingCapitalPage } from "./pages/WorkingCapitalPage";

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#F7F6F1] text-sm text-[#68736D]">
        Loading KaryaTrace...
      </div>
    );
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  return <>{children}</>;
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/qr/:token" element={<WorkerPortalPage />} />

          <Route
            path="/app"
            element={
              <ProtectedRoute>
                <AppShell />
              </ProtectedRoute>
            }
          >
            <Route index element={<DashboardPage />} />
            <Route path="challans" element={<ChallansPage />} />
            <Route path="challans/:id" element={<ChallanDetailPage />} />
            <Route path="workers" element={<WorkersPage />} />
            <Route path="materials" element={<MaterialsPage />} />
            <Route path="reconciliation" element={<ReconciliationPage />} />
            <Route path="disputes" element={<DisputesPage />} />
            <Route path="evidence" element={<EvidenceAuditPage />} />
            <Route path="reports" element={<ReportsPage />} />
            <Route path="settings" element={<SettingsPage />} />
            <Route path="ai/verification" element={<MaterialVerificationPage />} />
            <Route path="ai/genealogy" element={<MaterialGenealogyPage />} />
            <Route path="ai/predictions" element={<DelayPredictionPage />} />
            <Route path="ai/disputes" element={<IntelligentDisputesPage />} />
            <Route path="ai/capital" element={<WorkingCapitalPage />} />
          </Route>

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
