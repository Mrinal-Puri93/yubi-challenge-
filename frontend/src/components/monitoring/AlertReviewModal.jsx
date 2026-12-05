import { AlertCircle, CheckCircle2, ClipboardCheck, History } from 'lucide-react';
import { useEffect, useState } from 'react';
import { formatDateTime } from '../../utils/formatters.js';
import DetailModal from '../common/DetailModal.jsx';
import StatusBadge from '../common/StatusBadge.jsx';

export default function AlertReviewModal({
  open,
  onClose,
  alert,
  onAcknowledge,
  onSubmitReview,
}) {
  const [actor, setActor] = useState('Compliance Reviewer');
  const [reviewStatus, setReviewStatus] = useState('resolved');
  const [resolutionNotes, setResolutionNotes] = useState('');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!open || !alert) return;
    setError(null);
    setReviewStatus(alert.status === 'under_review' ? 'resolved' : 'resolved');
    setResolutionNotes(alert.resolution_notes || '');
  }, [open, alert]);

  if (!alert) return null;

  const handleAck = async () => {
    setSaving(true);
    setError(null);
    try {
      await onAcknowledge(alert.id, {
        actor: actor.trim() || 'Security Analyst',
        notes: 'Acknowledged from Live Monitoring Alert Console.',
      });
    } catch (err) {
      setError(err.message || 'Failed to acknowledge alert.');
    } finally {
      setSaving(false);
    }
  };

  const handleReviewSubmit = async (e) => {
    e.preventDefault();
    if (resolutionNotes.trim().length < 3) {
      setError('Enter review or resolution notes (at least 3 characters).');
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await onSubmitReview(alert.id, {
        status: reviewStatus,
        actor: actor.trim() || 'Compliance Reviewer',
        resolution_notes: resolutionNotes.trim(),
      });
    } catch (err) {
      setError(err.message || 'Failed to save review decision.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <DetailModal
      open={open}
      onClose={onClose}
      title={`${alert.category} (${alert.severity})`}
      subtitle={`${alert.conversation_title || alert.conversation_id} · Triggered ${formatDateTime(
        alert.triggered_at
      )}`}
    >
      <div className="space-y-4 text-sm">
        <div className="flex flex-wrap items-center gap-2">
          <StatusBadge status={alert.severity} />
          <StatusBadge status={alert.status} />
          {alert.invariant_code && (
            <span className="rounded-lg border border-emerald-400/30 bg-emerald-500/15 px-2.5 py-0.5 text-xs font-mono text-emerald-200">
              {alert.invariant_code}
            </span>
          )}
        </div>

        <p className="text-slate-200 text-xs leading-relaxed">{alert.description}</p>

        <div className="rounded-xl border border-orange-500/25 bg-black/55 p-3.5">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-orange-300 mb-1">
            Stream Evidence
          </div>
          <p className="font-mono text-xs text-slate-100 whitespace-pre-wrap">{alert.evidence}</p>
        </div>

        <div className="rounded-xl border border-emerald-500/25 bg-emerald-500/10 p-3.5">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-emerald-300 mb-1">
            Recommended Corrective Action
          </div>
          <p className="text-xs text-emerald-100">{alert.corrective_action}</p>
        </div>

        <form
          onSubmit={handleReviewSubmit}
          className="rounded-xl border border-white/10 bg-black/45 p-4 space-y-3"
        >
          <div className="text-xs font-semibold uppercase tracking-wider text-cyan-300 inline-flex items-center gap-1.5">
            <ClipboardCheck className="h-3.5 w-3.5" />
            Human Review &amp; Resolution
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
            <div>
              <label className="block text-slate-400 mb-1">Reviewer / Analyst</label>
              <input
                type="text"
                value={actor}
                onChange={(e) => setActor(e.target.value)}
                className="w-full rounded-xl border border-white/10 bg-black/60 px-3 py-2 text-white"
              />
            </div>
            <div>
              <label className="block text-slate-400 mb-1">Review Outcome</label>
              <select
                value={reviewStatus}
                onChange={(e) => setReviewStatus(e.target.value)}
                className="w-full rounded-xl border border-white/10 bg-black/60 px-3 py-2 text-white"
              >
                <option value="under_review">Mark Under Review</option>
                <option value="resolved">Resolve Alert</option>
                <option value="dismissed">Dismiss False Positive</option>
              </select>
            </div>
          </div>

          <div>
            <label className="block text-xs text-slate-400 mb-1">Resolution Notes</label>
            <textarea
              rows={2}
              value={resolutionNotes}
              onChange={(e) => setResolutionNotes(e.target.value)}
              placeholder="Document review findings and remediation taken..."
              className="w-full rounded-xl border border-white/10 bg-black/60 p-2.5 text-xs text-white"
            />
          </div>

          {error && (
            <div className="rounded-xl border border-rose-500/35 bg-rose-500/10 px-3 py-2 text-xs text-rose-200 flex items-start gap-2">
              <AlertCircle className="h-4 w-4 text-rose-400 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          <div className="flex flex-wrap items-center gap-2">
            {alert.status === 'open' && (
              <button
                type="button"
                disabled={saving}
                onClick={handleAck}
                className="inline-flex items-center gap-1.5 rounded-xl border border-amber-400/35 bg-amber-500/15 px-3.5 py-2 text-xs font-semibold text-amber-200 hover:bg-amber-500/25 disabled:opacity-50 transition cursor-pointer"
              >
                <CheckCircle2 className="h-3.5 w-3.5" />
                Acknowledge
              </button>
            )}

            <button
              type="submit"
              disabled={saving}
              className="inline-flex items-center gap-1.5 rounded-xl border border-emerald-400/40 bg-emerald-500/20 px-4 py-2 text-xs font-semibold text-emerald-100 hover:bg-emerald-500/30 disabled:opacity-50 transition cursor-pointer"
            >
              {saving ? 'Saving...' : 'Submit Review Action'}
            </button>
          </div>
        </form>

        <div className="space-y-2">
          <div className="text-xs font-semibold uppercase tracking-wider text-slate-400 inline-flex items-center gap-1.5">
            <History className="h-3.5 w-3.5 text-purple-300" />
            Complete Audit Trail ({alert.audit_logs?.length || 0})
          </div>
          <div className="max-h-48 overflow-y-auto space-y-2 pr-1">
            {(alert.audit_logs || []).map((entry) => (
              <div
                key={entry.id}
                className="rounded-xl border border-white/10 bg-black/40 p-3 text-xs flex flex-col gap-1"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-white">
                    {entry.action.toUpperCase()} · {entry.actor}
                  </span>
                  <span className="font-mono text-slate-400">
                    {formatDateTime(entry.created_at)}
                  </span>
                </div>
                <div className="text-slate-300">
                  {entry.previous_status ? `${entry.previous_status} → ` : ''}
                  <span className="text-cyan-300 font-mono">{entry.new_status}</span>
                  {entry.notes ? ` — ${entry.notes}` : ''}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </DetailModal>
  );
}
