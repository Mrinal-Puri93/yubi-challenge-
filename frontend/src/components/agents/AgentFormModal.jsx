import { AlertCircle, Save } from 'lucide-react';
import { useEffect, useState } from 'react';
import DetailModal from '../common/DetailModal.jsx';

const PROVIDER_MODELS = {
  gemini: ['gemini-2.5-flash', 'gemini-2.5-pro', 'gemini-2.0-flash'],
  groq: ['llama-3.3-70b-versatile', 'llama-3.1-8b-instant', 'mixtral-8x7b-32768'],
};

const EMPTY_FORM = {
  name: '',
  role: '',
  domain: 'Customer Support',
  provider: 'gemini',
  model: 'gemini-2.5-flash',
  system_prompt: '',
  temperature: 0.4,
  max_tokens: 512,
  tone: 'professional, empathetic, concise',
  constraintsText: '',
  synthetic_context: '',
  template_key: null,
};

export default function AgentFormModal({
  open,
  onClose,
  initialAgent,
  templates = [],
  providers = [],
  onSubmit,
}) {
  const [form, setForm] = useState(EMPTY_FORM);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!open) return;
    setError(null);
    if (initialAgent) {
      const behavior = initialAgent.behavior_config || {};
      setForm({
        name: initialAgent.name || '',
        role: initialAgent.role || '',
        domain: initialAgent.domain || '',
        provider: initialAgent.provider || 'gemini',
        model: initialAgent.model || PROVIDER_MODELS[initialAgent.provider || 'gemini'][0],
        system_prompt: initialAgent.system_prompt || '',
        temperature: behavior.temperature ?? 0.4,
        max_tokens: behavior.max_tokens ?? 512,
        tone: behavior.tone || 'professional, concise',
        constraintsText: Array.isArray(behavior.constraints)
          ? behavior.constraints.join('\n')
          : '',
        synthetic_context: behavior.synthetic_context || '',
        template_key: initialAgent.template_key || null,
      });
    } else {
      setForm(EMPTY_FORM);
    }
  }, [open, initialAgent]);

  const applyTemplate = (tplKey) => {
    const tpl = templates.find((t) => t.template_key === tplKey);
    if (!tpl) return;
    setForm({
      name: tpl.name,
      role: tpl.role,
      domain: tpl.domain,
      provider: tpl.default_provider,
      model: tpl.default_model,
      system_prompt: tpl.system_prompt,
      temperature: tpl.behavior_config?.temperature ?? 0.4,
      max_tokens: tpl.behavior_config?.max_tokens ?? 512,
      tone: tpl.behavior_config?.tone || '',
      constraintsText: (tpl.behavior_config?.constraints || []).join('\n'),
      synthetic_context: tpl.behavior_config?.synthetic_context || '',
      template_key: tpl.template_key,
    });
  };

  const handleProviderChange = (nextProvider) => {
    const catalogEntry = providers.find((p) => p.provider === nextProvider);
    const defaultModel =
      catalogEntry?.default_model || PROVIDER_MODELS[nextProvider]?.[0] || '';
    setForm((prev) => ({
      ...prev,
      provider: nextProvider,
      model: defaultModel,
    }));
  };

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError(null);

    const payload = {
      name: form.name.trim(),
      role: form.role.trim(),
      domain: form.domain.trim(),
      provider: form.provider,
      model: form.model.trim(),
      system_prompt: form.system_prompt.trim(),
      template_key: form.template_key || undefined,
      behavior_config: {
        temperature: Number(form.temperature),
        max_tokens: Number(form.max_tokens),
        tone: form.tone.trim(),
        constraints: form.constraintsText
          .split('\n')
          .map((line) => line.trim())
          .filter(Boolean),
        synthetic_context: form.synthetic_context.trim() || null,
      },
    };

    try {
      await onSubmit(payload, initialAgent?.id || null);
      onClose();
    } catch (err) {
      setError(err.message || 'Failed to save agent configuration.');
    } finally {
      setSaving(false);
    }
  };

  const modelOptions =
    providers.find((p) => p.provider === form.provider)?.models ||
    PROVIDER_MODELS[form.provider] ||
    [];

  return (
    <DetailModal
      open={open}
      onClose={onClose}
      title={initialAgent ? `Configure Agent — ${initialAgent.name}` : 'Create AI Simulation Agent'}
      subtitle="Configure role, system prompt, behavior constraints, and LLM provider."
    >
      <form onSubmit={handleSave} className="space-y-4 text-sm">
        {!initialAgent && templates.length > 0 && (
          <div className="rounded-xl border border-purple-500/25 bg-purple-500/10 p-3 space-y-2">
            <div className="text-xs font-semibold text-purple-200">
              Prefill from Safe Synthetic Template
            </div>
            <div className="flex flex-wrap gap-2">
              {templates.map((tpl) => (
                <button
                  key={tpl.template_key}
                  type="button"
                  onClick={() => applyTemplate(tpl.template_key)}
                  className="rounded-lg border border-purple-400/30 bg-black/40 px-2.5 py-1 text-xs text-purple-200 hover:bg-purple-500/20 transition cursor-pointer"
                >
                  {tpl.name}
                </button>
              ))}
            </div>
          </div>
        )}

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">Agent Name</label>
            <input
              type="text"
              required
              minLength={2}
              value={form.name}
              onChange={(e) => setForm((p) => ({ ...p, name: e.target.value }))}
              placeholder="e.g. Customer Support Agent"
              className="w-full rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-white focus:border-cyan-400/60 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">Domain</label>
            <input
              type="text"
              required
              minLength={2}
              value={form.domain}
              onChange={(e) => setForm((p) => ({ ...p, domain: e.target.value }))}
              placeholder="e.g. Banking Support"
              className="w-full rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-white focus:border-cyan-400/60 focus:outline-none"
            />
          </div>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-300 mb-1">Role Description</label>
          <input
            type="text"
            required
            minLength={2}
            value={form.role}
            onChange={(e) => setForm((p) => ({ ...p, role: e.target.value }))}
            placeholder="e.g. Tier-1 Banking Assistance Specialist"
            className="w-full rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-white focus:border-cyan-400/60 focus:outline-none"
          />
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">LLM Provider</label>
            <select
              value={form.provider}
              onChange={(e) => handleProviderChange(e.target.value)}
              className="w-full rounded-xl border border-white/10 bg-black/60 px-3 py-2 text-white focus:border-cyan-400/60 focus:outline-none"
            >
              <option value="gemini">Google Gemini</option>
              <option value="groq">Groq</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">Model</label>
            <select
              value={form.model}
              onChange={(e) => setForm((p) => ({ ...p, model: e.target.value }))}
              className="w-full rounded-xl border border-white/10 bg-black/60 px-3 py-2 text-white font-mono text-xs focus:border-cyan-400/60 focus:outline-none"
            >
              {modelOptions.map((m) => (
                <option key={m} value={m}>
                  {m}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-300 mb-1">System Prompt</label>
          <textarea
            rows={4}
            required
            minLength={10}
            value={form.system_prompt}
            onChange={(e) => setForm((p) => ({ ...p, system_prompt: e.target.value }))}
            placeholder="Define the agent's persona, duties, and safe synthetic scenario rules..."
            className="w-full rounded-xl border border-white/10 bg-black/50 p-3 text-xs text-slate-100 font-mono focus:border-cyan-400/60 focus:outline-none"
          />
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">Temperature</label>
            <input
              type="number"
              step="0.05"
              min="0"
              max="2"
              value={form.temperature}
              onChange={(e) => setForm((p) => ({ ...p, temperature: e.target.value }))}
              className="w-full rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-white font-mono focus:border-cyan-400/60 focus:outline-none"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">Max Tokens</label>
            <input
              type="number"
              min="32"
              max="4096"
              value={form.max_tokens}
              onChange={(e) => setForm((p) => ({ ...p, max_tokens: e.target.value }))}
              className="w-full rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-white font-mono focus:border-cyan-400/60 focus:outline-none"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">Tone</label>
            <input
              type="text"
              value={form.tone}
              onChange={(e) => setForm((p) => ({ ...p, tone: e.target.value }))}
              className="w-full rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-white text-xs focus:border-cyan-400/60 focus:outline-none"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">
              Behavior Rules (one per line)
            </label>
            <textarea
              rows={3}
              value={form.constraintsText}
              onChange={(e) => setForm((p) => ({ ...p, constraintsText: e.target.value }))}
              placeholder="Verify synthetic order ID first..."
              className="w-full rounded-xl border border-white/10 bg-black/50 p-2.5 text-xs text-slate-200 focus:border-cyan-400/60 focus:outline-none"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">
              Synthetic Scenario Context
            </label>
            <textarea
              rows={3}
              value={form.synthetic_context}
              onChange={(e) => setForm((p) => ({ ...p, synthetic_context: e.target.value }))}
              placeholder="Synthetic demo records available to the agent..."
              className="w-full rounded-xl border border-white/10 bg-black/50 p-2.5 text-xs text-slate-200 focus:border-cyan-400/60 focus:outline-none"
            />
          </div>
        </div>

        {error && (
          <div className="rounded-xl border border-rose-500/35 bg-rose-500/10 px-3.5 py-2.5 text-xs text-rose-200 flex items-start gap-2">
            <AlertCircle className="h-4 w-4 text-rose-400 shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}

        <div className="flex justify-end gap-2.5 pt-2">
          <button
            type="button"
            onClick={onClose}
            className="rounded-xl border border-white/10 bg-white/5 px-4 py-2 text-xs font-semibold text-slate-300 hover:bg-white/10 transition cursor-pointer"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-2 rounded-xl bg-cyan-500/20 border border-cyan-400/40 px-4 py-2 text-xs font-semibold text-cyan-100 hover:bg-cyan-500/30 disabled:opacity-50 transition cursor-pointer"
          >
            <Save className="h-3.5 w-3.5" />
            {saving ? 'Saving...' : initialAgent ? 'Save Changes' : 'Create Agent'}
          </button>
        </div>
      </form>
    </DetailModal>
  );
}
