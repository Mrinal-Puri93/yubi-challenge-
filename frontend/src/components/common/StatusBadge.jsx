const STATUS_STYLES = {
  healthy: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
  up: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
  pass: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
  active: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
  low: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
  completed: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
  live: 'bg-cyan-500/15 text-cyan-300 border-cyan-500/35',
  audit: 'bg-cyan-500/15 text-cyan-300 border-cyan-500/30',
  info: 'bg-cyan-500/15 text-cyan-300 border-cyan-500/30',
  enforced: 'bg-purple-500/15 text-purple-300 border-purple-500/30',
  block: 'bg-purple-500/15 text-purple-300 border-purple-500/30',
  degraded: 'bg-orange-500/15 text-orange-300 border-orange-500/35',
  elevated: 'bg-orange-500/15 text-orange-300 border-orange-500/35',
  warn: 'bg-orange-500/15 text-orange-300 border-orange-500/35',
  warning: 'bg-orange-500/15 text-orange-300 border-orange-500/35',
  review: 'bg-orange-500/15 text-orange-300 border-orange-500/35',
  high: 'bg-orange-500/15 text-orange-300 border-orange-500/35',
  medium: 'bg-amber-500/15 text-amber-300 border-amber-500/35',
  deterministic: 'bg-cyan-500/15 text-cyan-300 border-cyan-500/35',
  probabilistic: 'bg-purple-500/15 text-purple-300 border-purple-500/35',
  rag_evidence: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/35',
  critical: 'bg-rose-500/15 text-rose-300 border-rose-500/35',
  down: 'bg-rose-500/15 text-rose-300 border-rose-500/35',
  fail: 'bg-rose-500/15 text-rose-300 border-rose-500/35',
  paused: 'bg-slate-500/15 text-slate-300 border-slate-500/30',
  checking: 'bg-slate-500/15 text-slate-300 border-slate-500/30',
  unknown: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
  not_applicable: 'bg-slate-500/15 text-slate-300 border-slate-500/30',
  open: 'bg-rose-500/15 text-rose-300 border-rose-500/35',
  acknowledged: 'bg-amber-500/15 text-amber-300 border-amber-500/35',
  under_review: 'bg-purple-500/15 text-purple-300 border-purple-500/35',
  resolved: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
  dismissed: 'bg-slate-500/15 text-slate-300 border-slate-500/30',
  ended: 'bg-slate-500/15 text-slate-300 border-slate-500/30',
};

const DOT_STYLES = {
  healthy: 'bg-emerald-400',
  up: 'bg-emerald-400',
  pass: 'bg-emerald-400',
  active: 'bg-emerald-400',
  low: 'bg-emerald-400',
  completed: 'bg-emerald-400',
  live: 'bg-cyan-400 animate-pulse',
  audit: 'bg-cyan-400',
  info: 'bg-cyan-400',
  enforced: 'bg-purple-400',
  block: 'bg-purple-400',
  degraded: 'bg-orange-400',
  elevated: 'bg-orange-400',
  warn: 'bg-orange-400',
  warning: 'bg-orange-400',
  review: 'bg-orange-400',
  high: 'bg-orange-400',
  medium: 'bg-amber-400',
  deterministic: 'bg-cyan-400',
  probabilistic: 'bg-purple-400',
  rag_evidence: 'bg-emerald-400',
  critical: 'bg-rose-400 animate-pulse',
  down: 'bg-rose-400',
  fail: 'bg-rose-400',
  paused: 'bg-slate-400',
  checking: 'bg-slate-400 animate-pulse',
  unknown: 'bg-amber-400',
  not_applicable: 'bg-slate-400',
  open: 'bg-rose-400 animate-pulse',
  acknowledged: 'bg-amber-400',
  under_review: 'bg-purple-400',
  resolved: 'bg-emerald-400',
  dismissed: 'bg-slate-400',
  ended: 'bg-slate-400',
};

export default function StatusBadge({ status = 'checking', label }) {
  const normalized = String(status).toLowerCase();
  const badgeStyle = STATUS_STYLES[normalized] || STATUS_STYLES.checking;
  const dotStyle = DOT_STYLES[normalized] || DOT_STYLES.checking;

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold uppercase tracking-wide ${badgeStyle}`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${dotStyle}`} />
      {label || normalized}
    </span>
  );
}
