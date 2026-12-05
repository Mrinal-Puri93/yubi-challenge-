import { Link } from 'react-router-dom';
import StatusBadge from '../components/common/StatusBadge.jsx';
import { formatTimestamp } from '../utils/formatters.js';

const STACK_COMPONENTS = [
  {
    name: 'Frontend Interface',
    tech: 'React + Vite + Tailwind CSS (JavaScript)',
    description: 'Pure JSX/JS architecture with React Router and Axios service layer.',
  },
  {
    name: 'Backend API',
    tech: 'Python + FastAPI + Pydantic v2',
    description: 'Structured logging, request correlation IDs, and centralized exception handlers.',
  },
  {
    name: 'Relational Store',
    tech: 'PostgreSQL + SQLAlchemy + Alembic',
    description: 'Transactional ORM foundation with versioned schema migrations.',
  },
  {
    name: 'Vector & Cache Layer',
    tech: 'Qdrant + Redis',
    description: 'Semantic vector retrieval and low-latency state caching readiness.',
  },
];

export default function DashboardPage({ health, loading, error, lastCheckedAt, onRefresh }) {
  const overallStatus = loading && !health ? 'checking' : error ? 'down' : health?.status || 'checking';

  return (
    <div className="space-y-8">
      <section className="rounded-2xl border border-slate-800 bg-gradient-to-br from-slate-900 via-slate-900 to-indigo-950/40 p-6 sm:p-8 shadow-lg">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div>
            <span className="inline-flex items-center rounded-md bg-indigo-500/15 px-2.5 py-1 text-xs font-medium text-indigo-300 border border-indigo-500/30">
              Phase 0 Foundation
            </span>
            <h1 className="mt-3 text-2xl sm:text-3xl font-bold tracking-tight text-white">
              VoiceGuard AI Platform Ready
            </h1>
            <p className="mt-2 max-w-2xl text-sm sm:text-base text-slate-300">
              Core infrastructure, API health diagnostics, database migrations, and the JavaScript
              frontend workspace are wired and ready for Phase 1 voice agent capabilities.
            </p>
          </div>

          <div className="flex flex-col items-start sm:items-end gap-2">
            <StatusBadge status={overallStatus} />
            <span className="text-xs text-slate-400">
              Last checked: {formatTimestamp(lastCheckedAt)}
            </span>
            <div className="flex items-center gap-2 mt-1">
              <button
                type="button"
                onClick={onRefresh}
                disabled={loading}
                className="rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-500 disabled:opacity-50 transition cursor-pointer"
              >
                {loading ? 'Checking...' : 'Refresh Health'}
              </button>
              <Link
                to="/status"
                className="rounded-lg border border-slate-700 bg-slate-800/80 px-3.5 py-2 text-xs font-semibold text-slate-200 hover:bg-slate-800 transition"
              >
                Inspect Services
              </Link>
            </div>
          </div>
        </div>

        {error && (
          <div className="mt-5 rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-sm text-rose-200">
            Backend connection note: {error}. Start the FastAPI backend on port 8000 to inspect live
            dependency probes.
          </div>
        )}
      </section>

      <section>
        <h2 className="text-lg font-semibold text-slate-100 mb-4">
          Foundation Architecture
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {STACK_COMPONENTS.map((item) => (
            <div
              key={item.name}
              className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 hover:border-slate-700 transition"
            >
              <div className="text-xs font-semibold uppercase tracking-wider text-cyan-400">
                {item.name}
              </div>
              <div className="mt-1 text-base font-semibold text-white">
                {item.tech}
              </div>
              <p className="mt-2 text-sm text-slate-400">
                {item.description}
              </p>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
