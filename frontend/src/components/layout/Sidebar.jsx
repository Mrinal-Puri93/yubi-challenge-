import {
  Activity,
  BarChart3,
  Bot,
  CheckCheck,
  ChevronLeft,
  ChevronRight,
  FileAudio,
  FileText,
  LayoutDashboard,
  Radio,
  Settings,
  ShieldAlert,
  ShieldCheck,
  X,
} from 'lucide-react';
import { NavLink } from 'react-router-dom';

const NAV_GROUPS = [
  {
    label: 'Command',
    items: [
      { to: '/', label: 'Overview Dashboard', icon: LayoutDashboard, end: true },
      { to: '/voice-processing', label: 'Voice Processing', icon: FileAudio },
      { to: '/live-calls', label: 'Live Call Monitoring', icon: Radio },
      { to: '/analytics', label: 'Call Analytics', icon: BarChart3 },
    ],
  },
  {
    label: 'Guardrails & AI',
    items: [
      { to: '/agents', label: 'Agent Management', icon: Bot },
      { to: '/policies', label: 'Policy Center', icon: ShieldCheck },
      { to: '/safety-eval', label: 'Safety Evaluation', icon: ShieldAlert },
      { to: '/invariants', label: 'Invariant Verification', icon: CheckCheck },
      { to: '/benchmarks', label: 'Benchmarking', icon: BarChart3 },
    ],
  },
  {
    label: 'Governance',
    items: [
      { to: '/reports', label: 'Reports', icon: FileText },
      { to: '/settings', label: 'Settings', icon: Settings },
    ],
  },
];

function SidebarContent({ collapsed, onToggleCollapse, onNavigate, isMobile = false }) {
  return (
    <div className="flex h-full flex-col justify-between bg-[#05070d]/95 backdrop-blur-xl border-r border-white/[0.08]">
      <div>
        <div
          className={`flex items-center h-16 border-b border-white/[0.08] px-4 ${
            collapsed && !isMobile ? 'justify-center' : 'justify-between'
          }`}
        >
          <div className="flex items-center gap-3 overflow-hidden">
            <div className="h-9 w-9 shrink-0 rounded-xl bg-gradient-to-br from-purple-500 via-cyan-500 to-emerald-400 p-[1px] shadow-lg shadow-cyan-500/20">
              <div className="h-full w-full rounded-[11px] bg-[#070a12] flex items-center justify-center">
                <ShieldCheck className="h-5 w-5 text-cyan-300" />
              </div>
            </div>
            {(!collapsed || isMobile) && (
              <div className="min-w-0">
                <div className="text-sm font-bold tracking-tight text-white truncate">
                  VoiceGuard AI
                </div>
                <div className="text-[11px] font-medium text-cyan-400/90 truncate">
                  Cyber Safety Console
                </div>
              </div>
            )}
          </div>

          {isMobile ? (
            <button
              type="button"
              onClick={onNavigate}
              aria-label="Close navigation menu"
              className="rounded-lg p-1.5 text-slate-400 hover:bg-white/10 hover:text-white transition"
            >
              <X className="h-4 w-4" />
            </button>
          ) : (
            !collapsed && (
              <button
                type="button"
                onClick={onToggleCollapse}
                aria-label="Collapse sidebar"
                title="Collapse sidebar"
                className="rounded-lg border border-white/10 bg-white/5 p-1.5 text-slate-400 hover:text-cyan-300 hover:border-cyan-400/30 transition cursor-pointer"
              >
                <ChevronLeft className="h-4 w-4" />
              </button>
            )
          )}
        </div>

        {collapsed && !isMobile && (
          <div className="px-3 pt-3 flex justify-center">
            <button
              type="button"
              onClick={onToggleCollapse}
              aria-label="Expand sidebar"
              title="Expand sidebar"
              className="rounded-lg border border-white/10 bg-white/5 p-2 text-slate-400 hover:text-cyan-300 hover:border-cyan-400/30 transition cursor-pointer"
            >
              <ChevronRight className="h-4 w-4" />
            </button>
          </div>
        )}

        <nav className="px-3 py-4 space-y-5 overflow-y-auto" aria-label="Main navigation">
          {NAV_GROUPS.map((group) => (
            <div key={group.label}>
              {(!collapsed || isMobile) && (
                <div className="px-3 mb-2 text-[10px] font-semibold uppercase tracking-widest text-slate-500">
                  {group.label}
                </div>
              )}
              <div className="space-y-1">
                {group.items.map((item) => {
                  const Icon = item.icon;
                  return (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      end={item.end}
                      onClick={isMobile ? onNavigate : undefined}
                      title={collapsed && !isMobile ? item.label : undefined}
                      className={({ isActive }) =>
                        `group flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-all duration-200 ${
                          collapsed && !isMobile ? 'justify-center px-2' : ''
                        } ${
                          isActive
                            ? 'bg-gradient-to-r from-purple-500/20 via-cyan-500/15 to-transparent text-white border border-cyan-400/30 shadow-[0_0_20px_-6px_rgba(34,211,238,0.45)]'
                            : 'text-slate-400 hover:text-slate-100 hover:bg-white/[0.05] border border-transparent'
                        }`
                      }
                    >
                      {({ isActive }) => (
                        <>
                          <Icon
                            className={`h-4 w-4 shrink-0 transition-colors ${
                              isActive
                                ? 'text-cyan-300'
                                : 'text-slate-400 group-hover:text-cyan-300'
                            }`}
                          />
                          {(!collapsed || isMobile) && (
                            <span className="truncate">{item.label}</span>
                          )}
                        </>
                      )}
                    </NavLink>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>
      </div>

      <div className="p-3 border-t border-white/[0.08]">
        <NavLink
          to="/status"
          onClick={isMobile ? onNavigate : undefined}
          title={collapsed && !isMobile ? 'Infrastructure Health' : undefined}
          className={({ isActive }) =>
            `flex items-center gap-3 rounded-xl px-3 py-2.5 text-xs font-medium transition ${
              collapsed && !isMobile ? 'justify-center px-2' : ''
            } ${
              isActive
                ? 'bg-emerald-500/15 text-emerald-300 border border-emerald-500/30'
                : 'text-slate-400 hover:text-slate-200 hover:bg-white/[0.05] border border-transparent'
            }`
          }
        >
          <Activity className="h-4 w-4 shrink-0 text-emerald-400" />
          {(!collapsed || isMobile) && <span>Infrastructure Health</span>}
        </NavLink>
      </div>
    </div>
  );
}

export default function Sidebar({
  collapsed,
  mobileOpen,
  onToggleCollapse,
  onCloseMobile,
}) {
  return (
    <>
      <aside
        className={`hidden lg:block shrink-0 transition-all duration-300 ease-out sticky top-0 h-screen z-30 ${
          collapsed ? 'w-[76px]' : 'w-64'
        }`}
      >
        <SidebarContent
          collapsed={collapsed}
          onToggleCollapse={onToggleCollapse}
        />
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div
            className="fixed inset-0 bg-black/75 backdrop-blur-sm"
            onClick={onCloseMobile}
          />
          <aside className="relative w-72 max-w-[85vw] h-full z-10">
            <SidebarContent
              collapsed={false}
              isMobile
              onNavigate={onCloseMobile}
            />
          </aside>
        </div>
      )}
    </>
  );
}
