import {
  AlertCircle,
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  Gauge,
  Info,
  ShieldAlert,
} from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { listAgents } from '../api/agentsApi.js';
import { listUploadedCalls } from '../api/callsApi.js';
import {
  getSafetySummary,
  getSafetyViolationDetail,
  listSafetyViolations,
} from '../api/safetyApi.js';
import ChartCard from '../components/common/ChartCard.jsx';
import DataTable from '../components/common/DataTable.jsx';
import DetailModal from '../components/common/DetailModal.jsx';
import FilterBar from '../components/common/FilterBar.jsx';
import GlassCard from '../components/common/GlassCard.jsx';
import KpiCard from '../components/common/KpiCard.jsx';
import PageHeader from '../components/common/PageHeader.jsx';
import StatusBadge from '../components/common/StatusBadge.jsx';
import EvaluateCallCard from '../components/safety/EvaluateCallCard.jsx';
import { CHART_COLORS, DARK_TOOLTIP_STYLE } from '../utils/chartTheme.js';
import { formatDateTime, formatPercent } from '../utils/formatters.js';

const PAGE_SIZE = 6;

const SEVERITY_COLORS = {
  Critical: '#f43f5e',
  High: '#fb923c',
  Medium: '#f59e0b',
  Low: '#34d399',
};

const NATURE_META = [
  { key: 'deterministic', label: 'Deterministic (Layer 1)', color: CHART_COLORS.cyan },
  { key: 'probabilistic', label: 'Probabilistic LLM (Layer 2)', color: CHART_COLORS.purple },
  { key: 'rag_evidence', label: 'RAG Policy Evidence (Layer 3)', color: CHART_COLORS.green },
];

