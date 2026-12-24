import type { LucideIcon } from "lucide-react";

interface EmptyStateProps {
  icon: LucideIcon;
  title: string;
  description: string;
  actionLabel?: string;
  onAction?: () => void;
}

export function EmptyState({
  icon: Icon,
  title,
  description,
  actionLabel,
  onAction,
}: EmptyStateProps) {
  return (
    <div className="rounded-lg border border-dashed border-[var(--border-strong)] bg-[var(--bg-surface)] px-6 py-10 text-center">
      <div className="mx-auto flex h-10 w-10 items-center justify-center rounded-md border border-[var(--border-subtle)] bg-[var(--accent-tint)] text-[var(--accent)]">
        <Icon className="h-5 w-5" strokeWidth={1.75} />
      </div>
      <h3 className="mt-3 font-serif text-[22px] font-normal leading-tight text-[var(--text-primary)]">
        {title}
      </h3>
      <p className="mx-auto mt-1.5 max-w-md text-[13px] leading-relaxed text-[var(--text-secondary)]">
        {description}
      </p>
      {actionLabel && onAction && (
        <button
          type="button"
          onClick={onAction}
          className="mt-4 inline-flex h-9 items-center rounded-md bg-[var(--accent)] px-4 text-[13px] font-medium text-[var(--accent-ink)] transition-colors duration-150 hover:bg-[var(--accent-hover)]"
        >
          {actionLabel}
        </button>
      )}
    </div>
  );
}
