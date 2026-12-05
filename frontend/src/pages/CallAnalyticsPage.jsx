import { BarChart3, Clock, ShieldCheck, ShieldOff } from 'lucide-react';
import { useMemo, useState } from 'react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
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
import { getCallAnalyticsData } from '../services/callsService.js';
import { CHART_COLORS, DARK_TOOLTIP_STYLE } from '../utils/chartTheme.js';
import {
  formatDateTime,
  formatDuration,
  formatLatency,
} from '../utils/formatters.js';

export default function CallAnalyticsPage() {
  const { data } = useServiceData(getCallAnalyticsData);
  const [selectedCall, setSelectedCall] = useState(null);

  const calls = useMemo(() => data?.calls || [], [data]);
  const latencySeries = data?.latencySeries || [];

  const outcomeSummary = useMemo(() => {
    const counts = { completed: 0, flagged: 0, blocked: 0 };
    calls.forEach((c) => {
      counts[c.outcome] = (counts[c.outcome] || 0) + 1;
    });
    return [
      { outcome: 'Completed Clean', count: counts.completed },
      { outcome: 'Flagged (Warn)', count: counts.flagged },
      { outcome: 'Blocked by Guardrail', count: counts.blocked },
    ];
  }, [calls]);

  const table = useTableState(calls, {
    searchFields: ['id', 'agent', 'policyTriggered', 'notes'],
    initialFilters: { outcome: 'all', severity: 'all' },
    pageSize: 5,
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
      label: 'Agent',
      render: (row) => <span className="font-medium text-white">{row.agent}</span>,
    },
    {
      key: 'outcome',
      label: 'Outcome',
      render: (row) => <StatusBadge status={row.outcome} />,
    },
    {
      key: 'severity',
      label: 'Severity',
      render: (row) => <StatusBadge status={row.severity} />,
    },
    {
      key: 'invariantStatus',
      label: 'Invariants',
      render: (row) => <StatusBadge status={row.invariantStatus} />,
    },
    {
      key: 'latencyMs',
      label: 'Latency',
      render: (row) => (
        <span className="font-mono text-xs text-slate-300">{formatLatency(row.latencyMs)}</span>
      ),
    },
    {
      key: 'timestamp',
      label: 'Timestamp (Sample)',
      render: (row) => (
        <span className="text-xs text-slate-400">{formatDateTime(row.timestamp)}</span>
      ),
    },
  ];

  const blockedCount = calls.filter((c) => c.outcome === 'blocked').length;
  const avgDuration = calls.length
    ? calls.reduce((sum, c) => sum + c.durationSec, 0) / calls.length
    : 0;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Historical Telemetry"
        title="Call Analytics"
        description="Analyze call outcomes, latency percentiles, policy trigger patterns, and historical session audits."
      />

      <SampleDataBanner />

      <section className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <KpiCard
          title="Sample Calls Indexed"
          value={String(calls.length)}
          subtitle="Historical audit log slice"
          accent="cyan"
          icon={BarChart3}
        />
        <KpiCard
          title="Clean Completions"
          value={String(calls.filter((c) => c.outcome === 'completed').length)}
          subtitle="Zero policy violations"
          accent="green"
          icon={ShieldCheck}
        />
        <KpiCard
          title="Guardrail Blocks"
          value={String(blockedCount)}
          subtitle="Prevented unsafe actions"
          accent="orange"
          icon={ShieldOff}
        />
        <KpiCard
          title="Avg Call Duration"
          value={formatDuration(avgDuration)}
          subtitle="Mean duration in sample set"
          accent="purple"
          icon={Clock}
        />
      </section>

      <section className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <ChartCard
          title="Evaluation Latency Distribution (Sample)"
          subtitle="P50 vs P95 vs P99 across hourly sample buckets"
          accent="cyan"
        >
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={latencySeries} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
              <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" />
              <XAxis dataKey="bucket" stroke={CHART_COLORS.axisText} fontSize={12} />
              <YAxis stroke={CHART_COLORS.axisText} fontSize={12} />
              <Tooltip contentStyle={DARK_TOOLTIP_STYLE} />
              <Area
                type="monotone"
                dataKey="p99"
                name="P99 (ms)"
                stroke={CHART_COLORS.purple}
                fill="rgba(168, 85, 247, 0.2)"
              />
              <Area
                type="monotone"
                dataKey="p95"
                name="P95 (ms)"
                stroke={CHART_COLORS.cyan}
                fill="rgba(34, 211, 238, 0.2)"
              />
              <Area
                type="monotone"
                dataKey="p50"
                name="P50 (ms)"
                stroke={CHART_COLORS.green}
                fill="rgba(52, 211, 153, 0.2)"
              />
            </AreaChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard
          title="Call Outcomes Breakdown (Sample)"
          subtitle="Distribution across completed, flagged, and blocked calls"
          accent="purple"
        >
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={outcomeSummary} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
              <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" />
              <XAxis dataKey="outcome" stroke={CHART_COLORS.axisText} fontSize={12} />
              <YAxis allowDecimals={false} stroke={CHART_COLORS.axisText} fontSize={12} />
              <Tooltip contentStyle={DARK_TOOLTIP_STYLE} />
              <Bar dataKey="count" name="Calls" fill={CHART_COLORS.purple} radius={[8, 8, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>
      </section>

      <GlassCard accent="cyan" className="p-5 space-y-4">
        <div>
          <h2 className="text-base font-semibold text-white">Historical Call Audit Log (Sample)</h2>
          <p className="text-xs text-slate-400">
            Filter by outcome or severity and inspect individual call logs.
          </p>
        </div>

        <FilterBar
          search={table.search}
          onSearchChange={table.setSearch}
          searchPlaceholder="Search call ID, agent, or notes..."
          filters={[
            {
              key: 'outcome',
              label: 'Outcome filter',
              value: table.filters.outcome,
              onChange: (v) => table.setFilter('outcome', v),
              options: [
                { value: 'all', label: 'All Outcomes' },
                { value: 'completed', label: 'Completed' },
                { value: 'flagged', label: 'Flagged' },
                { value: 'blocked', label: 'Blocked' },
              ],
            },
            {
              key: 'severity',
              label: 'Severity filter',
              value: table.filters.severity,
              onChange: (v) => table.setFilter('severity', v),
              options: [
                { value: 'all', label: 'All Severities' },
                { value: 'critical', label: 'Critical' },
                { value: 'elevated', label: 'Elevated' },
                { value: 'low', label: 'Low' },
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
        title={selectedCall ? `Call Analytics Record — ${selectedCall.id}` : ''}
        subtitle={selectedCall ? `${selectedCall.agent} · ${formatDateTime(selectedCall.timestamp)}` : ''}
      >
        {selectedCall && (
          <div className="space-y-3 text-sm text-slate-300">
            <div className="flex flex-wrap gap-2">
              <StatusBadge status={selectedCall.outcome} />
              <StatusBadge status={selectedCall.severity} />
              <StatusBadge status={selectedCall.invariantStatus} label={`Invariant ${selectedCall.invariantStatus}`} />
            </div>
            <p className="rounded-xl border border-white/10 bg-black/50 p-4">{selectedCall.notes}</p>
            <div className="text-xs font-mono text-cyan-300">
              Duration: {formatDuration(selectedCall.durationSec)} · Eval Latency:{' '}
              {formatLatency(selectedCall.latencyMs)} · Policy: {selectedCall.policyTriggered}
            </div>
          </div>
        )}
      </DetailModal>
    </div>
  );
}
