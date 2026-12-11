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
}

const PRIORITY_VARIANT = {
  "High Priority": "rose",
  "Medium Priority": "amber",
  "Low Priority": "sky",
} as const;

export function ResumeImprovementPanel({
  report,
  isGenerating,
  onGenerate,
  onLocateBullet,
}: ResumeImprovementPanelProps) {
  const [copiedIdx, setCopiedIdx] = useState<number | null>(null);

  const handleCopy = async (text: string, idx: number) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedIdx(idx);
      window.setTimeout(() => setCopiedIdx(null), 2000);
    } catch {
      // Clipboard API unavailable in restricted contexts
    }
  };

  if (isGenerating) {
    return (
      <Card className="flex items-center justify-center p-10">
        <Loader2 className="h-5 w-5 animate-spin text-[var(--accent)]" />
        <span className="ml-3 text-[13px] font-medium text-[var(--text-secondary)]">
          Analyzing resume quality, bullets, and learning roadmap...
        </span>
      </Card>
    );
  }

  if (!report) {
    return (
      <Card className="p-6 text-center">
        <h3 className="text-[15px] font-semibold text-[var(--text-primary)]">
          Resume Improvement Engine
        </h3>
        <p className="mx-auto mt-1.5 max-w-md text-[13px] text-[var(--text-secondary)]">
          Evaluate resume structure, action verbs, quantifiable achievements,
          bullet rewrites, and a prioritized learning roadmap for this target
          role.
        </p>
        <button
          type="button"
          onClick={onGenerate}
          className="mt-4 inline-flex h-9 items-center gap-2 rounded-md bg-[var(--accent)] px-4 text-[13px] font-semibold text-[var(--accent-ink)] transition-colors hover:bg-[var(--accent-hover)]"
        >
          <Play className="h-3.5 w-3.5" />
          <span>Generate Improvement Report</span>
        </button>
      </Card>
    );
  }

  return (
    <div className="space-y-4">
      {/* Quality Score + Dimension Breakdown */}
      <Card className="p-4">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <div>
            <p className="font-mono text-[11px] font-medium uppercase tracking-wider text-[var(--text-muted)]">
              Resume Quality Score
            </p>
            <div className="mt-1 flex items-baseline gap-2.5">
              <span className="font-mono text-[28px] font-semibold leading-none tracking-tight tabular-nums text-[var(--text-primary)]">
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
            className="inline-flex h-7 items-center gap-1.5 rounded border border-[var(--border-strong)] bg-[var(--bg-elevated)] px-2.5 text-[12px] font-medium text-[var(--text-primary)] transition-colors hover:border-[var(--accent)] hover:text-[var(--accent)]"
          >
            <RefreshCw className="h-3 w-3" />
            <span>Re-run Analysis</span>
          </button>
        </div>

        <div className="mt-4 space-y-2.5">
          {report.score_breakdown.map((d) => (
            <div key={d.dimension} className="space-y-1">
              <div className="flex items-center justify-between text-[12px]">
                <span className="font-medium text-[var(--text-primary)]">
                  {d.dimension}
                </span>
                <span className="font-mono tabular-nums text-[var(--text-secondary)]">
                  {Number(d.score.toFixed(1))}/100
                </span>
              </div>
              <div className="h-1.5 w-full overflow-hidden rounded-full bg-[var(--bg-elevated)]">
                <div
                  className="h-full rounded-full bg-[var(--accent)]"
                  style={{ width: `${Math.min(100, Math.max(0, d.score))}%` }}
                />
              </div>
            </div>
          ))}
        </div>

        <div className="mt-3 flex items-start gap-2 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-3 py-2 text-[12px] text-[var(--text-secondary)]">
          <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--text-muted)]" />
          <p>{report.scoring_methodology}</p>
        </div>
      </Card>

      {/* Strengths & Weaknesses */}
      <div className="grid gap-4 sm:grid-cols-2">
        <Card className="p-4">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 text-[var(--success)]" />
            <h3 className="text-[13px] font-semibold text-[var(--text-primary)]">
              Detected Strengths
            </h3>
          </div>
          {report.strengths.length === 0 ? (
            <p className="mt-2.5 text-[12.5px] text-[var(--text-secondary)]">
              No strong structural signals detected yet.
            </p>
          ) : (
            <ul className="mt-2.5 space-y-1.5">
              {report.strengths.map((s, i) => (
                <li
                  key={i}
                  className="rounded border border-[var(--success-border)] bg-[var(--success-tint)] px-3 py-2 text-[12.5px] text-[var(--text-primary)]"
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
            <h3 className="text-[13px] font-semibold text-[var(--text-primary)]">
              Detected Weaknesses
            </h3>
          </div>
          {report.weaknesses.length === 0 ? (
            <p className="mt-2.5 text-[12.5px] text-[var(--text-secondary)]">
              No major structural weaknesses detected.
            </p>
          ) : (
            <ul className="mt-2.5 space-y-1.5">
              {report.weaknesses.map((w, i) => (
                <li
                  key={i}
                  className="rounded border border-[var(--error-border)] bg-[var(--error-tint)] px-3 py-2 text-[12.5px] text-[var(--text-primary)]"
                >
                  {w}
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      {/* Prioritized Recommendations */}
      <Card className="p-4">
        <div className="flex items-center gap-2">
          <Lightbulb className="h-4 w-4 text-[var(--accent)]" />
          <h3 className="text-[13.5px] font-semibold text-[var(--text-primary)]">
            Prioritized Improvement Recommendations
          </h3>
        </div>
        <div className="mt-3 space-y-2.5">
          {report.recommendations.map((rec, idx) => (
            <div
              key={idx}
              className="rounded-md border border-[var(--border-subtle)] bg-[var(--bg-canvas)] p-3.5"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h4 className="text-[13px] font-semibold text-[var(--text-primary)]">
                  {rec.problem}
                </h4>
                <div className="flex items-center gap-1.5">
                  <Badge variant="slate">{rec.section}</Badge>
                  <Badge variant={PRIORITY_VARIANT[rec.priority]}>
                    {rec.priority}
                  </Badge>
                </div>
              </div>
              <p className="mt-1.5 text-[12px] text-[var(--text-secondary)]">
                <span className="font-semibold text-[var(--text-primary)]">
                  Evidence:
                </span>{" "}
                {rec.evidence}
              </p>
              <p className="mt-1 text-[12px] text-[var(--text-secondary)]">
                <span className="font-semibold text-[var(--text-primary)]">
                  Why it matters:
                </span>{" "}
                {rec.why_it_matters}
              </p>
              <p className="mt-1.5 text-[12px] font-medium text-[var(--accent)]">
                Suggested Action: {rec.suggested_action}
              </p>
            </div>
          ))}
        </div>
      </Card>

      {/* Original vs Suggested Bullet Improvements (Diff Layout) */}
      {report.bullet_improvements.length > 0 && (
        <Card className="p-4">
          <h3 className="text-[13.5px] font-semibold text-[var(--text-primary)]">
            Bullet Point Improvements
          </h3>
          <p className="mt-1 text-[12px] text-[var(--text-muted)]">
            Placeholders like{" "}
            <code className="rounded border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-1 py-0.5 text-[11px] text-[var(--text-secondary)]">
              [add measurable outcome...]
            </code>{" "}
            must be replaced with your own verified metrics.
          </p>
          <div className="mt-3 space-y-3">
            {report.bullet_improvements.map((item, idx) => (
              <div
                key={idx}
                className="overflow-hidden rounded-md border border-[var(--border-subtle)] bg-[var(--bg-canvas)]"
              >
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-subtle)] bg-[var(--bg-surface)] px-3 py-2">
                  <span className="text-[11.5px] text-[var(--text-secondary)]">
                    {item.reason}
                  </span>
                  <div className="flex items-center gap-1.5">
                    {onLocateBullet && (
                      <button
                        type="button"
                        onClick={() => onLocateBullet(item.original_bullet)}
                        className="inline-flex items-center gap-1 rounded border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2 py-0.5 text-[11px] font-medium text-[var(--text-secondary)] hover:border-[var(--accent)] hover:text-[var(--accent)]"
                        title="Locate original bullet in resume"
                      >
                        <Crosshair className="h-3 w-3" />
                        <span>Locate</span>
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => void handleCopy(item.suggested_bullet, idx)}
                      className="inline-flex items-center gap-1 rounded border border-[var(--accent-border)] bg-[var(--accent-tint)] px-2 py-0.5 text-[11px] font-medium text-[var(--accent)] hover:opacity-90"
                    >
                      {copiedIdx === idx ? (
                        <>
                          <Check className="h-3 w-3" />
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

                {/* Original (-) */}
                <div className="flex gap-2.5 border-b border-[var(--border-subtle)] bg-[var(--error-tint)] px-3 py-2.5">
                  <span className="font-mono text-[12px] font-bold text-[var(--error)]">
                    -
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[var(--error)]">
                      Original
                    </p>
                    <p className="mt-0.5 text-[12.5px] leading-relaxed text-[var(--text-secondary)]">
                      {item.original_bullet}
                    </p>
                  </div>
                </div>

                {/* Suggested (+) */}
                <div className="flex gap-2.5 bg-[var(--success-tint)] px-3 py-2.5">
                  <span className="font-mono text-[12px] font-bold text-[var(--success)]">
                    +
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[var(--success)]">
                      Suggested Rewrite
                    </p>
                    <p className="mt-0.5 text-[12.5px] font-medium leading-relaxed text-[var(--text-primary)]">
                      {item.suggested_bullet}
                    </p>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}

      {/* Personalized Learning Roadmap */}
      {report.learning_roadmap.length > 0 && (
        <Card className="p-4">
          <div className="flex items-center gap-2">
            <Compass className="h-4 w-4 text-[var(--accent)]" />
            <h3 className="text-[13.5px] font-semibold text-[var(--text-primary)]">
              Personalized Learning Roadmap
            </h3>
          </div>
          <div className="mt-3 space-y-2.5">
            {report.learning_roadmap.map((step) => (
              <div
                key={step.step_order}
                className="rounded-md border border-[var(--border-subtle)] bg-[var(--bg-canvas)] p-3.5"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="flex h-5 w-5 items-center justify-center rounded bg-[var(--accent)] font-mono text-[11px] font-semibold text-[var(--accent-ink)]">
                      {step.step_order}
                    </span>
                    <h4 className="text-[13.5px] font-semibold text-[var(--text-primary)]">
                      {step.skill}
                    </h4>
                  </div>
                  <div className="flex flex-wrap items-center gap-1.5">
                    <Badge variant="slate">{step.difficulty}</Badge>
                    <Badge variant="indigo">{step.estimated_duration}</Badge>
                    <Badge variant={PRIORITY_VARIANT[step.priority]}>
                      {step.priority}
                    </Badge>
                  </div>
                </div>
                <p className="mt-2 text-[12px] text-[var(--text-secondary)]">
                  <span className="font-semibold text-[var(--text-primary)]">
                    Objective:
                  </span>{" "}
                  {step.learning_objective}
                </p>
                <p className="mt-1 text-[12px] text-[var(--text-secondary)]">
                  <span className="font-semibold text-[var(--text-primary)]">
                    Exercise:
                  </span>{" "}
                  {step.practical_exercise}
                </p>
                <div className="mt-2 flex items-start gap-2 rounded border border-[var(--accent-border)] bg-[var(--accent-tint)] px-2.5 py-2 text-[12px] text-[var(--text-primary)]">
                  <Wrench className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--accent)]" />
                  <span>
                    <strong className="font-semibold">Mini-Project:</strong>{" "}
                    {step.mini_project}
                  </span>
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
}
