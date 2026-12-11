import { useState } from "react";
import {
  ChevronLeft,
  ChevronRight,
  FileText,
  Plus,
  Search,
  Trash2,
} from "lucide-react";
import { Badge } from "../components/Badge";
import { Card } from "../components/Card";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { EmptyState } from "../components/EmptyState";
import { SkeletonRows } from "../components/Skeleton";
import { PAGE_SIZE } from "../hooks/useCareerMatchState";
import type { ResumeSummary } from "../types/api";

interface ResumeLibraryPageProps {
  resumes: ResumeSummary[];
  totalResumes: number;
  page: number;
  search: string;
  isLoadingResumes: boolean;
  demoMode?: boolean;
  onSearchChange: (val: string) => void;
  onSearchSubmit: (search: string) => void;
  onPageChange: (page: number) => void;
  onSelectResume: (documentId: string) => Promise<void>;
  onDeleteResume: (documentId: string) => Promise<void>;
  onClearSessionData?: () => Promise<void>;
  onGoToUpload: () => void;
}

export function ResumeLibraryPage({
  resumes,
  totalResumes,
  page,
  search,
  isLoadingResumes,
  demoMode = false,
  onSearchChange,
  onSearchSubmit,
  onPageChange,
  onSelectResume,
  onDeleteResume,
  onClearSessionData,
  onGoToUpload,
}: ResumeLibraryPageProps) {
  const [deleteTarget, setDeleteTarget] = useState<ResumeSummary | null>(null);
  const [confirmClearSession, setConfirmClearSession] = useState(false);
  const totalPages = Math.max(1, Math.ceil(totalResumes / PAGE_SIZE));

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    onSearchSubmit(search);
  };

  return (
    <div className="space-y-5">
      {/* Header & Search */}
      <div className="flex flex-col gap-3 border-b border-[var(--border-subtle)] pb-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="eyebrow">Documents</p>
          <h1 className="mt-1 font-serif text-[28px] font-normal leading-[1.15] tracking-[-0.02em] text-[var(--text-primary)]">
            Resume Library{" "}
            <span className="font-mono text-[14px] font-normal tabular-nums text-[var(--text-muted)]">
              ({totalResumes})
            </span>
          </h1>
          <p className="mt-0.5 text-[13px] text-[var(--text-secondary)]">
            {demoMode
              ? "Your temporary session uploads and shared sample resumes (auto-expires after 60 minutes)."
              : "Persisted PDF documents stored in your local SQLite database."}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <form onSubmit={handleSubmit} className="flex items-center gap-2">
            <div className="relative">
              <Search className="pointer-events-none absolute left-2.5 top-2.5 h-3.5 w-3.5 text-[var(--text-muted)]" />
              <input
                type="text"
                value={search}
                onChange={(e) => onSearchChange(e.target.value)}
                placeholder="Search filename..."
                className="h-8 rounded-md border border-[var(--border-strong)] bg-[var(--bg-surface)] pl-8 pr-3 text-[13px] text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:border-[var(--accent)] focus:outline-none"
              />
            </div>
            <button
              type="submit"
              className="h-8 rounded-md border border-[var(--border-strong)] bg-[var(--bg-elevated)] px-3 text-[12.5px] font-medium text-[var(--text-primary)] transition-colors hover:border-[var(--accent)]"
            >
              Search
            </button>
          </form>

          <button
            type="button"
            onClick={onGoToUpload}
            className="inline-flex h-8 items-center gap-1.5 rounded-md bg-[var(--accent)] px-3 text-[12.5px] font-semibold text-[var(--accent-ink)] transition-colors hover:bg-[var(--accent-hover)]"
          >
            <Plus className="h-3.5 w-3.5" />
            <span>Upload</span>
          </button>

          {demoMode && onClearSessionData && (
            <button
              type="button"
              onClick={() => setConfirmClearSession(true)}
              className="inline-flex h-8 items-center gap-1.5 rounded-md border border-[var(--error-border)] bg-[var(--error-tint)] px-3 text-[12.5px] font-medium text-[var(--error)] transition-opacity hover:opacity-90"
            >
              <Trash2 className="h-3.5 w-3.5" />
              <span>Delete Session Data</span>
            </button>
          )}
        </div>
      </div>

      {isLoadingResumes ? (
        <SkeletonRows count={4} />
      ) : resumes.length === 0 ? (
        <EmptyState
          icon={FileText}
          title="No Persisted Resumes Found"
          description="Upload a PDF resume to store it in your library for instant matching."
          actionLabel="Start New Analysis"
          onAction={onGoToUpload}
        />
      ) : (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-[13px]">
              <thead className="border-b border-[var(--border-subtle)] bg-[var(--bg-elevated)]/60 font-mono text-[11px] uppercase tracking-wider text-[var(--text-muted)]">
                <tr>
                  <th className="px-4 py-2.5 font-medium">Filename</th>
                  <th className="px-4 py-2.5 text-right font-medium">Pages</th>
                  <th className="px-4 py-2.5 text-right font-medium">Skills</th>
                  <th className="px-4 py-2.5 font-medium">Status</th>
                  <th className="px-4 py-2.5 font-medium">Uploaded</th>
                  <th className="px-4 py-2.5 text-right font-medium">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-subtle)]">
                {resumes.map((item) => (
                  <tr
                    key={item.document_id}
                    className="transition-colors hover:bg-[var(--bg-elevated)]/50"
                  >
                    <td className="px-4 py-3 font-medium text-[var(--text-primary)]">
                      <span>{item.original_filename}</span>
                      {item.is_sample && (
                        <span className="ml-2">
                          <Badge variant="slate">Sample</Badge>
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3 text-right font-mono tabular-nums text-[var(--text-secondary)]">
                      {item.page_count}
                    </td>
                    <td className="px-4 py-3 text-right font-mono tabular-nums text-[var(--text-secondary)]">
                      {item.total_skills}
                    </td>
                    <td className="px-4 py-3">
                      <Badge variant="emerald">{item.processing_status}</Badge>
                    </td>
                    <td className="px-4 py-3 font-mono text-[12px] tabular-nums text-[var(--text-muted)]">
                      {new Date(item.created_at).toLocaleDateString()}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() => void onSelectResume(item.document_id)}
                          className="rounded border border-[var(--accent-border)] bg-[var(--accent-tint)] px-2.5 py-1 text-[12px] font-medium text-[var(--accent)] transition-opacity hover:opacity-90"
                        >
                          Use for Analysis
                        </button>
                        {!item.is_sample && (
                          <button
                            type="button"
                            onClick={() => setDeleteTarget(item)}
                            className="rounded border border-[var(--border-subtle)] p-1.5 text-[var(--text-muted)] transition-colors hover:border-[var(--error-border)] hover:bg-[var(--error-tint)] hover:text-[var(--error)]"
                            aria-label={`Delete ${item.original_filename}`}
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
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
        title="Delete Resume"
        description={`Permanently delete "${deleteTarget?.original_filename ?? ""}" and all associated analysis reports? This action cannot be undone.`}
        onConfirm={() => {
          if (deleteTarget) {
            void onDeleteResume(deleteTarget.document_id);
          }
          setDeleteTarget(null);
        }}
        onCancel={() => setDeleteTarget(null)}
      />

      <ConfirmDialog
        open={confirmClearSession}
        title="Delete All Session Data"
        description="Immediately delete all resumes you uploaded, job descriptions, matching analyses, and improvement reports from this anonymous session? Shared sample resumes are unaffected."
        onConfirm={() => {
          setConfirmClearSession(false);
          if (onClearSessionData) {
            void onClearSessionData();
          }
        }}
        onCancel={() => setConfirmClearSession(false)}
      />
    </div>
  );
}
