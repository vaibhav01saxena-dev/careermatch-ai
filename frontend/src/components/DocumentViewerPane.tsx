import { useEffect, useMemo, useRef, useState } from "react";
import { FileText } from "lucide-react";
import type { BulletImprovement, ExtractedSkill } from "../types/api";

export type HighlightMode = "skills" | "bullets" | "off";

interface DocumentViewerPaneProps {
  filename?: string;
  totalPages?: number;
  extractedText: string;
  extractedSkills: ExtractedSkill[];
  matchingSkills: string[];
  bulletImprovements?: BulletImprovement[];
  focusedTerm: string | null;
  highlightMode: HighlightMode;
  onHighlightModeChange: (mode: HighlightMode) => void;
}

interface TextSegment {
  text: string;
  kind: "plain" | "skill" | "bullet" | "focused";
  label?: string;
}

function escapeRegex(value: string): string {
  return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function buildHighlightedSegments(
  text: string,
  terms: { value: string; kind: "skill" | "bullet"; label: string }[],
  focusedTerm: string | null
): TextSegment[] {
  if (!text) return [];
  const validTerms = terms
    .filter((t) => t.value.trim().length >= 2)
    .sort((a, b) => b.value.length - a.value.length);

  if (validTerms.length === 0 && !focusedTerm) {
    return [{ text, kind: "plain" }];
  }

  const matches: {
    start: number;
    end: number;
    kind: "skill" | "bullet" | "focused";
    label: string;
  }[] = [];

  if (focusedTerm && focusedTerm.trim().length >= 2) {
    const fRegex = new RegExp(escapeRegex(focusedTerm.trim()), "gi");
    let m: RegExpExecArray | null;
    while ((m = fRegex.exec(text)) !== null) {
      matches.push({
        start: m.index,
        end: m.index + m[0].length,
        kind: "focused",
        label: focusedTerm,
      });
      if (m[0].length === 0) break;
    }
  }

  for (const term of validTerms) {
    const isShortWord =
      /^[a-z0-9.+#-]+$/i.test(term.value) && term.value.length <= 16;
    const pattern = isShortWord
      ? `(?<![a-zA-Z0-9_])${escapeRegex(term.value)}(?![a-zA-Z0-9_])`
      : escapeRegex(term.value);
    const regex = new RegExp(pattern, "gi");
    let m: RegExpExecArray | null;
    while ((m = regex.exec(text)) !== null) {
      matches.push({
        start: m.index,
        end: m.index + m[0].length,
        kind: term.kind,
        label: term.label,
      });
      if (m[0].length === 0) break;
    }
  }

  matches.sort((a, b) => {
    if (a.start !== b.start) return a.start - b.start;
    if (a.kind === "focused" && b.kind !== "focused") return -1;
    if (b.kind === "focused" && a.kind !== "focused") return 1;
    return b.end - b.start - (a.end - a.start);
  });

  const nonOverlapping: typeof matches = [];
  let cursor = 0;
  for (const m of matches) {
    if (m.start >= cursor) {
      nonOverlapping.push(m);
      cursor = m.end;
    }
  }

  const segments: TextSegment[] = [];
  let pos = 0;
  for (const m of nonOverlapping) {
    if (m.start > pos) {
      segments.push({ text: text.slice(pos, m.start), kind: "plain" });
    }
    segments.push({
      text: text.slice(m.start, m.end),
      kind: m.kind,
      label: m.label,
    });
    pos = m.end;
  }
  if (pos < text.length) {
    segments.push({ text: text.slice(pos), kind: "plain" });
  }
  return segments;
}

export function DocumentViewerPane({
  filename,
  totalPages,
  extractedText,
  extractedSkills,
  matchingSkills,
  bulletImprovements = [],
  focusedTerm,
  highlightMode,
  onHighlightModeChange,
}: DocumentViewerPaneProps) {
  const focusRef = useRef<HTMLElement | null>(null);
  const [fontStyle, setFontStyle] = useState<"sans" | "mono">("sans");

  const terms = useMemo(() => {
    if (highlightMode === "off") return [];
    if (highlightMode === "bullets") {
      return bulletImprovements.map((b) => ({
        value: b.original_bullet,
        kind: "bullet" as const,
        label: "Bullet rewrite target",
      }));
    }

    const skillTerms: { value: string; kind: "skill"; label: string }[] = [];
    const seen = new Set<string>();
    for (const s of extractedSkills) {
      for (const matched of s.matched_text) {
        const key = matched.toLowerCase();
        if (!seen.has(key)) {
          seen.add(key);
          skillTerms.push({ value: matched, kind: "skill", label: s.name });
        }
      }
      const nameKey = s.name.toLowerCase();
      if (!seen.has(nameKey)) {
        seen.add(nameKey);
        skillTerms.push({ value: s.name, kind: "skill", label: s.name });
      }
    }
    for (const ms of matchingSkills) {
      const key = ms.toLowerCase();
      if (!seen.has(key)) {
        seen.add(key);
        skillTerms.push({ value: ms, kind: "skill", label: ms });
      }
    }
    return skillTerms;
  }, [highlightMode, extractedSkills, matchingSkills, bulletImprovements]);

  const segments = useMemo(
    () => buildHighlightedSegments(extractedText, terms, focusedTerm),
    [extractedText, terms, focusedTerm]
  );

  useEffect(() => {
    if (focusedTerm && focusRef.current) {
      focusRef.current.scrollIntoView({ behavior: "smooth", block: "center" });
    }
  }, [focusedTerm]);

  let firstFocusedAssigned = false;

  return (
    <div className="paper-sheet flex h-fit flex-col overflow-hidden rounded-lg lg:sticky lg:top-[76px] lg:max-h-[calc(100vh-100px)]">
      {/* Document Evidence Header */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-subtle)] bg-[var(--bg-surface)] px-4 py-2.5">
        <div className="flex min-w-0 items-center gap-2">
          <FileText
            className="h-3.5 w-3.5 shrink-0 text-[var(--accent)]"
            strokeWidth={1.75}
          />
          <span className="truncate text-[12px] font-semibold text-[var(--text-primary)]">
            {filename ?? "Extracted Resume"}
          </span>
          {typeof totalPages === "number" && totalPages > 0 && (
            <span className="shrink-0 text-[11px] text-[var(--text-muted)]">
              · {totalPages}p
            </span>
          )}
        </div>

        <div className="flex items-center gap-1.5">
          <div
            className="inline-flex rounded-[4px] border border-[var(--border-subtle)] bg-[var(--bg-canvas)] p-0.5 text-[11px]"
            role="group"
            aria-label="Highlight mode"
          >
            {(
              [
                { id: "skills", label: "Skills" },
                { id: "bullets", label: "Bullets" },
                { id: "off", label: "Off" },
              ] as const
            ).map((opt) => (
              <button
                key={opt.id}
                type="button"
                onClick={() => onHighlightModeChange(opt.id)}
                className={`rounded-[3px] px-2 py-0.5 font-medium transition-colors ${
                  highlightMode === opt.id
                    ? "bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-[0_1px_1px_rgba(32,38,34,0.06)]"
                    : "text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>

          <button
            type="button"
            onClick={() => setFontStyle((f) => (f === "sans" ? "mono" : "sans"))}
            className="rounded-[4px] border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-2 py-0.5 font-mono text-[11px] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            title="Toggle document font"
          >
            {fontStyle === "sans" ? "Aa" : "{}"}
          </button>
        </div>
      </div>

      {/* Document Body (Crisp Paper Sheet) */}
      <div className="flex-1 overflow-y-auto bg-[var(--bg-surface)] p-5 sm:p-6">
        {!extractedText ? (
          <p className="text-[13px] text-[var(--text-secondary)]">
            Extracted resume text is unavailable for this record.
          </p>
        ) : (
          <div
            className={`whitespace-pre-wrap break-words text-[13px] leading-[1.7] text-[var(--text-primary)] ${
              fontStyle === "mono" ? "font-mono text-[12px]" : ""
            }`}
          >
            {segments.map((seg, idx) => {
              if (seg.kind === "focused") {
                const assignRef = !firstFocusedAssigned;
                firstFocusedAssigned = true;
                return (
                  <mark
                    key={idx}
                    ref={assignRef ? focusRef : undefined}
                    className="rounded-[3px] bg-[var(--accent)] px-1 py-0.5 font-medium text-white"
                  >
                    {seg.text}
                  </mark>
                );
              }
              if (seg.kind === "skill") {
                return (
                  <mark
                    key={idx}
                    title={seg.label ? `Extracted skill: ${seg.label}` : undefined}
                    className="rounded-[2px] border-b border-[var(--accent)]/60 bg-[var(--accent-tint)] px-0.5 text-[var(--accent-on-tint)]"
                  >
                    {seg.text}
                  </mark>
                );
              }
              if (seg.kind === "bullet") {
                return (
                  <mark
                    key={idx}
                    title="Original bullet with suggested rewrite"
                    className="rounded-[2px] border-b border-[var(--warning)]/50 bg-[var(--warning-tint)] px-0.5 text-[var(--text-primary)]"
                  >
                    {seg.text}
                  </mark>
                );
              }
              return <span key={idx}>{seg.text}</span>;
            })}
          </div>
        )}
      </div>

      {/* Subtle Evidence Footer */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--border-subtle)] bg-[var(--bg-canvas)]/70 px-4 py-2 text-[11.5px] text-[var(--text-muted)]">
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-3.5 rounded-[2px] border border-[var(--accent-border)] bg-[var(--accent-tint)]" />
          Highlighted text reflects exact extracted matches
        </span>
        <span className="tabular-nums">
          {extractedSkills.length} skills indexed
        </span>
      </div>
    </div>
  );
}
