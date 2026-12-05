import { AlertCircle, CheckCircle2, FileText } from 'lucide-react';
import { useState } from 'react';
import { submitManualTranscript } from '../../api/callsApi.js';
import GlassCard from '../common/GlassCard.jsx';

export default function ManualTranscriptForm({ onSaved }) {
  const [title, setTitle] = useState('');
  const [agentName, setAgentName] = useState('VG-Support-Alpha');
  const [language, setLanguage] = useState('en');
  const [manualText, setManualText] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);
  const [successMsg, setSuccessMsg] = useState(null);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!manualText.trim()) {
      setError('Enter transcript text before submitting.');
      return;
    }

    setSubmitting(true);
    setError(null);
    setSuccessMsg(null);

    try {
      const saved = await submitManualTranscript({
        title: title.trim() || 'Manual Transcript Entry',
        agentName: agentName.trim() || null,
        language: language.trim() || 'en',
        manualText: manualText.trim(),
      });
      setTitle('');
      setManualText('');
      setSuccessMsg(`Saved manual transcript "${saved.title}".`);
      if (onSaved) onSaved(saved);
    } catch (err) {
      setError(err.message || 'Failed to save manual transcript.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <GlassCard accent="purple" className="p-6 space-y-4">
      <div>
        <h2 className="text-base font-semibold text-white">Manual Transcript Input</h2>
        <p className="text-xs text-slate-400 mt-1">
          Submit transcript text directly. Optional speaker labels and timestamps (e.g.{' '}
          <code className="text-cyan-300">[0.0 - 3.2] Caller: Hello...</code>) are parsed automatically.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">
              Call Title
            </label>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g. Escalation Review #104"
              className="w-full rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-sm text-white placeholder:text-slate-500 focus:border-purple-400/60 focus:outline-none"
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
              className="w-full rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-sm text-white placeholder:text-slate-500 focus:border-purple-400/60 focus:outline-none"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">
              Language
            </label>
            <input
              type="text"
              value={language}
              onChange={(e) => setLanguage(e.target.value)}
              placeholder="en"
              className="w-full rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-sm text-white placeholder:text-slate-500 focus:border-purple-400/60 focus:outline-none"
            />
          </div>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-300 mb-1">
            Transcript Text
          </label>
          <textarea
            rows={5}
            value={manualText}
            onChange={(e) => setManualText(e.target.value)}
            placeholder={
              '[0.0 - 2.4] Caller: Hi, I want to check my refund status.\n[2.4 - 5.5] Agent: Happy to help. Please confirm your verification PIN.'
            }
            className="w-full rounded-xl border border-white/10 bg-black/50 p-3 text-sm text-slate-100 placeholder:text-slate-500 font-mono focus:border-purple-400/60 focus:outline-none"
          />
        </div>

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
          disabled={submitting || !manualText.trim()}
          className="inline-flex items-center gap-2 rounded-xl bg-purple-500/20 border border-purple-400/40 px-5 py-2.5 text-xs font-semibold text-purple-100 hover:bg-purple-500/30 disabled:opacity-45 disabled:cursor-not-allowed transition cursor-pointer"
        >
          <FileText className="h-4 w-4 text-purple-300" />
          {submitting ? 'Saving Transcript...' : 'Save Manual Transcript'}
        </button>
      </form>
    </GlassCard>
  );
}
