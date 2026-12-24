import { lazy, Suspense, useRef, useState, type KeyboardEvent } from "react";
import {
  AlertTriangle,
  BookOpen,
  ChevronDown,
  FileText,
  Lightbulb,
  Loader2,
  Target,
  Wrench,
} from "lucide-react";
import { Badge } from "../components/Badge";
import { Card } from "../components/Card";
import {
  DocumentViewerPane,
  type HighlightMode,
} from "../components/DocumentViewerPane";
import { EmptyState } from "../components/EmptyState";
import { ScoreBreakdownStrip } from "../components/ScoreBreakdownStrip";
import { SkeletonRows } from "../components/Skeleton";
import { SkillBadgeList } from "../components/SkillBadgeList";
import type {
  AnalysisDetailResponse,
  ImprovementReportResponse,
  JobAnalyzeResponse,
  MatchAnalyzeResponse,
  PageRoute,
  ResumeUploadResponse,
  SkillExtractionResponse,
  SkillGapResponse,
} from "../types/api";

const ResumeImprovementPanel = lazy(() =>
  import("../components/ResumeImprovementPanel").then((m) => ({
    default: m.ResumeImprovementPanel,
  }))
);

interface MatchingResultsPageProps {
  matchResult: MatchAnalyzeResponse | AnalysisDetailResponse | null;
  skillGaps: SkillGapResponse | null;
  resumeUpload: ResumeUploadResponse | null;
  resumeSkills: SkillExtractionResponse | null;
  jobAnalysis?: JobAnalyzeResponse | null;
  improvementReport: ImprovementReportResponse | null;
  isLoadingGaps: boolean;
  isGeneratingImprovement: boolean;
  onGenerateImprovement: (analysisId: string) => void;
  onNavigate: (page: PageRoute) => void;
}

const PRIORITY_VARIANT = {
  "High Priority": "rose",
  "Medium Priority": "amber",
  "Low Priority": "sky",
} as const;

