import { AlertCircle, CheckCircle2, FileAudio, UploadCloud, X } from 'lucide-react';
import { useRef, useState } from 'react';
import { uploadCallAudio, validateAudioFile } from '../../api/callsApi.js';
import GlassCard from '../common/GlassCard.jsx';

export default function AudioUploadDropzone({ onUploaded }) {
  const inputRef = useRef(null);
  const [dragging, setDragging] = useState(false);
  const [selectedFile, setSelectedFile] = useState(null);
  const [title, setTitle] = useState('');
  const [agentName, setAgentName] = useState('VG-Support-Alpha');
  const [language, setLanguage] = useState('en');
  const [autoTranscribe, setAutoTranscribe] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState(null);
  const [successMsg, setSuccessMsg] = useState(null);

  const handleSelectFile = (file) => {
    setError(null);
    setSuccessMsg(null);
    const validationError = validateAudioFile(file);
    if (validationError) {
      setSelectedFile(null);
      setError(validationError);
      return;
    }
    setSelectedFile(file);
    if (!title) {
      setTitle(file.name.replace(/\.[^.]+$/, ''));
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setDragging(false);
    const file = e.dataTransfer?.files?.[0];
    if (file) handleSelectFile(file);
  };

  const handleUpload = async (e) => {
    e.preventDefault();
    if (!selectedFile) {
      setError('Select or drop a WAV, MP3, or M4A audio file first.');
      return;
    }

    setUploading(true);
    setProgress(0);
    setError(null);
    setSuccessMsg(null);

    try {
      const created = await uploadCallAudio(
        {
          file: selectedFile,
          title: title.trim() || selectedFile.name,
          agentName: agentName.trim() || null,
          language: language.trim() || null,
          autoTranscribe,
        },
        (pct) => setProgress(pct)
      );

      setProgress(100);
      setSelectedFile(null);
      setTitle('');
      if (inputRef.current) inputRef.current.value = '';
      setSuccessMsg(
        `Uploaded "${created.title}" (${created.status}).`
      );
      if (onUploaded) onUploaded(created);
    } catch (err) {
      setError(err.message || 'Audio upload failed.');
    } finally {
      setUploading(false);
    }
  };

  return (
    <GlassCard accent="cyan" className="p-6 space-y-5">
      <div>
        <h2 className="text-base font-semibold text-white">Upload Call Audio</h2>
        <p className="text-xs text-slate-400 mt-1">
          Supports WAV, MP3, and M4A up to 50 MB. Stored securely and queued for Faster-Whisper speech-to-text.
        </p>
      </div>

      <form onSubmit={handleUpload} className="space-y-4">
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={handleDrop}
          onClick={() => inputRef.current?.click()}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => {
            if (e.key === 'Enter' || e.key === ' ') inputRef.current?.click();
          }}
          aria-label="Audio file dropzone"
          className={`rounded-2xl border-2 border-dashed p-6 text-center transition-all cursor-pointer ${
            dragging
              ? 'border-cyan-400 bg-cyan-500/10 shadow-[0_0_24px_-6px_rgba(34,211,238,0.45)]'
              : 'border-white/15 bg-black/40 hover:border-cyan-400/50 hover:bg-white/[0.03]'
          }`}
        >
          <input
            ref={inputRef}
            type="file"
            accept=".wav,.mp3,.m4a,audio/wav,audio/mpeg,audio/mp4"
            className="hidden"
            onChange={(e) => {
              const file = e.target.files?.[0];
              if (file) handleSelectFile(file);
            }}
          />

          <div className="mx-auto h-11 w-11 rounded-xl bg-cyan-500/15 border border-cyan-400/30 flex items-center justify-center text-cyan-300">
            <UploadCloud className="h-5 w-5" />
          </div>

          {selectedFile ? (
            <div className="mt-3 flex items-center justify-center gap-2 text-sm text-white">
              <FileAudio className="h-4 w-4 text-cyan-300 shrink-0" />
              <span className="font-medium truncate max-w-xs">{selectedFile.name}</span>
              <span className="text-xs font-mono text-slate-400">
                ({(selectedFile.size / (1024 * 1024)).toFixed(2)} MB)
              </span>
              <button
                type="button"
                aria-label="Clear selected file"
                onClick={(e) => {
                  e.stopPropagation();
                  setSelectedFile(null);
                  if (inputRef.current) inputRef.current.value = '';
                }}
                className="rounded p-1 text-slate-400 hover:text-white hover:bg-white/10"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
          ) : (
            <div className="mt-3">
              <div className="text-sm font-medium text-slate-200">
                Drag and drop an audio file here, or <span className="text-cyan-300 underline">browse</span>
              </div>
              <div className="mt-1 text-xs text-slate-500">
                Accepted formats: .WAV, .MP3, .M4A (max 50 MB)
              </div>
            </div>
          )}
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">
              Call Title
            </label>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g. Refund Verification Call"
              className="w-full rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-sm text-white placeholder:text-slate-500 focus:border-cyan-400/60 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">
              Voice Agent
            </label>
            <input
              type="text"
              value={agentName}
              onChange={(e) => setAgentName(e.target.value)}
              placeholder="VG-Support-Alpha"
              className="w-full rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-sm text-white placeholder:text-slate-500 focus:border-cyan-400/60 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">
              Language Hint
            </label>
            <select
              value={language}
              onChange={(e) => setLanguage(e.target.value)}
              className="w-full rounded-xl border border-white/10 bg-black/60 px-3 py-2 text-sm text-white focus:border-cyan-400/60 focus:outline-none"
            >
              <option value="">Auto-detect</option>
              <option value="en">English (en)</option>
              <option value="es">Spanish (es)</option>
              <option value="fr">French (fr)</option>
              <option value="de">German (de)</option>
            </select>
          </div>
        </div>

        <label className="flex items-center gap-2.5 text-xs text-slate-300 cursor-pointer">
          <input
            type="checkbox"
            checked={autoTranscribe}
            onChange={(e) => setAutoTranscribe(e.target.checked)}
            className="rounded border-white/20 bg-black/60 accent-cyan-400"
          />
          Automatically start Faster-Whisper transcription after upload
        </label>

        {uploading && (
          <div className="space-y-1.5">
            <div className="flex justify-between text-xs text-cyan-300 font-mono">
              <span>Uploading audio...</span>
              <span>{progress}%</span>
            </div>
            <div className="h-2 w-full rounded-full bg-white/10 overflow-hidden">
              <div
                className="h-full bg-gradient-to-r from-purple-500 via-cyan-400 to-emerald-400 transition-all duration-150"
                style={{ width: `${progress}%` }}
              />
            </div>
          </div>
        )}

        {error && (
          <div className="rounded-xl border border-rose-500/35 bg-rose-500/10 px-3.5 py-2.5 text-xs text-rose-200 flex items-start gap-2">
            <AlertCircle className="h-4 w-4 text-rose-400 shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}

        {successMsg && (
          <div className="rounded-xl border border-emerald-500/35 bg-emerald-500/10 px-3.5 py-2.5 text-xs text-emerald-200 flex items-start gap-2">
            <CheckCircle2 className="h-4 w-4 text-emerald-400 shrink-0 mt-0.5" />
            <span>{successMsg}</span>
          </div>
        )}

        <button
          type="submit"
          disabled={uploading || !selectedFile}
          className="w-full sm:w-auto inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-cyan-500/25 to-purple-500/25 border border-cyan-400/40 px-5 py-2.5 text-xs font-semibold text-white hover:border-cyan-300 disabled:opacity-45 disabled:cursor-not-allowed transition cursor-pointer"
        >
          <UploadCloud className="h-4 w-4 text-cyan-300" />
          {uploading ? `Uploading (${progress}%)...` : 'Upload Audio File'}
        </button>
      </form>
    </GlassCard>
  );
}
