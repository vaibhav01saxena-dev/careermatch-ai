import type { ReactNode } from "react";

type BadgeVariant =
  | "indigo"
  | "emerald"
  | "rose"
  | "amber"
  | "sky"
  | "slate";

const STYLES: Record<BadgeVariant, string> = {
  indigo:
    "border-[var(--accent-border)] bg-[var(--accent-tint)] text-[var(--accent-on-tint)]",
  emerald:
    "border-[var(--success-border)] bg-[var(--success-tint)] text-[var(--success-on-tint)]",
  rose: "border-[var(--error-border)] bg-[var(--error-tint)] text-[var(--error-on-tint)]",
  amber:
    "border-[var(--warning-border)] bg-[var(--warning-tint)] text-[var(--warning-on-tint)]",
  sky: "border-[var(--border-subtle)] bg-[var(--bg-elevated)] text-[var(--text-secondary)]",
  slate:
    "border-[var(--border-subtle)] bg-[var(--bg-elevated)] text-[var(--text-secondary)]",
};

interface BadgeProps {
  children: ReactNode;
  variant?: BadgeVariant;
  className?: string;
}

export function Badge({
  children,
  variant = "slate",
  className = "",
}: BadgeProps) {
  return (
    <span
      className={`inline-flex items-center rounded-[4px] border px-2 py-0.5 text-[11.5px] font-medium leading-tight ${STYLES[variant]} ${className}`}
    >
      {children}
    </span>
  );
}
