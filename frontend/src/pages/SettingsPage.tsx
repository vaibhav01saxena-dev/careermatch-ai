import { useState } from "react";
import { RefreshCw, ShieldCheck, Trash2 } from "lucide-react";
import { Badge } from "../components/Badge";
import { Card } from "../components/Card";
import { ConfirmDialog } from "../components/ConfirmDialog";
import type {
  BackendConnectionStatus,
  HealthResponse,
  ModelStatusResponse,
  RootResponse,
} from "../types/api";

interface SettingsPageProps {
  rootInfo: RootResponse | null;
  backendHealth: HealthResponse | null;
  connectionStatus: BackendConnectionStatus;
  healthError: string | null;
  modelStatus: ModelStatusResponse | null;
  isCheckingModel: boolean;
  demoMode?: boolean;
  onRefreshHealth: () => void;
  onRefreshModel: () => void;
  onClearSessionData?: () => Promise<void>;
}

export function SettingsPage({
  rootInfo,
  backendHealth,
  connectionStatus,
  healthError,
  modelStatus,
  isCheckingModel,
  demoMode = false,
  onRefreshHealth,
  onRefreshModel,
  onClearSessionData,
}: SettingsPageProps) {
  const [confirmClear, setConfirmClear] = useState(false);

  const modelDiagnostic = (() => {
    if (connectionStatus === "starting") {
      return {
        badgeVariant: "amber" as const,
        readinessLabel: "Starting AI engine",
        modelName: "—",
        backendName: "Pending",
        cacheLabel: "Pending",
        message: "Waiting for the hosted backend service to finish starting.",
      };
    }
    if (connectionStatus === "unreachable" || !backendHealth) {
      return {
        badgeVariant: "rose" as const,
        readinessLabel: "Unknown (Backend unreachable)",
        modelName: "—",
        backendName: "Unknown",
        cacheLabel: "Unknown",
        message:
          "Model status cannot be verified while the backend is unreachable.",
      };
    }
    if (isCheckingModel && !modelStatus) {
      return {
        badgeVariant: "amber" as const,
        readinessLabel: "Checking...",
        modelName: "—",
        backendName: "Checking...",
        cacheLabel: "Checking...",
        message: "Querying backend semantic model readiness...",
      };
    }
    if (!modelStatus) {
      return {
        badgeVariant: "amber" as const,
        readinessLabel: "Unknown",
        modelName: "—",
        backendName: "Unknown",
        cacheLabel: "Unknown",
        message: "Semantic model readiness has not been retrieved yet.",
      };
    }
    if (modelStatus.ready) {
      return {
        badgeVariant: "emerald" as const,
        readinessLabel: "Ready",
        modelName: modelStatus.model_name,
        backendName: modelStatus.backend ?? "onnxruntime-cpu",
        cacheLabel: modelStatus.cached_locally ? "Cached" : "Not cached",
        message: modelStatus.message,
      };
    }
    return {
      badgeVariant: "amber" as const,
      readinessLabel: "Unavailable (Lexical Fallback)",
      modelName: modelStatus.model_name,
      backendName: modelStatus.backend ?? "None",
      cacheLabel: modelStatus.cached_locally ? "Cached" : "Not cached",
      message: modelStatus.message,
    };
  })();

  return (
    <div className="space-y-6">
      <div className="border-b border-[var(--border-subtle)] pb-5">
        <p className="eyebrow">Workspace Configuration</p>
        <h1 className="mt-1 font-serif text-[34px] font-normal leading-[1.15] tracking-[-0.015em] text-[var(--text-primary)]">
          Settings and Privacy
        </h1>
        <p className="mt-1 text-[13.5px] text-[var(--text-secondary)]">
          Backend connectivity, ONNX semantic inference readiness, scoring
          configuration, and session privacy controls.
        </p>
      </div>

      {/* AI Engine & Backend Status */}
      <Card className="p-5 sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-3 border-b border-[var(--border-subtle)] pb-4">
          <div>
            <h2 className="font-serif text-[24px] font-normal leading-tight text-[var(--text-primary)]">
              AI Engine Status
            </h2>
            <p className="mt-1 text-[13px] text-[var(--text-secondary)]">
              ONNX CPU semantic embedding &amp; TF-IDF lexical scoring service.
            </p>
          </div>
          <Badge variant={modelDiagnostic.badgeVariant}>
            {modelDiagnostic.readinessLabel}
          </Badge>
        </div>

        <dl className="mt-3 divide-y divide-[var(--border-subtle)] text-[13px]">
          <div className="flex items-center justify-between gap-4 py-2.5">
            <dt className="text-[var(--text-secondary)]">Backend Connection</dt>
            <dd>
              <Badge
                variant={
                  connectionStatus === "connected" && backendHealth?.status
                    ? "emerald"
                    : connectionStatus === "starting"
                    ? "amber"
                    : "rose"
                }
              >
                {connectionStatus === "starting"
                  ? "starting"
                  : backendHealth?.status || "unreachable"}
              </Badge>
            </dd>
          </div>
          <div className="flex items-center justify-between gap-4 py-2.5">
            <dt className="text-[var(--text-secondary)]">Application</dt>
            <dd className="font-medium text-[var(--text-primary)]">
              {rootInfo?.name ?? "CareerMatch AI"}{" "}
              {rootInfo?.version ? `v${rootInfo.version}` : ""}
            </dd>
          </div>
          <div className="flex items-center justify-between gap-4 py-2.5">
            <dt className="text-[var(--text-secondary)]">Model</dt>
            <dd className="truncate font-mono text-[12px] text-[var(--text-primary)]">
              {modelDiagnostic.modelName}
            </dd>
          </div>
          <div className="flex items-center justify-between gap-4 py-2.5">
            <dt className="text-[var(--text-secondary)]">Inference Engine</dt>
            <dd className="font-mono text-[12px] text-[var(--text-primary)]">
              {modelDiagnostic.backendName}
            </dd>
          </div>
          <div className="flex items-center justify-between gap-4 py-2.5">
            <dt className="text-[var(--text-secondary)]">Local Model Cache</dt>
            <dd className="font-medium text-[var(--text-primary)]">
              {modelDiagnostic.cacheLabel}
            </dd>
          </div>
        </dl>

        {(healthError || modelDiagnostic.message) && (
          <p className="mt-3 text-[12.5px] text-[var(--text-secondary)]">
            {healthError || modelDiagnostic.message}
          </p>
        )}

        <div className="mt-4 flex flex-wrap gap-2 border-t border-[var(--border-subtle)] pt-4">
          <button
            type="button"
            disabled={connectionStatus === "starting"}
            onClick={onRefreshHealth}
            className="inline-flex h-8 items-center gap-1.5 rounded-md border border-[var(--border-strong)] bg-[var(--bg-surface)] px-3 text-[12.5px] font-medium text-[var(--text-primary)] transition-colors hover:bg-[var(--bg-elevated)] disabled:opacity-50"
          >
            <RefreshCw
              className={`h-3 w-3 ${
                connectionStatus === "starting" ? "animate-spin" : ""
              }`}
            />
            <span>
              {connectionStatus === "unreachable"
                ? "Retry"
                : "Check Engine Health"}
            </span>
          </button>
          <button
            type="button"
            disabled={isCheckingModel || connectionStatus !== "connected"}
            onClick={onRefreshModel}
            className="inline-flex h-8 items-center gap-1.5 rounded-md border border-[var(--border-strong)] bg-[var(--bg-surface)] px-3 text-[12.5px] font-medium text-[var(--text-primary)] transition-colors hover:bg-[var(--bg-elevated)] disabled:opacity-50"
          >
            <RefreshCw
              className={`h-3 w-3 ${isCheckingModel ? "animate-spin" : ""}`}
            />
            <span>Verify Model</span>
          </button>
        </div>
      </Card>

      {/* Active Scoring Parameters (Read-only truth from backend) */}
      <Card className="p-5 sm:p-6">
        <h2 className="font-serif text-[24px] font-normal leading-tight text-[var(--text-primary)]">
          Matching Parameters
        </h2>
        <p className="mt-1 text-[13px] text-[var(--text-secondary)]">
          Configured hybrid scoring weights used by the backend inference
          pipeline. Scores measure document similarity, not hiring probability.
        </p>
        <div className="mt-4 grid gap-3 sm:grid-cols-2">
          <div className="rounded-md border border-[var(--border-subtle)] bg-[var(--bg-canvas)]/70 p-3.5">
            <p className="text-[11px] font-semibold uppercase tracking-[0.06em] text-[var(--text-muted)]">
              Scoring Balance
            </p>
            <p className="mt-1 text-[13.5px] font-medium text-[var(--text-primary)]">
              60% Semantic ONNX · 40% TF-IDF
            </p>
          </div>
          <div className="rounded-md border border-[var(--border-subtle)] bg-[var(--bg-canvas)]/70 p-3.5">
            <p className="text-[11px] font-semibold uppercase tracking-[0.06em] text-[var(--text-muted)]">
              Fallback Mode
            </p>
            <p className="mt-1 text-[13.5px] font-medium text-[var(--text-primary)]">
              Explicit TF-IDF lexical-only when model unavailable
            </p>
          </div>
        </div>
      </Card>

      {/* Privacy & Data Controls */}
      <Card className="p-5 sm:p-6">
        <div className="flex items-start gap-3">
          <ShieldCheck className="mt-1 h-4 w-4 shrink-0 text-[var(--accent)]" />
          <div>
            <h2 className="font-serif text-[24px] font-normal leading-tight text-[var(--text-primary)]">
              Privacy &amp; Data Controls
            </h2>
            <p className="mt-1.5 text-[13px] leading-relaxed text-[var(--text-secondary)]">
              {demoMode
                ? "Uploaded resumes and analysis reports are isolated to your signed anonymous session, stored privately on the hosted backend, and scheduled for automatic cleanup after 60 minutes. No external generative AI APIs receive your resume content."
                : "Uploaded resumes, extracted text, skill gap diagnostics, and matching reports are processed locally and persisted in your configured SQLite database. No external LLM APIs are called."}
            </p>
          </div>
        </div>
      </Card>

      {/* Destructive Session Data Control (Public Mode Only) */}
      {demoMode && onClearSessionData && (
        <Card className="flex flex-col gap-3 p-5 sm:flex-row sm:items-center sm:justify-between sm:p-6">
          <div>
            <h2 className="text-[14.5px] font-semibold text-[var(--error)]">
              Delete Session Data
            </h2>
            <p className="mt-0.5 text-[12.5px] text-[var(--text-secondary)]">
              Permanently deletes your uploaded resumes, job descriptions, and
              analysis reports from this anonymous session. Shared sample
              resumes remain intact.
            </p>
          </div>
          <button
            type="button"
            onClick={() => setConfirmClear(true)}
            className="inline-flex h-9 shrink-0 items-center justify-center gap-1.5 rounded-md border border-[var(--error-border)] bg-[var(--bg-surface)] px-4 text-[13px] font-medium text-[var(--error)] transition-colors hover:bg-[var(--error-tint)]"
          >
            <Trash2 className="h-3.5 w-3.5" />
            <span>Delete Session Data</span>
          </button>
        </Card>
      )}

      <ConfirmDialog
        open={confirmClear}
        title="Delete All Session Data"
        description="Immediately delete all resumes you uploaded, job descriptions, matching analyses, and improvement reports from this anonymous session? Shared sample resumes are unaffected."
        onConfirm={() => {
          setConfirmClear(false);
          if (onClearSessionData) {
            void onClearSessionData();
          }
        }}
        onCancel={() => setConfirmClear(false)}
      />
    </div>
  );
}