export function MatchingResultsPage({
  matchResult,
  skillGaps,
  resumeUpload,
  resumeSkills,
  jobAnalysis,
  improvementReport,
  isLoadingGaps,
  isGeneratingImprovement,
  onGenerateImprovement,
  onNavigate,
}: MatchingResultsPageProps) {
  const [activeTab, setActiveTab] = useState<"matching" | "improvement">(
    "matching"
  );
  const matchingTabRef = useRef<HTMLButtonElement | null>(null);
  const improvementTabRef = useRef<HTMLButtonElement | null>(null);
  const [mobilePane, setMobilePane] = useState<"critique" | "document">(
    "critique"
  );
  const [highlightMode, setHighlightMode] = useState<HighlightMode>("skills");
  const [focusedTerm, setFocusedTerm] = useState<string | null>(null);
  const [showCategories, setShowCategories] = useState(true);

  if (!matchResult) {
    return (
      <EmptyState
        icon={Target}
        title="No Matching Analysis Selected"
        description="Run a new resume-to-job matching analysis or open a saved report from History."
        actionLabel="New Analysis"
        onAction={() => onNavigate("new-analysis")}
      />
    );
  }

  const resumeLabel =
    "resume_filename" in matchResult
      ? matchResult.resume_filename
      : resumeUpload?.original_filename ?? `Document ${matchResult.document_id.slice(0, 8)}…`;

  const jobTitleLabel =
    "job_title" in matchResult
      ? matchResult.job_title
      : jobAnalysis && jobAnalysis.job_id === matchResult.job_id
      ? jobAnalysis.title
      : `Job ${matchResult.job_id.slice(0, 8)}…`;

  const companyLabel =
    "company" in matchResult
      ? matchResult.company
      : jobAnalysis && jobAnalysis.job_id === matchResult.job_id
      ? jobAnalysis.company
      : null;

  const high = skillGaps?.priority_classification["High Priority"] ?? [];
  const medium = skillGaps?.priority_classification["Medium Priority"] ?? [];
  const low = skillGaps?.priority_classification["Low Priority"] ?? [];

  const handleLocateSkill = (skill: string) => {
    setHighlightMode("skills");
    setFocusedTerm(skill);
    setMobilePane("document");
  };

  const handleLocateBullet = (originalBullet: string) => {
    setHighlightMode("bullets");
    setFocusedTerm(originalBullet);
    setMobilePane("document");
  };

  const handleTabChange = (tab: "matching" | "improvement") => {
    setActiveTab(tab);
    if (
      tab === "improvement" &&
      improvementReport &&
      improvementReport.bullet_improvements.length > 0
    ) {
      setHighlightMode("bullets");
    } else if (tab === "matching") {
      setHighlightMode("skills");
    }
  };

  const handleTabKeyDown = (e: KeyboardEvent<HTMLButtonElement>) => {
    if (e.key === "ArrowRight" || e.key === "End") {
      e.preventDefault();
      handleTabChange("improvement");
      improvementTabRef.current?.focus();
    } else if (e.key === "ArrowLeft" || e.key === "Home") {
      e.preventDefault();
      handleTabChange("matching");
      matchingTabRef.current?.focus();
    }
  };

  return (
    <div className="space-y-4">
      {/* Report Header & Tabs */}
      <div className="flex flex-col gap-3 border-b border-[var(--border-subtle)] pb-3.5 lg:flex-row lg:items-center lg:justify-between">
        <div className="min-w-0">
          <p className="eyebrow">Analysis Workspace</p>
          <h1 className="mt-1 break-words font-serif text-[22px] font-normal leading-[1.2] tracking-[-0.02em] text-[var(--text-primary)] sm:text-[26px]">
            {jobTitleLabel}
            {companyLabel ? ` (${companyLabel})` : ""}
          </h1>
          <p
            className="mt-1 truncate font-mono text-[11.5px] text-[var(--text-muted)]"
            title={resumeLabel}
          >
            {resumeLabel}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {/* Primary Critique Mode Tabs */}
          <div
            className="inline-flex rounded-md border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-0.5"
            role="tablist"
            aria-label="Analysis sections"
          >
            <button
              ref={matchingTabRef}
              type="button"
              role="tab"
              aria-selected={activeTab === "matching"}
              tabIndex={activeTab === "matching" ? 0 : -1}
              onClick={() => handleTabChange("matching")}
              onKeyDown={handleTabKeyDown}
              className={`inline-flex items-center gap-1.5 rounded px-3 py-1.5 text-[12.5px] font-medium transition-colors ${
                activeTab === "matching"
                  ? "bg-[var(--accent)] text-[var(--accent-ink)]"
                  : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
              }`}
            >
              <Target className="h-3.5 w-3.5" />
              <span>Match &amp; Skill Gaps</span>
            </button>
            <button
              ref={improvementTabRef}
              type="button"
              role="tab"
              aria-selected={activeTab === "improvement"}
              tabIndex={activeTab === "improvement" ? 0 : -1}
              onClick={() => handleTabChange("improvement")}
              onKeyDown={handleTabKeyDown}
              className={`inline-flex items-center gap-1.5 rounded px-3 py-1.5 text-[12.5px] font-medium transition-colors ${
                activeTab === "improvement"
                  ? "bg-[var(--accent)] text-[var(--accent-ink)]"
                  : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
              }`}
            >
              <Wrench className="h-3.5 w-3.5" />
              <span>Resume Improvement &amp; Roadmap</span>
            </button>
          </div>

          {/* Mobile/Tablet Pane Switcher */}
          <div className="inline-flex rounded-md border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-0.5 lg:hidden">
            <button
              type="button"
              onClick={() => setMobilePane("critique")}
              className={`rounded px-2.5 py-1.5 text-[12px] font-medium ${
                mobilePane === "critique"
                  ? "bg-[var(--bg-elevated)] text-[var(--text-primary)]"
                  : "text-[var(--text-muted)]"
              }`}
            >
              Critique
            </button>
            <button
              type="button"
              onClick={() => setMobilePane("document")}
              className={`inline-flex items-center gap-1 rounded px-2.5 py-1.5 text-[12px] font-medium ${
                mobilePane === "document"
                  ? "bg-[var(--bg-elevated)] text-[var(--text-primary)]"
                  : "text-[var(--text-muted)]"
              }`}
            >
              <FileText className="h-3 w-3" />
              <span>Resume</span>
            </button>
          </div>
        </div>
      </div>

      {/* Document-First Split View */}
      <div className="grid gap-5 lg:grid-cols-12 lg:items-start">
        {/* Left Pane: Extracted Resume Document */}
        <div
          className={`lg:col-span-5 ${
            mobilePane === "document" ? "block" : "hidden lg:block"
          }`}
        >
          <DocumentViewerPane
            filename={
              "resume_filename" in matchResult
                ? matchResult.resume_filename
                : resumeUpload?.original_filename
            }
            totalPages={resumeUpload?.total_pages}
            extractedText={resumeUpload?.extracted_text ?? ""}
            extractedSkills={resumeSkills?.skills ?? []}
            matchingSkills={matchResult.matching_skills}
            bulletImprovements={improvementReport?.bullet_improvements ?? []}
            focusedTerm={focusedTerm}
            highlightMode={highlightMode}
            onHighlightModeChange={setHighlightMode}
          />
        </div>

        {/* Right Pane: Structured Critique & Recommendations */}
        <div
          className={`space-y-4 lg:col-span-7 ${
            mobilePane === "critique" ? "block" : "hidden lg:block"
          }`}
        >
          {activeTab === "improvement" ? (
            <Suspense fallback={<SkeletonRows count={4} />}>
              <ResumeImprovementPanel
                report={improvementReport}
                isGenerating={isGeneratingImprovement}
                onGenerate={() => onGenerateImprovement(matchResult.analysis_id)}
                onLocateBullet={handleLocateBullet}
              />
            </Suspense>
          ) : (
            <>
              {matchResult.fallback_warning && (
                <div className="flex items-start gap-2.5 rounded-md border border-[var(--warning-border)] bg-[var(--warning-tint)] px-3.5 py-2.5 text-[12.5px] text-[var(--warning)]">
                  <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                  <div>
                    <p className="font-semibold">Lexical-Only Fallback Active</p>
                    <p className="mt-0.5 opacity-90">
                      {matchResult.fallback_warning}
                    </p>
                  </div>
                </div>
              )}

              <ScoreBreakdownStrip
                combinedScore={matchResult.combined_score}
                tfidfScore={matchResult.tfidf_score}
                semanticScore={matchResult.semantic_score}
                scoringMethod={matchResult.scoring_method}
                scoreExplanation={matchResult.score_explanation}
              />

              {/* Skill Comparison */}
              <div className="grid gap-3 sm:grid-cols-2">
                <SkillBadgeList
                  title="Matching Skills"
                  skills={matchResult.matching_skills}
                  emptyMessage="No direct skill matches detected."
                  variant="match"
                  onSkillClick={handleLocateSkill}
                />
                <SkillBadgeList
                  title="Missing Skills"
                  skills={matchResult.missing_skills}
                  emptyMessage="No missing job skills detected."
                  variant="missing"
                />
              </div>

              <SkillBadgeList
                title="Additional Resume Skills"
                skills={skillGaps?.additional_skills ?? []}
                emptyMessage="No additional skills outside the job description."
                variant="neutral"
                onSkillClick={handleLocateSkill}
              />

              {isLoadingGaps ? (
                <Card className="flex items-center justify-center p-8">
                  <Loader2 className="h-4 w-4 animate-spin text-[var(--accent)]" />
                  <span className="ml-2 text-[13px] text-[var(--text-secondary)]">
                    Loading skill gap report...
                  </span>
                </Card>
              ) : (
                skillGaps && (
                  <>
                    {/* Gap Priorities */}
                    <div className="grid gap-3 sm:grid-cols-3">
                      <SkillBadgeList
                        title="High Priority Gaps"
                        skills={high}
                        emptyMessage="None"
                        variant="high"
                      />
                      <SkillBadgeList
                        title="Medium Priority Gaps"
                        skills={medium}
                        emptyMessage="None"
                        variant="medium"
                      />
                      <SkillBadgeList
                        title="Low Priority Gaps"
                        skills={low}
                        emptyMessage="None"
                        variant="low"
                      />
                    </div>

                    {/* Expandable Categorized Comparison */}
                    <Card className="overflow-hidden">
                      <button
                        type="button"
                        onClick={() => setShowCategories((prev) => !prev)}
                        className="flex w-full items-center justify-between px-4 py-3 text-left transition-colors hover:bg-[var(--bg-elevated)]/60"
                      >
                        <span className="text-[13px] font-semibold text-[var(--text-primary)]">
                          Categorized Skill Comparison
                        </span>
                        <ChevronDown
                          className={`h-4 w-4 text-[var(--text-muted)] transition-transform ${
                            showCategories ? "rotate-180" : ""
                          }`}
                        />
                      </button>
                      {showCategories && (
                        <div className="grid gap-2.5 border-t border-[var(--border-subtle)] p-4 sm:grid-cols-2">
                          {Object.entries(skillGaps.categorized_skills).map(
                            ([category, buckets]) => (
                              <div
                                key={category}
                                className="rounded-md border border-[var(--border-subtle)] bg-[var(--bg-canvas)] p-3"
                              >
                                <p className="text-[12.5px] font-semibold text-[var(--text-primary)]">
                                  {category}
                                </p>
                                <p className="mt-1 text-[11.5px] text-[var(--success)]">
                                  Matching:{" "}
                                  {buckets.matching?.length
                                    ? buckets.matching.join(", ")
                                    : "None"}
                                </p>
                                <p className="mt-0.5 text-[11.5px] text-[var(--error)]">
                                  Missing:{" "}
                                  {buckets.missing?.length
                                    ? buckets.missing.join(", ")
                                    : "None"}
                                </p>
                              </div>
                            )
                          )}
                        </div>
                      )}
                    </Card>

                    {/* Personalized Recommendations */}
                    <Card className="p-4">
                      <div className="flex items-center gap-2">
                        <Lightbulb className="h-4 w-4 text-[var(--accent)]" />
                        <h3 className="text-[13.5px] font-semibold text-[var(--text-primary)]">
                          Personalized Recommendations
                        </h3>
                      </div>
                      <ul className="mt-3 space-y-2">
                        {skillGaps.recommendations.map((rec, idx) => (
                          <li
                            key={idx}
                            className="rounded-md border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-3 py-2.5 text-[12.5px] text-[var(--text-secondary)]"
                          >
                            {rec}
                          </li>
                        ))}
                      </ul>
                    </Card>

                    {/* Learning Suggestions */}
                    <Card className="p-4">
                      <div className="flex items-center gap-2">
                        <BookOpen className="h-4 w-4 text-[var(--accent)]" />
                        <h3 className="text-[13.5px] font-semibold text-[var(--text-primary)]">
                          Learning Suggestions &amp; Practical Projects
                        </h3>
                      </div>
                      {skillGaps.learning_suggestions.length === 0 ? (
                        <p className="mt-2.5 text-[12.5px] text-[var(--text-secondary)]">
                          No missing skills require learning exercises for this
                          match.
                        </p>
                      ) : (
                        <div className="mt-3 grid gap-3 sm:grid-cols-2">
                          {skillGaps.learning_suggestions.map((item) => (
                            <div
                              key={item.skill}
                              className="space-y-2 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-canvas)] p-3.5"
                            >
                              <div className="flex items-center justify-between gap-2">
                                <h4 className="text-[13px] font-semibold text-[var(--text-primary)]">
                                  {item.skill}
                                </h4>
                                <Badge variant={PRIORITY_VARIANT[item.priority]}>
                                  {item.priority}
                                </Badge>
                              </div>
                              <p className="text-[12px] text-[var(--text-secondary)]">
                                {item.why_it_matters}
                              </p>
                              <div className="rounded border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-2.5 py-2 text-[11.5px] text-[var(--text-secondary)]">
                                <strong className="text-[var(--text-primary)]">
                                  Topic:
                                </strong>{" "}
                                {item.suggested_topic}
                              </div>
                              <div className="flex items-start gap-1.5 rounded border border-[var(--accent-border)] bg-[var(--accent-tint)] px-2.5 py-2 text-[11.5px] text-[var(--text-primary)]">
                                <Wrench className="mt-0.5 h-3 w-3 shrink-0 text-[var(--accent)]" />
                                <span>
                                  <strong>Project:</strong>{" "}
                                  {item.suggested_project}
                                </span>
                              </div>
                            </div>
                          ))}
                        </div>
                      )}
                    </Card>
                  </>
                )
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
