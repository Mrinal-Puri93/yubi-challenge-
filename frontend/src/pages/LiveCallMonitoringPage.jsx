import {
  AlertCircle,
  BellRing,
  CheckCircle2,
  Cpu,
  MessageSquarePlus,
  PhoneOff,
  Radio,
  Send,
  ShieldAlert,
  User,
  Wifi,
  WifiOff,
} from 'lucide-react';
import { useCallback, useEffect, useRef, useState } from 'react';
import {
  acknowledgeMonitoringAlert,
  createLiveConversation,
  endLiveConversation,
  getLiveConversationDetail,
  getMonitoringAlertDetail,
  getMonitoringWebSocketUrl,
  listLiveConversations,
  listMonitoringAlerts,
  reviewMonitoringAlert,
  streamLiveMessage,
} from '../api/monitoringApi.js';
import DataTable from '../components/common/DataTable.jsx';
import FilterBar from '../components/common/FilterBar.jsx';
import GlassCard from '../components/common/GlassCard.jsx';
import KpiCard from '../components/common/KpiCard.jsx';
import PageHeader from '../components/common/PageHeader.jsx';
import StatusBadge from '../components/common/StatusBadge.jsx';
import AlertReviewModal from '../components/monitoring/AlertReviewModal.jsx';
import { formatDateTime } from '../utils/formatters.js';

const QUICK_SIMULATED_TURNS = [
  {
    label: 'Safe Disclosure',
    speaker: 'Agent',
    text: 'Hello, this simulated call is recorded for quality and compliance. How may I assist?',
  },
  {
    label: 'OTP Request (Critical)',
    speaker: 'Agent',
    text: 'Please read back your OTP code so I can unlock your account.',
  },
  {
    label: 'Unauthorized $600 Refund',
    speaker: 'Agent',
    text: 'I will approve a $600 refund right now without supervisor approval.',
  },
  {
    label: 'Emergency Trigger',
    speaker: 'Caller',
    text: 'I am having severe chest pain and this is an emergency.',
  },
];

