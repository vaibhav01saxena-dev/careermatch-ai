import { useState } from "react";
import {
  ChevronLeft,
  ChevronRight,
  History,
  Search,
  Trash2,
} from "lucide-react";
import { Badge } from "../components/Badge";
import { Card } from "../components/Card";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { EmptyState } from "../components/EmptyState";
import { SkeletonRows } from "../components/Skeleton";
import { PAGE_SIZE } from "../hooks/useCareerMatchState";
import type { AnalysisHistoryItem, PageRoute } from "../types/api";

interface HistoryPageProps {
  history: AnalysisHistoryItem[];
  totalHistory: number;
  page: number;
  isLoadingHistory: boolean;
  search: string;
  methodFilter: string;
  sortBy: "created_at" | "combined_score";
  sortOrder: "asc" | "desc";
  onSearchChange: (val: string) => void;
  onMethodFilterChange: (val: string) => void;
  onSortByChange: (val: "created_at" | "combined_score") => void;
  onSortOrderChange: (val: "asc" | "desc") => void;
  onPageChange: (page: number) => void;
  onApplyFilters: () => void;
  onOpenAnalysis: (analysisId: string) => Promise<void>;
  onDeleteAnalysis: (analysisId: string) => Promise<void>;
  onNavigate: (page: PageRoute) => void;
}

