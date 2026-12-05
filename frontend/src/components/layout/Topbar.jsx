import { LogIn, LogOut, Menu, RefreshCw, Shield } from 'lucide-react';
import { useState } from 'react';
import { Link } from 'react-router-dom';
import { clearStoredSession, getStoredUser } from '../../api/authApi.js';
import AuthModal from '../auth/AuthModal.jsx';
import StatusBadge from '../common/StatusBadge.jsx';

export default function Topbar({ onOpenMobile, health, loading, error, onRefresh }) {
  const [authUser, setAuthUser] = useState(getStoredUser);
  const [authOpen, setAuthOpen] = useState(false);

  const badgeStatus =
    loading && !health ? 'checking' : error ? 'down' : health?.status || 'checking';

  const handleLogout = () => {
    clearStoredSession();
    setAuthUser(null);
  };

  return (
    <>
      <header className="sticky top-0 z-20 h-16 border-b border-white/[0.08] bg-[#05070d]/80 backdrop-blur-xl px-4 sm:px-6 flex items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={onOpenMobile}
            aria-label="Open navigation menu"
            className="lg:hidden rounded-xl border border-white/10 bg-white/5 p-2 text-slate-300 hover:text-white hover:bg-white/10 transition"
          >
            <Menu className="h-5 w-5" />
          </button>

          <div className="flex items-center gap-2.5">
            <span className="hidden sm:inline-flex items-center rounded-md border border-cyan-500/30 bg-cyan-500/10 px-2 py-0.5 text-[11px] font-semibold uppercase tracking-wider text-cyan-300">
              RBAC Protected
            </span>
            <span className="text-xs sm:text-sm text-slate-400">
              Voice AI Guardrail &amp; Invariant Telemetry
            </span>
          </div>
        </div>

        <div className="flex items-center gap-2.5">
          {authUser ? (
            <div className="flex items-center gap-2 rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-3 py-1.5 text-xs">
              <Shield className="h-3.5 w-3.5 text-emerald-300" />
              <span className="text-slate-200 font-medium">{authUser.username}</span>
              <span className="rounded bg-black/40 px-1.5 py-0.5 font-mono text-[10px] uppercase text-emerald-300">
                {authUser.role}
              </span>
              <button
                type="button"
                onClick={handleLogout}
                title="Sign out"
                aria-label="Sign out"
                className="text-slate-400 hover:text-white transition cursor-pointer ml-1"
              >
                <LogOut className="h-3.5 w-3.5" />
              </button>
            </div>
          ) : (
            <button
              type="button"
              onClick={() => setAuthOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-xl border border-cyan-500/35 bg-cyan-500/15 px-3 py-1.5 text-xs font-semibold text-cyan-200 hover:bg-cyan-500/25 transition cursor-pointer"
            >
              <LogIn className="h-3.5 w-3.5" />
              Sign In
            </button>
          )}

          <Link
            to="/status"
            className="hover:opacity-90 transition"
            title="Inspect backend PostgreSQL, Redis, and Qdrant health"
          >
            <StatusBadge
              status={badgeStatus}
              label={error ? 'Backend Offline' : `API ${badgeStatus}`}
            />
          </Link>

          <button
            type="button"
            onClick={onRefresh}
            disabled={loading}
            title="Refresh backend health probe"
            aria-label="Refresh backend health probe"
            className="rounded-xl border border-white/10 bg-white/5 p-2 text-slate-300 hover:text-cyan-300 hover:border-cyan-400/30 disabled:opacity-50 transition cursor-pointer"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </header>

      <AuthModal
        isOpen={authOpen}
        onClose={() => setAuthOpen(false)}
        onAuthenticated={(user) => setAuthUser(user)}
      />
    </>
  );
}
