import { RefreshCw } from 'lucide-react';
import { API_BASE_URL } from '../api/client.js';
import GlassCard from '../components/common/GlassCard.jsx';
import PageHeader from '../components/common/PageHeader.jsx';
import StatusBadge from '../components/common/StatusBadge.jsx';
import {
  formatLatency,
  formatServiceLabel,
  formatTimestamp,
} from '../utils/formatters.js';

export default function SystemStatusPage({
  health,
  loading,
  error,
  lastCheckedAt,
  onRefresh,
}) {
  const services = health?.services ? Object.entries(health.services) : [];

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Live Phase 0 Infrastructure Probe"
        title="Infrastructure Health"
        badge="Live Backend Probe"
        description={`Real-time connectivity diagnostics from ${API_BASE_URL}/health for PostgreSQL, Redis, and Qdrant.`}
        actions={
          <button
            type="button"
            onClick={onRefresh}
            disabled={loading}
            className="inline-flex items-center gap-2 rounded-xl bg-cyan-500/20 border border-cyan-400/35 px-4 py-2 text-xs font-semibold text-cyan-200 hover:bg-cyan-500/30 disabled:opacity-50 transition cursor-pointer"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            {loading ? 'Probing...' : 'Re-check Services'}
          </button>
        }
      />

      {error && (
        <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 p-4 text-sm text-rose-200">
          <div className="font-semibold">Unable to reach FastAPI health endpoint</div>
          <p className="mt-1 text-rose-300/90">{error}</p>
        </div>
      )}

      {health && (
        <GlassCard accent="cyan" className="p-5 flex flex-wrap items-center justify-between gap-4">
          <div className="space-y-1">
            <div className="text-xs uppercase tracking-wider text-slate-400">Service Metadata</div>
            <div className="text-sm text-slate-200">
              <span className="font-semibold text-white">{health.service}</span> &middot; v
              {health.version} &middot; <span className="text-cyan-300">{health.environment}</span>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <span className="text-xs text-slate-400">
              Checked {formatTimestamp(lastCheckedAt)}
            </span>
            <StatusBadge status={health.status} />
          </div>
        </GlassCard>
      )}

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {services.length > 0 ? (
          services.map(([key, info]) => (
            <GlassCard
              key={key}
              accent={info.status === 'up' ? 'green' : 'orange'}
              className="p-5 flex flex-col justify-between gap-4"
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h2 className="text-base font-semibold text-white">
                    {formatServiceLabel(key)}
                  </h2>
                  <p className="text-xs text-slate-400 mt-1 font-mono">
                    Latency: {formatLatency(info.latency_ms)}
                  </p>
                </div>
                <StatusBadge status={info.status} />
              </div>

              <div className="rounded-xl bg-black/60 border border-white/10 px-3 py-2.5 text-xs text-slate-300 font-mono">
                {info.message || 'No diagnostic message'}
              </div>
            </GlassCard>
          ))
        ) : (
          <GlassCard className="md:col-span-3 p-8 text-center text-sm text-slate-400">
            {loading
              ? 'Querying PostgreSQL, Redis, and Qdrant health...'
              : 'Start the FastAPI backend on port 8000 to inspect live backing service probes.'}
          </GlassCard>
        )}
      </div>
    </div>
  );
}
