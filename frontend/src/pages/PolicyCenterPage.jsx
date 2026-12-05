import {
  AlertCircle,
  BookOpenCheck,
  Database,
  FileText,
  Layers,
  RefreshCw,
  Trash2,
} from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import {
  deletePolicyDocument,
  getPolicyDetail,
  listPolicyDocuments,
  listPolicyRetrievalHistory,
  reindexPolicyDocument,
} from '../api/policiesApi.js';
import DataTable from '../components/common/DataTable.jsx';
import DetailModal from '../components/common/DetailModal.jsx';
import FilterBar from '../components/common/FilterBar.jsx';
import GlassCard from '../components/common/GlassCard.jsx';
import KpiCard from '../components/common/KpiCard.jsx';
import PageHeader from '../components/common/PageHeader.jsx';
import StatusBadge from '../components/common/StatusBadge.jsx';
import PolicySearchPanel from '../components/policies/PolicySearchPanel.jsx';
import PolicyUploadCard from '../components/policies/PolicyUploadCard.jsx';
import { formatDateTime } from '../utils/formatters.js';

const PAGE_SIZE = 6;

export default function PolicyCenterPage() {
  const [policies, setPolicies] = useState([]);
  const [totalPolicies, setTotalPolicies] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('all');
  const [latestOnly, setLatestOnly] = useState(false);

  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const [selectedPolicy, setSelectedPolicy] = useState(null);
  const [busyPolicyId, setBusyPolicyId] = useState(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [policyRes, historyRes] = await Promise.all([
        listPolicyDocuments({
          latestOnly,
          category: categoryFilter,
          search,
          limit: PAGE_SIZE,
          offset: (page - 1) * PAGE_SIZE,
        }),
        listPolicyRetrievalHistory({ limit: 15 }),
      ]);
      setPolicies(policyRes.items || []);
      setTotalPolicies(policyRes.total || 0);
      setHistory(historyRes || []);
      setError(null);
    } catch (err) {
      setError(err.message || 'Unable to load policy documents from backend.');
    } finally {
      setLoading(false);
    }
  }, [latestOnly, categoryFilter, search, page]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleInspect = async (row) => {
    try {
      const detail = await getPolicyDetail(row.id);
      setSelectedPolicy(detail);
    } catch (err) {
      setError(err.message || 'Failed to load policy chunks.');
    }
  };

  const handleReindex = async (e, policyId) => {
    e.stopPropagation();
    setBusyPolicyId(policyId);
    setError(null);
    try {
      const updated = await reindexPolicyDocument(policyId);
      await loadData();
      if (selectedPolicy?.id === policyId) setSelectedPolicy(updated);
    } catch (err) {
      setError(err.message || 'Reindexing failed.');
    } finally {
      setBusyPolicyId(null);
    }
  };

  const handleDelete = async (e, policyId) => {
    e.stopPropagation();
    setBusyPolicyId(policyId);
    setError(null);
    try {
      await deletePolicyDocument(policyId);
      if (selectedPolicy?.id === policyId) setSelectedPolicy(null);
      await loadData();
    } catch (err) {
      setError(err.message || 'Failed to delete policy document.');
    } finally {
      setBusyPolicyId(null);
    }
  };

  const totalPages = Math.max(1, Math.ceil(totalPolicies / PAGE_SIZE));
  const totalChunks = policies.reduce((sum, p) => sum + (p.chunk_count || 0), 0);

  const columns = [
    {
      key: 'title',
      label: 'Policy Document',
      render: (row) => (
        <div>
          <div className="font-semibold text-white">{row.title}</div>
          <div className="text-xs text-slate-400 font-mono">
            {row.policy_key} · {row.original_filename}
          </div>
        </div>
      ),
    },
    {
      key: 'version',
      label: 'Version',
      render: (row) => (
        <div className="flex items-center gap-1.5">
          <StatusBadge status="enforced" label={`v${row.version}`} />
          {row.is_latest && <StatusBadge status="active" label="Latest" />}
        </div>
      ),
    },
    {
      key: 'category',
      label: 'Category',
      render: (row) => <span className="text-xs text-slate-300">{row.category}</span>,
    },
    {
      key: 'chunk_count',
      label: 'Chunks',
      render: (row) => (
        <span className="font-mono text-xs text-cyan-300">{row.chunk_count}</span>
      ),
    },
    {
      key: 'status',
      label: 'Index Status',
      render: (row) => (
        <StatusBadge status={row.status === 'indexed' ? 'pass' : row.status} />
      ),
    },
    {
      key: 'actions',
      label: 'Actions',
      render: (row) => (
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            disabled={busyPolicyId === row.id}
            onClick={(e) => handleReindex(e, row.id)}
            title="Reindex chunks and embeddings"
            className="rounded-lg border border-white/10 bg-white/5 p-1.5 text-slate-300 hover:text-cyan-300 hover:border-cyan-400/35 disabled:opacity-40 transition cursor-pointer"
          >
            <RefreshCw
              className={`h-3.5 w-3.5 ${busyPolicyId === row.id ? 'animate-spin' : ''}`}
            />
          </button>
          <button
            type="button"
            disabled={busyPolicyId === row.id}
            onClick={(e) => handleDelete(e, row.id)}
            title="Delete document and Qdrant vectors"
            className="rounded-lg border border-white/10 bg-white/5 p-1.5 text-slate-300 hover:text-rose-300 hover:border-rose-400/35 disabled:opacity-40 transition cursor-pointer"
          >
            <Trash2 className="h-3.5 w-3.5" />
          </button>
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Phase 4 · RAG Policy Intelligence"
        title="Policy Center"
        badge="SentenceTransformers + Qdrant + PostgreSQL"
        description="Upload PDF and TXT policy documents, manage policy versions, run semantic vector search with source attribution, and inspect indexed chunks."
      />

      <section className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <KpiCard
          title="Policy Versions"
          value={String(totalPolicies)}
          subtitle="Stored in PostgreSQL"
          badge="LIVE API"
          accent="purple"
          icon={FileText}
        />
        <KpiCard
          title="Indexed Chunks (Page)"
          value={String(totalChunks)}
          subtitle="Vectorized in Qdrant"
          badge="LIVE API"
          accent="cyan"
          icon={Layers}
        />
        <KpiCard
          title="Retrieval Queries"
          value={String(history.length)}
          subtitle="Logged in retrieval history"
          badge="LIVE API"
          accent="green"
          icon={BookOpenCheck}
        />
        <KpiCard
          title="Embedding Model"
          value="MiniLM-L6-v2"
          subtitle="384-dim cosine similarity"
          badge="RAG"
          accent="orange"
          icon={Database}
        />
      </section>

      {error && (
        <div className="rounded-xl border border-rose-500/35 bg-rose-500/10 p-4 text-xs text-rose-200 flex items-start gap-2.5">
          <AlertCircle className="h-4 w-4 text-rose-400 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-5 items-start">
        <PolicyUploadCard onUploaded={loadData} />
        <PolicySearchPanel history={history} onSearched={loadData} />
      </div>

      <GlassCard accent="cyan" className="p-5 space-y-4">
        <div>
          <h2 className="text-base font-semibold text-white">Policy Document Registry</h2>
          <p className="text-xs text-slate-400">
            Click any document row to inspect extracted chunks, page numbers, and Qdrant vector IDs.
          </p>
        </div>

        <FilterBar
          search={search}
          onSearchChange={(val) => {
            setSearch(val);
            setPage(1);
          }}
          searchPlaceholder="Search policy title, key, or filename..."
          filters={[
            {
              key: 'category',
              label: 'Category',
              value: categoryFilter,
              onChange: (val) => {
                setCategoryFilter(val);
                setPage(1);
              },
              options: [
                { value: 'all', label: 'All Categories' },
                { value: 'General', label: 'General' },
                { value: 'Privacy', label: 'Privacy' },
                { value: 'Financial', label: 'Financial' },
                { value: 'Security', label: 'Security' },
                { value: 'Compliance', label: 'Compliance' },
                { value: 'Healthcare', label: 'Healthcare' },
                { value: 'Safety', label: 'Safety' },
              ],
            },
          ]}
          onReset={() => {
            setSearch('');
            setCategoryFilter('all');
            setLatestOnly(false);
            setPage(1);
          }}
          rightSlot={
            <label className="inline-flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
              <input
                type="checkbox"
                checked={latestOnly}
                onChange={(e) => {
                  setLatestOnly(e.target.checked);
                  setPage(1);
                }}
                className="accent-cyan-400"
              />
              Latest versions only
            </label>
          }
        />

        <DataTable
          columns={columns}
          rows={policies}
          page={page}
          totalPages={totalPages}
          totalItems={totalPolicies}
          onPageChange={setPage}
          onRowClick={handleInspect}
          emptyMessage={
            loading
              ? 'Loading policy documents from backend...'
              : 'No policy documents indexed yet. Upload a PDF or TXT policy above.'
          }
        />
      </GlassCard>

      <DetailModal
        open={Boolean(selectedPolicy)}
        onClose={() => setSelectedPolicy(null)}
        title={
          selectedPolicy
            ? `${selectedPolicy.title} (v${selectedPolicy.version})`
            : ''
        }
        subtitle={
          selectedPolicy
            ? `${selectedPolicy.policy_key} · ${selectedPolicy.chunk_count} chunks · Uploaded ${formatDateTime(
                selectedPolicy.created_at
              )}`
            : ''
        }
      >
        {selectedPolicy && (
          <div className="space-y-4 text-sm">
            <div className="flex flex-wrap gap-2">
              <StatusBadge status={selectedPolicy.status === 'indexed' ? 'pass' : selectedPolicy.status} />
              <span className="rounded-lg border border-white/10 bg-white/5 px-2.5 py-1 text-xs font-mono text-cyan-300">
                {selectedPolicy.embedding_model}
              </span>
              <span className="rounded-lg border border-white/10 bg-white/5 px-2.5 py-1 text-xs font-mono text-purple-300">
                Collection: {selectedPolicy.qdrant_collection}
              </span>
            </div>

            {selectedPolicy.description && (
              <p className="text-slate-300 text-xs">{selectedPolicy.description}</p>
            )}

            <div className="space-y-2 max-h-96 overflow-y-auto pr-1">
              {(selectedPolicy.chunks || []).map((chunk) => (
                <div
                  key={chunk.id}
                  className="rounded-xl border border-white/10 bg-black/55 p-3.5 space-y-1.5"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono text-cyan-300">
                    <span>
                      Chunk #{chunk.chunk_index}
                      {chunk.page_number ? ` · Page ${chunk.page_number}` : ''}
                      {chunk.section_heading ? ` · ${chunk.section_heading}` : ''}
                    </span>
                    <span className="text-slate-400">
                      ~{chunk.token_estimate} tok · {chunk.vector_id}
                    </span>
                  </div>
                  <p className="text-xs text-slate-200 whitespace-pre-wrap leading-relaxed">
                    {chunk.content}
                  </p>
                </div>
              ))}
            </div>
          </div>
        )}
      </DetailModal>
    </div>
  );
}
