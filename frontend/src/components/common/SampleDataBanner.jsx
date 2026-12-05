import { FlaskConical } from 'lucide-react';

export default function SampleDataBanner({
  title = 'Preview Mode — Simulated Telemetry Data',
  description = 'Displayed metrics, call streams, policies, and invariant logs are clearly labelled sample datasets prepared for Phase 1 UI integration. Live backend persistence and telemetry streams connect in Phase 2+.',
}) {
  return (
    <div className="rounded-xl border border-purple-500/25 bg-gradient-to-r from-purple-500/10 via-cyan-500/5 to-transparent px-4 py-3 flex items-start gap-3">
      <div className="mt-0.5 rounded-lg bg-purple-500/15 border border-purple-500/30 p-1.5 text-purple-300 shrink-0">
        <FlaskConical className="h-4 w-4" />
      </div>
      <div className="text-xs sm:text-sm leading-relaxed">
        <span className="font-semibold text-purple-200">{title}: </span>
        <span className="text-slate-300">{description}</span>
      </div>
    </div>
  );
}
