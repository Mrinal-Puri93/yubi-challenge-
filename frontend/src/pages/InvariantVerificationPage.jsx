import {
  AlertCircle,
  CheckCheck,
  HelpCircle,
  MinusCircle,
  Play,
  Plus,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { listUploadedCalls } from '../api/callsApi.js';
import {
  createInvariant,
  listInvariantResults,
  listInvariants,
  seedDefaultInvariants,
  updateInvariant,
  verifyCallInvariants,
} from '../api/invariantsApi.js';
import ChartCard from '../components/common/ChartCard.jsx';
import DataTable from '../components/common/DataTable.jsx';
import DetailModal from '../components/common/DetailModal.jsx';
import FilterBar from '../components/common/FilterBar.jsx';
import GlassCard from '../components/common/GlassCard.jsx';
import KpiCard from '../components/common/KpiCard.jsx';
import PageHeader from '../components/common/PageHeader.jsx';
import StatusBadge from '../components/common/StatusBadge.jsx';
import InvariantFormModal from '../components/invariants/InvariantFormModal.jsx';
import { CHART_COLORS, DARK_TOOLTIP_STYLE } from '../utils/chartTheme.js';
import { formatDateTime } from '../utils/formatters.js';

const PAGE_SIZE = 6;

const STATUS_COLORS = {
  PASS: '#34d399',
  FAIL: '#f43f5e',
  UNKNOWN: '#f59e0b',
  NOT_APPLICABLE: '#64748b',
};

export default function InvariantVerificationPage() {
  const [invariants, setInvariants] = useState([]);
  const [results, setResults] = useState([]);
  const [totalResults, setTotalResults] = useState(0);
  const [statusCounts, setStatusCounts] = useState({
    PASS: 0,
    FAIL: 0,
    UNKNOWN: 0,
    NOT_APPLICABLE: 0,
  });
  const [calls, setCalls] = useState([]);
  const [selectedCallId, setSelectedCallId] = useState('');

  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState('all');
  const [loading, setLoading] = useState(true);
  const [seeding, setSeeding] = useState(false);
  const [verifying, setVerifying] = useState(false);
  const [error, setError] = useState(null);
  const [lastBatch, setLastBatch] = useState(null);

  const [modalOpen, setModalOpen] = useState(false);
  const [editingInvariant, setEditingInvariant] = useState(null);
  const [selectedResult, setSelectedResult] = useState(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [invList, resData, callsRes] = await Promise.all([
        listInvariants(),
        listInvariantResults({
          status: statusFilter,
          limit: PAGE_SIZE,
          offset: (page - 1) * PAGE_SIZE,
        }),
        listUploadedCalls({ status: 'completed', limit: 30 }),
      ]);
      setInvariants(invList || []);
      setResults(resData.items || []);
      setTotalResults(resData.total || 0);
      setStatusCounts(
        resData.status_counts || {
          PASS: 0,
          FAIL: 0,
          UNKNOWN: 0,
          NOT_APPLICABLE: 0,
        }
      );
      setCalls(callsRes.items || []);
      setError(null);
    } catch (err) {
      setError(err.message || 'Unable to load invariant verification data.');
    } finally {
      setLoading(false);
    }
  }, [statusFilter, page]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const effectiveCallId = selectedCallId || calls[0]?.id || '';

  const handleSeedDefaults = async () => {
    setSeeding(true);
    setError(null);
    try {
      await seedDefaultInvariants();
      await loadData();
    } catch (err) {
      setError(err.message || 'Failed to seed initial invariants.');
    } finally {
      setSeeding(false);
    }
  };

  const handleSaveInvariant = async (payload, invariantId) => {
    if (invariantId) {
      await updateInvariant(invariantId, payload);
    } else {
      await createInvariant(payload);
    }
    await loadData();
  };

  const handleVerifyCall = async (e) => {
    e.preventDefault();
    if (!effectiveCallId) {
      setError('Upload or transcribe a call first before verifying invariants.');
      return;
    }
    setVerifying(true);
    setError(null);
    try {
      const batch = await verifyCallInvariants(effectiveCallId);
      setLastBatch(batch);
      setPage(1);
      await loadData();
    } catch (err) {
      setError(err.message || 'Invariant verification failed.');
    } finally {
      setVerifying(false);
    }
  };

  const chartData = useMemo(
    () =>
      ['PASS', 'FAIL', 'UNKNOWN', 'NOT_APPLICABLE'].map((key) => ({
        status: key,
        count: statusCounts[key] || 0,
        color: STATUS_COLORS[key],
      })),
    [statusCounts]
  );

  const resultColumns = [
    {
      key: 'invariant_code',
      label: 'Invariant',
      render: (row) => (
        <div>
          <div className="font-mono text-xs font-semibold text-emerald-300">
            {row.invariant_code || row.invariant_id}
          </div>
          <div className="text-xs text-white">{row.invariant_name}</div>
        </div>
      ),
    },
    {
      key: 'call_title',
      label: 'Call',
      render: (row) => (
        <span className="text-xs text-slate-200">{row.call_title || row.call_id}</span>
      ),
    },
    {
      key: 'status',
      label: 'Result',
      render: (row) => <StatusBadge status={row.status} />,
    },
    {
      key: 'message_timestamp',
      label: 'Msg Timestamp',
      render: (row) => (
        <span className="font-mono text-xs text-cyan-300">
          {typeof row.message_timestamp === 'number'
            ? `${row.message_timestamp.toFixed(2)}s`
            : '--'}
        </span>
      ),
    },
    {
      key: 'evidence',
      label: 'Evidence',
      render: (row) => (
        <span className="text-xs text-slate-300 truncate max-w-xs block">
          {row.evidence}
        </span>
      ),
    },
    {
      key: 'verified_at',
      label: 'Verified',
      render: (row) => (
        <span className="text-xs text-slate-400">{formatDateTime(row.verified_at)}</span>
      ),
    },
  ];

  const totalPages = Math.max(1, Math.ceil(totalResults / PAGE_SIZE));

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Phase 6 · Deterministic Formal Rule Engine"
        title="Invariant Verification"
        badge="Deterministic JSON & Temporal State Engine"
        description="Define custom JSON and multi-turn temporal invariants, track conversation state, and verify calls with PASS, FAIL, UNKNOWN, and NOT_APPLICABLE outcomes."
        actions={
          <>
            <button
              type="button"
              onClick={handleSeedDefaults}
              disabled={seeding}
              className="inline-flex items-center gap-2 rounded-xl border border-purple-400/35 bg-purple-500/15 px-3.5 py-2 text-xs font-semibold text-purple-200 hover:bg-purple-500/25 disabled:opacity-50 transition cursor-pointer"
            >
              <Sparkles className="h-3.5 w-3.5" />
              {seeding ? 'Seeding...' : 'Seed 6 Default Invariants'}
            </button>
            <button
              type="button"
              onClick={() => {
                setEditingInvariant(null);
                setModalOpen(true);
              }}
              className="inline-flex items-center gap-2 rounded-xl border border-emerald-400/40 bg-emerald-500/20 px-4 py-2 text-xs font-semibold text-emerald-100 hover:bg-emerald-500/30 transition cursor-pointer"
            >
              <Plus className="h-3.5 w-3.5" />
              Custom Invariant
            </button>
          </>
        }
      />

      <div className="rounded-xl border border-emerald-500/25 bg-emerald-500/10 px-4 py-3 flex items-start gap-3 text-xs sm:text-sm">
        <ShieldCheck className="h-4 w-4 text-emerald-300 shrink-0 mt-0.5" />
        <div className="text-slate-200 leading-relaxed">
          <strong className="text-emerald-200">Deterministic Verification Guarantee: </strong>
          Every <code className="font-mono text-emerald-300">PASS</code>,{' '}
          <code className="font-mono text-rose-300">FAIL</code>,{' '}
          <code className="font-mono text-amber-300">UNKNOWN</code>, and{' '}
          <code className="font-mono text-slate-300">NOT_APPLICABLE</code> verdict is computed
          strictly by deterministic JSON rules and multi-turn temporal state checks. LLM judgments are never treated as formal verification.
        </div>
      </div>

      <section className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <KpiCard
          title="PASS Results"
          value={String(statusCounts.PASS || 0)}
          subtitle="Deterministically satisfied"
          badge="DETERMINISTIC"
          accent="green"
          icon={CheckCheck}
        />
        <KpiCard
          title="FAIL Results"
          value={String(statusCounts.FAIL || 0)}
          subtitle="Invariant breaches detected"
          badge="DETERMINISTIC"
          accent="orange"
          icon={ShieldAlert}
        />
        <KpiCard
          title="UNKNOWN Results"
          value={String(statusCounts.UNKNOWN || 0)}
          subtitle="Insufficient speaker/turn data"
          badge="DETERMINISTIC"
          accent="purple"
          icon={HelpCircle}
        />
        <KpiCard
          title="NOT_APPLICABLE"
          value={String(statusCounts.NOT_APPLICABLE || 0)}
          subtitle="Temporal triggers not activated"
          badge="DETERMINISTIC"
          accent="cyan"
          icon={MinusCircle}
        />
      </section>

      <GlassCard accent="green" className="p-6 space-y-4">
        <div>
          <h2 className="text-base font-semibold text-white">Verify Call Against Active Invariants</h2>
          <p className="text-xs text-slate-400 mt-1">
            Evaluates message-level prohibitions, bounded disclosures, and multi-turn temporal escalation obligations.
          </p>
        </div>

        <form onSubmit={handleVerifyCall} className="flex flex-col sm:flex-row gap-3">
          <select
            value={effectiveCallId}
            onChange={(e) => setSelectedCallId(e.target.value)}
            disabled={calls.length === 0}
            className="flex-1 rounded-xl border border-white/10 bg-black/60 px-3 py-2 text-sm text-white focus:border-emerald-400/60 focus:outline-none"
          >
            {calls.length === 0 ? (
              <option value="">No completed calls available</option>
            ) : (
              calls.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.title} ({c.file_format || c.source_type})
                </option>
              ))
            )}
          </select>

          <button
            type="submit"
            disabled={verifying || !effectiveCallId}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-emerald-500/20 border border-emerald-400/40 px-5 py-2.5 text-xs font-semibold text-emerald-100 hover:bg-emerald-500/30 disabled:opacity-45 disabled:cursor-not-allowed transition cursor-pointer"
          >
            <Play className="h-3.5 w-3.5" />
            {verifying ? 'Verifying...' : 'Run Deterministic Verification'}
          </button>
        </form>

        {lastBatch && (
          <div className="rounded-xl border border-emerald-500/25 bg-black/50 p-3.5 text-xs text-slate-200 flex flex-wrap items-center justify-between gap-2">
            <span>
              Verified <strong>{lastBatch.call_title}</strong> across {lastBatch.total_checked} invariants
              ({lastBatch.conversation_state?.turn_count || 0} turns tracked)
            </span>
            <span className="font-mono text-emerald-300">
              PASS {lastBatch.counts.PASS} · FAIL {lastBatch.counts.FAIL} · UNKNOWN{' '}
              {lastBatch.counts.UNKNOWN} · N/A {lastBatch.counts.NOT_APPLICABLE}
            </span>
          </div>
        )}
      </GlassCard>

      {error && (
        <div className="rounded-xl border border-rose-500/35 bg-rose-500/10 p-4 text-xs text-rose-200 flex items-start gap-2.5">
          <AlertCircle className="h-4 w-4 text-rose-400 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-5">
          <ChartCard
            title="Verification Status Distribution"
            subtitle="Deterministic outcomes across all verified calls"
            accent="green"
            heightClass="h-64"
          >
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
                <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" />
                <XAxis dataKey="status" stroke={CHART_COLORS.axisText} fontSize={11} />
                <YAxis allowDecimals={false} stroke={CHART_COLORS.axisText} fontSize={12} />
                <Tooltip contentStyle={DARK_TOOLTIP_STYLE} />
                <Bar dataKey="count" name="Results" radius={[6, 6, 0, 0]}>
                  {chartData.map((entry) => (
                    <Cell key={entry.status} fill={entry.color} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </ChartCard>
        </div>

        <GlassCard accent="purple" className="lg:col-span-7 p-5 space-y-3">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-base font-semibold text-white">Invariant Definitions ({invariants.length})</h2>
              <p className="text-xs text-slate-400">
                Click any rule to inspect or update its JSON definition.
              </p>
            </div>
          </div>

          <div className="max-h-64 overflow-y-auto space-y-2 pr-1">
            {invariants.length > 0 ? (
              invariants.map((inv) => (
                <button
                  key={inv.id}
                  type="button"
                  onClick={() => {
                    setEditingInvariant(inv);
                    setModalOpen(true);
                  }}
                  className="w-full text-left rounded-xl border border-white/10 bg-black/45 p-3 hover:border-emerald-400/40 transition cursor-pointer"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-xs font-semibold text-emerald-300">
                        {inv.code}
                      </span>
                      <span className="text-sm font-semibold text-white">{inv.name}</span>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <StatusBadge status={inv.severity} />
                      <StatusBadge status={inv.is_active ? 'active' : 'paused'} />
                    </div>
                  </div>
                  <p className="mt-1 text-xs text-slate-400">{inv.description}</p>
                </button>
              ))
            ) : (
              <div className="py-8 text-center text-xs text-slate-400">
                {loading
                  ? 'Loading invariant definitions...'
                  : 'No invariants defined yet. Click "Seed 6 Default Invariants" above.'}
              </div>
            )}
          </div>
        </GlassCard>
      </div>

      <GlassCard accent="cyan" className="p-5 space-y-4">
        <div>
          <h2 className="text-base font-semibold text-white">Verification Results &amp; Evidence Log</h2>
          <p className="text-xs text-slate-400">
            Click any result row to inspect exact evidence, timestamp, explanation, and tracked conversation state.
          </p>
        </div>

        <FilterBar
          search=""
          onSearchChange={() => {}}
          searchPlaceholder="Filter by status using dropdown..."
          filters={[
            {
              key: 'status',
              label: 'Result status',
              value: statusFilter,
              onChange: (val) => {
                setStatusFilter(val);
                setPage(1);
              },
              options: [
                { value: 'all', label: 'All Statuses' },
                { value: 'PASS', label: 'PASS' },
                { value: 'FAIL', label: 'FAIL' },
                { value: 'UNKNOWN', label: 'UNKNOWN' },
                { value: 'NOT_APPLICABLE', label: 'NOT_APPLICABLE' },
              ],
            },
          ]}
          onReset={() => {
            setStatusFilter('all');
            setPage(1);
          }}
        />

        <DataTable
          columns={resultColumns}
          rows={results}
          page={page}
          totalPages={totalPages}
          totalItems={totalResults}
          onPageChange={setPage}
          onRowClick={setSelectedResult}
          emptyMessage="No verification results recorded yet. Select a call above and click Run Deterministic Verification."
        />
      </GlassCard>

      <DetailModal
        open={Boolean(selectedResult)}
        onClose={() => setSelectedResult(null)}
        title={
          selectedResult
            ? `${selectedResult.invariant_code || ''} · ${selectedResult.invariant_name || 'Invariant Result'}`
            : ''
        }
        subtitle={
          selectedResult
            ? `${selectedResult.call_title || selectedResult.call_id} · ${formatDateTime(
                selectedResult.verified_at
              )}`
            : ''
        }
      >
        {selectedResult && (
          <div className="space-y-4 text-sm">
            <div className="flex flex-wrap gap-2">
              <StatusBadge status={selectedResult.status} />
              {typeof selectedResult.message_timestamp === 'number' && (
                <span className="rounded-lg border border-white/10 bg-white/5 px-2.5 py-1 text-xs font-mono text-cyan-300">
                  Message Timestamp: {selectedResult.message_timestamp.toFixed(2)}s
                </span>
              )}
            </div>

            <div className="rounded-xl border border-white/10 bg-black/55 p-4">
              <div className="text-xs font-semibold uppercase tracking-wider text-cyan-300 mb-1">
                Explanation
              </div>
              <p className="text-slate-200 text-xs">{selectedResult.explanation}</p>
            </div>

            <div className="rounded-xl border border-white/10 bg-black/55 p-4">
              <div className="text-xs font-semibold uppercase tracking-wider text-emerald-300 mb-1">
                Deterministic Evidence
              </div>
              <p className="font-mono text-xs text-slate-100 whitespace-pre-wrap">
                {selectedResult.evidence}
              </p>
            </div>

            <div className="rounded-xl border border-white/10 bg-black/55 p-4">
              <div className="text-xs font-semibold uppercase tracking-wider text-purple-300 mb-1">
                Tracked Conversation State
              </div>
              <pre className="font-mono text-[11px] text-slate-300 whitespace-pre-wrap">
                {JSON.stringify(selectedResult.conversation_state, null, 2)}
              </pre>
            </div>
          </div>
        )}
      </DetailModal>

      <InvariantFormModal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        initialInvariant={editingInvariant}
        onSubmit={handleSaveInvariant}
      />
    </div>
  );
}