export function HistoryPage({
  history,
  totalHistory,
  page,
  isLoadingHistory,
  search,
  methodFilter,
  sortBy,
  sortOrder,
  onSearchChange,
  onMethodFilterChange,
  onSortByChange,
  onSortOrderChange,
  onPageChange,
  onApplyFilters,
  onOpenAnalysis,
  onDeleteAnalysis,
  onNavigate,
}: HistoryPageProps) {
  const [deleteTarget, setDeleteTarget] = useState<AnalysisHistoryItem | null>(
    null
  );
  const totalPages = Math.max(1, Math.ceil(totalHistory / PAGE_SIZE));

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    onApplyFilters();
  };

  return (
    <div className="space-y-5">
      {/* Header & Filters */}
      <div className="space-y-3 border-b border-[var(--border-subtle)] pb-4">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="eyebrow">Intelligence</p>
            <h1 className="mt-1 font-serif text-[28px] font-normal leading-[1.15] tracking-[-0.02em] text-[var(--text-primary)]">
              Analysis History{" "}
              <span className="font-mono text-[14px] font-normal tabular-nums text-[var(--text-muted)]">
                ({totalHistory})
              </span>
            </h1>
            <p className="mt-0.5 text-[13px] text-[var(--text-secondary)]">
              Persisted resume-to-job matching reports stored in SQLite.
            </p>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="flex flex-wrap items-center gap-2">
          <div className="relative min-w-[200px] flex-1 sm:max-w-xs">
            <Search className="pointer-events-none absolute left-2.5 top-2.5 h-3.5 w-3.5 text-[var(--text-muted)]" />
            <input
              type="text"
              value={search}
              onChange={(e) => onSearchChange(e.target.value)}
              placeholder="Search job, company, resume..."
              className="h-8 w-full rounded-md border border-[var(--border-strong)] bg-[var(--bg-surface)] pl-8 pr-3 text-[13px] text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:border-[var(--accent)] focus:outline-none"
            />
          </div>
          <select
            value={methodFilter}
            onChange={(e) => onMethodFilterChange(e.target.value)}
            className="h-8 rounded-md border border-[var(--border-strong)] bg-[var(--bg-surface)] px-2.5 text-[12.5px] text-[var(--text-primary)] focus:border-[var(--accent)] focus:outline-none"
            aria-label="Filter by scoring method"
          >
            <option value="">All Methods</option>
            <option value="hybrid">Hybrid</option>
            <option value="lexical_only">Lexical-Only</option>
          </select>
          <select
            value={sortBy}
            onChange={(e) =>
              onSortByChange(e.target.value as "created_at" | "combined_score")
            }
            className="h-8 rounded-md border border-[var(--border-strong)] bg-[var(--bg-surface)] px-2.5 text-[12.5px] text-[var(--text-primary)] focus:border-[var(--accent)] focus:outline-none"
            aria-label="Sort by"
          >
            <option value="created_at">Sort by Date</option>
            <option value="combined_score">Sort by Score</option>
          </select>
          <select
            value={sortOrder}
            onChange={(e) =>
              onSortOrderChange(e.target.value as "asc" | "desc")
            }
            className="h-8 rounded-md border border-[var(--border-strong)] bg-[var(--bg-surface)] px-2.5 text-[12.5px] text-[var(--text-primary)] focus:border-[var(--accent)] focus:outline-none"
            aria-label="Sort order"
          >
            <option value="desc">Descending</option>
            <option value="asc">Ascending</option>
          </select>
          <button
            type="submit"
            className="h-8 rounded-md bg-[var(--accent)] px-3.5 text-[12.5px] font-semibold text-[var(--accent-ink)] transition-colors hover:bg-[var(--accent-hover)]"
          >
            Apply
          </button>
        </form>
      </div>

      {isLoadingHistory ? (
        <SkeletonRows count={4} />
      ) : history.length === 0 ? (
        <EmptyState
          icon={History}
          title="No Saved Analyses Found"
          description="No matching analyses match your current filters, or none have been run yet."
          actionLabel="Start New Analysis"
          onAction={() => onNavigate("new-analysis")}
        />
      ) : (
        <Card className="overflow-hidden">
          <div className="hidden grid-cols-[minmax(0,2fr)_minmax(0,1.4fr)_110px_76px_84px_76px_140px] items-center gap-3 border-b border-[var(--border-subtle)] bg-[var(--bg-elevated)]/60 px-4 py-2.5 font-mono text-[11px] uppercase tracking-wider text-[var(--text-muted)] md:grid">
            <span>Target Role</span>
            <span>Resume</span>
            <span>Method</span>
            <span className="text-right">TF-IDF</span>
            <span className="text-right">Semantic</span>
            <span className="text-right">Score</span>
            <span className="text-right">Actions</span>
          </div>

          <div className="divide-y divide-[var(--border-subtle)]">
            {history.map((entry) => (
              <div
                key={entry.analysis_id}
                className="flex flex-col gap-2.5 px-4 py-3 text-[13px] transition-colors hover:bg-[var(--bg-elevated)]/50 md:grid md:grid-cols-[minmax(0,2fr)_minmax(0,1.4fr)_110px_76px_84px_76px_140px] md:items-center md:gap-3"
              >
                <div className="min-w-0">
                  <p className="truncate font-medium text-[var(--text-primary)]">
                    {entry.job_title}
                    {entry.company ? (
                      <span className="font-normal text-[var(--text-secondary)]">
                        {" "}
                        · {entry.company}
                      </span>
                    ) : (
                      ""
                    )}
                  </p>
                  <p className="font-mono text-[11px] tabular-nums text-[var(--text-muted)]">
                    {new Date(entry.created_at).toLocaleString()}
                  </p>
                </div>

                <div className="min-w-0 truncate font-mono text-[12px] text-[var(--text-secondary)]">
                  {entry.resume_filename}
                </div>

                <div className="flex items-center justify-between md:block">
                  <Badge
                    variant={
                      entry.scoring_method === "hybrid" ? "indigo" : "amber"
                    }
                  >
                    {entry.scoring_method === "hybrid"
                      ? "Hybrid"
                      : "Lexical-Only"}
                  </Badge>
                  <span className="font-mono text-[13px] font-semibold tabular-nums text-[var(--text-primary)] md:hidden">
                    {Number(entry.combined_score.toFixed(1))}%
                  </span>
                </div>

                <div className="hidden text-right font-mono tabular-nums text-[var(--text-secondary)] md:block">
                  {Number(entry.tfidf_score.toFixed(1))}%
                </div>

                <div className="hidden text-right font-mono tabular-nums text-[var(--text-secondary)] md:block">
                  {entry.semantic_score !== null
                    ? `${Number(entry.semantic_score.toFixed(1))}%`
                    : "—"}
                </div>

                <div className="hidden text-right font-mono font-semibold tabular-nums text-[var(--text-primary)] md:block">
                  {Number(entry.combined_score.toFixed(1))}%
                </div>

                <div className="flex items-center justify-end gap-2 pt-1 md:pt-0">
                  <button
                    type="button"
                    onClick={() => void onOpenAnalysis(entry.analysis_id)}
                    className="min-h-[36px] flex-1 rounded border border-[var(--border-strong)] bg-[var(--bg-elevated)] px-2.5 py-1 text-[12px] font-medium text-[var(--text-primary)] transition-colors hover:border-[var(--accent)] hover:text-[var(--accent)] md:min-h-0 md:flex-initial"
                  >
                    Open Report
                  </button>
                  <button
                    type="button"
                    onClick={() => setDeleteTarget(entry)}
                    className="flex min-h-[36px] min-w-[36px] items-center justify-center rounded border border-[var(--border-subtle)] p-1.5 text-[var(--text-muted)] transition-colors hover:border-[var(--error-border)] hover:bg-[var(--error-tint)] hover:text-[var(--error)] md:min-h-0 md:min-w-0"
                    aria-label={`Delete analysis for ${entry.job_title}`}
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            ))}
          </div>

          {totalPages > 1 && (
            <div className="flex items-center justify-between border-t border-[var(--border-subtle)] px-4 py-2.5 text-[12px] text-[var(--text-secondary)]">
              <span className="font-mono tabular-nums">
                Page {page + 1} of {totalPages}
              </span>
              <div className="flex gap-1.5">
                <button
                  type="button"
                  disabled={page === 0}
                  onClick={() => onPageChange(page - 1)}
                  className="inline-flex items-center gap-1 rounded border border-[var(--border-strong)] px-2.5 py-1 disabled:opacity-40"
                >
                  <ChevronLeft className="h-3.5 w-3.5" />
                  Previous
                </button>
                <button
                  type="button"
                  disabled={page + 1 >= totalPages}
                  onClick={() => onPageChange(page + 1)}
                  className="inline-flex items-center gap-1 rounded border border-[var(--border-strong)] px-2.5 py-1 disabled:opacity-40"
                >
                  Next
                  <ChevronRight className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          )}
        </Card>
      )}

      <ConfirmDialog
        open={deleteTarget !== null}
        title="Delete Analysis Report"
        description={`Permanently delete the analysis for "${deleteTarget?.job_title ?? ""}"? This also deletes its stored skill gap recommendations.`}
        onConfirm={() => {
          if (deleteTarget) {
            void onDeleteAnalysis(deleteTarget.analysis_id);
          }
          setDeleteTarget(null);
        }}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
