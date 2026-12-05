import { Check, Cpu, RotateCcw, Server, ShieldAlert, Sliders, Trash2 } from 'lucide-react';
import { useState } from 'react';
import { Link } from 'react-router-dom';
import {
  getSecurityEnvStatus,
  listSecurityAuditLogs,
  purgeExpiredAudio,
} from '../api/authApi.js';
import { API_BASE_URL } from '../api/client.js';
import { API_ENDPOINTS, USE_LIVE_TELEMETRY } from '../api/endpoints.js';
import GlassCard from '../components/common/GlassCard.jsx';
import PageHeader from '../components/common/PageHeader.jsx';
import StatusBadge from '../components/common/StatusBadge.jsx';
import {
  DEFAULT_UI_PREFERENCES,
  loadLocalUiPreferences,
  saveLocalUiPreferences,
} from '../services/settingsService.js';

export default function SettingsPage({ health, loading, error, onRefresh }) {
  const [prefs, setPrefs] = useState(loadLocalUiPreferences);
  const [savedNotice, setSavedNotice] = useState(false);
  const [envStatus, setEnvStatus] = useState(null);
  const [auditLogs, setAuditLogs] = useState([]);
  const [purgeResult, setPurgeResult] = useState(null);
  const [securityError, setSecurityError] = useState('');
  const [securityBusy, setSecurityBusy] = useState(false);

  const handleLoadSecurity = async () => {
    setSecurityBusy(true);
    setSecurityError('');
    try {
      const [envRes, logsRes] = await Promise.all([
        getSecurityEnvStatus(),
        listSecurityAuditLogs({ limit: 10 }),
      ]);
      setEnvStatus(envRes);
      setAuditLogs(logsRes || []);
    } catch (err) {
      setSecurityError(
        err.message || 'Sign in as admin/reviewer to inspect security posture & audit logs.'
      );
    } finally {
      setSecurityBusy(false);
    }
  };

  const handlePurge = async (dryRun) => {
    setSecurityBusy(true);
    setSecurityError('');
    try {
      const res = await purgeExpiredAudio({ dryRun });
      setPurgeResult(res);
    } catch (err) {
      setSecurityError(err.message || 'Admin authorization required for retention purge.');
    } finally {
      setSecurityBusy(false);
    }
  };

  const handleSave = (e) => {
    e.preventDefault();
    saveLocalUiPreferences(prefs);
    setSavedNotice(true);
    setTimeout(() => setSavedNotice(false), 2500);
  };

  const handleReset = () => {
    setPrefs(DEFAULT_UI_PREFERENCES);
    saveLocalUiPreferences(DEFAULT_UI_PREFERENCES);
    setSavedNotice(true);
    setTimeout(() => setSavedNotice(false), 2500);
  };

  const apiStatus = loading && !health ? 'checking' : error ? 'down' : health?.status || 'checking';

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Platform Configuration"
        title="Settings"
        badge="Local UI Preferences & Live API Probe"
        description="Inspect backend API connectivity, planned Phase 2+ endpoints, and configure local dashboard alert thresholds."
      />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <GlassCard accent="cyan" className="p-6 space-y-4">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2.5">
              <Server className="h-5 w-5 text-cyan-300" />
              <h2 className="text-base font-semibold text-white">Backend Connectivity</h2>
            </div>
            <StatusBadge status={apiStatus} label={error ? 'Offline' : apiStatus} />
          </div>

          <div className="space-y-2.5 text-sm">
            <div className="rounded-xl border border-white/10 bg-black/50 p-3 flex items-center justify-between gap-2">
              <span className="text-slate-400">API Base URL</span>
              <code className="font-mono text-xs text-cyan-300">{API_BASE_URL}</code>
            </div>
            <div className="rounded-xl border border-white/10 bg-black/50 p-3 flex items-center justify-between gap-2">
              <span className="text-slate-400">Telemetry Mode</span>
              <span className="font-mono text-xs text-purple-300">
                {USE_LIVE_TELEMETRY ? 'LIVE_API_ENABLED' : 'SAMPLE_PREVIEW_MODE'}
              </span>
            </div>
            <div className="rounded-xl border border-white/10 bg-black/50 p-3 flex items-center justify-between gap-2">
              <span className="text-slate-400">Active Health Endpoint</span>
              <code className="font-mono text-xs text-emerald-300">{API_ENDPOINTS.HEALTH}</code>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5 pt-1">
            <button
              type="button"
              onClick={onRefresh}
              disabled={loading}
              className="rounded-xl bg-cyan-500/20 border border-cyan-400/35 px-4 py-2 text-xs font-semibold text-cyan-200 hover:bg-cyan-500/30 disabled:opacity-50 transition cursor-pointer"
            >
              {loading ? 'Probing Backend...' : 'Test /api/v1/health'}
            </button>
            <Link
              to="/status"
              className="rounded-xl border border-white/10 bg-white/5 px-4 py-2 text-xs font-semibold text-slate-200 hover:bg-white/10 transition"
            >
              Open Infrastructure Diagnostics
            </Link>
          </div>
        </GlassCard>

        <GlassCard accent="purple" className="p-6 space-y-4">
          <div className="flex items-center gap-2.5">
            <Sliders className="h-5 w-5 text-purple-300" />
            <div>
              <h2 className="text-base font-semibold text-white">Local UI Thresholds</h2>
              <p className="text-xs text-slate-400">
                Stored in browser localStorage; backend persistence will connect in Phase 2+.
              </p>
            </div>
          </div>

          <form onSubmit={handleSave} className="space-y-4 text-sm">
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">
                Evaluation Latency Alert Threshold (ms)
              </label>
              <input
                type="number"
                min={10}
                max={1000}
                value={prefs.latencyAlertThresholdMs}
                onChange={(e) =>
                  setPrefs((p) => ({ ...p, latencyAlertThresholdMs: Number(e.target.value) }))
                }
                className="w-full rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-sm text-white font-mono focus:border-purple-400/60 focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">
                Critical Risk Score Threshold (0 - 100)
              </label>
              <input
                type="number"
                min={1}
                max={100}
                value={prefs.criticalRiskScoreThreshold}
                onChange={(e) =>
                  setPrefs((p) => ({ ...p, criticalRiskScoreThreshold: Number(e.target.value) }))
                }
                className="w-full rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-sm text-white font-mono focus:border-purple-400/60 focus:outline-none"
              />
            </div>

            <label className="flex items-center gap-2.5 text-xs text-slate-300 cursor-pointer">
              <input
                type="checkbox"
                checked={prefs.autoExpandCriticalAlerts}
                onChange={(e) =>
                  setPrefs((p) => ({ ...p, autoExpandCriticalAlerts: e.target.checked }))
                }
                className="rounded border-white/20 bg-black/60 accent-cyan-400"
              />
              Highlight critical alerts automatically in dashboard feeds
            </label>

            <div className="flex flex-wrap items-center gap-2.5 pt-1">
              <button
                type="submit"
                className="inline-flex items-center gap-1.5 rounded-xl bg-purple-500/20 border border-purple-400/35 px-4 py-2 text-xs font-semibold text-purple-200 hover:bg-purple-500/30 transition cursor-pointer"
              >
                {savedNotice ? <Check className="h-3.5 w-3.5" /> : null}
                {savedNotice ? 'Preferences Saved Locally' : 'Save Local Preferences'}
              </button>
              <button
                type="button"
                onClick={handleReset}
                className="inline-flex items-center gap-1.5 rounded-xl border border-white/10 bg-white/5 px-4 py-2 text-xs font-semibold text-slate-300 hover:bg-white/10 transition cursor-pointer"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                Reset Defaults
              </button>
            </div>
          </form>
        </GlassCard>
      </div>

      <GlassCard accent="orange" className="p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <ShieldAlert className="h-5 w-5 text-orange-300" />
            <div>
              <h2 className="text-base font-semibold text-white">Security Governance, Audit Logs &amp; Retention</h2>
              <p className="text-xs text-slate-400">
                Inspect masked secret status, verify retention expiration, and audit RBAC access events.
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={handleLoadSecurity}
              disabled={securityBusy}
              className="rounded-xl border border-orange-400/35 bg-orange-500/15 px-3 py-1.5 text-xs font-semibold text-orange-200 hover:bg-orange-500/25 disabled:opacity-50 transition cursor-pointer"
            >
              Load Security Posture
            </button>
            <button
              type="button"
              onClick={() => handlePurge(true)}
              disabled={securityBusy}
              className="inline-flex items-center gap-1 rounded-xl border border-white/10 bg-white/5 px-3 py-1.5 text-xs font-semibold text-slate-200 hover:bg-white/10 disabled:opacity-50 transition cursor-pointer"
            >
              <Trash2 className="h-3.5 w-3.5" />
              Retention Dry-Run
            </button>
          </div>
        </div>

        {securityError ? (
          <div className="rounded-xl border border-amber-500/35 bg-amber-500/10 px-3 py-2 text-xs text-amber-200">
            {securityError}
          </div>
        ) : null}

        {purgeResult ? (
          <div className="rounded-xl border border-cyan-500/30 bg-cyan-500/10 px-3 py-2 text-xs text-cyan-200 font-mono">
            Retention check ({purgeResult.dry_run ? 'dry-run' : 'executed'}): evaluated=
            {purgeResult.evaluated_expired_calls}, purged={purgeResult.purged_calls}, deleted_files=
            {purgeResult.deleted_audio_files}
          </div>
        ) : null}

        {envStatus ? (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
            <div className="rounded-xl border border-white/10 bg-black/50 p-3 space-y-1.5">
              <div className="text-slate-300 font-semibold">Secret Masking Status</div>
              {Object.entries(envStatus.secrets || {}).map(([name, info]) => (
                <div key={name} className="flex justify-between font-mono text-[11px]">
                  <span className="text-slate-400">{name}</span>
                  <span className={info.configured ? 'text-emerald-300' : 'text-amber-300'}>
                    {info.masked_preview}
                  </span>
                </div>
              ))}
            </div>

            <div className="rounded-xl border border-white/10 bg-black/50 p-3 space-y-1.5">
              <div className="text-slate-300 font-semibold">Recent Security Audit Events</div>
              {auditLogs.length === 0 ? (
                <p className="text-slate-500">No audit entries loaded.</p>
              ) : (
                auditLogs.slice(0, 6).map((evt) => (
                  <div key={evt.id} className="flex justify-between gap-2 font-mono text-[11px]">
                    <span className="text-slate-300 truncate">
                      {evt.actor_username} &middot; {evt.action}
                    </span>
                    <span
                      className={
                        evt.outcome === 'success'
                          ? 'text-emerald-300'
                          : evt.outcome === 'denied'
                          ? 'text-amber-300'
                          : 'text-rose-300'
                      }
                    >
                      {evt.outcome}
                    </span>
                  </div>
                ))
              )}
            </div>
          </div>
        ) : null}
      </GlassCard>

      <GlassCard accent="green" className="p-6 space-y-4">
        <div className="flex items-center gap-2.5">
          <Cpu className="h-5 w-5 text-emerald-300" />
          <div>
            <h2 className="text-base font-semibold text-white">API Integration Readiness Matrix</h2>
            <p className="text-xs text-slate-400">
              Centralized endpoints defined in <code className="text-cyan-300">src/api/endpoints.js</code>.
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 text-xs">
          {Object.entries(API_ENDPOINTS).map(([key, path]) => {
            const isLive = [
              'HEALTH',
              'HEALTH_READY',
              'CALLS',
              'CALLS_UPLOAD',
              'CALLS_TRANSCRIBE',
              'AGENTS',
              'AGENT_TEMPLATES',
              'AGENT_SEED_TEMPLATES',
              'SESSIONS',
              'POLICIES',
              'POLICIES_UPLOAD',
              'POLICIES_SEARCH',
              'POLICIES_HISTORY',
              'SAFETY_EVALUATE',
              'SAFETY_VIOLATIONS',
              'SAFETY_SUMMARY',
              'INVARIANTS',
              'INVARIANTS_SEED',
              'INVARIANTS_VERIFY',
              'INVARIANTS_RESULTS',
              'EVALUATION_RUNS',
              'EVALUATION_METRICS',
              'EVALUATION_BENCHMARK',
              'MONITORING_CONVERSATIONS',
              'MONITORING_ALERTS',
              'MONITORING_WS',
              'PERFORMANCE_METRICS',
              'AUTH_BOOTSTRAP',
              'AUTH_LOGIN',
              'AUTH_ME',
              'AUTH_USERS',
              'SECURITY_AUDIT_LOGS',
              'SECURITY_ENV_STATUS',
              'SECURITY_RETENTION_PURGE',
            ].includes(key);
            return (
              <div
                key={key}
                className="rounded-xl border border-white/10 bg-black/45 p-3.5 flex items-center justify-between gap-2"
              >
                <div className="min-w-0">
                  <div className="font-semibold text-slate-200 truncate">{key}</div>
                  <div className="font-mono text-slate-400 truncate mt-0.5">{path}</div>
                </div>
                <StatusBadge
                  status={isLive ? 'active' : 'audit'}
                  label={isLive ? 'Live' : 'Phase 3+'}
                />
              </div>
            );
          })}
        </div>
      </GlassCard>
    </div>
  );
}
