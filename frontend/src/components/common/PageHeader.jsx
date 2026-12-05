export default function PageHeader({
  eyebrow,
  title,
  description,
  badge = 'Sample Telemetry Preview',
  actions,
}) {
  return (
    <div className="flex flex-col lg:flex-row lg:items-end lg:justify-between gap-4">
      <div>
        <div className="flex flex-wrap items-center gap-2">
          {eyebrow && (
            <span className="text-xs font-semibold uppercase tracking-widest text-cyan-400">
              {eyebrow}
            </span>
          )}
          {badge && (
            <span className="rounded-full border border-purple-500/30 bg-purple-500/10 px-2.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-purple-300">
              {badge}
            </span>
          )}
        </div>
        <h1 className="mt-1.5 text-2xl sm:text-3xl font-bold tracking-tight text-white">
          {title}
        </h1>
        {description && (
          <p className="mt-1.5 text-sm text-slate-400 max-w-3xl">{description}</p>
        )}
      </div>

      {actions && <div className="flex flex-wrap items-center gap-2.5">{actions}</div>}
    </div>
  );
}
