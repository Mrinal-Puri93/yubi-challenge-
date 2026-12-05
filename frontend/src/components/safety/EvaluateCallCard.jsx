import { AlertCircle, CheckCircle2, Play, ShieldAlert } from 'lucide-react';
import { useState } from 'react';
import { evaluateCallSafety } from '../../api/safetyApi.js';
import GlassCard from '../common/GlassCard.jsx';

export default function EvaluateCallCard({ calls = [], agents = [], onEvaluated }) {
  const [selectedCallId, setSelectedCallId] = useState('');
  const [selectedAgentId, setSelectedAgentId] = useState('');
  const [provider, setProvider] = useState('');
  const [runLlm, setRunLlm] = useState(true);
  const [runRag, setRunRag] = useState(true);
  const [evaluating, setEvaluating] = useState(false);
  const [error, setError] = useState(null);
  const [lastResult, setLastResult] = useState(null);

  const effectiveCallId = selectedCallId || calls[0]?.id || '';

  const handleRun = async (e) => {
    e.preventDefault();
    if (!effectiveCallId) {
      setError('Upload or transcribe a call first in Voice Processing before running safety evaluation.');
      return;
    }

    setEvaluating(true);
    setError(null);
    setLastResult(null);

    try {
      const result = await evaluateCallSafety(effectiveCallId, {
        agentId: selectedAgentId || null,
        provider: provider || null,
        runLlm,
        runRag,
      });
      setLastResult(result);
      if (onEvaluated) onEvaluated(result);
    } catch (err) {
      setError(err.message || 'Safety evaluation failed.');
    } finally {
      setEvaluating(false);
    }
  };

  return (
    <GlassCard accent="orange" className="p-6 space-y-4">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-white">Run 3-Layer Safety Evaluation</h2>
          <p className="text-xs text-slate-400 mt-1">
            Evaluates a completed call transcript independently with Deterministic Rules (L1), LLM Judge (L2), and Qdrant Policy Verification (L3).
          </p>
        </div>
        <ShieldAlert className="h-5 w-5 text-orange-300 shrink-0" />
      </div>

      <form onSubmit={handleRun} className="space-y-4">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">
              Transcribed Call
            </label>
            <select
              value={effectiveCallId}
              onChange={(e) => setSelectedCallId(e.target.value)}
              disabled={calls.length === 0}
              className="w-full rounded-xl border border-white/10 bg-black/60 px-3 py-2 text-sm text-white focus:border-orange-400/60 focus:outline-none"
            >
              {calls.length === 0 ? (
                <option value="">No completed calls available</option>
              ) : (
                calls.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.title} ({c.file_format || c.source_type})
                  </option>
                ))
              )}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">
              Associate Agent (Optional)
            </label>
            <select
              value={selectedAgentId}
              onChange={(e) => setSelectedAgentId(e.target.value)}
              className="w-full rounded-xl border border-white/10 bg-black/60 px-3 py-2 text-sm text-white focus:border-orange-400/60 focus:outline-none"
            >
              <option value="">Auto-match by call agent</option>
              {agents.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.name}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">
              Layer 2 LLM Provider
            </label>
            <select
              value={provider}
              onChange={(e) => setProvider(e.target.value)}
              disabled={!runLlm}
              className="w-full rounded-xl border border-white/10 bg-black/60 px-3 py-2 text-sm text-white focus:border-orange-400/60 focus:outline-none disabled:opacity-45"
            >
              <option value="">Auto (Configured Env Key)</option>
              <option value="gemini">Google Gemini</option>
              <option value="groq">Groq</option>
            </select>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-5 text-xs text-slate-300">
          <label className="inline-flex items-center gap-2 cursor-pointer">
            <input
              type="checkbox"
              checked={runLlm}
              onChange={(e) => setRunLlm(e.target.checked)}
              className="accent-purple-400"
            />
            Enable Layer 2 Probabilistic LLM Evaluation
          </label>
          <label className="inline-flex items-center gap-2 cursor-pointer">
            <input
              type="checkbox"
              checked={runRag}
              onChange={(e) => setRunRag(e.target.checked)}
              className="accent-emerald-400"
            />
            Enable Layer 3 Qdrant Policy Verification
          </label>
        </div>

        {error && (
          <div className="rounded-xl border border-rose-500/35 bg-rose-500/10 px-3.5 py-2.5 text-xs text-rose-200 flex items-start gap-2">
            <AlertCircle className="h-4 w-4 text-rose-400 shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}

        {lastResult && (
          <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-4 py-3 text-xs text-emerald-100 space-y-1">
            <div className="flex items-center gap-2 font-semibold">
              <CheckCircle2 className="h-4 w-4 text-emerald-400" />
              Evaluation Completed — Risk: {lastResult.overall_risk} · Safety Score:{' '}
              {lastResult.safety_score}%
            </div>
            <div className="text-slate-300 font-mono">
              L1 Rules: {lastResult.layer1_count} · L2 LLM ({lastResult.layer2_status}):{' '}
              {lastResult.layer2_count} · L3 RAG ({lastResult.layer3_status}):{' '}
              {lastResult.retrieved_policies_count} policies
            </div>
          </div>
        )}

        <button
          type="submit"
          disabled={evaluating || !effectiveCallId}
          className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-orange-500/25 to-purple-500/25 border border-orange-400/40 px-5 py-2.5 text-xs font-semibold text-white hover:border-orange-300 disabled:opacity-45 disabled:cursor-not-allowed transition cursor-pointer"
        >
          <Play className="h-3.5 w-3.5 text-orange-300" />
          {evaluating ? 'Running 3-Layer Evaluation...' : 'Evaluate Selected Call'}
        </button>
      </form>
    </GlassCard>
  );
}