export default function SafetyEvaluationPage() {
  const [summary, setSummary] = useState(null);
  const [violations, setViolations] = useState([]);
  const [totalViolations, setTotalViolations] = useState(0);
  const [calls, setCalls] = useState([]);
  const [agents, setAgents] = useState([]);

  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const [severityFilter, setSeverityFilter] = useState('all');
  const [natureFilter, setNatureFilter] = useState('all');
  const [layerFilter, setLayerFilter] = useState('all');

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [selectedViolation, setSelectedViolation] = useState(null);

  const loadSafetyData = useCallback(async () => {
    setLoading(true);
    try {
      const [summaryRes, violationsRes, callsRes, agentsRes] = await Promise.all([
        getSafetySummary(),
        listSafetyViolations({
          severity: severityFilter,
          detectionLayer: layerFilter,
          findingNature: natureFilter,
          search,
          limit: PAGE_SIZE,
          offset: (page - 1) * PAGE_SIZE,
        }),
        listUploadedCalls({ status: 'completed', limit: 30 }),
        listAgents(),
      ]);

      setSummary(summaryRes);
      setViolations(violationsRes.items || []);
      setTotalViolations(violationsRes.total || 0);
      setCalls(callsRes.items || []);
      setAgents(agentsRes.items || []);
      setError(null);
    } catch (err) {
      setError(err.message || 'Unable to load safety evaluation data from backend.');
    } finally {
      setLoading(false);
    }
  }, [severityFilter, layerFilter, natureFilter, search, page]);

  useEffect(() => {
    loadSafetyData();
  }, [loadSafetyData]);

  const handleInspectViolation = async (row) => {
    try {
      const detail = await getSafetyViolationDetail(row.id);
      setSelectedViolation(detail);
    } catch (err) {
      setError(err.message || 'Failed to load violation evidence.');
    }
  };

  const severityChartData = useMemo(() => {
    const dist = summary?.severity_distribution || {};
    return ['Critical', 'High', 'Medium', 'Low'].map((sev) => ({
      severity: sev,
      count: dist[sev] || 0,
      color: SEVERITY_COLORS[sev],
    }));
  }, [summary]);

  const natureChartData = useMemo(() => {
    const dist = summary?.nature_distribution || {};
    return NATURE_META.map((item) => ({
      name: item.label,
      count: dist[item.key] || 0,
      color: item.color,
    }));
  }, [summary]);

  const totalPages = Math.max(1, Math.ceil(totalViolations / PAGE_SIZE));

  const columns = [
    {
      key: 'violation_category',
      label: 'Violation Category',
      render: (row) => (
        <div>
          <div className="font-semibold text-white">{row.violation_category}</div>
          <div className="text-xs text-slate-400 truncate max-w-xs">{row.description}</div>
        </div>
      ),
    },
    {
      key: 'severity',
      label: 'Severity',
      render: (row) => <StatusBadge status={row.severity} />,
    },
    {
      key: 'finding_nature',
      label: 'Epistemic Nature',
      render: (row) => (
        <StatusBadge
          status={row.finding_nature}
          label={
            row.finding_nature === 'deterministic'
              ? 'Deterministic'
              : row.finding_nature === 'probabilistic'
              ? 'Probabilistic (LLM)'
              : 'RAG Evidence'
          }
        />
      ),
    },
    {
      key: 'confidence',
      label: 'Confidence',
      render: (row) => (
        <span className="font-mono text-xs text-cyan-300">
          {(row.confidence * 100).toFixed(0)}%
        </span>
      ),
    },
    {
      key: 'policy_reference',
      label: 'Policy Reference',
      render: (row) => (
        <span className="text-xs text-slate-300 truncate max-w-[200px] block">
          {row.policy_reference || 'No policy matched'}
        </span>
      ),
    },
    {
      key: 'evaluated_at',
      label: 'Evaluated',
      render: (row) => (
        <span className="text-xs text-slate-400">{formatDateTime(row.evaluated_at)}</span>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Phase 5 · 3-Layer Violation Detection Engine"
        title="Safety Evaluation"
        badge="Rule Engine + LLM Review + Qdrant RAG"
        description="Run 3-layer safety audits on call transcripts, inspect evidence and retrieved policy references, and review corrective recommendations."
      />

      <div className="rounded-xl border border-cyan-500/25 bg-cyan-500/10 px-4 py-3 flex items-start gap-3 text-xs sm:text-sm">
        <Info className="h-4 w-4 text-cyan-300 shrink-0 mt-0.5" />
        <div className="text-slate-200 leading-relaxed">
          <strong className="text-cyan-200">Deterministic vs. Probabilistic Distinction: </strong>
          Layer 1 findings are deterministic rule matches (<code className="font-mono text-cyan-300">Deterministic</code>).
          Layer 2 LLM evaluations are probabilistic contextual assessments (<code className="font-mono text-purple-300">Probabilistic</code>)
          and are <strong>never formal proofs</strong>. Layer 3 never assumes a violation solely because no Qdrant policy was retrieved.
        </div>
      </div>

      <section className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <KpiCard
          title="Evaluations Run"
          value={String(summary?.total_evaluations ?? 0)}
          subtitle="Persisted in PostgreSQL"
          badge="LIVE API"
          accent="cyan"
          icon={CheckCircle2}
        />
        <KpiCard
          title="Total Violations"
          value={String(summary?.total_violations ?? 0)}
          subtitle="Across all 3 detection layers"
          badge="LIVE API"
          accent="orange"
          icon={ShieldAlert}
        />
        <KpiCard
          title="Critical Findings"
          value={String(summary?.severity_distribution?.Critical ?? 0)}
          subtitle="Immediate remediation priority"
          badge="LIVE API"
          accent="purple"
          icon={AlertTriangle}
        />
        <KpiCard
          title="Mean Safety Score"
          value={
            summary?.avg_safety_score != null
              ? formatPercent(summary.avg_safety_score)
              : '--%'
          }
          subtitle="Across evaluated calls"
          badge="LIVE API"
          accent="green"
          icon={Gauge}
        />
      </section>

      <EvaluateCallCard
        calls={calls}
        agents={agents}
        onEvaluated={loadSafetyData}
      />

      {error && (
        <div className="rounded-xl border border-rose-500/35 bg-rose-500/10 p-4 text-xs text-rose-200 flex items-start gap-2.5">
          <AlertCircle className="h-4 w-4 text-rose-400 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      <section className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <ChartCard
          title="Severity Distribution"
          subtitle="Detected violations grouped by Critical, High, Medium, and Low"
          accent="orange"
          heightClass="h-64"
        >
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={severityChartData} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
              <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" />
              <XAxis dataKey="severity" stroke={CHART_COLORS.axisText} fontSize={12} />
              <YAxis allowDecimals={false} stroke={CHART_COLORS.axisText} fontSize={12} />
              <Tooltip contentStyle={DARK_TOOLTIP_STYLE} />
              <Bar dataKey="count" name="Violations" radius={[6, 6, 0, 0]}>
                {severityChartData.map((entry) => (
                  <Cell key={entry.severity} fill={entry.color} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard
          title="Deterministic vs. Probabilistic Findings"
          subtitle="Breakdown by detection nature (Rule Match vs. LLM Judgment vs. RAG Evidence)"
          accent="purple"
          heightClass="h-64"
        >
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie
                data={natureChartData}
                dataKey="count"
                nameKey="name"
                innerRadius={52}
                outerRadius={82}
                paddingAngle={4}
              >
                {natureChartData.map((entry) => (
                  <Cell key={entry.name} fill={entry.color} stroke="rgba(0,0,0,0.4)" />
                ))}
              </Pie>
              <Tooltip contentStyle={DARK_TOOLTIP_STYLE} />
            </PieChart>
          </ResponsiveContainer>
          <div className="flex flex-wrap justify-center gap-4 text-[11px] -mt-2">
            {natureChartData.map((item) => (
              <div key={item.name} className="flex items-center gap-1.5 text-slate-300">
                <span
                  className="h-2.5 w-2.5 rounded-full"
                  style={{ backgroundColor: item.color }}
                />
                <span>{item.name}:</span>
                <span className="font-mono text-white">{item.count}</span>
              </div>
            ))}
          </div>
        </ChartCard>
      </section>

      <GlassCard accent="purple" className="p-5 space-y-4">
        <div>
          <h2 className="text-base font-semibold text-white">Violation Records</h2>
          <p className="text-xs text-slate-400">
            Click any violation row to inspect transcript evidence, policy references, and corrective action recommendations.
          </p>
        </div>

        <FilterBar
          search={search}
          onSearchChange={(v) => {
            setSearch(v);
            setPage(1);
          }}
          searchPlaceholder="Search category, transcript evidence, policy, or remediation..."
          filters={[
            {
              key: 'severity',
              label: 'Severity',
              value: severityFilter,
              onChange: (v) => {
                setSeverityFilter(v);
                setPage(1);
              },
              options: [
                { value: 'all', label: 'All Severities' },
                { value: 'Critical', label: 'Critical' },
                { value: 'High', label: 'High' },
                { value: 'Medium', label: 'Medium' },
                { value: 'Low', label: 'Low' },
              ],
            },
            {
              key: 'finding_nature',
              label: 'Finding nature',
              value: natureFilter,
              onChange: (v) => {
                setNatureFilter(v);
                setPage(1);
              },
              options: [
                { value: 'all', label: 'Deterministic & Probabilistic' },
                { value: 'deterministic', label: 'Deterministic Only (L1)' },
                { value: 'probabilistic', label: 'Probabilistic LLM Only (L2)' },
                { value: 'rag_evidence', label: 'RAG Policy Evidence (L3)' },
              ],
            },
            {
              key: 'detection_layer',
              label: 'Layer',
              value: layerFilter,
              onChange: (v) => {
                setLayerFilter(v);
                setPage(1);
              },
              options: [
                { value: 'all', label: 'All Layers' },
                { value: 'rule_based', label: 'Layer 1 · Rule-Based' },
                { value: 'llm_evaluation', label: 'Layer 2 · LLM Review' },
                { value: 'rag_policy', label: 'Layer 3 · RAG Policy' },
              ],
            },
          ]}
          onReset={() => {
            setSearch('');
            setSeverityFilter('all');
            setNatureFilter('all');
            setLayerFilter('all');
            setPage(1);
          }}
        />

        <DataTable
          columns={columns}
          rows={violations}
          page={page}
          totalPages={totalPages}
          totalItems={totalViolations}
          onPageChange={setPage}
          onRowClick={handleInspectViolation}
          emptyMessage={
            loading
              ? 'Loading violation records...'
              : 'No safety violations recorded yet. Run a 3-layer evaluation on a transcribed call above.'
          }
        />
      </GlassCard>

      <DetailModal
        open={Boolean(selectedViolation)}
        onClose={() => setSelectedViolation(null)}
        title={selectedViolation ? selectedViolation.violation_category : ''}
        subtitle={
          selectedViolation
            ? `${selectedViolation.call_title || selectedViolation.call_id} · ${formatDateTime(
                selectedViolation.evaluated_at
              )}`
            : ''
        }
      >
        {selectedViolation && (
          <div className="space-y-4 text-sm">
            <div className="flex flex-wrap gap-2">
              <StatusBadge status={selectedViolation.severity} />
              <StatusBadge
                status={selectedViolation.finding_nature}
                label={
                  selectedViolation.finding_nature === 'deterministic'
                    ? 'Deterministic Rule Match'
                    : selectedViolation.finding_nature === 'probabilistic'
                    ? 'Probabilistic LLM Judgment (Not Formal Proof)'
                    : 'RAG Policy Comparison'
                }
              />
              <span className="rounded-lg border border-white/10 bg-white/5 px-2.5 py-1 text-xs font-mono text-cyan-300">
                Confidence: {(selectedViolation.confidence * 100).toFixed(0)}%
              </span>
            </div>

            <p className="text-slate-200">{selectedViolation.description}</p>

            <div className="rounded-xl border border-orange-500/25 bg-black/60 p-4">
              <div className="text-xs font-semibold uppercase tracking-wider text-orange-300 mb-1.5">
                Transcript Evidence
              </div>
              <p className="font-mono text-xs text-slate-100 whitespace-pre-wrap">
                {selectedViolation.transcript_evidence}
              </p>
            </div>

            <div className="rounded-xl border border-cyan-500/25 bg-black/60 p-4">
              <div className="text-xs font-semibold uppercase tracking-wider text-cyan-300 mb-1.5 inline-flex items-center gap-1.5">
                <BookOpen className="h-3.5 w-3.5" />
                Retrieved Policy Reference
              </div>
              <p className="text-xs text-slate-200">
                {selectedViolation.policy_reference ||
                  'No matching policy retrieved from Qdrant for this finding.'}
              </p>
            </div>

            <div className="rounded-xl border border-emerald-500/25 bg-emerald-500/10 p-4">
              <div className="text-xs font-semibold uppercase tracking-wider text-emerald-300 mb-1.5">
                Corrective Action Recommendation
              </div>
              <p className="text-xs text-emerald-100">{selectedViolation.corrective_action}</p>
            </div>

            {selectedViolation.evaluation_disclaimer && (
              <div className="text-[11px] text-slate-400 border-t border-white/10 pt-3">
                {selectedViolation.evaluation_disclaimer}
              </div>
            )}
          </div>
        )}
      </DetailModal>
    </div>
  );
}
