import { useState } from "react";
import { ChevronDown, Info } from "lucide-react";
import { Card } from "./Card";

interface ScoreBreakdownStripProps {
  combinedScore: number;
  tfidfScore: number;
  semanticScore: number | null;
  scoringMethod: string;
  scoreExplanation: string;
  matchingCount?: number;
  missingCount?: number;
  preferredMissingCount?: number;
}

export function ScoreBreakdownStrip({
  combinedScore,
  tfidfScore,
  semanticScore,
  scoringMethod,
  scoreExplanation,
  matchingCount,
  missingCount,
  preferredMissingCount = 0,
}: ScoreBreakdownStripProps) {
  const [showTech, setShowTech] = useState(false);

  const alignmentLabel =
    combinedScore >= 75
      ? "Strong alignment"
      : combinedScore >= 50
      ? "Moderate alignment"
      : "Partial alignment";

  const requiredMissing =
    typeof missingCount === "number"
      ? Math.max(0, missingCount - preferredMissingCount)
      : null;

  return (
    <Card className="p-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <p className="eyebrow">Document Similarity</p>
          <div className="mt-1 flex items-baseline gap-2.5">
            <span className="font-serif text-[44px] font-normal leading-none tracking-[-0.02em] tabular-nums text-[var(--text-primary)]">
              {Math.round(combinedScore)}%
            </span>
            <span className="text-[13px] font-medium text-[var(--text-secondary)]">
              {alignmentLabel}
            </span>
          </div>
          <p className="mt-1 text-[12px] text-[var(--text-muted)]">
            Similarity score — not a hiring probability
          </p>
        </div>

        <div className="flex flex-col items-start gap-2 sm:items-end">
          <span
            className={`inline-flex items-center rounded-[4px] border px-2.5 py-1 text-[11.5px] font-medium ${
              scoringMethod === "lexical_only"
                ? "border-[var(--warning-border)] bg-[var(--warning-tint)] text-[var(--warning-on-tint)]"
                : "border-[var(--accent-border)] bg-[var(--accent-tint)] text-[var(--accent-on-tint)]"
            }`}
          >
            {scoringMethod === "lexical_only"
              ? "Lexical-Only (TF-IDF Fallback)"
              : "Hybrid (TF-IDF + Semantic AI)"}
          </span>
          {typeof matchingCount === "number" &&
            typeof missingCount === "number" && (
              <p className="text-[12px] text-[var(--text-secondary)] tabular-nums">
                {matchingCount} matched · {requiredMissing} core{" "}
                {requiredMissing === 1 ? "gap" : "gaps"}
                {preferredMissingCount > 0
                  ? ` · ${preferredMissingCount} optional`
                  : ""}
              </p>
            )}
        </div>
      </div>

      {/* Main Horizontal Forest-Green Bar */}
      <div className="mt-4 h-2 w-full overflow-hidden rounded-full bg-[var(--bg-elevated)]">
        <div
          className="h-full rounded-full bg-[var(--accent)] transition-all"
          style={{ width: `${Math.min(100, Math.max(0, combinedScore))}%` }}
        />
      </div>

      {/* Expandable Technical Scoring Details */}
      <div className="mt-4 border-t border-[var(--border-subtle)] pt-3">
        <button
          type="button"
          onClick={() => setShowTech((prev) => !prev)}
          aria-expanded={showTech}
          className="flex w-full items-center justify-between text-left text-[12.5px] font-medium text-[var(--text-secondary)] transition-colors hover:text-[var(--text-primary)]"
        >
          <span>
            Technical Scoring Details (TF-IDF &amp; Semantic Similarity)
          </span>
          <ChevronDown
            className={`h-4 w-4 text-[var(--text-muted)] transition-transform ${
              showTech ? "rotate-180" : ""
            }`}
          />
        </button>

        {showTech && (
          <div className="mt-3 space-y-3">
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="rounded-md border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-3.5 py-2.5">
                <div className="flex items-center justify-between text-[12px]">
                  <span className="text-[var(--text-secondary)]">
                    TF-IDF Lexical Score
                  </span>
                  <span className="font-mono font-semibold tabular-nums text-[var(--text-primary)]">
                    {Number(tfidfScore.toFixed(1))}%
                  </span>
                </div>
                <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-[var(--bg-elevated)]">
                  <div
                    className="h-full rounded-full bg-[var(--text-secondary)]"
                    style={{
                      width: `${Math.min(100, Math.max(0, tfidfScore))}%`,
                    }}
                  />
                </div>
              </div>

              <div className="rounded-md border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-3.5 py-2.5">
                <div className="flex items-center justify-between text-[12px]">
                  <span className="text-[var(--text-secondary)]">
                    ONNX Semantic Score
                  </span>
                  <span className="font-mono font-semibold tabular-nums text-[var(--text-primary)]">
                    {semanticScore !== null
                      ? `${Number(semanticScore.toFixed(1))}%`
                      : "Unavailable"}
                  </span>
                </div>
                <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-[var(--bg-elevated)]">
                  <div
                    className="h-full rounded-full bg-[var(--accent)]"
                    style={{
                      width: `${
                        semanticScore !== null
                          ? Math.min(100, Math.max(0, semanticScore))
                          : 0
                      }%`,
                    }}
                  />
                </div>
              </div>
            </div>

            <div className="flex items-start gap-2 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-3 py-2.5 text-[12px] leading-relaxed text-[var(--text-secondary)]">
              <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--text-muted)]" />
              <p>{scoreExplanation}</p>
            </div>
          </div>
        )}
      </div>
    </Card>
  );
}
