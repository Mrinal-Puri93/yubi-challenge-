import { Link } from 'react-router-dom';
import GlassCard from '../components/common/GlassCard.jsx';

export default function NotFoundPage() {
  return (
    <GlassCard accent="orange" className="p-10 text-center max-w-lg mx-auto my-10">
      <div className="text-sm font-semibold uppercase tracking-widest text-orange-400">
        404
      </div>
      <h1 className="mt-2 text-2xl font-bold text-white">Route Not Found</h1>
      <p className="mt-2 text-sm text-slate-400">
        The requested dashboard view does not exist in VoiceGuard AI.
      </p>
      <Link
        to="/"
        className="mt-6 inline-flex items-center rounded-xl bg-cyan-500/20 border border-cyan-400/35 px-4 py-2 text-sm font-semibold text-cyan-200 hover:bg-cyan-500/30 transition"
      >
        Return to Overview Dashboard
      </Link>
    </GlassCard>
  );
}
