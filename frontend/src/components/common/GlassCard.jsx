const ACCENT_TOP_BORDERS = {
  cyan: 'before:from-cyan-400/70 before:via-cyan-500/20 before:to-transparent',
  purple: 'before:from-purple-400/70 before:via-purple-500/20 before:to-transparent',
  green: 'before:from-emerald-400/70 before:via-emerald-500/20 before:to-transparent',
  orange: 'before:from-orange-400/70 before:via-orange-500/20 before:to-transparent',
  none: '',
};

export default function GlassCard({
  children,
  className = '',
  hoverable = true,
  accent = 'none',
  onClick,
}) {
  const accentClasses =
    accent !== 'none'
      ? `relative overflow-hidden before:content-[""] before:absolute before:inset-x-0 before:top-0 before:h-[2px] before:bg-gradient-to-r ${ACCENT_TOP_BORDERS[accent] || ''}`
      : '';

  return (
    <div
      onClick={onClick}
      className={`vg-glass rounded-2xl ${hoverable ? 'vg-glass-hover' : ''} ${accentClasses} ${
        onClick ? 'cursor-pointer' : ''
      } ${className}`}
    >
      {children}
    </div>
  );
}
