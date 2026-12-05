import { Download, FileCheck2, FileSpreadsheet, FileText } from 'lucide-react';
import { useMemo, useState } from 'react';
import {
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
import { getReportsData } from '../services/reportsService.js';
import { CHART_COLORS, DARK_TOOLTIP_STYLE } from '../utils/chartTheme.js';
import { formatDateTime } from '../utils/formatters.js';

export default function ReportsPage() {
  const { data } = useServiceData(getReportsData);
  const [selectedReport, setSelectedReport] = useState(null);

  const reports = useMemo(() => data?.reports || [], [data]);

  const table = useTableState(reports, {
    searchFields: ['id', 'title', 'type', 'coverage', 'summary'],
    initialFilters: { status: 'all', type: 'all' },
    pageSize: 5,
  });

  const handleDownloadSampleJson = (report) => {
    const payload = {
      sampleWarning: 'VoiceGuard AI Phase 1 Sample Report Preview — Not live production data',
      ...report,
    };
    const blob = new Blob([JSON.stringify(payload, null, 2)], {
      type: 'application/json',
    });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `${report.id.toLowerCase()}-sample-preview.json`;
    link.click();
    URL.revokeObjectURL(url);
  };

  const columns = [
    {
      key: 'id',
      label: 'Report ID',
      render: (row) => (
        <span className="font-mono text-xs font-semibold text-cyan-300">{row.id}</span>
      ),
    },
    {
      key: 'title',
      label: 'Title',
      render: (row) => (
        <div>
          <div className="font-semibold text-white">{row.title}</div>
          <div className="text-xs text-slate-400">{row.coverage}</div>
        </div>
      ),
    },
    {
      key: 'type',
      label: 'Type',
      render: (row) => <span className="text-xs text-slate-300">{row.type}</span>,
    },
    {
      key: 'status',
      label: 'Status',
      render: (row) => <StatusBadge status={row.status} />,
    },
    {
      key: 'findingsCount',
      label: 'Findings',
      render: (row) => (
        <span className="font-mono text-xs text-orange-300">{row.findingsCount}</span>
      ),
    },
    {
      key: 'generatedAt',
      label: 'Generated (Sample)',
      render: (row) => (
        <span className="text-xs text-slate-400">{formatDateTime(row.generatedAt)}</span>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Audit & Compliance Exports"
        title="Reports"
        description="Browse compliance audit digests, invariant verification certificates, and exportable sample report previews."
      />

      <SampleDataBanner
        title="Sample Report Archive"
        description="Listed reports and JSON downloads are sample preview structures. Server-side report generation pipelines will connect in Phase 2+."
      />

      <section className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <KpiCard
          title="Sample Reports"
          value={String(reports.length)}
          subtitle="Available preview artifacts"
          accent="cyan"
          icon={FileText}
        />
        <KpiCard
          title="Completed Audits"
          value={String(reports.filter((r) => r.status === 'completed').length)}
          subtitle="Ready for preview export"
          accent="green"
          icon={FileCheck2}
        />
        <KpiCard
          title="Total Findings Logged"
          value={String(reports.reduce((sum, r) => sum + r.findingsCount, 0))}
          subtitle="Across sample audit periods"
          accent="orange"
          icon={FileSpreadsheet}
        />
        <KpiCard
          title="Supported Formats"
          value="JSON / CSV"
          subtitle="Client preview export enabled"
          accent="purple"
          icon={Download}
        />
      </section>

      <ChartCard
        title="Findings Count by Sample Report"
        subtitle="Number of guardrail findings summarized in each report"
        accent="cyan"
        heightClass="h-60"
      >
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={reports} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
            <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" />
            <XAxis dataKey="id" stroke={CHART_COLORS.axisText} fontSize={11} />
            <YAxis allowDecimals={false} stroke={CHART_COLORS.axisText} fontSize={12} />
            <Tooltip contentStyle={DARK_TOOLTIP_STYLE} />
            <Bar dataKey="findingsCount" name="Findings" fill={CHART_COLORS.cyan} radius={[6, 6, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </ChartCard>

      <GlassCard accent="purple" className="p-5 space-y-4">
        <div>
          <h2 className="text-base font-semibold text-white">Report Archive (Sample)</h2>
          <p className="text-xs text-slate-400">
            Click a report row to inspect its summary or download the sample JSON payload.
          </p>
        </div>

        <FilterBar
          search={table.search}
          onSearchChange={table.setSearch}
          searchPlaceholder="Search report ID, title, or coverage..."
          filters={[
            {
              key: 'status',
              label: 'Status',
              value: table.filters.status,
              onChange: (v) => table.setFilter('status', v),
              options: [
                { value: 'all', label: 'All Statuses' },
                { value: 'completed', label: 'Completed' },
                { value: 'review', label: 'In Review' },
              ],
            },
            {
              key: 'type',
              label: 'Report Type',
              value: table.filters.type,
              onChange: (v) => table.setFilter('type', v),
              options: [
                { value: 'all', label: 'All Types' },
                { value: 'Safety Digest', label: 'Safety Digest' },
                { value: 'Invariant Audit', label: 'Invariant Audit' },
                { value: 'Compliance', label: 'Compliance' },
                { value: 'Incident Review', label: 'Incident Review' },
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
          onRowClick={setSelectedReport}
        />
      </GlassCard>

      <DetailModal
        open={Boolean(selectedReport)}
        onClose={() => setSelectedReport(null)}
        title={selectedReport ? selectedReport.title : ''}
        subtitle={
          selectedReport
            ? `${selectedReport.id} · ${selectedReport.coverage}`
            : ''
        }
      >
        {selectedReport && (
          <div className="space-y-4 text-sm">
            <div className="flex flex-wrap gap-2">
              <StatusBadge status={selectedReport.status} />
              <span className="rounded-lg border border-white/10 bg-white/5 px-2.5 py-1 text-xs font-mono text-cyan-300">
                {selectedReport.format}
              </span>
            </div>
            <p className="text-slate-300">{selectedReport.summary}</p>
            <button
              type="button"
              onClick={() => handleDownloadSampleJson(selectedReport)}
              className="inline-flex items-center gap-2 rounded-xl bg-cyan-500/20 border border-cyan-400/35 px-4 py-2 text-xs font-semibold text-cyan-200 hover:bg-cyan-500/30 transition cursor-pointer"
            >
              <Download className="h-4 w-4" />
              Download Sample JSON Preview
            </button>
          </div>
        )}
      </DetailModal>
    </div>
  );
}
