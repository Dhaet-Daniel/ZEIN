import type { ReactNode } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { AlertsReportsPage } from "./pages/AlertsReportsPage";
import { DataIntegrationPage } from "./pages/DataIntegrationPage";
import { FarmChainPage } from "./pages/FarmChainPage";
import { ForecastPage } from "./pages/ForecastPage";
import { LoginPage } from "./pages/LoginPage";
import { MarketPulsePage } from "./pages/MarketPulsePage";
import { OverviewPage } from "./pages/OverviewPage";
import { RelationshipsPage } from "./pages/RelationshipsPage";

function RequireAuth({ children }: { children: ReactNode }) {
  const { token } = useAuth();
  if (!token) return <Navigate to="/login" replace />;
  return <>{children}</>;
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route
            element={
              <RequireAuth>
                <Layout />
              </RequireAuth>
            }
          >
            <Route path="/" element={<Navigate to="/overview" replace />} />
            <Route path="/overview" element={<OverviewPage />} />
            <Route path="/farmchain" element={<FarmChainPage />} />
            <Route path="/marketpulse" element={<MarketPulsePage />} />
            <Route path="/relationships" element={<RelationshipsPage />} />
            <Route path="/forecasts" element={<ForecastPage />} />
            <Route path="/alerts" element={<AlertsReportsPage />} />
            <Route path="/data-integration" element={<DataIntegrationPage />} />
            <Route path="*" element={<Navigate to="/overview" replace />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