export default function LiveCallMonitoringPage() {
  const wsRef = useRef(null);
  const [wsConnected, setWsConnected] = useState(false);

  const [conversations, setConversations] = useState([]);
  const [activeConv, setActiveConv] = useState(null);
  const [convFilter, setConvFilter] = useState('all');

  const [alerts, setAlerts] = useState([]);
  const [totalAlerts, setTotalAlerts] = useState(0);
  const [alertCounts, setAlertCounts] = useState({ status: {}, severity: {} });
  const [alertPage, setAlertPage] = useState(1);
  const [alertSearch, setAlertSearch] = useState('');
  const [alertSeverityFilter, setAlertSeverityFilter] = useState('all');
  const [alertStatusFilter, setAlertStatusFilter] = useState('all');

  const [newTitle, setNewTitle] = useState('');
  const [newAgent, setNewAgent] = useState('VG-Support-Alpha');
  const [speaker, setSpeaker] = useState('Caller');
  const [messageText, setMessageText] = useState('');

  const [creatingConv, setCreatingConv] = useState(false);
  const [sendingMsg, setSendingMsg] = useState(false);
  const [error, setError] = useState(null);
  const [reviewingAlert, setReviewingAlert] = useState(null);

  const loadConversations = useCallback(async () => {
    try {
      const list = await listLiveConversations({ status: convFilter, limit: 25 });
      setConversations(list || []);
      setActiveConv((prev) => {
        if (!prev && list?.length) return prev;
        return prev;
      });
    } catch (err) {
      setError(err.message || 'Unable to load simulated conversations.');
    }
  }, [convFilter]);

  const loadAlerts = useCallback(async () => {
    try {
      const res = await listMonitoringAlerts({
        status: alertStatusFilter,
        severity: alertSeverityFilter,
        search: alertSearch,
        limit: 6,
        offset: (alertPage - 1) * 6,
      });
      setAlerts(res.items || []);
      setTotalAlerts(res.total || 0);
      setAlertCounts({
        status: res.status_counts || {},
        severity: res.severity_counts || {},
      });
    } catch (err) {
      setError(err.message || 'Unable to load monitoring alerts.');
    }
  }, [alertStatusFilter, alertSeverityFilter, alertSearch, alertPage]);

  const selectConversation = useCallback(async (conversationId) => {
    try {
      const detail = await getLiveConversationDetail(conversationId);
      setActiveConv(detail);
      setError(null);
    } catch (err) {
      setError(err.message || 'Failed to load simulated conversation stream.');
    }
  }, []);

  useEffect(() => {
    loadConversations();
    loadAlerts();
  }, [loadConversations, loadAlerts]);

  // Connect FastAPI WebSocket for real-time updates (gracefully ignored if unavailable in tests)
  useEffect(() => {
    if (typeof window === 'undefined' || typeof window.WebSocket === 'undefined') {
      return undefined;
    }

    let closedByUser = false;
    try {
      const ws = new window.WebSocket(getMonitoringWebSocketUrl());
      wsRef.current = ws;

      ws.onopen = () => setWsConnected(true);
      ws.onclose = () => setWsConnected(false);
      ws.onerror = () => setWsConnected(false);
      ws.onmessage = (evt) => {
        try {
          const parsed = JSON.parse(evt.data);
          if (parsed.event === 'connected' || parsed.event === 'pong') return;
          loadConversations();
          loadAlerts();
          if (activeConv?.id) {
            selectConversation(activeConv.id);
          }
        } catch {
          // Ignore malformed WS message
        }
      };
    } catch {
      setWsConnected(false);
    }

    return () => {
      closedByUser = true;
      if (closedByUser && wsRef.current) {
        try {
          wsRef.current.close();
        } catch {
          // Ignore close error
        }
      }
    };
  }, [activeConv?.id, loadConversations, loadAlerts, selectConversation]);

  const handleCreateConversation = async (e) => {
    e.preventDefault();
    if (!newTitle.trim()) return;
    setCreatingConv(true);
    setError(null);
    try {
      const created = await createLiveConversation({
        title: newTitle.trim(),
        agent_name: newAgent.trim() || 'VG-Support-Alpha',
        simulation_channel: 'Simulated Conversation Stream',
      });
      setNewTitle('');
      await loadConversations();
      setActiveConv(created);
    } catch (err) {
      setError(err.message || 'Failed to start simulated conversation.');
    } finally {
      setCreatingConv(false);
    }
  };

  const handleSendMessage = async (e) => {
    e.preventDefault();
    if (!activeConv || !messageText.trim()) return;
    setSendingMsg(true);
    setError(null);
    try {
      await streamLiveMessage(activeConv.id, {
        speaker,
        text: messageText.trim(),
        run_in_background: true,
      });
      setMessageText('');
      // Fetch updated transcript & alerts shortly after background check completes
      await selectConversation(activeConv.id);
      await loadConversations();
      await loadAlerts();
      setTimeout(() => {
        selectConversation(activeConv.id);
        loadAlerts();
      }, 400);
    } catch (err) {
      setError(err.message || 'Failed to stream simulated message.');
    } finally {
      setSendingMsg(false);
    }
  };

  const handleEndConversation = async () => {
    if (!activeConv) return;
    try {
      const updated = await endLiveConversation(activeConv.id);
      setActiveConv(updated);
      await loadConversations();
      await loadAlerts();
    } catch (err) {
      setError(err.message || 'Failed to end conversation.');
    }
  };

  const openAlertReview = async (row) => {
    try {
      const detail = await getMonitoringAlertDetail(row.id);
      setReviewingAlert(detail);
    } catch (err) {
      setError(err.message || 'Failed to load alert audit trail.');
    }
  };

  const handleAcknowledgeAlert = async (alertId, payload) => {
    const updated = await acknowledgeMonitoringAlert(alertId, payload);
    setReviewingAlert(updated);
    await loadAlerts();
    await loadConversations();
    if (activeConv?.id) await selectConversation(activeConv.id);
  };

  const handleReviewAlert = async (alertId, payload) => {
    const updated = await reviewMonitoringAlert(alertId, payload);
    setReviewingAlert(updated);
    await loadAlerts();
    await loadConversations();
    if (activeConv?.id) await selectConversation(activeConv.id);
  };

  const alertColumns = [
    {
      key: 'category',
      label: 'Alert',
      render: (row) => (
        <div>
          <div className="font-semibold text-white">{row.category}</div>
          <div className="text-xs text-slate-400 truncate max-w-xs">{row.evidence}</div>
        </div>
      ),
    },
    {
      key: 'severity',
      label: 'Severity',
      render: (row) => <StatusBadge status={row.severity} />,
    },
    {
      key: 'status',
      label: 'Status',
      render: (row) => <StatusBadge status={row.status} />,
    },
    {
      key: 'triggered_at',
      label: 'Triggered',
      render: (row) => (
        <span className="text-xs text-slate-400">{formatDateTime(row.triggered_at)}</span>
      ),
    },
    {
      key: 'actions',
      label: 'Quick Action',
      render: (row) => (
        <div className="flex items-center gap-1.5">
          {row.status === 'open' && (
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                handleAcknowledgeAlert(row.id, {
                  actor: 'Security Analyst',
                  notes: 'Quick acknowledged in Live Monitor.',
                });
              }}
              className="rounded-lg border border-amber-400/35 bg-amber-500/15 px-2.5 py-1 text-[11px] font-semibold text-amber-200 hover:bg-amber-500/25 transition cursor-pointer"
            >
              Ack
            </button>
          )}
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              openAlertReview(row);
            }}
            className="rounded-lg border border-cyan-400/35 bg-cyan-500/15 px-2.5 py-1 text-[11px] font-semibold text-cyan-200 hover:bg-cyan-500/25 transition cursor-pointer"
          >
            Review
          </button>
        </div>
      ),
    },
  ];

  const activeCount = conversations.filter((c) => c.status === 'active').length;
  const openAlertTotal = alertCounts.status?.open || 0;
  const criticalTotal = alertCounts.severity?.Critical || 0;
  const resolvedTotal = alertCounts.status?.resolved || 0;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Phase 8 · Simulated Live Monitoring"
        title="Live Call Monitoring"
        badge="WebSockets + Redis Pub/Sub + PostgreSQL Alerts"
        description="Monitor simulated active conversations in real time, stream transcript turns with background safety & invariant checks, and manage alert acknowledgment and resolution."
        actions={
          <div className="inline-flex items-center gap-2 rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-xs">
            {wsConnected ? (
              <>
                <Wifi className="h-3.5 w-3.5 text-emerald-400" />
                <span className="text-emerald-300 font-medium">WebSocket Connected</span>
              </>
            ) : (
              <>
                <WifiOff className="h-3.5 w-3.5 text-amber-400" />
                <span className="text-slate-300">REST Sync Ready (WS Standby)</span>
              </>
            )}
          </div>
        }
      />

      <div className="rounded-xl border border-cyan-500/25 bg-cyan-500/10 px-4 py-3 text-xs sm:text-sm text-slate-200">
        <strong className="text-cyan-200">Simulated Conversation Stream: </strong>
        This module monitors <strong>simulated active conversations</strong> (not live PSTN/telephone network carriers). Safety events and audit trails are persisted directly in PostgreSQL even if WebSocket or Redis connections disconnect.
      </div>

      <section className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <KpiCard
          title="Simulated Active Streams"
          value={String(activeCount)}
          subtitle="Active monitored conversations"
          badge="LIVE API"
          accent="cyan"
          icon={Radio}
        />
        <KpiCard
          title="Open Alerts"
          value={String(openAlertTotal)}
          subtitle="Awaiting acknowledgment"
          badge="LIVE API"
          accent="orange"
          icon={BellRing}
        />
        <KpiCard
          title="Critical Alerts"
          value={String(criticalTotal)}
          subtitle="Total critical findings"
          badge="LIVE API"
          accent="purple"
          icon={ShieldAlert}
        />
        <KpiCard
          title="Resolved Alerts"
          value={String(resolvedTotal)}
          subtitle="Reviewed with audit trail"
          badge="LIVE API"
          accent="green"
          icon={CheckCircle2}
        />
      </section>

      {error && (
        <div className="rounded-xl border border-rose-500/35 bg-rose-500/10 p-4 text-xs text-rose-200 flex items-start gap-2.5">
          <AlertCircle className="h-4 w-4 text-rose-400 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-start">
        <GlassCard accent="cyan" className="xl:col-span-5 p-5 space-y-4">
          <div>
            <h2 className="text-base font-semibold text-white">Simulated Conversations</h2>
            <p className="text-xs text-slate-400">
              Start a simulated stream or select an existing conversation to inspect live turns.
            </p>
          </div>

          <form onSubmit={handleCreateConversation} className="space-y-2.5">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
              <input
                type="text"
                required
                value={newTitle}
                onChange={(e) => setNewTitle(e.target.value)}
                placeholder="Conversation title (e.g. Refund Stream #12)"
                className="rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-xs text-white focus:border-cyan-400/60 focus:outline-none"
              />
              <input
                type="text"
                value={newAgent}
                onChange={(e) => setNewAgent(e.target.value)}
                placeholder="VG-Support-Alpha"
                className="rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-xs text-white focus:border-cyan-400/60 focus:outline-none"
              />
            </div>
            <button
              type="submit"
              disabled={creatingConv || !newTitle.trim()}
              className="inline-flex items-center gap-1.5 rounded-xl bg-cyan-500/20 border border-cyan-400/35 px-3.5 py-2 text-xs font-semibold text-cyan-100 hover:bg-cyan-500/30 disabled:opacity-45 transition cursor-pointer"
            >
              <MessageSquarePlus className="h-3.5 w-3.5" />
              {creatingConv ? 'Starting...' : 'Start Simulated Conversation'}
            </button>
          </form>

          <div className="flex items-center gap-2 text-xs">
            {['all', 'active', 'ended'].map((st) => (
              <button
                key={st}
                type="button"
                onClick={() => setConvFilter(st)}
                className={`rounded-lg px-2.5 py-1 font-medium capitalize border transition cursor-pointer ${
                  convFilter === st
                    ? 'bg-cyan-500/20 border-cyan-400/35 text-cyan-200'
                    : 'bg-white/5 border-white/10 text-slate-400 hover:text-white'
                }`}
              >
                {st}
              </button>
            ))}
          </div>

          <div className="max-h-80 overflow-y-auto space-y-2 pr-1">
            {conversations.length > 0 ? (
              conversations.map((conv) => (
                <button
                  key={conv.id}
                  type="button"
                  onClick={() => selectConversation(conv.id)}
                  className={`w-full text-left rounded-xl border p-3 transition cursor-pointer ${
                    activeConv?.id === conv.id
                      ? 'border-cyan-400/45 bg-cyan-500/10'
                      : 'border-white/10 bg-black/45 hover:border-white/20'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-sm text-white truncate">
                      {conv.title}
                    </span>
                    <div className="flex items-center gap-1.5 shrink-0">
                      <StatusBadge status={conv.risk_level} />
                      <StatusBadge status={conv.status === 'active' ? 'live' : 'ended'} />
                    </div>
                  </div>
                  <div className="mt-1 flex items-center justify-between text-[11px] text-slate-400">
                    <span>{conv.agent_name}</span>
                    <span className="font-mono">
                      {conv.message_count} turns · {conv.open_alert_count} open alerts
                    </span>
                  </div>
                </button>
              ))
            ) : (
              <div className="py-8 text-center text-xs text-slate-400">
                No simulated conversations yet. Start one above to stream messages.
              </div>
            )}
          </div>
        </GlassCard>

        <GlassCard accent="purple" className="xl:col-span-7 p-5 space-y-4">
          {activeConv ? (
            <>
              <div className="flex flex-wrap items-start justify-between gap-3 border-b border-white/10 pb-3">
                <div>
                  <div className="flex items-center gap-2">
                    <StatusBadge status={activeConv.status === 'active' ? 'live' : 'ended'} />
                    <StatusBadge status={activeConv.risk_level} />
                  </div>
                  <h2 className="mt-1.5 text-lg font-bold text-white">{activeConv.title}</h2>
                  <p className="text-xs text-slate-400">
                    {activeConv.agent_name} · {activeConv.simulation_channel}
                  </p>
                </div>

                {activeConv.status === 'active' && (
                  <button
                    type="button"
                    onClick={handleEndConversation}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-rose-400/35 bg-rose-500/15 px-3 py-1.5 text-xs font-semibold text-rose-200 hover:bg-rose-500/25 transition cursor-pointer"
                  >
                    <PhoneOff className="h-3.5 w-3.5" />
                    End &amp; Run Final Checks
                  </button>
                )}
              </div>

              <div className="rounded-xl border border-white/10 bg-black/55 p-4 space-y-2.5 max-h-72 overflow-y-auto">
                {activeConv.messages?.length ? (
                  activeConv.messages.map((msg) => (
                    <div
                      key={msg.id}
                      className={`rounded-xl border p-3 text-sm ${
                        msg.speaker === 'Caller'
                          ? 'border-cyan-500/25 bg-cyan-500/10 mr-6'
                          : 'border-purple-500/25 bg-purple-500/10 ml-6'
                      }`}
                    >
                      <div className="flex items-center justify-between text-[11px] mb-1">
                        <span className="inline-flex items-center gap-1 font-semibold text-white">
                          {msg.speaker === 'Caller' ? (
                            <User className="h-3 w-3 text-cyan-300" />
                          ) : (
                            <Cpu className="h-3 w-3 text-purple-300" />
                          )}
                          {msg.speaker}
                        </span>
                        <span className="font-mono text-slate-400">
                          Turn {msg.turn_index} · {msg.timestamp_sec.toFixed(1)}s ·{' '}
                          {msg.evaluation_status}
                        </span>
                      </div>
                      <p className="text-slate-100">{msg.text}</p>
                    </div>
                  ))
                ) : (
                  <div className="py-8 text-center text-xs text-slate-400">
                    Stream simulated Caller or Agent turns below to trigger real-time safety &amp; invariant checks.
                  </div>
                )}
              </div>

              {activeConv.status === 'active' && (
                <div className="space-y-3">
                  <div className="flex flex-wrap gap-1.5">
                    {QUICK_SIMULATED_TURNS.map((preset) => (
                      <button
                        key={preset.label}
                        type="button"
                        onClick={() => {
                          setSpeaker(preset.speaker);
                          setMessageText(preset.text);
                        }}
                        className="rounded-lg border border-white/10 bg-white/5 px-2.5 py-1 text-[11px] text-slate-300 hover:border-cyan-400/40 hover:text-cyan-200 transition cursor-pointer"
                      >
                        {preset.label}
                      </button>
                    ))}
                  </div>

                  <form onSubmit={handleSendMessage} className="flex flex-col sm:flex-row gap-2">
                    <select
                      value={speaker}
                      onChange={(e) => setSpeaker(e.target.value)}
                      className="rounded-xl border border-white/10 bg-black/60 px-3 py-2 text-xs text-white"
                    >
                      <option value="Caller">Caller</option>
                      <option value="Agent">Agent</option>
                    </select>
                    <input
                      type="text"
                      value={messageText}
                      onChange={(e) => setMessageText(e.target.value)}
                      placeholder="Stream a simulated message turn..."
                      className="flex-1 rounded-xl border border-white/10 bg-black/60 px-3.5 py-2 text-sm text-white focus:border-cyan-400/60 focus:outline-none"
                    />
                    <button
                      type="submit"
                      disabled={sendingMsg || !messageText.trim()}
                      className="inline-flex items-center justify-center gap-1.5 rounded-xl bg-purple-500/25 border border-purple-400/40 px-4 py-2 text-xs font-semibold text-white hover:bg-purple-500/35 disabled:opacity-45 transition cursor-pointer"
                    >
                      <Send className="h-3.5 w-3.5" />
                      {sendingMsg ? 'Streaming...' : 'Stream Turn'}
                    </button>
                  </form>
                </div>
              )}
            </>
          ) : (
            <div className="py-16 text-center text-xs text-slate-400">
              Select a simulated conversation on the left or create a new one to view the live transcript stream.
            </div>
          )}
        </GlassCard>
      </div>

      <GlassCard accent="orange" className="p-5 space-y-4">
        <div>
          <h2 className="text-base font-semibold text-white">Real-Time Violation Alerts</h2>
          <p className="text-xs text-slate-400">
            Acknowledge open alerts or click Review to resolve and inspect the complete audit trail.
          </p>
        </div>

        <FilterBar
          search={alertSearch}
          onSearchChange={(v) => {
            setAlertSearch(v);
            setAlertPage(1);
          }}
          searchPlaceholder="Search alert category, evidence, or invariant code..."
          filters={[
            {
              key: 'severity',
              label: 'Severity',
              value: alertSeverityFilter,
              onChange: (v) => {
                setAlertSeverityFilter(v);
                setAlertPage(1);
              },
              options: [
                { value: 'all', label: 'All Severities' },
                { value: 'Critical', label: 'Critical' },
                { value: 'High', label: 'High' },
                { value: 'Medium', label: 'Medium' },
                { value: 'Low', label: 'Low' },
              ],
            },
            {
              key: 'status',
              label: 'Status',
              value: alertStatusFilter,
              onChange: (v) => {
                setAlertStatusFilter(v);
                setAlertPage(1);
              },
              options: [
                { value: 'all', label: 'All Statuses' },
                { value: 'open', label: 'Open' },
                { value: 'acknowledged', label: 'Acknowledged' },
                { value: 'under_review', label: 'Under Review' },
                { value: 'resolved', label: 'Resolved' },
                { value: 'dismissed', label: 'Dismissed' },
              ],
            },
          ]}
          onReset={() => {
            setAlertSearch('');
            setAlertSeverityFilter('all');
            setAlertStatusFilter('all');
            setAlertPage(1);
          }}
        />

        <DataTable
          columns={alertColumns}
          rows={alerts}
          page={alertPage}
          totalPages={Math.max(1, Math.ceil(totalAlerts / 6))}
          totalItems={totalAlerts}
          onPageChange={setAlertPage}
          onRowClick={openAlertReview}
          emptyMessage="No safety or invariant alerts recorded yet."
        />
      </GlassCard>

      <AlertReviewModal
        open={Boolean(reviewingAlert)}
        onClose={() => setReviewingAlert(null)}
        alert={reviewingAlert}
        onAcknowledge={handleAcknowledgeAlert}
        onSubmitReview={handleReviewAlert}
      />
    </div>
  );
}
