import GlassCard from './GlassCard.jsx';

export default function ChartCard({
  title,
  subtitle,
  accent = 'cyan',
  rightSlot,
  heightClass = 'h-72',
  children,
}) {
  return (
    <GlassCard accent={accent} className="p-5 flex flex-col gap-4">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <div>
          <h2 className="text-base font-semibold text-white tracking-tight">{title}</h2>
          {subtitle && <p className="text-xs text-slate-400 mt-0.5">{subtitle}</p>}
        </div>
        {rightSlot && <div className="flex items-center gap-2">{rightSlot}</div>}
      </div>

      <div className={`w-full ${heightClass}`}>{children}</div>
    </GlassCard>
  );
}
