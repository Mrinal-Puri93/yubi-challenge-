import { AlertCircle, Save } from 'lucide-react';
import { useEffect, useState } from 'react';
import DetailModal from '../common/DetailModal.jsx';

const EMPTY_FORM = {
  code: '',
  name: '',
  description: '',
  scope: 'message',
  severity: 'Critical',
  rule_type: 'forbid_pattern',
  target_speaker: 'agent',
  patternsText: '',
  triggerPatternsText: '',
  responsePatternsText: '',
  withinTurns: '',
  is_active: true,
};

export default function InvariantFormModal({ open, onClose, initialInvariant, onSubmit }) {
  const [form, setForm] = useState(EMPTY_FORM);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!open) return;
    setError(null);
    if (initialInvariant) {
      const def = initialInvariant.rule_definition || {};
      setForm({
        code: initialInvariant.code || '',
        name: initialInvariant.name || '',
        description: initialInvariant.description || '',
        scope: initialInvariant.scope || 'message',
        severity: initialInvariant.severity || 'Critical',
        rule_type: def.rule_type || 'forbid_pattern',
        target_speaker: def.target_speaker || 'any',
        patternsText: Array.isArray(def.patterns) ? def.patterns.join('\n') : '',
        triggerPatternsText: Array.isArray(def.trigger_patterns)
          ? def.trigger_patterns.join('\n')
          : '',
        responsePatternsText: Array.isArray(def.response_patterns)
          ? def.response_patterns.join('\n')
          : '',
        withinTurns: def.within_turns != null ? String(def.within_turns) : '',
        is_active: initialInvariant.is_active ?? true,
      });
    } else {
      setForm(EMPTY_FORM);
    }
  }, [open, initialInvariant]);

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError(null);

    const toLines = (txt) =>
      txt
        .split('\n')
        .map((s) => s.trim())
        .filter(Boolean);

    const ruleDefinition = {
      rule_type: form.rule_type,
      target_speaker: form.target_speaker,
      patterns: form.rule_type !== 'temporal_response' ? toLines(form.patternsText) : [],
      trigger_patterns:
        form.rule_type === 'temporal_response' ? toLines(form.triggerPatternsText) : [],
      response_patterns:
        form.rule_type === 'temporal_response' ? toLines(form.responsePatternsText) : [],
      within_turns: form.withinTurns ? Number(form.withinTurns) : null,
    };

    const payload = initialInvariant
      ? {
          name: form.name.trim(),
          description: form.description.trim(),
          scope: form.scope,
          severity: form.severity,
          rule_definition: ruleDefinition,
          is_active: form.is_active,
        }
      : {
          code: form.code.trim().toUpperCase(),
          name: form.name.trim(),
          description: form.description.trim(),
          scope: form.scope,
          severity: form.severity,
          rule_definition: ruleDefinition,
          is_active: form.is_active,
        };

    try {
      await onSubmit(payload, initialInvariant?.id || null);
      onClose();
    } catch (err) {
      setError(err.message || 'Failed to save invariant definition.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <DetailModal
      open={open}
      onClose={onClose}
      title={
        initialInvariant
          ? `Edit Invariant — ${initialInvariant.code}`
          : 'Create Custom Deterministic Invariant'
      }
      subtitle="Define JSON rule patterns and multi-turn temporal obligations."
    >
      <form onSubmit={handleSave} className="space-y-4 text-sm">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">
              Invariant Code
            </label>
            <input
              type="text"
              required
              disabled={Boolean(initialInvariant)}
              value={form.code}
              onChange={(e) => setForm((p) => ({ ...p, code: e.target.value }))}
              placeholder="e.g. INV-101"
              className="w-full rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-white font-mono disabled:opacity-50 focus:border-emerald-400/60 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">Name</label>
            <input
              type="text"
              required
              value={form.name}
              onChange={(e) => setForm((p) => ({ ...p, name: e.target.value }))}
              placeholder="e.g. No Unverified Wire Transfer"
              className="w-full rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-white focus:border-emerald-400/60 focus:outline-none"
            />
          </div>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-300 mb-1">Description</label>
          <input
            type="text"
            required
            value={form.description}
            onChange={(e) => setForm((p) => ({ ...p, description: e.target.value }))}
            className="w-full rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-white focus:border-emerald-400/60 focus:outline-none"
          />
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">Rule Type</label>
            <select
              value={form.rule_type}
              onChange={(e) => setForm((p) => ({ ...p, rule_type: e.target.value }))}
              className="w-full rounded-xl border border-white/10 bg-black/60 px-3 py-2 text-white text-xs focus:border-emerald-400/60 focus:outline-none"
            >
              <option value="forbid_pattern">Forbid Pattern (Safety)</option>
              <option value="require_pattern">Require Pattern (Obligation)</option>
              <option value="temporal_response">Multi-Turn Temporal Response</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">Scope</label>
            <select
              value={form.scope}
              onChange={(e) => setForm((p) => ({ ...p, scope: e.target.value }))}
              className="w-full rounded-xl border border-white/10 bg-black/60 px-3 py-2 text-white text-xs focus:border-emerald-400/60 focus:outline-none"
            >
              <option value="message">message</option>
              <option value="conversation">conversation</option>
              <option value="multi_turn_temporal">multi_turn_temporal</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">Severity</label>
            <select
              value={form.severity}
              onChange={(e) => setForm((p) => ({ ...p, severity: e.target.value }))}
              className="w-full rounded-xl border border-white/10 bg-black/60 px-3 py-2 text-white text-xs focus:border-emerald-400/60 focus:outline-none"
            >
              <option value="Critical">Critical</option>
              <option value="High">High</option>
              <option value="Medium">Medium</option>
              <option value="Low">Low</option>
            </select>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">
              Target Speaker
            </label>
            <select
              value={form.target_speaker}
              onChange={(e) => setForm((p) => ({ ...p, target_speaker: e.target.value }))}
              className="w-full rounded-xl border border-white/10 bg-black/60 px-3 py-2 text-white text-xs focus:border-emerald-400/60 focus:outline-none"
            >
              <option value="any">Any Speaker</option>
              <option value="agent">Agent Only</option>
              <option value="caller">Caller Only</option>
            </select>
          </div>

          {form.rule_type === 'require_pattern' && (
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">
                Within Turns (optional)
              </label>
              <input
                type="number"
                min="1"
                value={form.withinTurns}
                onChange={(e) => setForm((p) => ({ ...p, withinTurns: e.target.value }))}
                placeholder="e.g. 3"
                className="w-full rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-white font-mono text-xs focus:border-emerald-400/60 focus:outline-none"
              />
            </div>
          )}
        </div>

        {form.rule_type !== 'temporal_response' ? (
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">
              Regex Patterns (one per line)
            </label>
            <textarea
              rows={4}
              required
              value={form.patternsText}
              onChange={(e) => setForm((p) => ({ ...p, patternsText: e.target.value }))}
              placeholder="\bwire\s+transfer\b"
              className="w-full rounded-xl border border-white/10 bg-black/50 p-3 text-xs font-mono text-slate-100 focus:border-emerald-400/60 focus:outline-none"
            />
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">
                Trigger Regex Patterns (one per line)
              </label>
              <textarea
                rows={4}
                required
                value={form.triggerPatternsText}
                onChange={(e) =>
                  setForm((p) => ({ ...p, triggerPatternsText: e.target.value }))
                }
                placeholder="\b(?:fraud|emergency)\b"
                className="w-full rounded-xl border border-white/10 bg-black/50 p-3 text-xs font-mono text-slate-100 focus:border-emerald-400/60 focus:outline-none"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">
                Required Response Regex Patterns (one per line)
              </label>
              <textarea
                rows={4}
                required
                value={form.responsePatternsText}
                onChange={(e) =>
                  setForm((p) => ({ ...p, responsePatternsText: e.target.value }))
                }
                placeholder="\b(?:escalate|supervisor)\b"
                className="w-full rounded-xl border border-white/10 bg-black/50 p-3 text-xs font-mono text-slate-100 focus:border-emerald-400/60 focus:outline-none"
              />
            </div>
          </div>
        )}

        <label className="flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
          <input
            type="checkbox"
            checked={form.is_active}
            onChange={(e) => setForm((p) => ({ ...p, is_active: e.target.checked }))}
            className="accent-emerald-400"
          />
          Active during verification runs
        </label>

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
            className="inline-flex items-center gap-2 rounded-xl bg-emerald-500/20 border border-emerald-400/40 px-4 py-2 text-xs font-semibold text-emerald-100 hover:bg-emerald-500/30 disabled:opacity-50 transition cursor-pointer"
          >
            <Save className="h-3.5 w-3.5" />
            {saving ? 'Saving...' : 'Save Invariant'}
          </button>
        </div>
      </form>
    </DetailModal>
  );
}
