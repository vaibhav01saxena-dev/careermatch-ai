import { useEffect, useState } from "react";
import {
  ChevronLeft,
  ChevronRight,
  FileText,
  Loader2,
  Search,
  Trash2,
  Upload,
} from "lucide-react";
import { Badge } from "../components/Badge";
import { Card } from "../components/Card";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { EmptyState } from "../components/EmptyState";
import { SkeletonRows } from "../components/Skeleton";
import { PAGE_SIZE } from "../hooks/useCareerMatchState";
import { fetchResumeDetail } from "../services/api";
import type { ResumeDetailResponse, ResumeSummary } from "../types/api";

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
  const [previewId, setPreviewId] = useState<string | null>(null);
  const [previewDetail, setPreviewDetail] =
    useState<ResumeDetailResponse | null>(null);
  const [isLoadingPreview, setIsLoadingPreview] = useState(false);
  const totalPages = Math.max(1, Math.ceil(totalResumes / PAGE_SIZE));

  const activePreviewId =
    previewId && resumes.some((r) => r.document_id === previewId)
      ? previewId
      : resumes[0]?.document_id ?? null;

  useEffect(() => {
    if (!activePreviewId) {
      setPreviewDetail(null);
      return;
    }
    let cancelled = false;
    setIsLoadingPreview(true);
    fetchResumeDetail(activePreviewId)
      .then((detail) => {
        if (!cancelled) setPreviewDetail(detail);
      })
      .catch(() => {
        if (!cancelled) setPreviewDetail(null);
      })
      .finally(() => {
        if (!cancelled) setIsLoadingPreview(false);
      });
    return () => {
      cancelled = true;
    };
  }, [activePreviewId]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    onSearchSubmit(search);
  };

  return (
    <div className="space-y-6">
      {/* Header & Search */}
      <div className="flex flex-col gap-4 border-b border-[var(--border-subtle)] pb-5 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="eyebrow">Document Store</p>
          <h1 className="mt-1 font-serif text-[34px] font-normal leading-[1.15] tracking-[-0.015em] text-[var(--text-primary)]">
            Resume Library{" "}
            <span className="font-sans text-[14px] font-normal tabular-nums text-[var(--text-muted)]">
              ({totalResumes})
            </span>
          </h1>
          <p className="mt-1 text-[13px] text-[var(--text-secondary)]">
            {demoMode
              ? "Your private session uploads and shared sample resumes (auto-expires after 60 minutes)."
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
                className="h-9 rounded-md border border-[var(--border-strong)] bg-[var(--bg-surface)] pl-8 pr-3 text-[13px] text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:border-[var(--accent)] focus:outline-none"
              />
            </div>
            <button
              type="submit"
              className="h-9 rounded-md border border-[var(--border-strong)] bg-[var(--bg-surface)] px-3 text-[12.5px] font-medium text-[var(--text-primary)] transition-colors hover:bg-[var(--bg-elevated)]"
            >
              Search
            </button>
          </form>

          <button
            type="button"
            onClick={onGoToUpload}
            className="inline-flex h-9 items-center gap-1.5 rounded-md bg-[var(--accent)] px-4 text-[13px] font-medium text-[var(--accent-ink)] transition-colors hover:bg-[var(--accent-hover)]"
          >
            <Upload className="h-3.5 w-3.5" />
            <span>Upload PDF Resume</span>
          </button>

          {demoMode && onClearSessionData && (
            <button
              type="button"
              onClick={() => setConfirmClearSession(true)}
              className="inline-flex h-9 items-center gap-1.5 rounded-md border border-[var(--error-border)] bg-[var(--error-tint)] px-3 text-[12.5px] font-medium text-[var(--error-on-tint)] transition-opacity hover:opacity-90"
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
        <div className="grid gap-6 lg:grid-cols-12 lg:items-start">
          {/* Document List */}
          <Card className="overflow-hidden lg:col-span-8">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-[13px]">
                <thead className="border-b border-[var(--border-subtle)] bg-[var(--bg-canvas)]/70 text-[11px] font-semibold uppercase tracking-[0.06em] text-[var(--text-muted)]">
                  <tr>
                    <th className="px-4 py-2.5">Document</th>
                    <th className="hidden px-3 py-2.5 text-right sm:table-cell">
                      Pages
                    </th>
                    <th className="hidden px-3 py-2.5 text-right sm:table-cell">
                      Skills
                    </th>
                    <th className="px-4 py-2.5 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border-subtle)]">
                  {resumes.map((item) => {
                    const isSelected = item.document_id === activePreviewId;
                    return (
                      <tr
                        key={item.document_id}
                        onClick={() => setPreviewId(item.document_id)}
                        className={`cursor-pointer transition-colors ${
                          isSelected
                            ? "bg-[var(--accent-tint)]/35"
                            : "hover:bg-[var(--bg-canvas)]/60"
                        }`}
                      >
                        <td className="px-4 py-3.5 font-medium text-[var(--text-primary)]">
                          <div className="flex items-start gap-2.5">
                            <FileText
                              className={`mt-0.5 h-4 w-4 shrink-0 ${
                                isSelected
                                  ? "text-[var(--accent)]"
                                  : "text-[var(--text-muted)]"
                              }`}
                              strokeWidth={1.75}
                            />
                            <div className="min-w-0">
                              <div className="flex flex-wrap items-center gap-2">
                                <span className="break-all font-semibold">
                                  {item.original_filename}
                                </span>
                                {item.is_sample && (
                                  <Badge variant="slate">Sample</Badge>
                                )}
                              </div>
                              <p className="mt-0.5 text-[11.5px] font-normal tabular-nums text-[var(--text-muted)]">
                                {new Date(item.created_at).toLocaleDateString()}{" "}
                                · {item.page_count}p · {item.total_skills}{" "}
                                skills · {item.processing_status}
                              </p>
                            </div>
                          </div>
                        </td>
                        <td className="hidden px-3 py-3.5 text-right tabular-nums text-[var(--text-secondary)] sm:table-cell">
                          {item.page_count}
                        </td>
                        <td className="hidden px-3 py-3.5 text-right tabular-nums text-[var(--text-secondary)] sm:table-cell">
                          {item.total_skills}
                        </td>
                        <td
                          className="px-4 py-3.5 text-right"
                          onClick={(e) => e.stopPropagation()}
                        >
                          <div className="inline-flex items-center gap-2">
                            <button
                              type="button"
                              onClick={() =>
                                void onSelectResume(item.document_id)
                              }
                              className={`h-8 rounded-md px-3 text-[12px] font-medium transition-colors ${
                                isSelected
                                  ? "bg-[var(--accent)] text-[var(--accent-ink)] hover:bg-[var(--accent-hover)]"
                                  : "border border-[var(--border-strong)] bg-[var(--bg-surface)] text-[var(--text-primary)] hover:bg-[var(--bg-elevated)]"
                              }`}
                            >
                              Use for Analysis
                            </button>
                            {!item.is_sample && (
                              <button
                                type="button"
                                onClick={() => setDeleteTarget(item)}
                                className="flex h-8 w-8 items-center justify-center rounded-md border border-[var(--border-subtle)] text-[var(--text-muted)] transition-colors hover:border-[var(--error-border)] hover:bg-[var(--error-tint)] hover:text-[var(--error)]"
                                aria-label={`Delete ${item.original_filename}`}
                              >
                                <Trash2 className="h-3.5 w-3.5" />
                              </button>
                            )}
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>

            {totalPages > 1 && (
              <div className="flex items-center justify-between border-t border-[var(--border-subtle)] px-4 py-2.5 text-[12px] text-[var(--text-secondary)]">
                <span className="tabular-nums">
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

          {/* Right Sticky Selected Document Inspector */}
          <Card className="h-fit p-5 lg:sticky lg:top-[76px] lg:col-span-4">
            <p className="eyebrow">Selected Document</p>
            {isLoadingPreview ? (
              <div className="flex items-center gap-2 py-8 text-[13px] text-[var(--text-secondary)]">
                <Loader2 className="h-4 w-4 animate-spin text-[var(--accent)]" />
                <span>Loading document preview...</span>
              </div>
            ) : !previewDetail ? (
              <p className="mt-3 text-[13px] text-[var(--text-muted)]">
                Select a resume from the list to inspect its extracted skills
                and parsed text.
              </p>
            ) : (
              <div className="mt-2 space-y-4">
                <div>
                  <h2 className="break-words font-serif text-[22px] font-normal leading-snug text-[var(--text-primary)]">
                    {previewDetail.original_filename}
                  </h2>
                  <p className="mt-1 text-[12px] text-[var(--text-muted)]">
                    Uploaded{" "}
                    {new Date(previewDetail.created_at).toLocaleDateString()} ·{" "}
                    {previewDetail.page_count}{" "}
                    {previewDetail.page_count === 1 ? "page" : "pages"}
                  </p>
                </div>

                <div className="border-t border-[var(--border-subtle)] pt-3.5">
                  <h3 className="text-[12.5px] font-semibold text-[var(--text-primary)]">
                    Extracted Skills ({previewDetail.extracted_skills.length})
                  </h3>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {previewDetail.extracted_skills.length === 0 ? (
                      <p className="text-[12px] text-[var(--text-muted)]">
                        No recognized skills detected.
                      </p>
                    ) : (
                      previewDetail.extracted_skills
                        .slice(0, 18)
                        .map((skill) => (
                          <Badge key={skill.name} variant="slate">
                            {skill.name}
                          </Badge>
                        ))
                    )}
                  </div>
                </div>

                <div className="border-t border-[var(--border-subtle)] pt-3.5">
                  <h3 className="text-[12.5px] font-semibold text-[var(--text-primary)]">
                    Parsed Summary
                  </h3>
                  <p className="mt-1.5 line-clamp-6 whitespace-pre-wrap text-[12.5px] leading-relaxed text-[var(--text-secondary)]">
                    {previewDetail.extracted_text ||
                      "No extractable text available."}
                  </p>
                </div>
              </div>
            )}
          </Card>
        </div>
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
