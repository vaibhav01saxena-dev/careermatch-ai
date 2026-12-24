import { useState } from "react";
import {
  Check,
  CheckCircle2,
  Compass,
  Copy,
  Crosshair,
  Info,
  Lightbulb,
  Loader2,
  Play,
  RefreshCw,
  Wrench,
  XCircle,
} from "lucide-react";
import { Badge } from "./Badge";
import { Card } from "./Card";
import type { ImprovementReportResponse } from "../types/api";

interface ResumeImprovementPanelProps {
  report: ImprovementReportResponse | null;
  isGenerating: boolean;
  onGenerate: () => void;
  onLocateBullet?: (originalBullet: string) => void;
  mode?: "all" | "improvements" | "roadmap";
}

const PRIORITY_VARIANT = {
  "High Priority": "rose",
  "Medium Priority": "amber",
  "Low Priority": "slate",
} as const;

export function ResumeImprovementPanel({
  report,
  isGenerating,
  onGenerate,
  onLocateBullet,
  mode = "all",
}: ResumeImprovementPanelProps) {
  const [copiedIdx, setCopiedIdx] = useState<number | null>(null);
  const [copiedAll, setCopiedAll] = useState(false);

  const handleCopy = async (text: string, idx: number) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedIdx(idx);
      window.setTimeout(() => setCopiedIdx(null), 2000);
    } catch {
      // Clipboard API unavailable in restricted contexts
    }
  };

  const handleCopyAll = async () => {
    if (!report || report.bullet_improvements.length === 0) return;
    const text = report.bullet_improvements
      .map((item) => `- ${item.suggested_bullet}`)
      .join("\n");
    try {
      await navigator.clipboard.writeText(text);
      setCopiedAll(true);
      window.setTimeout(() => setCopiedAll(false), 2000);
    } catch {
      // Ignore clipboard failure
    }
  };

  if (isGenerating) {
    return (
      <Card className="flex items-center justify-center p-10">
        <Loader2 className="h-5 w-5 animate-spin text-[var(--accent)]" />
        <span className="ml-3 text-[13px] font-medium text-[var(--text-secondary)]">
          Analyzing resume quality, bullet rewrites, and learning roadmap...
        </span>
      </Card>
    );
  }

  if (!report) {
    return (
      <Card className="p-7 text-center">
        <h3 className="font-serif text-[24px] font-normal text-[var(--text-primary)]">
          {mode === "roadmap"
            ? "Personalized Learning Roadmap"
            : "Resume Improvement Engine"}
        </h3>
        <p className="mx-auto mt-1.5 max-w-md text-[13px] leading-relaxed text-[var(--text-secondary)]">
          {mode === "roadmap"
            ? "Generate your improvement report to build a prioritized learning roadmap targeting the missing skills for this role."
            : "Evaluate resume structure, action verbs, quantifiable achievements, evidence-based bullet rewrites, and a prioritized learning roadmap."}
        </p>
        <button
          type="button"
          onClick={onGenerate}
          className="mt-5 inline-flex h-9 items-center gap-2 rounded-md bg-[var(--accent)] px-4 text-[13px] font-medium text-[var(--accent-ink)] transition-colors hover:bg-[var(--accent-hover)]"
        >
          <Play className="h-3.5 w-3.5" />
          <span>Generate Improvement Report</span>
        </button>
      </Card>
    );
  }

  const showImprovements = mode === "all" || mode === "improvements";
  const showRoadmap = mode === "all" || mode === "roadmap";

  return (
    <div className="space-y-4">
      {showImprovements && (
        <>
          {/* Resume Quality Score + Dimension Breakdown */}
          <Card className="p-5">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <p className="eyebrow">Resume Quality Score</p>
                <div className="mt-1 flex items-baseline gap-2.5">
                  <span className="font-serif text-[40px] font-normal leading-none tracking-[-0.02em] tabular-nums text-[var(--text-primary)]">
                    {Number(report.overall_quality_score.toFixed(1))}%
                  </span>
                  <span className="text-[12px] text-[var(--text-muted)]">
                    Separate from job matching score
                  </span>
                </div>
              </div>

              <button
                type="button"
                onClick={onGenerate}
                className="inline-flex h-8 items-center gap-1.5 rounded-md border border-[var(--border-strong)] bg-[var(--bg-surface)] px-3 text-[12px] font-medium text-[var(--text-primary)] transition-colors hover:bg-[var(--bg-elevated)]"
              >
                <RefreshCw className="h-3 w-3" />
                <span>Re-run Analysis</span>
              </button>
            </div>

            <div className="mt-4 space-y-3">
              {report.score_breakdown.map((d) => (
                <div key={d.dimension} className="space-y-1">
                  <div className="flex items-center justify-between text-[12.5px]">
                    <span className="font-medium text-[var(--text-primary)]">
                      {d.dimension}
                    </span>
                    <span className="font-mono text-[12px] tabular-nums text-[var(--text-secondary)]">
                      {Number(d.score.toFixed(1))}/100
                    </span>
                  </div>
                  <div className="h-1.5 w-full overflow-hidden rounded-full bg-[var(--bg-elevated)]">
                    <div
                      className="h-full rounded-full bg-[var(--accent)]"
                      style={{
                        width: `${Math.min(100, Math.max(0, d.score))}%`,
                      }}
                    />
                  </div>
                  <p className="text-[11.5px] text-[var(--text-muted)]">
                    {d.reason}
                  </p>
                </div>
              ))}
            </div>

            <div className="mt-4 flex items-start gap-2 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-3 py-2.5 text-[12px] leading-relaxed text-[var(--text-secondary)]">
              <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--text-muted)]" />
              <p>{report.scoring_methodology}</p>
            </div>
          </Card>

          {/* Strengths & Weaknesses */}
          <div className="grid gap-4 sm:grid-cols-2">
            <Card className="p-4">
              <div className="flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 text-[var(--success)]" />
                <h3 className="text-[13.5px] font-semibold text-[var(--text-primary)]">
                  Detected Strengths
                </h3>
              </div>
              {report.strengths.length === 0 ? (
                <p className="mt-2.5 text-[12.5px] text-[var(--text-secondary)]">
                  No strong structural signals detected yet.
                </p>
              ) : (
                <ul className="mt-2.5 space-y-2">
                  {report.strengths.map((s, i) => (
                    <li
                      key={i}
                      className="rounded-md border border-[var(--success-border)] bg-[var(--success-tint)] px-3 py-2 text-[12.5px] leading-relaxed text-[var(--success-on-tint)]"
                    >
                      {s}
                    </li>
                  ))}
                </ul>
              )}
            </Card>

            <Card className="p-4">
              <div className="flex items-center gap-2">
                <XCircle className="h-4 w-4 text-[var(--error)]" />
                <h3 className="text-[13.5px] font-semibold text-[var(--text-primary)]">
                  Detected Weaknesses
                </h3>
              </div>
              {report.weaknesses.length === 0 ? (
                <p className="mt-2.5 text-[12.5px] text-[var(--text-secondary)]">
                  No major structural weaknesses detected.
                </p>
              ) : (
                <ul className="mt-2.5 space-y-2">
                  {report.weaknesses.map((w, i) => (
                    <li
                      key={i}
                      className="rounded-md border border-[var(--error-border)] bg-[var(--error-tint)] px-3 py-2 text-[12.5px] leading-relaxed text-[var(--error-on-tint)]"
                    >
                      {w}
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </div>

          {/* Prioritized Recommendations */}
          <Card className="p-5">
            <div className="flex items-center gap-2">
              <Lightbulb className="h-4 w-4 text-[var(--accent)]" />
              <h3 className="text-[14px] font-semibold text-[var(--text-primary)]">
                Prioritized Improvement Recommendations
              </h3>
            </div>
            <div className="mt-3 space-y-3">
              {report.recommendations.map((rec, idx) => (
                <div
                  key={idx}
                  className="rounded-md border border-[var(--border-subtle)] bg-[var(--bg-canvas)]/70 p-4"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h4 className="text-[13.5px] font-semibold text-[var(--text-primary)]">
                      {rec.problem}
                    </h4>
                    <div className="flex items-center gap-1.5">
                      <Badge variant="slate">{rec.section}</Badge>
                      <Badge variant={PRIORITY_VARIANT[rec.priority]}>
                        {rec.priority}
                      </Badge>
                    </div>
                  </div>
                  <p className="mt-2 text-[12.5px] text-[var(--text-secondary)]">
                    <span className="font-semibold text-[var(--text-primary)]">
                      Evidence:
                    </span>{" "}
                    {rec.evidence}
                  </p>
                  <p className="mt-1 text-[12.5px] text-[var(--text-secondary)]">
                    <span className="font-semibold text-[var(--text-primary)]">
                      Why it matters:
                    </span>{" "}
                    {rec.why_it_matters}
                  </p>
                  <p className="mt-1.5 text-[12.5px] font-medium text-[var(--accent)]">
                    Suggested Action: {rec.suggested_action}
                  </p>
                </div>
              ))}
            </div>
          </Card>

          {/* Editorial Bullet Point Improvements */}
          {report.bullet_improvements.length > 0 && (
            <Card className="p-5">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h3 className="text-[14px] font-semibold text-[var(--text-primary)]">
                    Bullet Point Improvements
                  </h3>
                  <p className="mt-1 text-[12px] text-[var(--text-muted)]">
                    Replace any{" "}
                    <code className="rounded bg-[var(--bg-elevated)] px-1 py-0.5 text-[11px] text-[var(--text-secondary)]">
                      [add measurable outcome...]
                    </code>{" "}
                    placeholder with your own verified metrics.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => void handleCopyAll()}
                  className="inline-flex h-8 items-center gap-1.5 rounded-md bg-[var(--accent)] px-3 text-[12px] font-medium text-[var(--accent-ink)] transition-colors hover:bg-[var(--accent-hover)]"
                >
                  {copiedAll ? (
                    <>
                      <Check className="h-3.5 w-3.5" />
                      <span>Copied All</span>
                    </>
                  ) : (
                    <>
                      <Copy className="h-3.5 w-3.5" />
                      <span>Copy All Rewrites</span>
                    </>
                  )}
                </button>
              </div>

              <div className="mt-4 space-y-3">
                {report.bullet_improvements.map((item, idx) => (
                  <div
                    key={idx}
                    className="overflow-hidden rounded-md border border-[var(--border-subtle)] bg-[var(--bg-canvas)]/60"
                  >
                    <div className="space-y-2.5 p-4">
                      <div>
                        <p className="text-[10.5px] font-semibold uppercase tracking-[0.06em] text-[var(--text-muted)]">
                          Original Bullet
                        </p>
                        <p className="mt-1 text-[13px] leading-relaxed text-[var(--text-muted)] line-through decoration-[var(--border-strong)]">
                          {item.original_bullet}
                        </p>
                      </div>
                      <div className="border-t border-[var(--border-subtle)] pt-2.5">
                        <p className="text-[10.5px] font-semibold uppercase tracking-[0.06em] text-[var(--accent)]">
                          Suggested Rewrite
                        </p>
                        <p className="mt-1 text-[13px] font-medium leading-relaxed text-[var(--text-primary)]">
                          {item.suggested_bullet}
                        </p>
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--border-subtle)] bg-[var(--bg-surface)] px-4 py-2">
                      <span className="text-[11.5px] text-[var(--text-muted)]">
                        {item.reason}
                      </span>
                      <div className="flex items-center gap-1.5">
                        {onLocateBullet && (
                          <button
                            type="button"
                            onClick={() => onLocateBullet(item.original_bullet)}
                            className="inline-flex h-7 items-center gap-1 rounded-[4px] border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-2 text-[11.5px] font-medium text-[var(--text-secondary)] hover:border-[var(--accent)] hover:text-[var(--text-primary)]"
                            title="Locate original bullet in resume"
                          >
                            <Crosshair className="h-3 w-3" />
                            <span>Locate</span>
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() =>
                            void handleCopy(item.suggested_bullet, idx)
                          }
                          className="inline-flex h-7 items-center gap-1 rounded-[4px] border border-[var(--border-strong)] bg-[var(--bg-surface)] px-2.5 text-[11.5px] font-medium text-[var(--text-primary)] hover:border-[var(--accent)] hover:text-[var(--accent)]"
                        >
                          {copiedIdx === idx ? (
                            <>
                              <Check className="h-3 w-3 text-[var(--success)]" />
                              <span>Copied</span>
                            </>
                          ) : (
                            <>
                              <Copy className="h-3 w-3" />
                              <span>Copy</span>
                            </>
                          )}
                        </button>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </Card>
          )}
        </>
      )}

      {/* Personalized Learning Roadmap */}
      {showRoadmap && (
        <Card className="p-5">
          <div className="flex flex-wrap items-baseline justify-between gap-2 border-b border-[var(--border-subtle)] pb-3">
            <div className="flex items-center gap-2">
              <Compass className="h-4 w-4 text-[var(--accent)]" />
              <h3 className="text-[14px] font-semibold text-[var(--text-primary)]">
                Personalized Learning Roadmap
              </h3>
            </div>
            {report.learning_roadmap.length > 0 && (
              <span className="text-[12px] text-[var(--text-muted)]">
                {report.learning_roadmap.length}{" "}
                {report.learning_roadmap.length === 1 ? "topic" : "topics"}{" "}
                sequenced by priority
              </span>
            )}
          </div>

          {report.learning_roadmap.length === 0 ? (
            <p className="mt-4 text-[13px] text-[var(--text-secondary)]">
              No missing skills require a learning roadmap for this comparison.
            </p>
          ) : (
            <div className="divide-y divide-[var(--border-subtle)]">
              {report.learning_roadmap.map((step) => (
                <div key={step.step_order} className="py-4 first:pt-4 last:pb-1">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-baseline gap-2.5">
                      <span className="text-[11px] font-semibold uppercase tracking-[0.06em] text-[var(--text-muted)]">
                        Step {step.step_order}
                      </span>
                      <h4 className="font-serif text-[22px] font-normal leading-tight text-[var(--text-primary)]">
                        {step.skill}
                      </h4>
                    </div>
                    <div className="flex flex-wrap items-center gap-1.5">
                      <Badge variant="slate">{step.difficulty}</Badge>
                      <Badge variant="slate">{step.estimated_duration}</Badge>
                      <Badge variant={PRIORITY_VARIANT[step.priority]}>
                        {step.priority}
                      </Badge>
                    </div>
                  </div>
                  <p className="mt-2 text-[13px] leading-relaxed text-[var(--text-secondary)]">
                    <span className="font-semibold text-[var(--text-primary)]">
                      Objective:
                    </span>{" "}
                    {step.learning_objective}
                  </p>
                  <p className="mt-1 text-[13px] leading-relaxed text-[var(--text-secondary)]">
                    <span className="font-semibold text-[var(--text-primary)]">
                      Exercise:
                    </span>{" "}
                    {step.practical_exercise}
                  </p>
                  <div className="mt-2.5 flex items-start gap-2 rounded-md border border-[var(--accent-border)] bg-[var(--accent-tint)] px-3 py-2 text-[12.5px] text-[var(--accent-on-tint)]">
                    <Wrench className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--accent)]" />
                    <span>
                      <strong className="font-semibold">Mini-Project:</strong>{" "}
                      {step.mini_project}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>
      )}
    </div>
  );
}
