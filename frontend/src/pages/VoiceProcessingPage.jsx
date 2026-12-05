import {
  AlertCircle,
  CheckCheck,
  Clock,
  FileAudio,
  FileText,
  Mic,
  RefreshCw,
} from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import {
  getUploadedCallDetail,
  listUploadedCalls,
  transcribeCallAudio,
} from '../api/callsApi.js';
import DataTable from '../components/common/DataTable.jsx';
import FilterBar from '../components/common/FilterBar.jsx';
import GlassCard from '../components/common/GlassCard.jsx';
import KpiCard from '../components/common/KpiCard.jsx';
import PageHeader from '../components/common/PageHeader.jsx';
import StatusBadge from '../components/common/StatusBadge.jsx';
import AudioUploadDropzone from '../components/voice/AudioUploadDropzone.jsx';
import ManualTranscriptForm from '../components/voice/ManualTranscriptForm.jsx';
import TranscriptViewer from '../components/voice/TranscriptViewer.jsx';
import { formatDateTime, formatDuration } from '../utils/formatters.js';

const PAGE_SIZE = 6;

export default function VoiceProcessingPage() {
  const [inputMode, setInputMode] = useState('audio'); // 'audio' | 'manual'
  const [calls, setCalls] = useState([]);
  const [totalCalls, setTotalCalls] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const [listLoading, setListLoading] = useState(true);
  const [listError, setListError] = useState(null);

  const [selectedCall, setSelectedCall] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const [actionError, setActionError] = useState(null);

  const fetchCalls = useCallback(async () => {
    setListLoading(true);
    try {
      const result = await listUploadedCalls({
        status: statusFilter,
        search,
        limit: PAGE_SIZE,
        offset: (page - 1) * PAGE_SIZE,
      });
      setCalls(result.items || []);
      setTotalCalls(result.total || 0);
      setListError(null);
    } catch (err) {
      setListError(err.message || 'Unable to fetch calls from backend.');
    } finally {
      setListLoading(false);
    }
  }, [statusFilter, search, page]);

  useEffect(() => {
    fetchCalls();
  }, [fetchCalls]);

  const loadCallDetail = useCallback(async (callId) => {
    setDetailLoading(true);
    setActionError(null);
    try {
      const detail = await getUploadedCallDetail(callId);
      setSelectedCall(detail);
    } catch (err) {
      setActionError(err.message || 'Failed to load call transcript.');
    } finally {
      setDetailLoading(false);
    }
  }, []);

  // Poll automatically while selected call or visible list has pending/processing items.
  useEffect(() => {
    const needsPolling =
      selectedCall?.status === 'processing' ||
      calls.some((c) => c.status === 'processing');

    if (!needsPolling) return undefined;

    const timer = setInterval(() => {
      fetchCalls();
      if (selectedCall?.id) {
        loadCallDetail(selectedCall.id);
      }
    }, 2500);

    return () => clearInterval(timer);
  }, [calls, selectedCall, fetchCalls, loadCallDetail]);

  const handleCreatedCall = async (created) => {
    setPage(1);
    await fetchCalls();
    await loadCallDetail(created.id);
  };

  const handleTriggerTranscribe = async (callId) => {
    setTranscribing(true);
    setActionError(null);
    try {
      const updated = await transcribeCallAudio({
        callId,
        background: true,
      });
      setSelectedCall(updated);
      await fetchCalls();
    } catch (err) {
      setActionError(err.message || 'Failed to start Faster-Whisper transcription.');
      await loadCallDetail(callId);
    } finally {
      setTranscribing(false);
    }
  };

  const totalPages = Math.max(1, Math.ceil(totalCalls / PAGE_SIZE));
  const completedCount = calls.filter((c) => c.status === 'completed').length;
  const processingCount = calls.filter(
    (c) => c.status === 'pending' || c.status === 'processing'
  ).length;
  const failedCount = calls.filter((c) => c.status === 'failed').length;

  const columns = [
    {
      key: 'title',
      label: 'Call / File',
      render: (row) => (
        <div>
          <div className="font-semibold text-white">{row.title}</div>
          <div className="text-xs text-slate-400 font-mono">
            {row.original_filename || row.source_type}
          </div>
        </div>
      ),
    },
    {
      key: 'file_format',
      label: 'Format',
      render: (row) => (
        <span className="uppercase font-mono text-xs text-cyan-300">
          {row.file_format || '--'}
        </span>
      ),
    },
    {
      key: 'status',
      label: 'Status',
      render: (row) => <StatusBadge status={row.status} />,
    },
    {
      key: 'duration_seconds',
      label: 'Duration',
      render: (row) => (
        <span className="font-mono text-xs text-slate-300">
          {typeof row.duration_seconds === 'number'
            ? formatDuration(row.duration_seconds)
            : '--'}
        </span>
      ),
    },
    {
      key: 'created_at',
      label: 'Uploaded',
      render: (row) => (
        <span className="text-xs text-slate-400">{formatDateTime(row.created_at)}</span>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Phase 2 · Speech-to-Text Pipeline"
        title="Voice Processing & Transcripts"
        badge="Live PostgreSQL + Faster-Whisper API"
        description="Upload WAV, MP3, or M4A call recordings, run Faster-Whisper speech-to-text, play audio, and inspect persisted timestamped transcripts."
        actions={
          <button
            type="button"
            onClick={fetchCalls}
            disabled={listLoading}
            className="inline-flex items-center gap-2 rounded-xl border border-white/10 bg-white/5 px-3.5 py-2 text-xs font-semibold text-slate-200 hover:bg-white/10 disabled:opacity-50 transition cursor-pointer"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${listLoading ? 'animate-spin' : ''}`} />
            Sync Calls
          </button>
        }
      />

      <section className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <KpiCard
          title="Stored Calls"
          value={String(totalCalls)}
          subtitle="Persisted in PostgreSQL"
          badge="LIVE API"
          accent="cyan"
          icon={Mic}
        />
        <KpiCard
          title="Completed (Page)"
          value={String(completedCount)}
          subtitle="Transcripts ready"
          badge="LIVE API"
          accent="green"
          icon={CheckCheck}
        />
        <KpiCard
          title="Pending / Processing"
          value={String(processingCount)}
          subtitle="Awaiting or running Whisper"
          badge="LIVE API"
          accent="purple"
          icon={Clock}
        />
        <KpiCard
          title="Failed Jobs"
          value={String(failedCount)}
          subtitle="Check call error detail"
          badge="LIVE API"
          accent="orange"
          icon={AlertCircle}
        />
      </section>

      <div className="flex items-center gap-2">
        <button
          type="button"
          onClick={() => setInputMode('audio')}
          className={`inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs font-semibold border transition cursor-pointer ${
            inputMode === 'audio'
              ? 'bg-cyan-500/20 border-cyan-400/40 text-cyan-200'
              : 'bg-white/5 border-white/10 text-slate-400 hover:text-white'
          }`}
        >
          <FileAudio className="h-4 w-4" />
          Audio Upload (WAV / MP3 / M4A)
        </button>
        <button
          type="button"
          onClick={() => setInputMode('manual')}
          className={`inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs font-semibold border transition cursor-pointer ${
            inputMode === 'manual'
              ? 'bg-purple-500/20 border-purple-400/40 text-purple-200'
              : 'bg-white/5 border-white/10 text-slate-400 hover:text-white'
          }`}
        >
          <FileText className="h-4 w-4" />
          Manual Transcript Input
        </button>
      </div>

      {inputMode === 'audio' ? (
        <AudioUploadDropzone onUploaded={handleCreatedCall} />
      ) : (
        <ManualTranscriptForm onSaved={handleCreatedCall} />
      )}

      {(listError || actionError) && (
        <div className="rounded-xl border border-rose-500/35 bg-rose-500/10 p-4 text-xs text-rose-200 flex items-start gap-2.5">
          <AlertCircle className="h-4 w-4 text-rose-400 shrink-0 mt-0.5" />
          <span>{actionError || listError}</span>
        </div>
      )}

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-start">
        <GlassCard accent="purple" className="xl:col-span-6 p-5 space-y-4">
          <div>
            <h2 className="text-base font-semibold text-white">Uploaded Calls &amp; Transcripts</h2>
            <p className="text-xs text-slate-400">
              Select a row to stream audio and view its Faster-Whisper or manual transcript.
            </p>
          </div>

          <FilterBar
            search={search}
            onSearchChange={(val) => {
              setSearch(val);
              setPage(1);
            }}
            searchPlaceholder="Search title, filename, or agent..."
            filters={[
              {
                key: 'status',
                label: 'Filter by status',
                value: statusFilter,
                onChange: (val) => {
                  setStatusFilter(val);
                  setPage(1);
                },
                options: [
                  { value: 'all', label: 'All Statuses' },
                  { value: 'pending', label: 'Pending' },
                  { value: 'processing', label: 'Processing' },
                  { value: 'completed', label: 'Completed' },
                  { value: 'failed', label: 'Failed' },
                ],
              },
            ]}
            onReset={() => {
              setSearch('');
              setStatusFilter('all');
              setPage(1);
            }}
          />

          <DataTable
            columns={columns}
            rows={calls}
            page={page}
            totalPages={totalPages}
            totalItems={totalCalls}
            onPageChange={setPage}
            onRowClick={(row) => loadCallDetail(row.id)}
            emptyMessage={
              listLoading
                ? 'Loading calls from backend...'
                : 'No calls uploaded yet. Drop a WAV, MP3, or M4A file above to start.'
            }
          />
        </GlassCard>

        <div className="xl:col-span-6">
          <TranscriptViewer
            call={selectedCall}
            loading={detailLoading}
            transcribing={transcribing}
            onTranscribe={handleTriggerTranscribe}
            onRefresh={loadCallDetail}
          />
        </div>
      </div>
    </div>
  );
}
