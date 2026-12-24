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

type ResultsTab = "matching" | "improvement" | "roadmap";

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
  "Low Priority": "slate",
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
  const [activeTab, setActiveTab] = useState<ResultsTab>("matching");
  const tabRefs = useRef<Record<ResultsTab, HTMLButtonElement | null>>({
    matching: null,
    improvement: null,
    roadmap: null,
  });
  const [mobilePane, setMobilePane] = useState<"critique" | "document">(
    "critique"
  );
  const [highlightMode, setHighlightMode] = useState<HighlightMode>("skills");
  const [focusedTerm, setFocusedTerm] = useState<string | null>(null);
  const [showCategories, setShowCategories] = useState(false);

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
      : resumeUpload?.original_filename ??
        `Document ${matchResult.document_id.slice(0, 8)}…`;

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

  const preferredMissingCount =
    skillGaps?.priority_details.filter((d) =>
      d.reason.toLowerCase().includes("preferred/optional")
    ).length ?? 0;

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

  const handleTabChange = (tab: ResultsTab) => {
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

  const tabOrder: ResultsTab[] = ["matching", "improvement", "roadmap"];
  const handleTabKeyDown = (
    current: ResultsTab,
    e: KeyboardEvent<HTMLButtonElement>
  ) => {
    const idx = tabOrder.indexOf(current);
    let next: ResultsTab | null = null;
    if (e.key === "ArrowRight") next = tabOrder[(idx + 1) % tabOrder.length];
    else if (e.key === "ArrowLeft")
      next = tabOrder[(idx - 1 + tabOrder.length) % tabOrder.length];
    else if (e.key === "Home") next = tabOrder[0];
    else if (e.key === "End") next = tabOrder[tabOrder.length - 1];
    if (next) {
      e.preventDefault();
      handleTabChange(next);
      tabRefs.current[next]?.focus();
    }
  };

  return (
    <div className="space-y-5">
      {/* Editorial Report Header */}
      <div className="flex flex-col gap-3 border-b border-[var(--border-subtle)] pb-4 lg:flex-row lg:items-end lg:justify-between">
        <div className="min-w-0">
          <p className="eyebrow">Analysis Workspace</p>
          <h1 className="mt-1 break-words font-serif text-[28px] font-normal leading-[1.15] tracking-[-0.015em] text-[var(--text-primary)] sm:text-[34px]">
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
          <button
            type="button"
            onClick={() => onNavigate("new-analysis")}
            className="inline-flex h-8 items-center rounded-md border border-[var(--border-strong)] bg-[var(--bg-surface)] px-3 text-[12px] font-medium text-[var(--text-primary)] transition-colors hover:bg-[var(--bg-elevated)]"
          >
            Edit Inputs
          </button>

          {/* Mobile/Tablet Pane Switcher */}
          <div className="inline-flex rounded-md border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-0.5 lg:hidden">
            <button
              type="button"
              onClick={() => setMobilePane("critique")}
              className={`rounded-[4px] px-2.5 py-1 text-[12px] font-medium ${
                mobilePane === "critique"
                  ? "bg-[var(--bg-elevated)] text-[var(--text-primary)]"
                  : "text-[var(--text-muted)]"
              }`}
            >
              Report
            </button>
            <button
              type="button"
              onClick={() => setMobilePane("document")}
              className={`inline-flex items-center gap-1 rounded-[4px] px-2.5 py-1 text-[12px] font-medium ${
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
      <div className="grid gap-6 lg:grid-cols-12 lg:items-start">
        {/* Left Pane: Paper Document Evidence Preview */}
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

        {/* Right Pane: Score Hero + 3-Tab Analytical Inspector */}
        <div
          className={`space-y-5 lg:col-span-7 ${
            mobilePane === "critique" ? "block" : "hidden lg:block"
          }`}
        >
          {matchResult.fallback_warning && (
            <div className="flex items-start gap-2.5 rounded-md border border-[var(--warning-border)] bg-[var(--warning-tint)] px-4 py-3 text-[12.5px] text-[var(--warning-on-tint)]">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[var(--warning)]" />
              <div>
                <p className="font-semibold">Lexical-Only Fallback Active</p>
                <p className="mt-0.5">{matchResult.fallback_warning}</p>
              </div>
            </div>
          )}

          <ScoreBreakdownStrip
            combinedScore={matchResult.combined_score}
            tfidfScore={matchResult.tfidf_score}
            semanticScore={matchResult.semantic_score}
            scoringMethod={matchResult.scoring_method}
            scoreExplanation={matchResult.score_explanation}
            matchingCount={matchResult.matching_skills.length}
            missingCount={matchResult.missing_skills.length}
            preferredMissingCount={preferredMissingCount}
          />

          {/* Stitch Horizontal Editorial Underline Tabs */}
          <div
            className="flex items-center gap-3.5 overflow-x-auto border-b border-[var(--border-subtle)] sm:gap-5"
            role="tablist"
            aria-label="Analysis sections"
          >
            {(
              [
                { id: "matching", label: "Match Analysis" },
                { id: "improvement", label: "Resume Improvements" },
                { id: "roadmap", label: "Learning Roadmap" },
              ] as const
            ).map((tab) => {
              const selected = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  ref={(el) => {
                    tabRefs.current[tab.id] = el;
                  }}
                  type="button"
                  role="tab"
                  aria-selected={selected}
                  tabIndex={selected ? 0 : -1}
                  onClick={() => handleTabChange(tab.id)}
                  onKeyDown={(e) => handleTabKeyDown(tab.id, e)}
                  className={`relative shrink-0 pb-2.5 text-[12px] transition-colors sm:text-[13px] ${
                    selected
                      ? "font-semibold text-[var(--text-primary)]"
                      : "font-medium text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                  }`}
                >
                  {tab.label}
                  {selected && (
                    <span
                      className="absolute inset-x-0 bottom-0 h-[2px] bg-[var(--accent)]"
                      aria-hidden="true"
                    />
                  )}
                </button>
              );
            })}
          </div>

          {activeTab === "improvement" && (
            <Suspense fallback={<SkeletonRows count={4} />}>
              <ResumeImprovementPanel
                report={improvementReport}
                isGenerating={isGeneratingImprovement}
                onGenerate={() => onGenerateImprovement(matchResult.analysis_id)}
                onLocateBullet={handleLocateBullet}
                mode="improvements"
              />
            </Suspense>
          )}

          {activeTab === "roadmap" && (
            <Suspense fallback={<SkeletonRows count={4} />}>
              <ResumeImprovementPanel
                report={improvementReport}
                isGenerating={isGeneratingImprovement}
                onGenerate={() => onGenerateImprovement(matchResult.analysis_id)}
                onLocateBullet={handleLocateBullet}
                mode="roadmap"
              />
            </Suspense>
          )}

          {activeTab === "matching" && (
            <div className="space-y-4">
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

                    {/* Personalized Recommendations */}
                    <Card className="p-5">
                      <div className="flex items-center gap-2">
                        <Lightbulb className="h-4 w-4 text-[var(--accent)]" />
                        <h3 className="text-[13.5px] font-semibold text-[var(--text-primary)]">
                          Prioritized Recommendations
                        </h3>
                      </div>
                      <ol className="mt-3 list-decimal space-y-2 pl-5 text-[13px] leading-relaxed text-[var(--text-secondary)]">
                        {skillGaps.recommendations.map((rec, idx) => (
                          <li key={idx}>{rec}</li>
                        ))}
                      </ol>
                    </Card>

                    {/* Expandable Categorized Comparison */}
                    <Card className="overflow-hidden">
                      <button
                        type="button"
                        onClick={() => setShowCategories((prev) => !prev)}
                        className="flex w-full items-center justify-between px-5 py-3 text-left transition-colors hover:bg-[var(--bg-canvas)]/60"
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
                        <div className="grid gap-3 border-t border-[var(--border-subtle)] p-4 sm:grid-cols-2">
                          {Object.entries(skillGaps.categorized_skills).map(
                            ([category, buckets]) => (
                              <div
                                key={category}
                                className="rounded-md border border-[var(--border-subtle)] bg-[var(--bg-canvas)] p-3"
                              >
                                <p className="text-[12.5px] font-semibold text-[var(--text-primary)]">
                                  {category}
                                </p>
                                <p className="mt-1 text-[12px] text-[var(--success)]">
                                  Matching:{" "}
                                  {buckets.matching?.length
                                    ? buckets.matching.join(", ")
                                    : "None"}
                                </p>
                                <p className="mt-0.5 text-[12px] text-[var(--error)]">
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

                    {/* Learning Suggestions & Practical Projects */}
                    <Card className="p-5">
                      <div className="flex items-center gap-2">
                        <BookOpen className="h-4 w-4 text-[var(--accent)]" />
                        <h3 className="text-[13.5px] font-semibold text-[var(--text-primary)]">
                          Learning Suggestions &amp; Practical Projects
                        </h3>
                      </div>
                      {skillGaps.learning_suggestions.length === 0 ? (
                        <p className="mt-2.5 text-[13px] text-[var(--text-secondary)]">
                          No missing skills require learning exercises for this
                          match.
                        </p>
                      ) : (
                        <div className="mt-3 grid gap-3 sm:grid-cols-2">
                          {skillGaps.learning_suggestions.map((item) => (
                            <div
                              key={item.skill}
                              className="space-y-2 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-canvas)]/60 p-3.5"
                            >
                              <div className="flex items-center justify-between gap-2">
                                <h4 className="text-[13px] font-semibold text-[var(--text-primary)]">
                                  {item.skill}
                                </h4>
                                <Badge variant={PRIORITY_VARIANT[item.priority]}>
                                  {item.priority}
                                </Badge>
                              </div>
                              <p className="text-[12px] leading-relaxed text-[var(--text-secondary)]">
                                {item.why_it_matters}
                              </p>
                              <div className="rounded border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-2.5 py-2 text-[11.5px] text-[var(--text-secondary)]">
                                <strong className="text-[var(--text-primary)]">
                                  Topic:
                                </strong>{" "}
                                {item.suggested_topic}
                              </div>
                              <div className="flex items-start gap-1.5 rounded border border-[var(--accent-border)] bg-[var(--accent-tint)] px-2.5 py-2 text-[11.5px] text-[var(--accent-on-tint)]">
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
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
