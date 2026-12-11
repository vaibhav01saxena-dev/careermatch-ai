import { Badge } from "./Badge";
import { Card } from "./Card";

interface SkillBadgeListProps {
  title: string;
  skills: string[];
  emptyMessage: string;
  variant?: "match" | "missing" | "neutral" | "high" | "medium" | "low";
  onSkillClick?: (skill: string) => void;
}

const BADGE_MAP = {
  match: "emerald",
  missing: "rose",
  neutral: "slate",
  high: "rose",
  medium: "amber",
  low: "sky",
} as const;

export function SkillBadgeList({
  title,
  skills,
  emptyMessage,
  variant = "neutral",
  onSkillClick,
}: SkillBadgeListProps) {
  return (
    <Card className="p-4">
      <div className="flex items-center justify-between gap-2">
        <h3 className="text-[13px] font-semibold text-[var(--text-primary)]">
          {title}
        </h3>
        <span className="font-mono text-[12px] tabular-nums text-[var(--text-muted)]">
          {skills.length}
        </span>
      </div>
      {skills.length === 0 ? (
        <p className="mt-2.5 text-[13px] text-[var(--text-secondary)]">
          {emptyMessage}
        </p>
      ) : (
        <div className="mt-2.5 flex flex-wrap gap-1.5">
          {skills.map((skill) =>
            onSkillClick ? (
              <button
                key={skill}
                type="button"
                onClick={() => onSkillClick(skill)}
                className="transition-opacity hover:opacity-80"
                title={`Locate ${skill} in resume`}
              >
                <Badge variant={BADGE_MAP[variant]}>{skill}</Badge>
              </button>
            ) : (
              <Badge key={skill} variant={BADGE_MAP[variant]}>
                {skill}
              </Badge>
            )
          )}
        </div>
      )}
    </Card>
  );
}
