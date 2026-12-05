import { AlertCircle, Bot, Cpu, Plus, Sparkles } from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  createAgent,
  listAgents,
  listAgentTemplates,
  seedAgentTemplates,
  updateAgent,
} from '../api/agentsApi.js';
import AgentFormModal from '../components/agents/AgentFormModal.jsx';
import AgentSimulatorPanel from '../components/agents/AgentSimulatorPanel.jsx';
import DataTable from '../components/common/DataTable.jsx';
import FilterBar from '../components/common/FilterBar.jsx';
import GlassCard from '../components/common/GlassCard.jsx';
import KpiCard from '../components/common/KpiCard.jsx';
import PageHeader from '../components/common/PageHeader.jsx';
import StatusBadge from '../components/common/StatusBadge.jsx';
import { useTableState } from '../hooks/useTableState.js';
import { formatDateTime } from '../utils/formatters.js';

export default function AgentManagementPage() {
  const [agents, setAgents] = useState([]);
  const [providers, setProviders] = useState([]);
  const [templates, setTemplates] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [seeding, setSeeding] = useState(false);

  const [selectedAgent, setSelectedAgent] = useState(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [editingAgent, setEditingAgent] = useState(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [agentRes, templateRes] = await Promise.all([
        listAgents(),
        listAgentTemplates(),
      ]);
      const items = agentRes.items || [];
      setAgents(items);
      setProviders(agentRes.providers || []);
      setTemplates(templateRes || []);
      setSelectedAgent((prev) => {
        if (!prev) return items[0] || null;
        return items.find((a) => a.id === prev.id) || items[0] || null;
      });
      setError(null);
    } catch (err) {
      setError(err.message || 'Unable to load agents from backend.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleSeedTemplates = async () => {
    setSeeding(true);
    setError(null);
    try {
      await seedAgentTemplates();
      await loadData();
    } catch (err) {
      setError(err.message || 'Failed to seed initial agent templates.');
    } finally {
      setSeeding(false);
    }
  };

  const handleSaveAgent = async (payload, agentId) => {
    const saved = agentId
      ? await updateAgent(agentId, payload)
      : await createAgent(payload);
    await loadData();
    setSelectedAgent(saved);
  };

  const table = useTableState(agents, {
    searchFields: ['name', 'role', 'domain', 'provider', 'model'],
    initialFilters: { provider: 'all' },
    pageSize: 5,
  });

  const selectedTemplate = useMemo(() => {
    if (!selectedAgent?.template_key) return null;
    return templates.find((t) => t.template_key === selectedAgent.template_key) || null;
  }, [selectedAgent, templates]);

  const columns = [
    {
      key: 'name',
      label: 'Agent',
      render: (row) => (
        <div>
          <div className="font-semibold text-white">{row.name}</div>
          <div className="text-xs text-slate-400">{row.domain}</div>
        </div>
      ),
    },
    {
      key: 'provider',
      label: 'Provider & Model',
      render: (row) => (
        <div>
          <div className="text-xs font-semibold uppercase text-cyan-300">{row.provider}</div>
          <div className="text-[11px] font-mono text-slate-400">{row.model}</div>
        </div>
      ),
    },
    {
      key: 'session_count',
      label: 'Sessions',
      render: (row) => (
        <span className="font-mono text-xs text-slate-200">{row.session_count}</span>
      ),
    },
    {
      key: 'updated_at',
      label: 'Updated',
      render: (row) => (
        <span className="text-xs text-slate-400">{formatDateTime(row.updated_at)}</span>
      ),
    },
  ];

  const configuredProvidersCount = providers.filter((p) => p.configured).length;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Phase 3 · LLM Agent Simulation"
        title="Agent Management"
        badge="Live PostgreSQL + Gemini / Groq"
        description="Create AI simulation agents, configure system prompts and behavioral rules, switch between Google Gemini and Groq, and run multi-turn conversations."
        actions={
          <>
            <button
              type="button"
              onClick={handleSeedTemplates}
              disabled={seeding}
              className="inline-flex items-center gap-2 rounded-xl border border-purple-400/35 bg-purple-500/15 px-3.5 py-2 text-xs font-semibold text-purple-200 hover:bg-purple-500/25 disabled:opacity-50 transition cursor-pointer"
            >
              <Sparkles className="h-3.5 w-3.5" />
              {seeding ? 'Seeding...' : 'Seed 3 Safe Templates'}
            </button>
            <button
              type="button"
              onClick={() => {
                setEditingAgent(null);
                setModalOpen(true);
              }}
              className="inline-flex items-center gap-2 rounded-xl border border-cyan-400/40 bg-cyan-500/20 px-4 py-2 text-xs font-semibold text-cyan-100 hover:bg-cyan-500/30 transition cursor-pointer"
            >
              <Plus className="h-3.5 w-3.5" />
              New Agent
            </button>
          </>
        }
      />

      <section className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <KpiCard
          title="Configured Agents"
          value={String(agents.length)}
          subtitle="Persisted in PostgreSQL"
          badge="LIVE API"
          accent="cyan"
          icon={Bot}
        />
        <KpiCard
          title="Safe Templates"
          value={String(templates.length)}
          subtitle="Customer, Banking, Healthcare"
          badge="SYNTHETIC"
          accent="purple"
          icon={Sparkles}
        />
        <KpiCard
          title="LLM Providers Ready"
          value={`${configuredProvidersCount} / ${providers.length || 2}`}
          subtitle="Via GEMINI_API_KEY & GROQ_API_KEY"
          badge="ENV CONFIG"
          accent="green"
          icon={Cpu}
        />
        <KpiCard
          title="Total Sessions"
          value={String(agents.reduce((sum, a) => sum + (a.session_count || 0), 0))}
          subtitle="Saved conversation histories"
          badge="LIVE API"
          accent="orange"
          icon={Bot}
        />
      </section>

      {providers.length > 0 && (
        <div className="flex flex-wrap items-center gap-3">
          {providers.map((p) => (
            <div
              key={p.provider}
              className="vg-glass rounded-xl px-4 py-2.5 flex items-center gap-3 text-xs"
            >
              <span className="font-semibold text-white">{p.display_name}</span>
              <code className="font-mono text-slate-400">{p.default_model}</code>
              <StatusBadge
                status={p.configured ? 'active' : 'warn'}
                label={p.configured ? 'Key Configured' : 'API Key Missing'}
              />
            </div>
          ))}
        </div>
      )}

      {error && (
        <div className="rounded-xl border border-rose-500/35 bg-rose-500/10 p-4 text-xs text-rose-200 flex items-start gap-2.5">
          <AlertCircle className="h-4 w-4 text-rose-400 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-start">
        <GlassCard accent="cyan" className="xl:col-span-5 p-5 space-y-4">
          <div>
            <h2 className="text-base font-semibold text-white">Agent Registry</h2>
            <p className="text-xs text-slate-400">
              Select an agent to inspect its sessions, edit prompts, or start chatting.
            </p>
          </div>

          <FilterBar
            search={table.search}
            onSearchChange={table.setSearch}
            searchPlaceholder="Search name, domain, or model..."
            filters={[
              {
                key: 'provider',
                label: 'Filter by provider',
                value: table.filters.provider,
                onChange: (v) => table.setFilter('provider', v),
                options: [
                  { value: 'all', label: 'All Providers' },
                  { value: 'gemini', label: 'Google Gemini' },
                  { value: 'groq', label: 'Groq' },
                ],
              },
            ]}
            onReset={table.reset}
          />

          <DataTable
            columns={columns}
            rows={table.paginatedRows}
            page={table.page}
            totalPages={table.totalPages}
            totalItems={table.totalItems}
            onPageChange={table.setPage}
            onRowClick={setSelectedAgent}
            emptyMessage={
              loading
                ? 'Loading agents from backend...'
                : 'No agents created yet. Click "Seed 3 Safe Templates" or "New Agent" above.'
            }
          />
        </GlassCard>

        <div className="xl:col-span-7">
          <AgentSimulatorPanel
            agent={selectedAgent}
            providers={providers}
            sampleScenarios={selectedTemplate?.sample_scenarios || []}
            onEditAgent={(agentToEdit) => {
              setEditingAgent(agentToEdit);
              setModalOpen(true);
            }}
            onSessionActivity={loadData}
          />
        </div>
      </div>

      <AgentFormModal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        initialAgent={editingAgent}
        templates={templates}
        providers={providers}
        onSubmit={handleSaveAgent}
      />
    </div>
  );
}
