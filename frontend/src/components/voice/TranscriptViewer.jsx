import {
  AlertTriangle,
  Clock,
  FileAudio,
  Languages,
  Play,
  RefreshCw,
  Search,
  Sparkles,
  User,
} from 'lucide-react';
import { useMemo, useRef, useState } from 'react';
import { getCallAudioUrl } from '../../api/callsApi.js';
import { formatDateTime, formatDuration } from '../../utils/formatters.js';
import GlassCard from '../common/GlassCard.jsx';
import StatusBadge from '../common/StatusBadge.jsx';

export default function TranscriptViewer({
  call,
  loading,
  transcribing,
  onTranscribe,
  onRefresh,
}) {
  const audioRef = useRef(null);
  const [segmentFilter, setSegmentFilter] = useState('');
  const [activeSegmentId, setActiveSegmentId] = useState(null);

  const segments = useMemo(
    () => call?.transcript?.segments || [],
    [call]
  );

  const filteredSegments = useMemo(() => {
    const q = segmentFilter.trim().toLowerCase();
    if (!q) return segments;
    return segments.filter(
      (seg) =>
        seg.text.toLowerCase().includes(q) ||
        (seg.speaker && seg.speaker.toLowerCase().includes(q))
    );
  }, [segments, segmentFilter]);

  const handleSeekTo = (segment) => {
    setActiveSegmentId(segment.id);
    if (audioRef.current && call?.has_audio) {
      audioRef.current.currentTime = segment.start;
      audioRef.current.play().catch(() => {});
    }
  };

  if (!call) {
    return (
      <GlassCard accent="green" className="p-8 text-center flex flex-col items-center justify-center min-h-[360px]">
        <div className="h-12 w-12 rounded-2xl bg-white/5 border border-white/10 flex items-center justify-center text-slate-400">
          <FileAudio className="h-6 w-6" />
        </div>
        <h3 className="mt-4 text-base font-semibold text-white">Select a Call Record</h3>
        <p className="mt-1.5 text-xs text-slate-400 max-w-sm">
          Choose an uploaded audio file or manual transcript from the list to play audio, trigger Faster-Whisper transcription, and inspect timestamped segments.
        </p>
      </GlassCard>
    );
  }

  return (
    <GlassCard accent="green" className="p-6 space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3 border-b border-white/10 pb-4">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge status={call.status} />
            <span className="font-mono text-xs text-slate-400">{call.id}</span>
          </div>
          <h2 className="mt-2 text-lg font-bold text-white truncate">{call.title}</h2>
          <div className="mt-1 flex flex-wrap items-center gap-3 text-xs text-slate-400">
            {call.agent_name && <span>Agent: {call.agent_name}</span>}
            {call.file_format && (
              <span className="uppercase font-mono text-cyan-300">{call.file_format}</span>
            )}
            {typeof call.duration_seconds === 'number' && (
              <span className="inline-flex items-center gap-1 font-mono">
                <Clock className="h-3.5 w-3.5" />
                {formatDuration(call.duration_seconds)}
              </span>
            )}
            <span>Created {formatDateTime(call.created_at)}</span>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <button
            type="button"
            onClick={() => onRefresh(call.id)}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-xl border border-white/10 bg-white/5 px-3 py-2 text-xs font-medium text-slate-200 hover:bg-white/10 disabled:opacity-50 transition cursor-pointer"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>

          {call.has_audio && (
            <button
              type="button"
              onClick={() => onTranscribe(call.id)}
              disabled={transcribing || call.status === 'processing'}
              className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-500/20 border border-emerald-400/35 px-3.5 py-2 text-xs font-semibold text-emerald-200 hover:bg-emerald-500/30 disabled:opacity-45 disabled:cursor-not-allowed transition cursor-pointer"
            >
              <Sparkles className="h-3.5 w-3.5" />
              {transcribing || call.status === 'processing'
                ? 'Transcribing...'
                : call.has_transcript
                ? 'Re-transcribe'
                : 'Run Faster-Whisper'}
            </button>
          )}
        </div>
      </div>

      {call.status === 'failed' && call.error_message && (
        <div className="rounded-xl border border-rose-500/35 bg-rose-500/10 p-3.5 text-xs text-rose-200 flex items-start gap-2.5">
          <AlertTriangle className="h-4 w-4 text-rose-400 shrink-0 mt-0.5" />
          <div>
            <div className="font-semibold text-rose-100">Transcription Failed</div>
            <p className="mt-0.5 font-mono">{call.error_message}</p>
          </div>
        </div>
      )}

      {call.has_audio && (
        <div className="rounded-xl border border-white/10 bg-black/50 p-4 space-y-2">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span className="font-semibold uppercase tracking-wider text-cyan-300">
              Audio Playback
            </span>
            <span className="font-mono">{call.original_filename}</span>
          </div>
          <audio
            ref={audioRef}
            controls
            preload="metadata"
            src={getCallAudioUrl(call.id)}
            className="w-full h-10"
          >
            Your browser does not support HTML5 audio playback.
          </audio>
        </div>
      )}

      {call.transcript ? (
        <div className="space-y-4">
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
            <div className="rounded-xl border border-white/10 bg-white/[0.03] p-3">
              <div className="text-slate-400">Source</div>
              <div className="mt-1 font-mono font-semibold text-cyan-300">
                {call.transcript.source}
              </div>
            </div>
            <div className="rounded-xl border border-white/10 bg-white/[0.03] p-3">
              <div className="text-slate-400">Language</div>
              <div className="mt-1 font-mono font-semibold text-white inline-flex items-center gap-1">
                <Languages className="h-3.5 w-3.5 text-purple-300" />
                {call.transcript.language || 'auto'}
              </div>
            </div>
            <div className="rounded-xl border border-white/10 bg-white/[0.03] p-3">
              <div className="text-slate-400">Word Count</div>
              <div className="mt-1 font-mono font-semibold text-emerald-300">
                {call.transcript.word_count}
              </div>
            </div>
            <div className="rounded-xl border border-white/10 bg-white/[0.03] p-3">
              <div className="text-slate-400">Segments</div>
              <div className="mt-1 font-mono font-semibold text-white">
                {segments.length}
              </div>
            </div>
          </div>

          <div className="rounded-xl border border-white/10 bg-black/50 p-4 space-y-2">
            <div className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              Full Transcript
            </div>
            <p className="text-sm text-slate-100 leading-relaxed whitespace-pre-wrap">
              {call.transcript.full_text || '(No speech detected)'}
            </p>
          </div>

          <div className="space-y-3">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
              <div className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                Timestamped Segments ({filteredSegments.length})
              </div>
              <div className="relative max-w-xs w-full">
                <Search className="h-3.5 w-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  value={segmentFilter}
                  onChange={(e) => setSegmentFilter(e.target.value)}
                  placeholder="Filter segments or speaker..."
                  className="w-full rounded-lg border border-white/10 bg-black/50 pl-8 pr-3 py-1.5 text-xs text-white placeholder:text-slate-500 focus:border-cyan-400/60 focus:outline-none"
                />
              </div>
            </div>

            <div className="max-h-80 overflow-y-auto space-y-2 pr-1">
              {filteredSegments.length > 0 ? (
                filteredSegments.map((seg) => (
                  <button
                    key={seg.id}
                    type="button"
                    onClick={() => handleSeekTo(seg)}
                    className={`w-full text-left rounded-xl border p-3 transition cursor-pointer ${
                      activeSegmentId === seg.id
                        ? 'border-cyan-400/45 bg-cyan-500/10'
                        : 'border-white/10 bg-black/40 hover:border-white/20 hover:bg-white/[0.03]'
                    }`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
                      <div className="flex items-center gap-2">
                        <span className="inline-flex items-center gap-1 font-mono text-cyan-300">
                          <Play className="h-3 w-3" />
                          {formatDuration(seg.start)} &ndash; {formatDuration(seg.end)}
                        </span>
                        {seg.speaker && (
                          <span className="inline-flex items-center gap-1 rounded-full bg-purple-500/15 border border-purple-400/30 px-2 py-0.5 font-semibold text-purple-200">
                            <User className="h-3 w-3" />
                            {seg.speaker}
                          </span>
                        )}
                      </div>
                      {typeof seg.confidence === 'number' && (
                        <span className="font-mono text-slate-400">
                          conf {(seg.confidence * 100).toFixed(0)}%
                        </span>
                      )}
                    </div>
                    <p className="mt-1.5 text-sm text-slate-200">{seg.text}</p>
                  </button>
                ))
              ) : (
                <div className="rounded-xl border border-white/10 bg-black/30 p-4 text-center text-xs text-slate-400">
                  No transcript segments match your filter.
                </div>
              )}
            </div>
          </div>
        </div>
      ) : (
        <div className="rounded-xl border border-white/10 bg-black/40 p-6 text-center text-xs text-slate-400">
          {call.status === 'processing'
            ? 'Faster-Whisper is currently processing this audio file...'
            : 'No transcript has been generated for this call yet. Click "Run Faster-Whisper" above to transcribe.'}
        </div>
      )}
    </GlassCard>
  );
}
