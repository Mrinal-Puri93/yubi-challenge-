import { AlertCircle, BookOpen, History, Search, ShieldAlert } from 'lucide-react';
import { useState } from 'react';
import { searchPoliciesRag } from '../../api/policiesApi.js';
import { formatDateTime } from '../../utils/formatters.js';
import GlassCard from '../common/GlassCard.jsx';
import StatusBadge from '../common/StatusBadge.jsx';

export default function PolicySearchPanel({ history = [], onSearched }) {
  const [query, setQuery] = useState('');
  const [topK, setTopK] = useState(5);
  const [minScore, setMinScore] = useState(0.25);
  const [latestOnly, setLatestOnly] = useState(true);
  const [searching, setSearching] = useState(false);
  const [searchResult, setSearchResult] = useState(null);
  const [error, setError] = useState(null);
  const [showHistory, setShowHistory] = useState(false);

  const handleSearch = async (e) => {
    e.preventDefault();
    if (!query.trim()) return;

    setSearching(true);
    setError(null);
    try {
      const res = await searchPoliciesRag({
        query: query.trim(),
        topK,
        minScore,
        latestOnly,
      });
      setSearchResult(res);
      if (onSearched) onSearched();
    } catch (err) {
      setError(err.message || 'Semantic policy search failed.');
    } finally {
      setSearching(false);
    }
  };

  return (
    <GlassCard accent="cyan" className="p-6 space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <div>
          <h2 className="text-base font-semibold text-white">Semantic Policy Evidence Search</h2>
          <p className="text-xs text-slate-400 mt-0.5">
            Queries Qdrant vectors with source attribution. Returns zero invented policies if no chunk meets the relevance threshold.
          </p>
        </div>

        <button
          type="button"
          onClick={() => setShowHistory((p) => !p)}
          className="inline-flex items-center gap-1.5 self-start rounded-xl border border-white/10 bg-white/5 px-3 py-1.5 text-xs font-medium text-slate-300 hover:bg-white/10 transition cursor-pointer"
        >
          <History className="h-3.5 w-3.5 text-cyan-300" />
          {showHistory ? 'Hide History' : `Retrieval History (${history.length})`}
        </button>
      </div>

      <form onSubmit={handleSearch} className="space-y-3">
        <div className="flex flex-col sm:flex-row gap-2.5">
          <div className="relative flex-1">
            <Search className="h-4 w-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Ask a policy question, e.g. What is the maximum autonomous refund threshold?"
              className="w-full rounded-xl border border-white/10 bg-black/60 pl-10 pr-4 py-2.5 text-sm text-white placeholder:text-slate-500 focus:border-cyan-400/60 focus:outline-none"
            />
          </div>
          <button
            type="submit"
            disabled={searching || query.trim().length < 2}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-cyan-500/20 border border-cyan-400/40 px-5 py-2.5 text-xs font-semibold text-cyan-100 hover:bg-cyan-500/30 disabled:opacity-45 disabled:cursor-not-allowed transition cursor-pointer"
          >
            <Search className="h-3.5 w-3.5" />
            {searching ? 'Searching...' : 'Search Policies'}
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-4 text-xs text-slate-300">
          <label className="inline-flex items-center gap-2">
            <span>Top K:</span>
            <input
              type="number"
              min="1"
              max="20"
              value={topK}
              onChange={(e) => setTopK(Number(e.target.value))}
              className="w-16 rounded-lg border border-white/10 bg-black/50 px-2 py-1 font-mono text-white"
            />
          </label>
          <label className="inline-flex items-center gap-2">
            <span>Min Score:</span>
            <input
              type="number"
              min="0"
              max="1"
              step="0.05"
              value={minScore}
              onChange={(e) => setMinScore(Number(e.target.value))}
              className="w-20 rounded-lg border border-white/10 bg-black/50 px-2 py-1 font-mono text-white"
            />
          </label>
          <label className="inline-flex items-center gap-2 cursor-pointer">
            <input
              type="checkbox"
              checked={latestOnly}
              onChange={(e) => setLatestOnly(e.target.checked)}
              className="accent-cyan-400"
            />
            Search latest versions only
          </label>
        </div>
      </form>

      {error && (
        <div className="rounded-xl border border-rose-500/35 bg-rose-500/10 px-3.5 py-2.5 text-xs text-rose-200 flex items-start gap-2">
          <AlertCircle className="h-4 w-4 text-rose-400 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      {searchResult && (
        <div className="space-y-3">
          {!searchResult.has_evidence ? (
            <div className="rounded-xl border border-orange-500/35 bg-orange-500/10 p-4 text-xs text-orange-200 flex items-start gap-2.5">
              <ShieldAlert className="h-4 w-4 text-orange-400 shrink-0 mt-0.5" />
              <div>
                <div className="font-semibold text-orange-100">No Relevant Evidence Retrieved</div>
                <p className="mt-1">{searchResult.notice}</p>
              </div>
            </div>
          ) : (
            <div className="space-y-2.5">
              <div className="text-xs text-emerald-300 font-medium">{searchResult.notice}</div>
              {searchResult.results.map((item) => (
                <div
                  key={item.chunk_id}
                  className="rounded-xl border border-white/10 bg-black/50 p-4 space-y-2"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                    <div className="flex flex-wrap items-center gap-2">
                      <BookOpen className="h-3.5 w-3.5 text-cyan-300" />
                      <span className="font-semibold text-white">{item.policy_title}</span>
                      <StatusBadge status="enforced" label={`v${item.version}`} />
                      <span className="text-slate-400">{item.category}</span>
                    </div>
                    <span className="font-mono text-emerald-300">
                      Relevance {(item.score * 100).toFixed(1)}%
                    </span>
                  </div>

                  <p className="text-sm text-slate-200 leading-relaxed whitespace-pre-wrap">
                    {item.content}
                  </p>

                  <div className="flex flex-wrap gap-3 text-[11px] font-mono text-slate-400">
                    <span>Chunk #{item.chunk_index} ({item.chunk_id})</span>
                    {item.page_number && <span>Page {item.page_number}</span>}
                    {item.section_heading && <span>Section: {item.section_heading}</span>}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {showHistory && (
        <div className="border-t border-white/10 pt-4 space-y-2">
          <div className="text-xs font-semibold uppercase tracking-wider text-slate-400">
            Recent Retrieval History
          </div>
          {history.length > 0 ? (
            <div className="max-h-56 overflow-y-auto space-y-2 pr-1">
              {history.map((log) => (
                <div
                  key={log.id}
                  className="rounded-xl border border-white/10 bg-black/40 p-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs"
                >
                  <div className="min-w-0">
                    <div className="font-medium text-white truncate">{log.query_text}</div>
                    <div className="text-slate-400 mt-0.5">
                      {log.source_context} · {formatDateTime(log.created_at)}
                    </div>
                  </div>
                  <StatusBadge
                    status={log.has_evidence ? 'pass' : 'warn'}
                    label={log.has_evidence ? `${log.results_count} hits` : 'No evidence'}
                  />
                </div>
              ))}
            </div>
          ) : (
            <div className="text-xs text-slate-500">No semantic searches recorded yet.</div>
          )}
        </div>
      )}
    </GlassCard>
  );
}
