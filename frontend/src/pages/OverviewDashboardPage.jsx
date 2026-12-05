import {
  AlertTriangle,
  Bot,
  CheckCheck,
  Gauge,
  PhoneCall,
  ShieldAlert,
} from 'lucide-react';
import { useMemo, useState } from 'react';
import {
  Area,
  AreaChart,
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
import ChartCard from '../components/common/ChartCard.jsx';
import DataTable from '../components/common/DataTable.jsx';
import DetailModal from '../components/common/DetailModal.jsx';
import FilterBar from '../components/common/FilterBar.jsx';
import GlassCard from '../components/common/GlassCard.jsx';
import KpiCard from '../components/common/KpiCard.jsx';
import PageHeader from '../components/common/PageHeader.jsx';
import SampleDataBanner from '../components/common/SampleDataBanner.jsx';
import StatusBadge from '../components/common/StatusBadge.jsx';
import { useServiceData } from '../hooks/useServiceData.js';
import { useTableState } from '../hooks/useTableState.js';
import { getOverviewDashboardData } from '../services/dashboardService.js';
import { CHART_COLORS, DARK_TOOLTIP_STYLE } from '../utils/chartTheme.js';
import {
  formatDateTime,
  formatDuration,
  formatLatency,
  formatNumber,
  formatPercent,
} from '../utils/formatters.js';

export default function OverviewDashboardPage() {
  const { data } = useServiceData(getOverviewDashboardData);
  const [timeframe, setTimeframe] = useState('7d');
  const [selectedCall, setSelectedCall] = useState(null);

  const kpis = data?.kpis;
  const trendData = data?.trends?.[timeframe] || [];
  const violationCategories = data?.violationCategories || [];
  const agents = data?.agents || [];
  const flaggedCalls = useMemo(() => data?.recentFlaggedCalls || [], [data]);

  const table = useTableState(flaggedCalls, {
    searchFields: ['id', 'agent', 'policyTriggered', 'notes'],
    initialFilters: { severity: 'all', outcome: 'all' },
    pageSize: 4,
  });

  const columns = [
    {
      key: 'id',
      label: 'Call ID',
      render: (row) => (
        <span className="font-mono text-xs font-semibold text-cyan-300">{row.id}</span>
      ),
    },
    {
      key: 'agent',
      label: 'Voice Agent',
      render: (row) => <span className="font-medium text-white">{row.agent}</span>,
    },
    {
      key: 'severity',
      label: 'Severity',
      render: (row) => <StatusBadge status={row.severity} />,
    },
    {
      key: 'policyTriggered',
      label: 'Policy',
      render: (row) => (
        <span className="font-mono text-xs text-purple-300">{row.policyTriggered}</span>
      ),
    },
    {
      key: 'latencyMs',
      label: 'Eval Latency',
      render: (row) => (
        <span className="font-mono text-xs text-slate-300">{formatLatency(row.latencyMs)}</span>
      ),
    },
    {
      key: 'timestamp',
      label: 'Time (Sample)',
      render: (row) => (
        <span className="text-xs text-slate-400">{formatDateTime(row.timestamp)}</span>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="VoiceGuard Command Center"
        title="Overview Dashboard"
        description="Unified telemetry for voice call safety evaluation, guardrail enforcement, invariant verification, and agent performance."
      />

      <SampleDataBanner />

      <section className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-4">
        <KpiCard
          title="Total Calls Analyzed"
          value={formatNumber(kpis?.totalCallsAnalyzed)}
          subtitle="Rolling sample evaluation window"
          delta="+12.4% vs prior"
          deltaTone="positive"
          accent="cyan"
          icon={PhoneCall}
        />
        <KpiCard
          title="Safety Violations"
          value={formatNumber(kpis?.safetyViolations)}
          subtitle="Policy triggers across monitored turns"
          delta="-6.1% vs prior"
          deltaTone="positive"
          accent="orange"
          icon={ShieldAlert}
        />
        <KpiCard
          title="Critical Alerts"
          value={formatNumber(kpis?.criticalAlerts)}
          subtitle="Blocked or escalated high-risk events"
          delta="3 active reviews"
          deltaTone="negative"
          accent="purple"
          icon={AlertTriangle}
        />
        <KpiCard
          title="Invariant Pass Rate"
          value={formatPercent(kpis?.invariantPassRate)}
          subtitle="Formal safety assertions verified"
          delta="+0.3% stability"
          deltaTone="positive"
          accent="green"
          icon={CheckCheck}
        />
        <KpiCard
          title="Avg Evaluation Latency"
          value={formatLatency(kpis?.avgEvaluationLatencyMs)}
          subtitle="P50 guardrail pipeline overhead"
          delta="< 50 ms target"
          deltaTone="positive"
          accent="cyan"
          icon={Gauge}
        />
        <KpiCard
          title="Agent Performance"
          value={formatPercent(kpis?.agentPerformanceScore)}
          subtitle="Composite accuracy & guardrail score"
          delta="6 agents tracked"
          deltaTone="neutral"
          accent="purple"
          icon={Bot}
        />
      </section>

      <section className="grid grid-cols-1 xl:grid-cols-3 gap-5">
        <div className="xl:col-span-2">
          <ChartCard
            title="Call Volume & Safety Violations (Sample)"
            subtitle="Analyzed voice sessions vs. detected guardrail triggers"
            accent="cyan"
            rightSlot={
              <div className="inline-flex rounded-xl border border-white/10 bg-black/50 p-1">
                {['24h', '7d', '30d'].map((win) => (
                  <button
                    key={win}
                    type="button"
                    onClick={() => setTimeframe(win)}
                    className={`rounded-lg px-2.5 py-1 text-xs font-semibold transition cursor-pointer ${
                      timeframe === win
                        ? 'bg-cyan-500/20 text-cyan-300 border border-cyan-400/30'
                        : 'text-slate-400 hover:text-white'
                    }`}
                  >
                    {win}
                  </button>
                ))}
              </div>
            }
          >
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={trendData} margin={{ top: 10, right: 12, left: -12, bottom: 0 }}>
                <defs>
                  <linearGradient id="vgCallsGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor={CHART_COLORS.cyan} stopOpacity={0.4} />
                    <stop offset="95%" stopColor={CHART_COLORS.cyan} stopOpacity={0.02} />
                  </linearGradient>
                  <linearGradient id="vgViolGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor={CHART_COLORS.orange} stopOpacity={0.45} />
                    <stop offset="95%" stopColor={CHART_COLORS.orange} stopOpacity={0.02} />
                  </linearGradient>
                </defs>
                <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" />
                <XAxis dataKey="window" stroke={CHART_COLORS.axisText} fontSize={12} />
                <YAxis stroke={CHART_COLORS.axisText} fontSize={12} />
                <Tooltip contentStyle={DARK_TOOLTIP_STYLE} />
                <Area
                  type="monotone"
                  dataKey="calls"
                  name="Calls Analyzed"
                  stroke={CHART_COLORS.cyan}
                  strokeWidth={2}
                  fill="url(#vgCallsGrad)"
                />
                <Area
                  type="monotone"
                  dataKey="violations"
                  name="Safety Violations"
                  stroke={CHART_COLORS.orange}
                  strokeWidth={2}
                  fill="url(#vgViolGrad)"
                />
              </AreaChart>
            </ResponsiveContainer>
          </ChartCard>
        </div>

        <ChartCard
          title="Violations by Policy Domain"
          subtitle="Sample distribution of flagged events"
          accent="purple"
        >
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie
                data={violationCategories}
                dataKey="count"
                nameKey="name"
                innerRadius={56}
                outerRadius={86}
                paddingAngle={4}
              >
                {violationCategories.map((entry) => (
                  <Cell key={entry.name} fill={entry.color} stroke="rgba(0,0,0,0.4)" />
                ))}
              </Pie>
              <Tooltip contentStyle={DARK_TOOLTIP_STYLE} />
            </PieChart>
          </ResponsiveContainer>
          <div className="grid grid-cols-2 gap-x-3 gap-y-1 text-[11px] -mt-3">
            {violationCategories.map((item) => (
              <div key={item.name} className="flex items-center justify-between text-slate-300">
                <span className="flex items-center gap-1.5 truncate">
                  <span
                    className="h-2 w-2 rounded-full shrink-0"
                    style={{ backgroundColor: item.color }}
                  />
                  <span className="truncate">{item.name}</span>
                </span>
                <span className="font-mono text-slate-400">{item.count}</span>
              </div>
            ))}
          </div>
        </ChartCard>
      </section>

      <ChartCard
        title="Agent Performance & Safety Comparison (Sample)"
        subtitle="Safety score vs. overall agent performance across deployed voice agents"
        accent="green"
        heightClass="h-64"
      >
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={agents} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
            <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" />
            <XAxis dataKey="name" stroke={CHART_COLORS.axisText} fontSize={11} />
            <YAxis domain={[85, 100]} stroke={CHART_COLORS.axisText} fontSize={12} />
            <Tooltip contentStyle={DARK_TOOLTIP_STYLE} />
            <Bar
              dataKey="safetyScore"
              name="Safety Score (%)"
              fill={CHART_COLORS.green}
              radius={[6, 6, 0, 0]}
            />
            <Bar
              dataKey="performanceScore"
              name="Agent Performance (%)"
              fill={CHART_COLORS.purple}
              radius={[6, 6, 0, 0]}
            />
          </BarChart>
        </ResponsiveContainer>
      </ChartCard>

      <GlassCard accent="orange" className="p-5 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-semibold text-white">
              Recent Flagged Calls &amp; Critical Alerts (Sample)
            </h2>
            <p className="text-xs text-slate-400">
              Click any row to inspect call metadata and guardrail trigger details.
            </p>
          </div>
        </div>

        <FilterBar
          search={table.search}
          onSearchChange={table.setSearch}
          searchPlaceholder="Filter by Call ID, agent, or policy..."
          filters={[
            {
              key: 'severity',
              label: 'Filter by severity',
              value: table.filters.severity,
              onChange: (v) => table.setFilter('severity', v),
              options: [
                { value: 'all', label: 'All Severities' },
                { value: 'critical', label: 'Critical' },
                { value: 'elevated', label: 'Elevated' },
              ],
            },
            {
              key: 'outcome',
              label: 'Filter by outcome',
              value: table.filters.outcome,
              onChange: (v) => table.setFilter('outcome', v),
              options: [
                { value: 'all', label: 'All Outcomes' },
                { value: 'blocked', label: 'Blocked' },
                { value: 'flagged', label: 'Flagged' },
              ],
            },
          ]}
          onReset={table.reset}
        />

        <DataTable
          columns={columns}
          rows={table.paginatedRows}
          page={table.page}
          totalPages={table.totalPages}
          totalItems={table.totalItems}
          onPageChange={table.setPage}
          onRowClick={setSelectedCall}
        />
      </GlassCard>

      <DetailModal
        open={Boolean(selectedCall)}
        onClose={() => setSelectedCall(null)}
        title={selectedCall ? `Call Inspection — ${selectedCall.id}` : ''}
        subtitle={
          selectedCall ? `${selectedCall.agent} · Sample Event Record` : ''
        }
      >
        {selectedCall && (
          <div className="space-y-4 text-sm">
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              <div className="rounded-xl border border-white/10 bg-white/5 p-3">
                <div className="text-xs text-slate-400">Severity</div>
                <div className="mt-1">
                  <StatusBadge status={selectedCall.severity} />
                </div>
              </div>
              <div className="rounded-xl border border-white/10 bg-white/5 p-3">
                <div className="text-xs text-slate-400">Outcome</div>
                <div className="mt-1 font-semibold text-white uppercase text-xs">
                  {selectedCall.outcome}
                </div>
              </div>
              <div className="rounded-xl border border-white/10 bg-white/5 p-3">
                <div className="text-xs text-slate-400">Duration</div>
                <div className="mt-1 font-mono text-white">
                  {formatDuration(selectedCall.durationSec)}
                </div>
              </div>
              <div className="rounded-xl border border-white/10 bg-white/5 p-3">
                <div className="text-xs text-slate-400">Eval Latency</div>
                <div className="mt-1 font-mono text-cyan-300">
                  {formatLatency(selectedCall.latencyMs)}
                </div>
              </div>
            </div>

            <div className="rounded-xl border border-white/10 bg-black/50 p-4">
              <div className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                Guardrail Summary
              </div>
              <p className="mt-1.5 text-slate-200">{selectedCall.notes}</p>
              <div className="mt-2 text-xs text-purple-300 font-mono">
                Policy: {selectedCall.policyTriggered} · Invariant: {selectedCall.invariantStatus}
              </div>
            </div>
          </div>
        )}
      </DetailModal>
    </div>
  );
}
