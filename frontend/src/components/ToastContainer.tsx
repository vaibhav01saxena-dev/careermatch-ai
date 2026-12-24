import { AlertCircle, CheckCircle2, Info, X } from "lucide-react";

export interface ToastItem {
  id: string;
  type: "success" | "error" | "info";
  message: string;
}

interface ToastContainerProps {
  toasts: ToastItem[];
  onDismiss: (id: string) => void;
}

export function ToastContainer({ toasts, onDismiss }: ToastContainerProps) {
  if (toasts.length === 0) return null;
  const visibleToasts = toasts.slice(-2);

  return (
    <div
      className="pointer-events-none fixed right-4 bottom-4 z-40 flex max-w-xs flex-col gap-2"
      aria-live="polite"
    >
      {visibleToasts.map((toast) => (
        <div
          key={toast.id}
          className={`pointer-events-auto flex items-start gap-2 rounded-md border bg-[var(--bg-surface)] px-3 py-2.5 text-[12.5px] shadow-[0_4px_12px_rgba(32,38,34,0.08)] ${
            toast.type === "success"
              ? "border-[var(--success-border)] text-[var(--text-primary)]"
              : toast.type === "error"
              ? "border-[var(--error-border)] text-[var(--text-primary)]"
              : "border-[var(--border-strong)] text-[var(--text-primary)]"
          }`}
        >
          {toast.type === "success" ? (
            <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--success)]" />
          ) : toast.type === "error" ? (
            <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--error)]" />
          ) : (
            <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--accent)]" />
          )}
          <p className="flex-1 text-[12px] font-medium leading-snug">
            {toast.message}
          </p>
          <button
            type="button"
            onClick={() => onDismiss(toast.id)}
            className="rounded p-0.5 text-[var(--text-muted)] hover:text-[var(--text-primary)]"
            aria-label="Dismiss notification"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      ))}
    </div>
  );
}
