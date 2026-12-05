import { Outlet } from 'react-router-dom';
import { useSidebar } from '../../hooks/useSidebar.js';
import Sidebar from './Sidebar.jsx';
import Topbar from './Topbar.jsx';

export default function AppShell({ health, loading, error, onRefresh }) {
  const { collapsed, mobileOpen, toggleCollapsed, openMobile, closeMobile } =
    useSidebar();

  return (
    <div className="min-h-screen vg-bg-canvas text-slate-100 flex">
      <Sidebar
        collapsed={collapsed}
        mobileOpen={mobileOpen}
        onToggleCollapse={toggleCollapsed}
        onCloseMobile={closeMobile}
      />

      <div className="flex-1 min-w-0 flex flex-col">
        <Topbar
          onOpenMobile={openMobile}
          health={health}
          loading={loading}
          error={error}
          onRefresh={onRefresh}
        />

        <main className="flex-1 px-4 sm:px-6 lg:px-8 py-6 sm:py-8 max-w-[1440px] w-full mx-auto">
          <Outlet />
        </main>

        <footer className="border-t border-white/[0.06] px-6 py-4 text-xs text-slate-500 flex flex-col sm:flex-row items-center justify-between gap-2">
          <span>VoiceGuard AI &middot; Phase 1 Frontend Dashboard (JavaScript + React)</span>
          <span>Live infrastructure health via /api/v1/health &middot; Sample telemetry labelled</span>
        </footer>
      </div>
    </div>
  );
}
