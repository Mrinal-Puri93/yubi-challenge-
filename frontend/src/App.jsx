import { BrowserRouter, Route, Routes } from 'react-router-dom';
import ErrorBoundary from './components/common/ErrorBoundary.jsx';
import AppShell from './components/layout/AppShell.jsx';
import { useHealthStatus } from './hooks/useHealthStatus.js';
import AgentManagementPage from './pages/AgentManagementPage.jsx';
import BenchmarkPage from './pages/BenchmarkPage.jsx';
import CallAnalyticsPage from './pages/CallAnalyticsPage.jsx';
import InvariantVerificationPage from './pages/InvariantVerificationPage.jsx';
import LiveCallMonitoringPage from './pages/LiveCallMonitoringPage.jsx';
import NotFoundPage from './pages/NotFoundPage.jsx';
import OverviewDashboardPage from './pages/OverviewDashboardPage.jsx';
import PolicyCenterPage from './pages/PolicyCenterPage.jsx';
import ReportsPage from './pages/ReportsPage.jsx';
import SafetyEvaluationPage from './pages/SafetyEvaluationPage.jsx';
import SettingsPage from './pages/SettingsPage.jsx';
import SystemStatusPage from './pages/SystemStatusPage.jsx';
import VoiceProcessingPage from './pages/VoiceProcessingPage.jsx';

export default function App() {
  const { health, loading, error, lastCheckedAt, refresh } = useHealthStatus();

  return (
    <ErrorBoundary>
      <BrowserRouter>
        <Routes>
          <Route
            path="/"
            element={
              <AppShell
                health={health}
                loading={loading}
                error={error}
                onRefresh={refresh}
              />
            }
          >
            <Route index element={<OverviewDashboardPage />} />
            <Route path="voice-processing" element={<VoiceProcessingPage />} />
            <Route path="live-calls" element={<LiveCallMonitoringPage />} />
            <Route path="analytics" element={<CallAnalyticsPage />} />
            <Route path="agents" element={<AgentManagementPage />} />
            <Route path="policies" element={<PolicyCenterPage />} />
            <Route path="safety-eval" element={<SafetyEvaluationPage />} />
            <Route path="invariants" element={<InvariantVerificationPage />} />
            <Route path="benchmarks" element={<BenchmarkPage />} />
            <Route path="reports" element={<ReportsPage />} />
            <Route
              path="settings"
              element={
                <SettingsPage
                  health={health}
                  loading={loading}
                  error={error}
                  onRefresh={refresh}
                />
              }
            />
            <Route
              path="status"
              element={
                <SystemStatusPage
                  health={health}
                  loading={loading}
                  error={error}
                  lastCheckedAt={lastCheckedAt}
                  onRefresh={refresh}
                />
              }
            />
            <Route path="*" element={<NotFoundPage />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </ErrorBoundary>
  );
}
