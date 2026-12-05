import GlassCard from './GlassCard.jsx';

const ACCENT_ICON_BG = {
  cyan: 'bg-cyan-500/15 text-cyan-300 border-cyan-500/30',
  purple: 'bg-purple-500/15 text-purple-300 border-purple-500/30',
  green: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
  orange: 'bg-orange-500/15 text-orange-300 border-orange-500/30',
};

const TREND_TONES = {
  positive: 'text-emerald-300 bg-emerald-500/10 border-emerald-500/25',
  negative: 'text-orange-300 bg-orange-500/10 border-orange-500/25',
  neutral: 'text-slate-300 bg-slate-500/10 border-slate-500/25',
};

export default function KpiCard({
  title,
  value,
  subtitle,
  delta,
  deltaTone = 'neutral',
  accent = 'cyan',
  icon: Icon,
  badge = 'SAMPLE',
}) {
  return (
    <GlassCard accent={accent} className="p-5 flex flex-col justify-between gap-4">
      <div className="flex items-start justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <span className="text-xs font-medium uppercase tracking-wider text-slate-400">
              {title}
            </span>
            {badge && (
              <span className="rounded px-1.5 py-0.5 text-[10px] font-semibold tracking-wider uppercase bg-white/5 text-slate-400 border border-white/10">
                {badge}
              </span>
            )}
          </div>
          <div className="mt-2 text-2xl sm:text-3xl font-bold tracking-tight text-white tabular-nums">
            {value}
          </div>
        </div>

        {Icon && (
          <div
            className={`h-10 w-10 rounded-xl border flex items-center justify-center shrink-0 ${
              ACCENT_ICON_BG[accent] || ACCENT_ICON_BG.cyan
            }`}
          >
            <Icon className="h-5 w-5" />
          </div>
        )}
      </div>

      <div className="flex items-center justify-between gap-2 text-xs">
        <span className="text-slate-400 truncate">{subtitle}</span>
        {delta && (
          <span
            className={`shrink-0 rounded-full border px-2 py-0.5 font-medium tabular-nums ${
              TREND_TONES[deltaTone] || TREND_TONES.neutral
            }`}
          >
            {delta}
          </span>
        )}
      </div>
    </GlassCard>
  );
}
