import { useRef, useState, type ChangeEvent, type DragEvent } from "react";
import { FileText, FileUp, Loader2 } from "lucide-react";
import { Badge } from "../components/Badge";
import { Card } from "../components/Card";
import type { MissingSkillFrequency } from "../hooks/useCareerMatchState";
import type {
  AnalysisHistoryItem,
  PageRoute,
  ResumeSummary,
} from "../types/api";

interface DashboardPageProps {
  totalResumes: number;
  totalHistory: number;
  resumes: ResumeSummary[];
  history: AnalysisHistoryItem[];
  frequentMissingSkills: MissingSkillFrequency[];
  isUploading: boolean;
  demoMode?: boolean;
  onNavigate: (page: PageRoute) => void;
  onUploadFromWorkspace: (file: File) => Promise<void>;
  onSelectResume: (documentId: string) => Promise<void>;
  onOpenAnalysis: (analysisId: string) => Promise<void>;
}

export function DashboardPage({
  totalResumes,
  totalHistory,
  resumes,
  history,
  frequentMissingSkills,
  isUploading,
  demoMode = false,
  onNavigate,
  onUploadFromWorkspace,
  onSelectResume,
  onOpenAnalysis,
}: DashboardPageProps) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);

  const validateAndUpload = async (file: File | undefined) => {
    if (!file || isUploading) return;
    setUploadError(null);
    if (!file.name.toLowerCase().endsWith(".pdf")) {
      setUploadError("Only PDF (.pdf) files are supported.");
      return;
    }
    if (file.size === 0) {
      setUploadError("The selected PDF file is empty.");
      return;
    }
    const maxBytes = demoMode ? 5 * 1024 * 1024 : 10 * 1024 * 1024;
    const maxLabel = demoMode ? "5 MB" : "10 MB";
    if (file.size > maxBytes) {
      setUploadError(`File exceeds the ${maxLabel} maximum size limit.`);
      return;
    }
    await onUploadFromWorkspace(file);
  };

  const handleFileChange = (e: ChangeEvent<HTMLInputElement>) => {
    void validateAndUpload(e.target.files?.[0]);
    e.target.value = "";
  };

  const handleDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setIsDragging(false);
    void validateAndUpload(e.dataTransfer.files?.[0]);
  };

  return (
    <div className="space-y-8 sm:space-y-10">
      {/* Editorial Hero Header */}
      <div className="max-w-2xl">
        <p className="eyebrow">Resume Intelligence Workspace</p>
        <h1 className="mt-2 font-serif text-[36px] font-normal leading-[1.12] tracking-[-0.02em] text-[var(--text-primary)] sm:text-[48px]">
          Your next career move starts here.
        </h1>
        <p className="mt-3 text-[15px] leading-relaxed text-[var(--text-secondary)]">
          Upload a PDF resume and compare it against any target job description
          for evidence-backed skill gaps, targeted rewrites, and a structured
          learning roadmap.
        </p>
      </div>

      {/* Primary Action Grid: Dropzone + Sample & Saved Resumes */}
      <div className="grid gap-6 lg:grid-cols-12 lg:items-stretch">
        <Card className="min-w-0 p-4 sm:p-5 lg:col-span-8">
          <div
            onDragOver={(e) => {
              e.preventDefault();
              setIsDragging(true);
            }}
            onDragLeave={() => setIsDragging(false)}
            onDrop={handleDrop}
            className={`flex h-full min-h-[250px] flex-col items-center justify-center rounded-md border border-dashed px-6 py-10 text-center transition-colors duration-150 ${
              isDragging
                ? "border-[var(--accent)] bg-[var(--accent-tint)]/60"
                : "border-[var(--border-strong)] bg-[var(--bg-canvas)]/55 hover:border-[var(--accent)]"
            }`}
          >
            <div className="flex h-10 w-10 items-center justify-center rounded-md bg-[var(--accent-tint)] text-[var(--accent)]">
              {isUploading ? (
                <Loader2 className="h-5 w-5 animate-spin" />
              ) : (
                <FileUp className="h-5 w-5" strokeWidth={1.75} />
              )}
            </div>
            <h2 className="mt-4 font-serif text-[26px] font-normal leading-tight text-[var(--text-primary)]">
              Drop your PDF resume here
            </h2>
            <p className="mt-1.5 max-w-md text-[13px] text-[var(--text-secondary)]">
              {demoMode
                ? "Supports single or multi-page PDFs up to 5 MB in your private temporary session."
                : "Supports single or multi-page PDFs up to 10 MB. Text and skills are extracted locally before matching."}
            </p>

            <input
              ref={inputRef}
              type="file"
              accept=".pdf,application/pdf"
              onChange={handleFileChange}
              className="hidden"
            />

            <div className="mt-5 flex w-full max-w-sm flex-col gap-2.5 sm:w-auto sm:max-w-none sm:flex-row">
              <button
                type="button"
                disabled={isUploading}
                onClick={() => inputRef.current?.click()}
                className="inline-flex h-10 items-center justify-center gap-2 rounded-md bg-[var(--accent)] px-5 text-[13.5px] font-medium text-[var(--accent-ink)] transition-colors duration-150 hover:bg-[var(--accent-hover)] disabled:opacity-60"
              >
                <FileText className="h-4 w-4" strokeWidth={1.75} />
                <span>{isUploading ? "Uploading..." : "Upload PDF Resume"}</span>
              </button>
              <button
                type="button"
                onClick={() => onNavigate("new-analysis")}
                className="inline-flex h-10 items-center justify-center rounded-md border border-[var(--border-strong)] bg-[var(--bg-surface)] px-5 text-[13.5px] font-medium text-[var(--text-primary)] transition-colors duration-150 hover:bg-[var(--bg-elevated)]"
              >
                New Analysis
              </button>
            </div>

            {uploadError && (
              <p
                role="alert"
                className="mt-3 text-[12.5px] font-medium text-[var(--error)]"
              >
                {uploadError}
              </p>
            )}
          </div>
        </Card>

        <Card className="flex min-w-0 flex-col overflow-hidden lg:col-span-4">
          <div className="flex items-center justify-between border-b border-[var(--border-subtle)] px-5 py-3.5">
            <h2 className="text-[13.5px] font-semibold text-[var(--text-primary)]">
              Sample &amp; Saved Resumes
            </h2>
            <span className="text-[12px] tabular-nums text-[var(--text-muted)]">
              {totalResumes} {totalResumes === 1 ? "file" : "files"}
            </span>
          </div>

          {resumes.length === 0 ? (
            <div className="flex flex-1 flex-col items-center justify-center px-5 py-8 text-center">
              <p className="text-[13px] font-medium text-[var(--text-primary)]">
                No resumes saved yet
              </p>
              <p className="mt-1 text-[12.5px] text-[var(--text-muted)]">
                Upload a PDF resume to begin matching against job descriptions.
              </p>
            </div>
          ) : (
            <>
              <p className="border-b border-[var(--border-subtle)] px-5 py-2.5 text-[12px] text-[var(--text-muted)]">
                Select a prepared resume to start the matching workflow
                immediately.
              </p>
              <div className="flex-1 divide-y divide-[var(--border-subtle)]">
                {resumes.slice(0, 4).map((r) => (
                  <div
                    key={r.document_id}
                    className="flex items-center justify-between gap-3 px-5 py-3 transition-colors hover:bg-[var(--bg-canvas)]/60"
                  >
                    <div className="min-w-0">
                      <p className="truncate text-[13px] font-semibold text-[var(--text-primary)]">
                        {r.original_filename}
                      </p>
                      <p className="mt-0.5 text-[12px] tabular-nums text-[var(--text-muted)]">
                        {r.page_count} {r.page_count === 1 ? "page" : "pages"} ·{" "}
                        {r.total_skills} skills extracted
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => void onSelectResume(r.document_id)}
                      className="shrink-0 text-[12.5px] font-medium text-[var(--accent)] transition-opacity hover:opacity-75"
                    >
                      Use
                    </button>
                  </div>
                ))}
              </div>
              {totalResumes > 4 && (
                <div className="border-t border-[var(--border-subtle)] px-5 py-2.5 text-right">
                  <button
                    type="button"
                    onClick={() => onNavigate("resumes")}
                    className="text-[12px] font-medium text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                  >
                    View all {totalResumes} resumes →
                  </button>
                </div>
              )}
            </>
          )}
        </Card>
      </div>

      {/* Secondary Grid: Recent Analyses + Recurring Skill Gaps */}
      <div className="grid gap-6 lg:grid-cols-12 lg:items-start">
        <section className="min-w-0 lg:col-span-8">
          <div className="mb-3 flex items-baseline justify-between gap-2">
            <h2 className="font-serif text-[26px] font-normal leading-tight text-[var(--text-primary)]">
              Recent Analyses
            </h2>
            {totalHistory > 0 && (
              <button
                type="button"
                onClick={() => onNavigate("history")}
                className="text-[12px] text-[var(--text-muted)] hover:text-[var(--accent)]"
              >
                Showing {Math.min(history.length, 4)} of {totalHistory} reports
              </button>
            )}
          </div>

          <Card className="overflow-hidden">
            {history.length === 0 ? (
              <div className="px-6 py-10 text-center">
                <p className="font-serif text-[20px] text-[var(--text-primary)]">
                  No saved analyses yet
                </p>
                <p className="mx-auto mt-1 max-w-sm text-[13px] text-[var(--text-secondary)]">
                  Upload a PDF resume and compare it against a job description
                  to store your first report.
                </p>
              </div>
            ) : (
              <div className="divide-y divide-[var(--border-subtle)]">
                {history.slice(0, 4).map((entry) => (
                  <div
                    key={entry.analysis_id}
                    className="flex flex-col gap-3 px-5 py-4 transition-colors hover:bg-[var(--bg-canvas)]/50 sm:flex-row sm:items-center sm:justify-between"
                  >
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-baseline gap-x-2 gap-y-0.5">
                        <p className="text-[13.5px] font-semibold text-[var(--text-primary)]">
                          {entry.job_title}
                          {entry.company ? ` · ${entry.company}` : ""}
                        </p>
                        <span className="text-[12px] text-[var(--text-muted)]">
                          {new Date(entry.created_at).toLocaleDateString()}
                        </span>
                      </div>
                      <p className="mt-0.5 truncate text-[12px] text-[var(--text-secondary)]">
                        {entry.resume_filename} · {entry.matching_skills_count}{" "}
                        matched · {entry.missing_skills_count}{" "}
                        {entry.missing_skills_count === 1 ? "gap" : "gaps"} ·{" "}
                        {entry.scoring_method === "hybrid"
                          ? "Hybrid"
                          : "Lexical-Only"}
                      </p>
                    </div>

                    <div className="flex shrink-0 items-center justify-between gap-4 sm:justify-end">
                      <div className="text-right">
                        <p className="font-serif text-[26px] font-normal leading-none tabular-nums text-[var(--text-primary)]">
                          {Math.round(entry.combined_score)}%
                        </p>
                        <p className="mt-0.5 text-[11px] text-[var(--text-muted)]">
                          Similarity
                        </p>
                      </div>
                      <button
                        type="button"
                        onClick={() => void onOpenAnalysis(entry.analysis_id)}
                        className="inline-flex h-8 items-center rounded-md border border-[var(--border-strong)] bg-[var(--bg-surface)] px-3 text-[12px] font-medium text-[var(--text-primary)] transition-colors hover:bg-[var(--bg-elevated)]"
                      >
                        View Report
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Card>
        </section>

        <aside className="min-w-0 lg:col-span-4">
          <div className="mb-3">
            <h2 className="font-serif text-[26px] font-normal leading-tight text-[var(--text-primary)]">
              Recurring Skill Gaps
            </h2>
          </div>

          <Card className="overflow-hidden">
            <p className="border-b border-[var(--border-subtle)] px-5 py-3 text-[12px] leading-relaxed text-[var(--text-muted)]">
              Missing skills appearing most often across your recent saved
              reports.
            </p>
            {frequentMissingSkills.length === 0 ? (
              <div className="px-5 py-8 text-center">
                <p className="text-[12.5px] text-[var(--text-secondary)]">
                  Skill gap patterns appear once you run matching analyses.
                </p>
              </div>
            ) : (
              <ul className="divide-y divide-[var(--border-subtle)]">
                {frequentMissingSkills.map((item) => (
                  <li
                    key={item.skill}
                    className="flex items-center justify-between gap-3 px-5 py-3"
                  >
                    <span className="truncate text-[13px] font-medium text-[var(--text-primary)]">
                      {item.skill}
                    </span>
                    <Badge variant="rose">
                      {item.count} {item.count === 1 ? "report" : "reports"}
                    </Badge>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </aside>
      </div>
    </div>
  );
}
