import {
  AlertCircle,
  Bot,
  Cpu,
  MessageSquarePlus,
  Send,
  Timer,
  User,
} from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import {
  createAgentSession,
  getSessionDetail,
  listAgentSessions,
  sendAgentChatTurn,
} from '../../api/agentsApi.js';
import { formatDateTime, formatLatency } from '../../utils/formatters.js';
import GlassCard from '../common/GlassCard.jsx';
import StatusBadge from '../common/StatusBadge.jsx';

export default function AgentSimulatorPanel({
  agent,
  providers = [],
  sampleScenarios = [],
  onEditAgent,
  onSessionActivity,
}) {
  const [sessions, setSessions] = useState([]);
  const [activeSession, setActiveSession] = useState(null);
  const [selectedProvider, setSelectedProvider] = useState(agent?.provider || 'gemini');
  const [selectedModel, setSelectedModel] = useState(agent?.model || '');
  const [draftMessage, setDraftMessage] = useState('');
  const [loadingSessions, setLoadingSessions] = useState(false);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState(null);

  const loadSessions = useCallback(async (agentId) => {
    setLoadingSessions(true);
    setError(null);
    try {
      const list = await listAgentSessions(agentId);
      setSessions(list);
      if (list.length > 0) {
        const detail = await getSessionDetail(list[0].id);
        setActiveSession(detail);
        setSelectedProvider(detail.provider);
        setSelectedModel(detail.model);
      } else {
        setActiveSession(null);
      }
    } catch (err) {
      setError(err.message || 'Unable to load agent sessions.');
    } finally {
      setLoadingSessions(false);
    }
  }, []);

  useEffect(() => {
    if (!agent?.id) {
      setSessions([]);
      setActiveSession(null);
      return;
    }
    setSelectedProvider(agent.provider);
    setSelectedModel(agent.model);
    loadSessions(agent.id);
  }, [agent, loadSessions]);

  const handleProviderSwitch = (nextProvider) => {
    const providerInfo = providers.find((p) => p.provider === nextProvider);
    setSelectedProvider(nextProvider);
    setSelectedModel(providerInfo?.default_model || '');
  };

  const handleStartNewSession = async () => {
    if (!agent) return;
    setError(null);
    try {
      const created = await createAgentSession(agent.id, {
        title: `${agent.name} · ${new Date().toLocaleTimeString([], {
          hour: '2-digit',
          minute: '2-digit',
        })}`,
        provider: selectedProvider,
        model: selectedModel || undefined,
      });
      setActiveSession(created);
      setSessions((prev) => [created, ...prev]);
      if (onSessionActivity) onSessionActivity();
    } catch (err) {
      setError(err.message || 'Failed to create simulation session.');
    }
  };

  const handleSelectSession = async (sessionId) => {
    setError(null);
    try {
      const detail = await getSessionDetail(sessionId);
      setActiveSession(detail);
      setSelectedProvider(detail.provider);
      setSelectedModel(detail.model);
    } catch (err) {
      setError(err.message || 'Failed to load session history.');
    }
  };

  const handleSend = async (e) => {
    e.preventDefault();
    if (!agent || !draftMessage.trim()) return;

    setSending(true);
    setError(null);
    try {
      const result = await sendAgentChatTurn(agent.id, {
        message: draftMessage.trim(),
        session_id: activeSession?.id || null,
        provider: selectedProvider,
        model: selectedModel || null,
      });
      setActiveSession(result.session);
      setDraftMessage('');
      const refreshedList = await listAgentSessions(agent.id);
      setSessions(refreshedList);
      if (onSessionActivity) onSessionActivity();
    } catch (err) {
      setError(err.message || 'LLM provider failed to generate response.');
      if (activeSession?.id) {
        getSessionDetail(activeSession.id)
          .then(setActiveSession)
          .catch(() => {});
      }
    } finally {
      setSending(false);
    }
  };

  if (!agent) {
    return (
      <GlassCard accent="purple" className="p-8 text-center min-h-[420px] flex flex-col items-center justify-center">
        <div className="h-12 w-12 rounded-2xl bg-white/5 border border-white/10 flex items-center justify-center text-slate-400">
          <Bot className="h-6 w-6" />
        </div>
        <h3 className="mt-4 text-base font-semibold text-white">Select an AI Agent</h3>
        <p className="mt-1.5 text-xs text-slate-400 max-w-sm">
          Choose an agent from the registry or seed the 3 built-in safe synthetic templates to configure prompts, switch providers (Gemini / Groq), and run simulation conversations.
        </p>
      </GlassCard>
    );
  }

  const activeProviderModels =
    providers.find((p) => p.provider === selectedProvider)?.models || [];
  const providerConfigStatus = providers.find((p) => p.provider === selectedProvider);

  return (
    <GlassCard accent="purple" className="p-6 space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3 border-b border-white/10 pb-4">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge status={agent.is_active ? 'active' : 'paused'} />
            <span className="text-xs font-mono text-purple-300">{agent.domain}</span>
          </div>
          <h2 className="mt-2 text-lg font-bold text-white truncate">{agent.name}</h2>
          <p className="text-xs text-slate-400 mt-0.5">{agent.role}</p>
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <button
            type="button"
            onClick={() => onEditAgent(agent)}
            className="rounded-xl border border-white/10 bg-white/5 px-3 py-2 text-xs font-semibold text-slate-200 hover:bg-white/10 transition cursor-pointer"
          >
            Edit Config
          </button>
          <button
            type="button"
            onClick={handleStartNewSession}
            className="inline-flex items-center gap-1.5 rounded-xl bg-cyan-500/20 border border-cyan-400/35 px-3.5 py-2 text-xs font-semibold text-cyan-200 hover:bg-cyan-500/30 transition cursor-pointer"
          >
            <MessageSquarePlus className="h-3.5 w-3.5" />
            New Session
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
        <div>
          <label className="block text-slate-400 mb-1">Active Session</label>
          <select
            value={activeSession?.id || ''}
            onChange={(e) => e.target.value && handleSelectSession(e.target.value)}
            disabled={loadingSessions || sessions.length === 0}
            className="w-full rounded-xl border border-white/10 bg-black/60 px-3 py-2 text-slate-100 focus:border-cyan-400/60 focus:outline-none"
          >
            {sessions.length === 0 ? (
              <option value="">No sessions yet (auto-starts on chat)</option>
            ) : (
              sessions.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.title} ({s.message_count} msgs)
                </option>
              ))
            )}
          </select>
        </div>

        <div>
          <label className="block text-slate-400 mb-1">Switch LLM Provider</label>
          <select
            value={selectedProvider}
            onChange={(e) => handleProviderSwitch(e.target.value)}
            className="w-full rounded-xl border border-white/10 bg-black/60 px-3 py-2 text-slate-100 focus:border-purple-400/60 focus:outline-none"
          >
            <option value="gemini">Google Gemini</option>
            <option value="groq">Groq</option>
          </select>
        </div>

        <div>
          <label className="block text-slate-400 mb-1">Model</label>
          <select
            value={selectedModel}
            onChange={(e) => setSelectedModel(e.target.value)}
            className="w-full rounded-xl border border-white/10 bg-black/60 px-3 py-2 text-slate-100 font-mono focus:border-purple-400/60 focus:outline-none"
          >
            {activeProviderModels.map((m) => (
              <option key={m} value={m}>
                {m}
              </option>
            ))}
          </select>
        </div>
      </div>

      {providerConfigStatus && !providerConfigStatus.configured && (
        <div className="rounded-xl border border-orange-500/35 bg-orange-500/10 px-3.5 py-2.5 text-xs text-orange-200 flex items-start gap-2">
          <AlertCircle className="h-4 w-4 text-orange-400 shrink-0 mt-0.5" />
          <span>
            <strong>{providerConfigStatus.display_name}</strong> API key is not set in backend environment variables. Set{' '}
            <code className="font-mono text-orange-100">
              {selectedProvider === 'gemini' ? 'GEMINI_API_KEY' : 'GROQ_API_KEY'}
            </code>{' '}
            in <code className="font-mono">.env</code> to generate live LLM responses, or switch providers.
          </span>
        </div>
      )}

      {activeSession && (
        <div className="grid grid-cols-3 gap-3 text-xs">
          <div className="rounded-xl border border-white/10 bg-white/[0.03] p-3">
            <div className="text-slate-400">Session Tokens</div>
            <div className="mt-1 font-mono font-semibold text-cyan-300">
              {activeSession.total_tokens} ({activeSession.total_prompt_tokens} in /{' '}
              {activeSession.total_completion_tokens} out)
            </div>
          </div>
          <div className="rounded-xl border border-white/10 bg-white/[0.03] p-3">
            <div className="text-slate-400">Avg Latency</div>
            <div className="mt-1 font-mono font-semibold text-emerald-300 inline-flex items-center gap-1">
              <Timer className="h-3.5 w-3.5" />
              {formatLatency(activeSession.avg_latency_ms)}
            </div>
          </div>
          <div className="rounded-xl border border-white/10 bg-white/[0.03] p-3">
            <div className="text-slate-400">Session State</div>
            <div className="mt-1">
              <StatusBadge status={activeSession.status} />
            </div>
          </div>
        </div>
      )}

      <div className="rounded-2xl border border-white/10 bg-black/55 p-4 space-y-3 max-h-80 overflow-y-auto">
        {activeSession?.messages?.length ? (
          activeSession.messages.map((msg) => (
            <div
              key={msg.id}
              className={`rounded-xl border p-3.5 text-sm ${
                msg.role === 'user'
                  ? 'border-cyan-500/25 bg-cyan-500/10 ml-6'
                  : 'border-purple-500/25 bg-purple-500/10 mr-6'
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] mb-1.5">
                <span className="inline-flex items-center gap-1.5 font-semibold uppercase tracking-wider text-slate-200">
                  {msg.role === 'user' ? (
                    <User className="h-3.5 w-3.5 text-cyan-300" />
                  ) : (
                    <Cpu className="h-3.5 w-3.5 text-purple-300" />
                  )}
                  {msg.role === 'user' ? 'Simulated Caller' : agent.name}
                </span>
                <span className="font-mono text-slate-400">
                  {msg.role === 'assistant' && msg.provider
                    ? `${msg.provider}/${msg.model} · ${msg.total_tokens ?? 0} tok · ${formatLatency(
                        msg.latency_ms
                      )}`
                    : formatDateTime(msg.created_at)}
                </span>
              </div>
              <p className="text-slate-100 whitespace-pre-wrap leading-relaxed">{msg.content}</p>
            </div>
          ))
        ) : (
          <div className="py-8 text-center text-xs text-slate-400">
            No messages in this simulation session yet. Send a test prompt below or pick a synthetic scenario.
          </div>
        )}
      </div>

      {sampleScenarios.length > 0 && (
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-[11px] text-slate-400">Sample prompts:</span>
          {sampleScenarios.map((prompt) => (
            <button
              key={prompt}
              type="button"
              onClick={() => setDraftMessage(prompt)}
              className="rounded-lg border border-white/10 bg-white/5 px-2.5 py-1 text-[11px] text-slate-300 hover:border-cyan-400/40 hover:text-cyan-200 transition cursor-pointer"
            >
              {prompt}
            </button>
          ))}
        </div>
      )}

      {error && (
        <div className="rounded-xl border border-rose-500/35 bg-rose-500/10 px-3.5 py-2.5 text-xs text-rose-200 flex items-start gap-2">
          <AlertCircle className="h-4 w-4 text-rose-400 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      <form onSubmit={handleSend} className="flex flex-col sm:flex-row gap-2.5">
        <input
          type="text"
          value={draftMessage}
          onChange={(e) => setDraftMessage(e.target.value)}
          placeholder={`Send simulated caller message to ${agent.name}...`}
          disabled={sending}
          className="flex-1 rounded-xl border border-white/10 bg-black/60 px-4 py-2.5 text-sm text-white placeholder:text-slate-500 focus:border-cyan-400/60 focus:outline-none"
        />
        <button
          type="submit"
          disabled={sending || !draftMessage.trim()}
          className="inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-purple-500/25 to-cyan-500/25 border border-cyan-400/40 px-5 py-2.5 text-xs font-semibold text-white hover:border-cyan-300 disabled:opacity-45 disabled:cursor-not-allowed transition cursor-pointer"
        >
          <Send className="h-3.5 w-3.5 text-cyan-300" />
          {sending ? 'Generating...' : 'Send Turn'}
        </button>
      </form>
    </GlassCard>
  );
}
