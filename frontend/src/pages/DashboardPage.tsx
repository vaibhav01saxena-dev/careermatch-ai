import {
  ArrowRight,
  FileText,
  FolderOpen,
  History,
  Plus,
} from "lucide-react";
import { Card } from "../components/Card";
import { EmptyState } from "../components/EmptyState";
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
  onNavigate: (page: PageRoute) => void;
  onSelectResume: (documentId: string) => Promise<void>;
  onOpenAnalysis: (analysisId: string) => Promise<void>;
}

export function DashboardPage({
  totalResumes,
  totalHistory,
  resumes,
  history,
  frequentMissingSkills,
  onNavigate,
  onSelectResume,
  onOpenAnalysis,
}: DashboardPageProps) {
  const avgScore =
    history.length > 0
      ? (
          history.reduce((sum, item) => sum + item.combined_score, 0) /
          history.length
        ).toFixed(1)
      : null;

  const maxGapCount =
    frequentMissingSkills.length > 0
      ? Math.max(...frequentMissingSkills.map((s) => s.count))
      : 1;

  return (
    <div className="space-y-6">
      {/* Workspace Header */}
      <div className="flex flex-col gap-4 border-b border-[var(--border-subtle)] pb-5 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="eyebrow">Workspace</p>
          <h1 className="mt-1 font-serif text-[28px] font-normal leading-[1.15] tracking-[-0.02em] text-[var(--text-primary)]">
            Resume &amp; Job Matching Overview
          </h1>
          <p className="mt-1 max-w-2xl text-[13px] text-[var(--text-secondary)]">
            Compare candidate PDFs against target job descriptions with TF-IDF
            lexical scoring, ONNX semantic embeddings, and evidence-backed
            critiques.
          </p>
          {(totalResumes > 0 || totalHistory > 0) && (
            <div className="mt-2.5 flex flex-wrap items-center gap-x-4 gap-y-1 font-mono text-[12px] tabular-nums text-[var(--text-muted)]">
              <span>{totalResumes} saved resumes</span>
              <span>·</span>
              <span>{totalHistory} analysis reports</span>
              {avgScore !== null && (
                <>
                  <span>·</span>
                  <span>{avgScore}% avg match</span>
                </>
              )}
            </div>
          )}
        </div>

        <div className="flex shrink-0 items-center gap-2.5">
          <button
            type="button"
            onClick={() => onNavigate("resumes")}
            className="inline-flex h-9 items-center gap-1.5 rounded-md border border-[var(--border-strong)] bg-[var(--bg-surface)] px-3.5 text-[13px] font-medium text-[var(--text-primary)] transition-colors hover:bg-[var(--bg-elevated)]"
          >
            <FolderOpen className="h-3.5 w-3.5 text-[var(--text-secondary)]" />
            <span>Resumes</span>
          </button>
          <button
            type="button"
            onClick={() => onNavigate("new-analysis")}
            className="inline-flex h-9 items-center gap-1.5 rounded-md bg-[var(--accent)] px-3.5 text-[13px] font-semibold text-[var(--accent-ink)] transition-colors hover:bg-[var(--accent-hover)]"
          >
            <Plus className="h-4 w-4" />
            <span>New Analysis</span>
          </button>
        </div>
      </div>

      {/* Main Workspace Grid */}
      <div className="grid gap-5 lg:grid-cols-12">
        {/* Left: Recent Analysis Reports */}
        <section className="lg:col-span-7">
          <Card className="overflow-hidden">
            <div className="flex items-center justify-between border-b border-[var(--border-subtle)] px-4 py-3">
              <div className="flex items-center gap-2">
                <History className="h-4 w-4 text-[var(--text-secondary)]" />
                <h2 className="text-[13px] font-semibold text-[var(--text-primary)]">
                  Recent Analysis Reports
                </h2>
              </div>
              {history.length > 0 && (
                <button
                  type="button"
                  onClick={() => onNavigate("history")}
                  className="inline-flex items-center gap-1 text-[12px] font-medium text-[var(--accent)] hover:underline"
                >
                  <span>View all</span>
                  <ArrowRight className="h-3 w-3" />
                </button>
              )}
            </div>

            {history.length === 0 ? (
              <div className="p-4">
                <EmptyState
                  icon={History}
                  title="No saved analyses yet"
                  description="Upload a PDF resume and compare it against a job description to store your first report."
                  actionLabel="Start New Analysis"
                  onAction={() => onNavigate("new-analysis")}
                />
              </div>
            ) : (
              <div className="divide-y divide-[var(--border-subtle)]">
                {history.slice(0, 6).map((entry) => (
                  <div
                    key={entry.analysis_id}
                    className="flex flex-col gap-2.5 px-4 py-3 transition-colors hover:bg-[var(--bg-elevated)]/60 sm:flex-row sm:items-center sm:justify-between"
                  >
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2">
                        <p className="truncate text-[13.5px] font-medium text-[var(--text-primary)]">
                          {entry.job_title}
                        </p>
                        {entry.company && (
                          <span className="truncate text-[12px] text-[var(--text-muted)]">
                            · {entry.company}
                          </span>
                        )}
                      </div>
                      <p className="mt-0.5 truncate font-mono text-[11.5px] text-[var(--text-secondary)]">
                        {entry.resume_filename} ·{" "}
                        {entry.scoring_method === "hybrid"
                          ? "Hybrid"
                          : "Lexical"}{" "}
                        · {new Date(entry.created_at).toLocaleDateString()}
                      </p>
                    </div>

                    <div className="flex shrink-0 items-center gap-4">
                      <div className="flex items-center gap-2">
                        <div className="hidden h-1.5 w-16 overflow-hidden rounded-full bg-[var(--bg-elevated)] sm:block">
                          <div
                            className="h-full rounded-full bg-[var(--accent)]"
                            style={{
                              width: `${Math.min(100, Math.max(0, entry.combined_score))}%`,
                            }}
                          />
                        </div>
                        <span className="w-12 text-right font-mono text-[12.5px] font-semibold tabular-nums text-[var(--text-primary)]">
                          {entry.combined_score.toFixed(1)}%
                        </span>
                      </div>
                      <button
                        type="button"
                        onClick={() => void onOpenAnalysis(entry.analysis_id)}
                        className="rounded border border-[var(--border-strong)] bg-[var(--bg-elevated)] px-2.5 py-1 text-[12px] font-medium text-[var(--text-primary)] transition-colors hover:border-[var(--accent)] hover:text-[var(--accent)]"
                      >
                        Open Report
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Card>
        </section>

        {/* Right: Resume Selection + Skill Gap Insights */}
        <aside className="space-y-5 lg:col-span-5">
          {/* Quick Resume Selection */}
          <Card className="overflow-hidden">
            <div className="flex items-center justify-between border-b border-[var(--border-subtle)] px-4 py-3">
              <div className="flex items-center gap-2">
                <FileText className="h-4 w-4 text-[var(--text-secondary)]" />
                <h2 className="text-[13px] font-semibold text-[var(--text-primary)]">
                  Saved Resumes
                </h2>
              </div>
              {resumes.length > 0 && (
                <button
                  type="button"
                  onClick={() => onNavigate("resumes")}
                  className="text-[12px] font-medium text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                >
                  Manage
                </button>
              )}
            </div>

            {resumes.length === 0 ? (
              <div className="px-4 py-6 text-center">
                <p className="text-[13px] font-medium text-[var(--text-primary)]">
                  No resumes uploaded
                </p>
                <p className="mt-1 text-[12px] text-[var(--text-secondary)]">
                  Upload a PDF in New Analysis to save it to your library.
                </p>
              </div>
            ) : (
              <div className="divide-y divide-[var(--border-subtle)]">
                {resumes.slice(0, 5).map((r) => (
                  <div
                    key={r.document_id}
                    className="flex items-center justify-between gap-3 px-4 py-2.5 transition-colors hover:bg-[var(--bg-elevated)]/60"
                  >
                    <div className="min-w-0">
                      <p className="truncate text-[13px] font-medium text-[var(--text-primary)]">
                        {r.original_filename}
                      </p>
                      <p className="font-mono text-[11.5px] tabular-nums text-[var(--text-muted)]">
                        {r.page_count}p · {r.total_skills} skills
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => void onSelectResume(r.document_id)}
                      className="inline-flex shrink-0 items-center gap-1 rounded border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 py-1 text-[12px] font-medium text-[var(--text-secondary)] transition-colors hover:border-[var(--accent)] hover:text-[var(--accent)]"
                    >
                      <span>Analyze</span>
                      <ArrowRight className="h-3 w-3" />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </Card>

          {/* Skill Gap Insights (only populated from persisted analyses) */}
          <Card className="overflow-hidden">
            <div className="border-b border-[var(--border-subtle)] px-4 py-3">
              <h2 className="text-[13px] font-semibold text-[var(--text-primary)]">
                Recurring Skill Gaps
              </h2>
              <p className="mt-0.5 text-[11.5px] text-[var(--text-muted)]">
                Missing skills across your recent saved reports
              </p>
            </div>

            {frequentMissingSkills.length === 0 ? (
              <div className="px-4 py-6 text-center">
                <p className="text-[12.5px] text-[var(--text-secondary)]">
                  Skill gap patterns appear once you run matching analyses.
                </p>
              </div>
            ) : (
              <ul className="divide-y divide-[var(--border-subtle)]">
                {frequentMissingSkills.map((item) => {
                  const pct = Math.round((item.count / maxGapCount) * 100);
                  return (
                    <li
                      key={item.skill}
                      className="flex items-center justify-between gap-3 px-4 py-2.5"
                    >
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center justify-between text-[12.5px]">
                          <span className="truncate font-medium text-[var(--text-primary)]">
                            {item.skill}
                          </span>
                          <span className="font-mono text-[11.5px] tabular-nums text-[var(--text-secondary)]">
                            {item.count} {item.count === 1 ? "job" : "jobs"}
                          </span>
                        </div>
                        <div className="mt-1.5 h-1 w-full overflow-hidden rounded-full bg-[var(--bg-elevated)]">
                          <div
                            className="h-full rounded-full bg-[var(--error)]/75"
                            style={{ width: `${pct}%` }}
                          />
                        </div>
                      </div>
                    </li>
                  );
                })}
              </ul>
            )}
          </Card>
        </aside>
      </div>
    </div>
  );
}
