import { AlertCircle, CheckCircle2, FileText, UploadCloud, X } from 'lucide-react';
import { useRef, useState } from 'react';
import { uploadPolicyDocument, validatePolicyFile } from '../../api/policiesApi.js';
import GlassCard from '../common/GlassCard.jsx';

const CATEGORIES = [
  'General',
  'Privacy',
  'Financial',
  'Security',
  'Compliance',
  'Healthcare',
  'Safety',
];

export default function PolicyUploadCard({ onUploaded }) {
  const inputRef = useRef(null);
  const [dragging, setDragging] = useState(false);
  const [selectedFile, setSelectedFile] = useState(null);
  const [title, setTitle] = useState('');
  const [policyKey, setPolicyKey] = useState('');
  const [category, setCategory] = useState('Compliance');
  const [description, setDescription] = useState('');
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState(null);
  const [successMsg, setSuccessMsg] = useState(null);

  const handleSelectFile = (file) => {
    setError(null);
    setSuccessMsg(null);
    const validationErr = validatePolicyFile(file);
    if (validationErr) {
      setSelectedFile(null);
      setError(validationErr);
      return;
    }
    setSelectedFile(file);
    if (!title) {
      setTitle(file.name.replace(/\.[^.]+$/, ''));
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!selectedFile) {
      setError('Select or drop a PDF or TXT policy document.');
      return;
    }

    setUploading(true);
    setProgress(0);
    setError(null);
    setSuccessMsg(null);

    try {
      const created = await uploadPolicyDocument(
        {
          file: selectedFile,
          title: title.trim() || selectedFile.name,
          policyKey: policyKey.trim() || null,
          category,
          description: description.trim() || null,
        },
        (pct) => setProgress(pct)
      );
      setProgress(100);
      setSelectedFile(null);
      setTitle('');
      setPolicyKey('');
      setDescription('');
      if (inputRef.current) inputRef.current.value = '';
      setSuccessMsg(
        `Indexed "${created.title}" v${created.version} (${created.chunk_count} chunks stored in Qdrant).`
      );
      if (onUploaded) onUploaded(created);
    } catch (err) {
      setError(err.message || 'Policy upload and indexing failed.');
    } finally {
      setUploading(false);
    }
  };

  return (
    <GlassCard accent="purple" className="p-6 space-y-4">
      <div>
        <h2 className="text-base font-semibold text-white">Upload &amp; Index Policy Document</h2>
        <p className="text-xs text-slate-400 mt-1">
          Extracts, cleans, chunks, and embeds PDF/TXT documents via Sentence Transformers into Qdrant. Reusing a Policy Key creates a new version automatically.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-4">
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragging(false);
            const file = e.dataTransfer?.files?.[0];
            if (file) handleSelectFile(file);
          }}
          onClick={() => inputRef.current?.click()}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => {
            if (e.key === 'Enter' || e.key === ' ') inputRef.current?.click();
          }}
          aria-label="Policy document dropzone"
          className={`rounded-2xl border-2 border-dashed p-5 text-center transition cursor-pointer ${
            dragging
              ? 'border-purple-400 bg-purple-500/10'
              : 'border-white/15 bg-black/40 hover:border-purple-400/50 hover:bg-white/[0.03]'
          }`}
        >
          <input
            ref={inputRef}
            type="file"
            accept=".pdf,.txt,application/pdf,text/plain"
            className="hidden"
            onChange={(e) => {
              const file = e.target.files?.[0];
              if (file) handleSelectFile(file);
            }}
          />

          <div className="mx-auto h-10 w-10 rounded-xl bg-purple-500/15 border border-purple-400/30 flex items-center justify-center text-purple-300">
            <UploadCloud className="h-5 w-5" />
          </div>

          {selectedFile ? (
            <div className="mt-2.5 flex items-center justify-center gap-2 text-sm text-white">
              <FileText className="h-4 w-4 text-purple-300" />
              <span className="font-medium truncate max-w-xs">{selectedFile.name}</span>
              <span className="text-xs font-mono text-slate-400">
                ({(selectedFile.size / 1024).toFixed(1)} KB)
              </span>
              <button
                type="button"
                aria-label="Clear selected policy file"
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
            <div className="mt-2.5 text-xs text-slate-300">
              Drag &amp; drop a <span className="text-purple-300 font-semibold">.PDF</span> or{' '}
              <span className="text-purple-300 font-semibold">.TXT</span> policy file, or browse
            </div>
          )}
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">Policy Title</label>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g. Refund Authority Policy"
              className="w-full rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-sm text-white focus:border-purple-400/60 focus:outline-none"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">
              Policy Key (for versioning)
            </label>
            <input
              type="text"
              value={policyKey}
              onChange={(e) => setPolicyKey(e.target.value)}
              placeholder="auto-slug from title"
              className="w-full rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-sm text-white font-mono focus:border-purple-400/60 focus:outline-none"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">Category</label>
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="w-full rounded-xl border border-white/10 bg-black/60 px-3 py-2 text-sm text-white focus:border-purple-400/60 focus:outline-none"
            >
              {CATEGORIES.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-300 mb-1">
            Description (optional)
          </label>
          <input
            type="text"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Brief summary or version notes..."
            className="w-full rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-sm text-white focus:border-purple-400/60 focus:outline-none"
          />
        </div>

        {uploading && (
          <div className="space-y-1">
            <div className="flex justify-between text-xs font-mono text-purple-300">
              <span>Uploading &amp; generating Qdrant embeddings...</span>
              <span>{progress}%</span>
            </div>
            <div className="h-2 w-full rounded-full bg-white/10 overflow-hidden">
              <div
                className="h-full bg-gradient-to-r from-purple-500 to-cyan-400 transition-all"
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
          className="inline-flex items-center gap-2 rounded-xl bg-purple-500/25 border border-purple-400/40 px-5 py-2.5 text-xs font-semibold text-white hover:bg-purple-500/35 disabled:opacity-45 disabled:cursor-not-allowed transition cursor-pointer"
        >
          <UploadCloud className="h-4 w-4 text-purple-300" />
          {uploading ? 'Indexing Policy...' : 'Upload & Index Policy'}
        </button>
      </form>
    </GlassCard>
  );
}
