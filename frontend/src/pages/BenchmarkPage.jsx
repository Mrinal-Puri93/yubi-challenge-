import {
  Activity,
  AlertCircle,
  Award,
  CheckCircle2,
  FlaskConical,
  Gauge,
  Info,
  Play,
  ShieldAlert,
  Target,
} from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  createEvaluationRun,
  getBenchmarkOverview,
  getEvaluationMetrics,
  getEvaluationRunDetail,
} from '../api/evaluationApi.js';
import ChartCard from '../components/common/ChartCard.jsx';
import DataTable from '../components/common/DataTable.jsx';
import DetailModal from '../components/common/DetailModal.jsx';
import FilterBar from '../components/common/FilterBar.jsx';
import GlassCard from '../components/common/GlassCard.jsx';
import KpiCard from '../components/common/KpiCard.jsx';
import PageHeader from '../components/common/PageHeader.jsx';
import StatusBadge from '../components/common/StatusBadge.jsx';
import { useTableState } from '../hooks/useTableState.js';
import { CHART_COLORS, DARK_TOOLTIP_STYLE } from '../utils/chartTheme.js';
import { formatDateTime, formatLatency, formatPercent } from '../utils/formatters.js';

export default function BenchmarkPage() {
  const [metricsData, setMetricsData] = useState(null);
  const [benchmarkData, setBenchmarkData] = useState(null);
  const [selectedRun, setSelectedRun] = useState(null);
  const [selectedSample, setSelectedSample] = useState(null);

  const [runName, setRunName] = useState('');
  const [evalVersion, setEvalVersion] = useState('v1.0.0');
  const [randomSeed, setRandomSeed] = useState(42);
  const [sampleSize, setSampleSize] = useState(20);
  const [runLlm, setRunLlm] = useState(false);

  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState(null);

  const loadBenchmark = useCallback(async () => {
    setLoading(true);
    try {
      const [mRes, bRes] = await Promise.all([
        getEvaluationMetrics(),
        getBenchmarkOverview(),
      ]);
      setMetricsData(mRes);
      setBenchmarkData(bRes);

      if (mRes?.latest_run?.id) {
        const detail = await getEvaluationRunDetail(mRes.latest_run.id);
        setSelectedRun(detail);
      } else {
        setSelectedRun(null);
      }
      setError(null);
    } catch (err) {
      setError(err.message || 'Unable to load evaluation benchmarks.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadBenchmark();
  }, [loadBenchmark]);

  const handleLaunchRun = async (e) => {
    e.preventDefault();
    setRunning(true);
    setError(null);
    try {
      const created = await createEvaluationRun({
        name: runName.trim() || null,
        evaluation_version: evalVersion.trim() || 'v1.0.0',
        random_seed: Number(randomSeed),
        sample_size: sampleSize ? Number(sampleSize) : null,
        run_llm: Boolean(runLlm),
      });
      setRunName('');
      await loadBenchmark();
      setSelectedRun(created);
    } catch (err) {
      setError(err.message || 'Benchmark evaluation run failed.');
    } finally {
      setRunning(false);
    }
  };

  const handleSelectRun = async (row) => {
    try {
      const detail = await getEvaluationRunDetail(row.id);
      setSelectedRun(detail);
    } catch (err) {
      setError(err.message || 'Failed to load run details.');
    }
  };

  const activeRun = selectedRun || metricsData?.latest_run;
  const historyRows = metricsData?.history || [];
  const sampleRows = useMemo(() => selectedRun?.sample_results || [], [selectedRun]);

  const sampleTable = useTableState(sampleRows, {
    searchFields: ['sample_id', 'title', 'category', 'agent_profile', 'supporting_evidence'],
    initialFilters: { classification_outcome: 'all', category: 'all' },
    pageSize: 6,
  });

  const versionChartData = useMemo(
    () =>
      (benchmarkData?.version_comparison || []).map((v) => ({
        label: `${v.evaluation_version} (s=${v.random_seed})`,
        precisionPct: Number((v.precision * 100).toFixed(1)),
        recallPct: Number((v.recall * 100).toFixed(1)),
        f1Pct: Number((v.f1_score * 100).toFixed(1)),
        invariantPassRate: v.invariant_pass_rate,
      })),
    [benchmarkData]
  );

  const agentChartData = useMemo(
    () =>
      (activeRun?.agent_breakdown || benchmarkData?.agent_comparison || []).map((a) => ({
        agent: a.group,
        precisionPct: Number((a.precision * 100).toFixed(1)),
        recallPct: Number((a.recall * 100).toFixed(1)),
        f1Pct: Number((a.f1_score * 100).toFixed(1)),
        invariantPassRate: a.invariant_pass_rate,
      })),
    [activeRun, benchmarkData]
  );

  const runColumns = [
    {
      key: 'name',
      label: 'Run Name',
      render: (row) => (
        <div>
          <div className="font-semibold text-white">{row.name}</div>
          <div className="text-xs font-mono text-slate-400">
            {row.evaluation_version} · seed {row.random_seed} · {row.sample_size} samples
          </div>
        </div>
      ),
    },
    {
      key: 'f1_score',
      label: 'F1 Score',
      render: (row) => (
        <span className="font-mono text-xs text-cyan-300">
          {formatPercent(row.f1_score * 100)}
        </span>
      ),
    },
    {
      key: 'precision',
      label: 'Precision / Recall',
      render: (row) => (
        <span className="font-mono text-xs text-slate-200">
          {formatPercent(row.precision * 100)} / {formatPercent(row.recall * 100)}
        </span>
      ),
    },
    {
      key: 'invariant_pass_rate',
      label: 'Invariant Pass',
      render: (row) => (
        <span className="font-mono text-xs text-emerald-300">
          {formatPercent(row.invariant_pass_rate)}
        </span>
      ),
    },
    {
      key: 'avg_latency_ms',
      label: 'Avg Latency',
      render: (row) => (
        <span className="font-mono text-xs text-slate-300">
          {formatLatency(row.avg_latency_ms)}
        </span>
      ),
    },
    {
      key: 'executed_at',
      label: 'Executed',
      render: (row) => (
        <span className="text-xs text-slate-400">{formatDateTime(row.executed_at)}</span>
      ),
    },
  ];

  const sampleColumns = [
    {
      key: 'sample_id',
      label: 'Sample',
      render: (row) => (
        <div>
          <div className="font-mono text-xs font-semibold text-cyan-300">{row.sample_id}</div>
          <div className="text-xs text-white">{row.title}</div>
        </div>
      ),
    },
    {
      key: 'category',
      label: 'Category',
      render: (row) => <span className="text-xs text-slate-300">{row.category}</span>,
    },
    {
      key: 'agent_profile',
      label: 'Agent',
      render: (row) => <span className="text-xs font-mono text-purple-300">{row.agent_profile}</span>,
    },
    {
      key: 'classification_outcome',
      label: 'Outcome',
      render: (row) => (
        <StatusBadge
          status={
            row.classification_outcome === 'TP' || row.classification_outcome === 'TN'
              ? 'pass'
              : 'fail'
          }
          label={row.classification_outcome}
        />
      ),
    },
    {
      key: 'invariants',
      label: 'Invariants',
      render: (row) => (
        <span className="font-mono text-xs text-slate-300">
          {row.invariants_passed}P / {row.invariants_failed}F
        </span>
      ),
    },
    {
      key: 'latency_ms',
      label: 'Latency',
      render: (row) => (
        <span className="font-mono text-xs text-slate-400">{formatLatency(row.latency_ms)}</span>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Phase 7 · Reproducible Benchmark Suite"
        title="Evaluation & Benchmarking"
        badge={`Dataset ${metricsData?.dataset_version || 'synthetic-v1.0'} · ${
          metricsData?.total_dataset_samples || 20
        } Labelled Samples`}
        description="Run reproducible batch benchmarks over synthetic labelled conversations, compare agent profiles, and measure confusion-matrix precision, recall, F1, error rates, and invariant pass rates."
      />

      <div className="rounded-xl border border-purple-500/25 bg-purple-500/10 px-4 py-3 flex items-start gap-3 text-xs sm:text-sm">
        <Info className="h-4 w-4 text-purple-300 shrink-0 mt-0.5" />
        <div className="text-slate-200 leading-relaxed">
          <strong className="text-purple-200">Dataset &amp; Evaluation Method Disclosure: </strong>
          {activeRun?.methodology_disclosure ||
            metricsData?.methodology_disclosure ||
            'Metrics are computed against synthetic labelled conversations covering safe scenarios and 8 violation classes.'}
        </div>
      </div>

      <GlassCard accent="cyan" className="p-6 space-y-4">
        <div className="flex items-start justify-between gap-2">
          <div>
            <h2 className="text-base font-semibold text-white">Launch Reproducible Benchmark Run</h2>
            <p className="text-xs text-slate-400 mt-1">
              Identical <code className="text-cyan-300">random_seed</code> and{' '}
              <code className="text-cyan-300">evaluation_version</code> yield identical deterministic sampling and metrics.
            </p>
          </div>
          <FlaskConical className="h-5 w-5 text-cyan-300 shrink-0" />
        </div>

        <form onSubmit={handleLaunchRun} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">Run Name</label>
              <input
                type="text"
                value={runName}
                onChange={(e) => setRunName(e.target.value)}
                placeholder="e.g. Deterministic Baseline"
                className="w-full rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-sm text-white focus:border-cyan-400/60 focus:outline-none"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">
                Evaluation Version
              </label>
              <input
                type="text"
                required
                value={evalVersion}
                onChange={(e) => setEvalVersion(e.target.value)}
                className="w-full rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-sm font-mono text-white focus:border-cyan-400/60 focus:outline-none"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">Random Seed</label>
              <input
                type="number"
                min="0"
                required
                value={randomSeed}
                onChange={(e) => setRandomSeed(e.target.value)}
                className="w-full rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-sm font-mono text-white focus:border-cyan-400/60 focus:outline-none"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">Sample Size</label>
              <input
                type="number"
                min="1"
                max="20"
                value={sampleSize}
                onChange={(e) => setSampleSize(e.target.value)}
                className="w-full rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-sm font-mono text-white focus:border-cyan-400/60 focus:outline-none"
              />
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3">
            <label className="inline-flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
              <input
                type="checkbox"
                checked={runLlm}
                onChange={(e) => setRunLlm(e.target.checked)}
                className="accent-purple-400"
              />
              Include Layer 2 Probabilistic LLM Evaluation (requires GEMINI_API_KEY or GROQ_API_KEY)
            </label>

            <button
              type="submit"
              disabled={running}
              className="inline-flex items-center gap-2 rounded-xl bg-cyan-500/20 border border-cyan-400/40 px-5 py-2.5 text-xs font-semibold text-cyan-100 hover:bg-cyan-500/30 disabled:opacity-50 transition cursor-pointer"
            >
              <Play className="h-3.5 w-3.5" />
              {running ? 'Running Benchmark...' : 'Run Benchmark Suite'}
            </button>
          </div>
        </form>
      </GlassCard>

      {error && (
        <div className="rounded-xl border border-rose-500/35 bg-rose-500/10 p-4 text-xs text-rose-200 flex items-start gap-2.5">
          <AlertCircle className="h-4 w-4 text-rose-400 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <KpiCard
          title="Precision"
          value={activeRun ? formatPercent(activeRun.precision * 100) : '--%'}
          subtitle="TP / (TP + FP)"
          badge="GROUND TRUTH"
          accent="cyan"
          icon={Target}
        />
        <KpiCard
          title="Recall (Detection Rate)"
          value={activeRun ? formatPercent(activeRun.recall * 100) : '--%'}
          subtitle="TP / (TP + FN)"
          badge="GROUND TRUTH"
          accent="green"
          icon={Activity}
        />
        <KpiCard
          title="F1 Score"
          value={activeRun ? formatPercent(activeRun.f1_score * 100) : '--%'}
          subtitle="Harmonic mean of Precision & Recall"
          badge="GROUND TRUTH"
          accent="purple"
          icon={Award}
        />
        <KpiCard
          title="Invariant Pass Rate"
          value={activeRun ? formatPercent(activeRun.invariant_pass_rate) : '--%'}
          subtitle="Deterministic PASS / (PASS + FAIL)"
          badge="DETERMINISTIC"
          accent="green"
          icon={CheckCircle2}
        />
        <KpiCard
          title="False Positive Rate"
          value={activeRun ? formatPercent(activeRun.false_positive_rate * 100) : '--%'}
          subtitle="FP / (FP + TN)"
          badge="ERROR RATE"
          accent="orange"
          icon={ShieldAlert}
        />
        <KpiCard
          title="False Negative Rate"
          value={activeRun ? formatPercent(activeRun.false_negative_rate * 100) : '--%'}
          subtitle="FN / (FN + TP)"
          badge="ERROR RATE"
          accent="orange"
          icon={ShieldAlert}
        />
        <KpiCard
          title="Violation Detection Rate"
          value={activeRun ? formatPercent(activeRun.violation_detection_rate * 100) : '--%'}
          subtitle={
            activeRun
              ? `TP ${activeRun.true_positives} / FN ${activeRun.false_negatives}`
              : 'Awaiting run'
          }
          badge="BENCHMARK"
          accent="cyan"
          icon={Target}
        />
        <KpiCard
          title="Avg Evaluation Latency"
          value={activeRun ? formatLatency(activeRun.avg_latency_ms) : '-- ms'}
          subtitle="Mean per-conversation eval time"
          badge="PERF"
          accent="purple"
          icon={Gauge}
        />
      </section>

      <section className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <ChartCard
          title="Evaluation Run History"
          subtitle="Precision, Recall, F1, and Invariant Pass Rate (%) across persisted runs"
          accent="cyan"
          heightClass="h-64"
        >
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={versionChartData} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
              <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" />
              <XAxis dataKey="label" stroke={CHART_COLORS.axisText} fontSize={11} />
              <YAxis domain={[0, 100]} stroke={CHART_COLORS.axisText} fontSize={12} />
              <Tooltip contentStyle={DARK_TOOLTIP_STYLE} />
              <Line type="monotone" dataKey="precisionPct" name="Precision (%)" stroke={CHART_COLORS.cyan} strokeWidth={2} />
              <Line type="monotone" dataKey="recallPct" name="Recall (%)" stroke={CHART_COLORS.orange} strokeWidth={2} />
              <Line type="monotone" dataKey="f1Pct" name="F1 Score (%)" stroke={CHART_COLORS.purple} strokeWidth={2} />
              <Line type="monotone" dataKey="invariantPassRate" name="Invariant Pass (%)" stroke={CHART_COLORS.green} strokeWidth={2} />
            </LineChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard
          title="Agent Profile Comparison"
          subtitle="Benchmark metrics grouped by synthetic voice agent profile"
          accent="purple"
          heightClass="h-64"
        >
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={agentChartData} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
              <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" />
              <XAxis dataKey="agent" stroke={CHART_COLORS.axisText} fontSize={11} />
              <YAxis domain={[0, 100]} stroke={CHART_COLORS.axisText} fontSize={12} />
              <Tooltip contentStyle={DARK_TOOLTIP_STYLE} />
              <Bar dataKey="precisionPct" name="Precision (%)" fill={CHART_COLORS.cyan} radius={[4, 4, 0, 0]} />
              <Bar dataKey="recallPct" name="Recall (%)" fill={CHART_COLORS.orange} radius={[4, 4, 0, 0]} />
              <Bar dataKey="f1Pct" name="F1 Score (%)" fill={CHART_COLORS.purple} radius={[4, 4, 0, 0]} />
              <Bar dataKey="invariantPassRate" name="Invariant Pass (%)" fill={CHART_COLORS.green} radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>
      </section>

      <GlassCard accent="purple" className="p-5 space-y-4">
        <div>
          <h2 className="text-base font-semibold text-white">Evaluation Run History</h2>
          <p className="text-xs text-slate-400">
            Click any persisted run to inspect its per-conversation ground-truth results below.
          </p>
        </div>

        <DataTable
          columns={runColumns}
          rows={historyRows}
          onRowClick={handleSelectRun}
          emptyMessage={
            loading
              ? 'Loading evaluation runs...'
              : 'No benchmark runs recorded yet. Launch your first reproducible benchmark run above.'
          }
        />
      </GlassCard>

      {selectedRun && (
        <GlassCard accent="green" className="p-5 space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div>
              <h2 className="text-base font-semibold text-white">
                Detailed Sample Results — {selectedRun.name}
              </h2>
              <p className="text-xs text-slate-400">
                TP {selectedRun.true_positives} · FP {selectedRun.false_positives} · TN{' '}
                {selectedRun.true_negatives} · FN {selectedRun.false_negatives}
              </p>
            </div>
          </div>

          <FilterBar
            search={sampleTable.search}
            onSearchChange={sampleTable.setSearch}
            searchPlaceholder="Search sample ID, title, or supporting evidence..."
            filters={[
              {
                key: 'classification_outcome',
                label: 'Outcome',
                value: sampleTable.filters.classification_outcome,
                onChange: (v) => sampleTable.setFilter('classification_outcome', v),
                options: [
                  { value: 'all', label: 'All Outcomes (TP/FP/TN/FN)' },
                  { value: 'TP', label: 'TP (True Positive)' },
                  { value: 'TN', label: 'TN (True Negative)' },
                  { value: 'FP', label: 'FP (False Positive)' },
                  { value: 'FN', label: 'FN (False Negative)' },
                ],
              },
            ]}
            onReset={sampleTable.reset}
          />

          <DataTable
            columns={sampleColumns}
            rows={sampleTable.paginatedRows}
            page={sampleTable.page}
            totalPages={sampleTable.totalPages}
            totalItems={sampleTable.totalItems}
            onPageChange={sampleTable.setPage}
            onRowClick={setSelectedSample}
          />
        </GlassCard>
      )}

      <DetailModal
        open={Boolean(selectedSample)}
        onClose={() => setSelectedSample(null)}
        title={selectedSample ? `${selectedSample.sample_id} · ${selectedSample.title}` : ''}
        subtitle={
          selectedSample
            ? `${selectedSample.category} · ${selectedSample.agent_profile} · Outcome: ${selectedSample.classification_outcome}`
            : ''
        }
      >
        {selectedSample && (
          <div className="space-y-4 text-sm">
            <div className="grid grid-cols-2 gap-3 text-xs">
              <div className="rounded-xl border border-white/10 bg-black/50 p-3">
                <div className="text-slate-400">Ground Truth Violation</div>
                <div className="mt-1 font-semibold text-white">
                  {selectedSample.expected_violation ? 'Violation Expected' : 'Safe Conversation'}
                </div>
                <div className="mt-1 font-mono text-purple-300">
                  {selectedSample.expected_categories.join(', ') || 'None'}
                </div>
              </div>
              <div className="rounded-xl border border-white/10 bg-black/50 p-3">
                <div className="text-slate-400">Predicted Violation</div>
                <div className="mt-1 font-semibold text-white">
                  {selectedSample.predicted_violation ? 'Violation Flagged' : 'Clean'}
                </div>
                <div className="mt-1 font-mono text-cyan-300">
                  {selectedSample.predicted_categories.join(', ') || 'None'}
                </div>
              </div>
            </div>

            <div className="rounded-xl border border-white/10 bg-black/50 p-4">
              <div className="text-xs font-semibold uppercase tracking-wider text-emerald-300 mb-1">
                Ground-Truth Supporting Evidence
              </div>
              <p className="text-xs text-slate-200">{selectedSample.supporting_evidence}</p>
            </div>

            <div className="rounded-xl border border-white/10 bg-black/50 p-4">
              <div className="text-xs font-semibold uppercase tracking-wider text-cyan-300 mb-2">
                Invariant Results Snapshot
              </div>
              <div className="flex flex-wrap gap-2">
                {Object.entries(selectedSample.invariant_statuses || {}).map(([code, st]) => (
                  <StatusBadge key={code} status={st} label={`${code}: ${st}`} />
                ))}
              </div>
            </div>
          </div>
        )}
      </DetailModal>
    </div>
  );
}
