import { useState, type ReactNode } from "react";
import { AlertCircle, Loader2, Menu, RefreshCw, X } from "lucide-react";
import type {
  BackendConnectionStatus,
  HealthResponse,
  ModelStatusResponse,
  PageRoute,
} from "../types/api";

interface DashboardLayoutProps {
  activePage: PageRoute;
  onNavigate: (page: PageRoute) => void;
  backendHealth: HealthResponse | null;
  connectionStatus: BackendConnectionStatus;
  healthError: string | null;
  modelStatus: ModelStatusResponse | null;
  isCheckingModel: boolean;
  onRefreshModelStatus: () => void;
  onRetryConnection: () => void;
  errorMessage: string | null;
  onClearError: () => void;
  children: ReactNode;
}

const NAV_ITEMS: { id: PageRoute; label: string }[] = [
  { id: "dashboard", label: "Workspace" },
  { id: "new-analysis", label: "New Analysis" },
  { id: "matching", label: "Results" },
  { id: "resumes", label: "Resumes" },
  { id: "history", label: "History" },
  { id: "settings", label: "Settings" },
];

export function DashboardLayout({
  activePage,
  onNavigate,
  backendHealth,
  connectionStatus,
  healthError,
  modelStatus,
  isCheckingModel,
  onRefreshModelStatus,
  onRetryConnection,
  errorMessage,
  onClearError,
  children,
}: DashboardLayoutProps) {
  const [mobileOpen, setMobileOpen] = useState(false);

  const statusInfo = (() => {
    if (connectionStatus === "starting") {
      return {
        label: "Starting AI Engine...",
        dotClass: "bg-[var(--warning)] animate-pulse",
        title: "Waking hosted backend and initializing inference engine",
      };
    }
    if (connectionStatus === "unreachable" || !backendHealth?.api_status) {
      return {
        label: "API Offline",
        dotClass: "bg-[var(--error)]",
        title: healthError
          ? `Backend unreachable: ${healthError}`
          : "Backend unreachable",
      };
    }
    if (isCheckingModel && !modelStatus) {
      return {
        label: "Checking Model...",
        dotClass: "bg-[var(--warning)] animate-pulse",
        title: "Checking semantic model readiness",
      };
    }
    if (!modelStatus) {
      return {
        label: "Model Status Unknown",
        dotClass: "bg-[var(--warning)]",
        title: "Could not retrieve semantic model status",
      };
    }
    if (modelStatus.ready) {
      return {
        label: "Semantic AI Ready",
        dotClass: "bg-[var(--success)]",
        title: modelStatus.message,
      };
    }
    return {
      label: "Lexical Fallback",
      dotClass: "bg-[var(--warning)]",
      title: modelStatus.message,
    };
  })();

  const handleSelect = (page: PageRoute) => {
    onNavigate(page);
    setMobileOpen(false);
  };

  const containerWidth =
    activePage === "matching" || activePage === "new-analysis"
      ? "max-w-[1440px]"
      : activePage === "settings"
      ? "max-w-[780px]"
      : "max-w-[1240px]";

  return (
    <div className="flex min-h-screen flex-col bg-[var(--bg-canvas)] text-[var(--text-primary)]">
      {/* Sticky Top Utility Bar */}
      <header className="sticky top-0 z-30 border-b border-[var(--border-subtle)] bg-[var(--bg-surface)]/95 backdrop-blur-xs">
        <div className="mx-auto flex h-[54px] max-w-[1440px] items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
          <div className="flex min-w-0 items-center gap-7">
            {/* Editorial Brand Wordmark */}
            <button
              type="button"
              onClick={() => handleSelect("dashboard")}
              aria-label="CareerMatch AI — workspace home"
              className="group flex shrink-0 items-center gap-2 text-left"
            >
              <svg
                viewBox="0 0 24 24"
                className="h-[19px] w-[19px] shrink-0 text-[var(--accent)]"
                aria-hidden="true"
                fill="none"
              >
                <circle cx="9" cy="12" r="6.4" stroke="currentColor" strokeWidth="1.4" />
                <circle
                  cx="15"
                  cy="12"
                  r="6.4"
                  fill="currentColor"
                  fillOpacity="0.22"
                  stroke="currentColor"
                  strokeWidth="1.4"
                />
                <circle cx="15" cy="12" r="1.4" fill="currentColor" />
              </svg>
              <span className="flex items-baseline">
                <span className="font-serif text-[22px] italic leading-none text-[var(--text-primary)]">
                  Career
                </span>
                <span className="text-[18px] font-semibold leading-none tracking-[-0.04em] text-[var(--text-secondary)] transition-colors group-hover:text-[var(--text-primary)]">
                  Match
                </span>
                <span className="ml-1 font-mono text-[8px] font-semibold text-[var(--accent)]">
                  AI
                </span>
              </span>
            </button>

            {/* Desktop Primary Navigation */}
            <nav
              className="hidden items-center gap-1 md:flex"
              aria-label="Primary navigation"
            >
              {NAV_ITEMS.map(({ id, label }) => {
                const active = activePage === id;
                return (
                  <button
                    key={id}
                    type="button"
                    onClick={() => handleSelect(id)}
                    aria-current={active ? "page" : undefined}
                    className={`relative flex h-[54px] items-center px-2.5 text-[13px] font-medium transition-colors ${
                      active
                        ? "text-[var(--text-primary)]"
                        : "text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                    }`}
                  >
                    <span>{label}</span>
                    {active && (
                      <span
                        className="absolute inset-x-2 bottom-0 h-[2px] rounded-t-full bg-[var(--accent)]"
                        aria-hidden="true"
                      />
                    )}
                  </button>
                );
              })}
            </nav>
          </div>

          {/* Right Utility Controls */}
          <div className="flex shrink-0 items-center gap-2">
            {/* Compact Inference Engine Status */}
            <div className="hidden items-center gap-1.5 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 py-1 text-[12px] font-medium sm:inline-flex">
              <span
                className={`h-1.5 w-1.5 rounded-full ${statusInfo.dotClass}`}
                aria-hidden="true"
              />
              <button
                type="button"
                onClick={() => handleSelect("settings")}
                className="text-[var(--text-secondary)] transition-colors hover:text-[var(--text-primary)]"
                title={statusInfo.title}
              >
                {statusInfo.label}
              </button>
              <button
                type="button"
                onClick={
                  connectionStatus === "connected"
                    ? onRefreshModelStatus
                    : onRetryConnection
                }
                disabled={isCheckingModel || connectionStatus === "starting"}
                className="ml-0.5 rounded p-0.5 text-[var(--text-muted)] transition-colors hover:text-[var(--text-primary)] disabled:opacity-50"
                aria-label="Refresh AI model status"
                title={
                  connectionStatus === "connected"
                    ? "Refresh model status"
                    : "Retry backend connection"
                }
              >
                <RefreshCw
                  className={`h-3 w-3 ${
                    isCheckingModel || connectionStatus === "starting"
                      ? "animate-spin"
                      : ""
                  }`}
                />
              </button>
            </div>

            {/* Mobile Nav Drawer Trigger */}
            <button
              type="button"
              onClick={() => setMobileOpen((prev) => !prev)}
              className="inline-flex h-8 w-8 items-center justify-center rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] text-[var(--text-secondary)] hover:text-[var(--text-primary)] md:hidden"
              aria-label={mobileOpen ? "Close navigation" : "Open navigation"}
              aria-expanded={mobileOpen}
            >
              {mobileOpen ? (
                <X className="h-4 w-4" />
              ) : (
                <Menu className="h-4 w-4" />
              )}
            </button>
          </div>
        </div>

        {/* Mobile Navigation Menu */}
        {mobileOpen && (
          <nav
            className="border-t border-[var(--border-subtle)] bg-[var(--bg-surface)] px-4 py-2 md:hidden"
            aria-label="Mobile navigation"
          >
            <div className="flex flex-col gap-0.5">
              {NAV_ITEMS.map(({ id, label }) => {
                const active = activePage === id;
                return (
                  <button
                    key={id}
                    type="button"
                    onClick={() => handleSelect(id)}
                    aria-current={active ? "page" : undefined}
                    className={`flex min-h-[44px] items-center justify-between rounded-md px-3 text-[13px] font-medium transition-colors ${
                      active
                        ? "bg-[var(--accent-tint)] text-[var(--accent)]"
                        : "text-[var(--text-secondary)] hover:bg-[var(--bg-elevated)] hover:text-[var(--text-primary)]"
                    }`}
                  >
                    <span>{label}</span>
                    {active && (
                      <span
                        className="h-1.5 w-1.5 rounded-full bg-[var(--accent)]"
                        aria-hidden="true"
                      />
                    )}
                  </button>
                );
              })}
            </div>
            <div className="mt-2 flex items-center justify-between border-t border-[var(--border-subtle)] px-3 py-2.5 text-[12px] text-[var(--text-secondary)]">
              <span className="flex items-center gap-2">
                <span
                  className={`h-1.5 w-1.5 rounded-full ${statusInfo.dotClass}`}
                />
                {statusInfo.label}
              </span>
              <span className="font-mono text-[11px] text-[var(--text-muted)]">
                API:{" "}
                {connectionStatus === "starting"
                  ? "starting"
                  : backendHealth?.api_status || "offline"}
              </span>
            </div>
          </nav>
        )}
      </header>

      {/* Main Content */}
      <main className="flex-1">
        <div className={`mx-auto w-full px-4 py-6 sm:px-6 lg:px-8 ${containerWidth}`}>
          {connectionStatus === "starting" && (
            <div
              role="status"
              data-testid="backend-starting-banner"
              className="mb-5 flex items-center gap-2.5 rounded-md border border-[var(--warning-border)] bg-[var(--warning-tint)] px-3.5 py-2.5 text-[13px] text-[var(--warning)]"
            >
              <Loader2 className="h-4 w-4 shrink-0 animate-spin" />
              <span>
                Starting AI engine — waking the hosted backend service. This can
                take up to a minute after inactivity.
              </span>
            </div>
          )}

          {connectionStatus === "unreachable" && (
            <div
              role="alert"
              data-testid="backend-unreachable-banner"
              className="mb-5 flex flex-wrap items-center justify-between gap-3 rounded-md border border-[var(--error-border)] bg-[var(--error-tint)] px-3.5 py-2.5 text-[13px] text-[var(--error)]"
            >
              <div className="flex items-center gap-2">
                <AlertCircle className="h-4 w-4 shrink-0" />
                <span>
                  {healthError ||
                    "Unable to reach the CareerMatch AI backend service."}
                </span>
              </div>
              <button
                type="button"
                onClick={onRetryConnection}
                className="inline-flex h-7 items-center gap-1.5 rounded border border-[var(--error-border)] bg-[var(--bg-surface)] px-2.5 text-[12px] font-medium text-[var(--text-primary)] hover:border-[var(--accent)]"
              >
                <RefreshCw className="h-3 w-3" />
                <span>Retry Connection</span>
              </button>
            </div>
          )}
          {errorMessage && (
            <div
              role="alert"
              className="mb-5 flex items-center justify-between gap-3 rounded-md border border-[var(--error-border)] bg-[var(--error-tint)] px-3.5 py-2.5 text-[13px] text-[var(--error)]"
            >
              <div className="flex items-center gap-2">
                <AlertCircle className="h-4 w-4 shrink-0" />
                <span>{errorMessage}</span>
              </div>
              <button
                type="button"
                onClick={onClearError}
                className="rounded p-1 hover:opacity-80"
                aria-label="Dismiss error"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
          )}

          {children}
        </div>
      </main>
    </div>
  );
}
