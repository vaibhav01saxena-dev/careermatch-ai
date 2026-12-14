import { Cpu, RefreshCw, Server, ShieldCheck } from "lucide-react";
import { Badge } from "../components/Badge";
import { Card } from "../components/Card";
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
  onRefreshHealth: () => void;
  onRefreshModel: () => void;
}

export function SettingsPage({
  rootInfo,
  backendHealth,
  connectionStatus,
  healthError,
  modelStatus,
  isCheckingModel,
  onRefreshHealth,
  onRefreshModel,
}: SettingsPageProps) {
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
    <div className="space-y-5">
      <div className="border-b border-[var(--border-subtle)] pb-4">
        <p className="eyebrow">System</p>
        <h1 className="mt-1 font-serif text-[28px] font-normal leading-[1.15] tracking-[-0.02em] text-[var(--text-primary)]">
          Settings &amp; Diagnostics
        </h1>
        <p className="mt-1 text-[13px] text-[var(--text-secondary)]">
          Backend connectivity, local ONNX CPU inference status, and data
          privacy guarantees.
        </p>
      </div>

      {/* Backend Connectivity */}
      <Card className="p-4 sm:p-5">
        <div className="flex items-center justify-between border-b border-[var(--border-subtle)] pb-3">
          <div className="flex items-center gap-2">
            <Server className="h-4 w-4 text-[var(--accent)]" />
            <h2 className="text-[14px] font-semibold text-[var(--text-primary)]">
              Backend Connection
            </h2>
          </div>
          <button
            type="button"
            disabled={connectionStatus === "starting"}
            onClick={onRefreshHealth}
            className="inline-flex h-7 items-center gap-1.5 rounded border border-[var(--border-strong)] bg-[var(--bg-elevated)] px-2.5 text-[12px] font-medium text-[var(--text-primary)] transition-colors hover:border-[var(--accent)] disabled:opacity-50"
          >
            <RefreshCw
              className={`h-3 w-3 ${
                connectionStatus === "starting" ? "animate-spin" : ""
              }`}
            />
            <span>
              {connectionStatus === "unreachable" ? "Retry" : "Recheck"}
            </span>
          </button>
        </div>

        <dl className="mt-3 divide-y divide-[var(--border-subtle)] text-[13px]">
          <div className="flex items-center justify-between py-2">
            <dt className="text-[var(--text-secondary)]">Status</dt>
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
          <div className="flex items-center justify-between py-2">
            <dt className="text-[var(--text-secondary)]">Application</dt>
            <dd className="font-medium text-[var(--text-primary)]">
              {rootInfo?.name ?? "CareerMatch AI"}
            </dd>
          </div>
          <div className="flex items-center justify-between py-2">
            <dt className="text-[var(--text-secondary)]">Version</dt>
            <dd className="font-mono text-[12.5px] tabular-nums text-[var(--text-primary)]">
              {rootInfo?.version ?? "—"}
            </dd>
          </div>
        </dl>
        {healthError && (
          <p className="mt-2 text-[12px] text-[var(--error)]">{healthError}</p>
        )}
      </Card>

      {/* AI Model Readiness */}
      <Card className="p-4 sm:p-5">
        <div className="flex items-center justify-between border-b border-[var(--border-subtle)] pb-3">
          <div className="flex items-center gap-2">
            <Cpu className="h-4 w-4 text-[var(--accent)]" />
            <h2 className="text-[14px] font-semibold text-[var(--text-primary)]">
              AI Model Readiness
            </h2>
          </div>
          <button
            type="button"
            disabled={isCheckingModel || connectionStatus !== "connected"}
            onClick={onRefreshModel}
            className="inline-flex h-7 items-center gap-1.5 rounded border border-[var(--border-strong)] bg-[var(--bg-elevated)] px-2.5 text-[12px] font-medium text-[var(--text-primary)] transition-colors hover:border-[var(--accent)] disabled:opacity-50"
          >
            <RefreshCw
              className={`h-3 w-3 ${isCheckingModel ? "animate-spin" : ""}`}
            />
            <span>Verify Model</span>
          </button>
        </div>

        <dl className="mt-3 divide-y divide-[var(--border-subtle)] text-[13px]">
          <div className="flex items-center justify-between py-2">
            <dt className="text-[var(--text-secondary)]">Readiness</dt>
            <dd>
              <Badge variant={modelDiagnostic.badgeVariant}>
                {modelDiagnostic.readinessLabel}
              </Badge>
            </dd>
          </div>
          <div className="flex items-center justify-between gap-4 py-2">
            <dt className="text-[var(--text-secondary)]">Model</dt>
            <dd className="truncate font-mono text-[12.5px] text-[var(--text-primary)]">
              {modelDiagnostic.modelName}
            </dd>
          </div>
          <div className="flex items-center justify-between py-2">
            <dt className="text-[var(--text-secondary)]">Inference Engine</dt>
            <dd className="font-mono text-[12.5px] text-[var(--text-primary)]">
              {modelDiagnostic.backendName}
            </dd>
          </div>
          <div className="flex items-center justify-between py-2">
            <dt className="text-[var(--text-secondary)]">Local Model Cache</dt>
            <dd className="font-medium text-[var(--text-primary)]">
              {modelDiagnostic.cacheLabel}
            </dd>
          </div>
        </dl>
        {modelDiagnostic.message && (
          <p className="mt-2 text-[12px] text-[var(--text-secondary)]">
            {modelDiagnostic.message}
          </p>
        )}
      </Card>

      {/* Data Privacy */}
      <Card className="p-4 sm:p-5">
        <div className="flex items-start gap-3">
          <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-[var(--accent)]" />
          <div>
            <h2 className="text-[14px] font-semibold text-[var(--text-primary)]">
              Local Data &amp; Privacy
            </h2>
            <p className="mt-1 text-[12.5px] leading-relaxed text-[var(--text-secondary)]">
              Uploaded resumes, extracted text, skill gap diagnostics, and
              matching reports are processed locally and persisted in your
              configured SQLite database. No external LLM APIs are called.
            </p>
          </div>
        </div>
      </Card>
    </div>
  );
}
