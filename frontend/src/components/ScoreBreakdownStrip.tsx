import { Info } from "lucide-react";
import { Card } from "./Card";

interface ScoreBreakdownStripProps {
  combinedScore: number;
  tfidfScore: number;
  semanticScore: number | null;
  scoringMethod: string;
  scoreExplanation: string;
}

export function ScoreBreakdownStrip({
  combinedScore,
  tfidfScore,
  semanticScore,
  scoringMethod,
  scoreExplanation,
}: ScoreBreakdownStripProps) {
  return (
    <Card className="p-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <div>
          <p className="font-mono text-[11px] font-medium uppercase tracking-wider text-[var(--text-muted)]">
            Combined Match Score
          </p>
          <div className="mt-1 flex items-baseline gap-2.5">
            <span className="font-mono text-[28px] font-semibold leading-none tracking-tight tabular-nums text-[var(--text-primary)]">
              {Number(combinedScore.toFixed(1))}%
            </span>
            <span className="text-[12px] text-[var(--text-muted)]">
              Similarity score (not hiring probability)
            </span>
          </div>
        </div>

        <span
          className={`inline-flex items-center rounded border px-2 py-0.5 text-[11.5px] font-medium ${
            scoringMethod === "lexical_only"
              ? "border-[var(--warning-border)] bg-[var(--warning-tint)] text-[var(--warning)]"
              : "border-[var(--accent-border)] bg-[var(--accent-tint)] text-[var(--accent)]"
          }`}
        >
          {scoringMethod === "lexical_only"
            ? "Lexical-Only (TF-IDF Fallback)"
            : "Hybrid (TF-IDF + Semantic AI)"}
        </span>
      </div>

      {/* Main Horizontal Score Bar */}
      <div className="mt-3 h-2 w-full overflow-hidden rounded-full bg-[var(--bg-elevated)]">
        <div
          className="h-full rounded-full bg-[var(--accent)] transition-all"
          style={{ width: `${Math.min(100, Math.max(0, combinedScore))}%` }}
        />
      </div>

      {/* Component Breakdown */}
      <div className="mt-4 grid gap-3 sm:grid-cols-2">
        <div className="rounded-md border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-3 py-2.5">
          <div className="flex items-center justify-between text-[12px]">
            <span className="text-[var(--text-secondary)]">TF-IDF Similarity</span>
            <span className="font-mono font-semibold tabular-nums text-[var(--text-primary)]">
              {Number(tfidfScore.toFixed(1))}%
            </span>
          </div>
          <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-[var(--bg-elevated)]">
            <div
              className="h-full rounded-full bg-[var(--text-secondary)]"
              style={{ width: `${Math.min(100, Math.max(0, tfidfScore))}%` }}
            />
          </div>
        </div>

        <div className="rounded-md border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-3 py-2.5">
          <div className="flex items-center justify-between text-[12px]">
            <span className="text-[var(--text-secondary)]">
              Semantic Similarity
            </span>
            <span className="font-mono font-semibold tabular-nums text-[var(--text-primary)]">
              {semanticScore !== null ? `${Number(semanticScore.toFixed(1))}%` : "Unavailable"}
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

      {/* Explanation */}
      <div className="mt-3 flex items-start gap-2 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-3 py-2 text-[12px] text-[var(--text-secondary)]">
        <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--text-muted)]" />
        <p>{scoreExplanation}</p>
      </div>
    </Card>
  );
}
