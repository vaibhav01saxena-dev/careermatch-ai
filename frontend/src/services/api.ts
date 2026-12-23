import axios, { AxiosError } from "axios";
import type {
  AnalysisDetailResponse,
  AnalysisHistoryListResponse,
  DeleteResponse,
  HealthResponse,
  ImprovementReportResponse,
  JobAnalyzeRequest,
  JobAnalyzeResponse,
  MatchAnalyzeRequest,
  MatchAnalyzeResponse,
  ModelStatusResponse,
  ResumeDetailResponse,
  ResumeListResponse,
  ResumeUploadResponse,
  RootResponse,
  SessionDeleteResponse,
  SessionStatusResponse,
  SkillExtractionResponse,
  SkillGapResponse,
} from "../types/api";

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.trim() ||
  (import.meta.env.PROD ? "" : "http://127.0.0.1:8000");

const DEMO_SESSION_KEY = "careermatch-demo-session";

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 60000,
});

apiClient.interceptors.request.use((config) => {
  if (typeof window !== "undefined") {
    const sessionId = window.sessionStorage.getItem(DEMO_SESSION_KEY);
    if (sessionId) {
      config.headers.set("X-Demo-Session", sessionId);
    }
  }
  return config;
});

apiClient.interceptors.response.use(
  (response) => {
    if (typeof window !== "undefined") {
      const headerVal =
        response.headers["x-demo-session"] ?? response.headers["X-Demo-Session"];
      if (typeof headerVal === "string" && headerVal.trim()) {
        window.sessionStorage.setItem(DEMO_SESSION_KEY, headerVal.trim());
      }
    }
    return response;
  },
  (error: unknown) => {
    if (
      typeof window !== "undefined" &&
      error instanceof AxiosError &&
      error.response?.status === 401
    ) {
      window.sessionStorage.removeItem(DEMO_SESSION_KEY);
    }
    return Promise.reject(error);
  }
);

export async function createPublicSession(): Promise<SessionStatusResponse> {
  const { data } = await apiClient.post<SessionStatusResponse>("/api/v1/sessions");
  return data;
}

export async function fetchCurrentSession(): Promise<SessionStatusResponse> {
  const { data } = await apiClient.get<SessionStatusResponse>(
    "/api/v1/sessions/current"
  );
  return data;
}

let pendingSessionPromise: Promise<void> | null = null;

export async function ensurePublicSession(): Promise<void> {
  if (typeof window === "undefined") return;
  if (pendingSessionPromise) {
    return pendingSessionPromise;
  }
  pendingSessionPromise = (async () => {
    const existing = window.sessionStorage.getItem(DEMO_SESSION_KEY);
    if (existing) {
      try {
        await fetchCurrentSession();
        return;
      } catch {
        window.sessionStorage.removeItem(DEMO_SESSION_KEY);
      }
    }
    await createPublicSession();
  })();
  try {
    await pendingSessionPromise;
  } finally {
    pendingSessionPromise = null;
  }
}

export async function deleteCurrentSession(): Promise<SessionDeleteResponse> {
  const { data } = await apiClient.delete<SessionDeleteResponse>(
    "/api/v1/sessions/current"
  );
  if (typeof window !== "undefined") {
    window.sessionStorage.removeItem(DEMO_SESSION_KEY);
  }
  return data;
}

export function extractApiErrorMessage(error: unknown): string {
  if (error instanceof AxiosError) {
    const detail = error.response?.data?.detail;
    if (typeof detail === "string" && detail.trim()) {
      return detail;
    }
    if (Array.isArray(detail) && detail.length > 0) {
      const firstMsg = detail[0]?.msg;
      if (typeof firstMsg === "string" && firstMsg.trim()) {
        return firstMsg;
      }
    }
    if (error.code === "ECONNABORTED") {
      return `Request timed out waiting for ${API_BASE_URL}. If the server just woke from a cold start, please retry.`;
    }
    if (error.code === "ERR_NETWORK") {
      return `Unable to reach the CareerMatch AI backend at ${API_BASE_URL}. If hosted on a free tier, the service may be waking up.`;
    }
    return error.message || "Request failed.";
  }
  if (error instanceof Error) {
    return error.message;
  }
  return "An unexpected error occurred.";
}

export async function fetchRootInfo(): Promise<RootResponse> {
  const { data } = await apiClient.get<RootResponse>("/api/v1/info");
  return data;
}

export async function checkBackendHealth(): Promise<HealthResponse> {
  const { data } = await apiClient.get<HealthResponse>("/health");
  return data;
}

export async function fetchModelStatus(): Promise<ModelStatusResponse> {
  const { data } = await apiClient.get<ModelStatusResponse>(
    "/api/v1/matching/model-status"
  );
  return data;
}

export async function uploadResumePdf(
  file: File,
  onProgress?: (percent: number) => void
): Promise<ResumeUploadResponse> {
  // Files > 4 MB use signed private Supabase Storage upload when configured
  // to stay below Vercel Hobby's 4.5 MB serverless request body limit.
  if (file.size > 4 * 1024 * 1024) {
    try {
      const { data: signed } = await apiClient.post<{
        storage_enabled: boolean;
        document_id?: string | null;
        signed_url?: string | null;
      }>("/api/v1/resumes/upload-url", {
        filename: file.name,
        file_size_bytes: file.size,
      });
      if (signed.storage_enabled && signed.signed_url && signed.document_id) {
        await axios.put(signed.signed_url, file, {
          headers: { "Content-Type": "application/pdf" },
          onUploadProgress: (event) => {
            if (onProgress && event.total) {
              onProgress(Math.round((event.loaded * 90) / event.total));
            }
          },
        });
        const { data: ingested } = await apiClient.post<ResumeUploadResponse>(
          "/api/v1/resumes/ingest-storage",
          { document_id: signed.document_id, filename: file.name }
        );
        if (onProgress) onProgress(100);
        return ingested;
      }
    } catch (err) {
      if (err instanceof AxiosError && err.response?.status && err.response.status < 500) {
        throw err;
      }
    }
  }

  const formData = new FormData();
  formData.append("file", file);

  const { data } = await apiClient.post<ResumeUploadResponse>(
    "/api/v1/resumes/upload",
    formData,
    {
      headers: { "Content-Type": "multipart/form-data" },
      onUploadProgress: (event) => {
        if (onProgress && event.total) {
          onProgress(Math.round((event.loaded * 100) / event.total));
        }
      },
    }
  );
  return data;
}

export async function extractResumeSkills(
  documentId: string
): Promise<SkillExtractionResponse> {
  const { data } = await apiClient.post<SkillExtractionResponse>(
    `/api/v1/resumes/${encodeURIComponent(documentId)}/extract-skills`
  );
  return data;
}

export async function fetchResumes(params?: {
  search?: string;
  limit?: number;
  offset?: number;
}): Promise<ResumeListResponse> {
  const { data } = await apiClient.get<ResumeListResponse>("/api/v1/resumes", {
    params,
  });
  return data;
}

export async function fetchResumeDetail(
  documentId: string
): Promise<ResumeDetailResponse> {
  const { data } = await apiClient.get<ResumeDetailResponse>(
    `/api/v1/resumes/${encodeURIComponent(documentId)}`
  );
  return data;
}

export async function deleteResumeById(
  documentId: string
): Promise<DeleteResponse> {
  const { data } = await apiClient.delete<DeleteResponse>(
    `/api/v1/resumes/${encodeURIComponent(documentId)}`
  );
  return data;
}

export async function analyzeJobDescription(
  payload: JobAnalyzeRequest
): Promise<JobAnalyzeResponse> {
  const { data } = await apiClient.post<JobAnalyzeResponse>(
    "/api/v1/jobs/analyze",
    payload
  );
  return data;
}

export async function analyzeMatch(
  payload: MatchAnalyzeRequest
): Promise<MatchAnalyzeResponse> {
  const { data } = await apiClient.post<MatchAnalyzeResponse>(
    "/api/v1/matching/analyze",
    payload
  );
  return data;
}

export async function fetchAnalysisHistory(params?: {
  search?: string;
  scoring_method?: string;
  sort_by?: "created_at" | "combined_score";
  sort_order?: "asc" | "desc";
  limit?: number;
  offset?: number;
}): Promise<AnalysisHistoryListResponse> {
  const { data } = await apiClient.get<AnalysisHistoryListResponse>(
    "/api/v1/matching/history",
    { params }
  );
  return data;
}

export async function fetchAnalysisDetail(
  analysisId: string
): Promise<AnalysisDetailResponse> {
  const { data } = await apiClient.get<AnalysisDetailResponse>(
    `/api/v1/matching/${encodeURIComponent(analysisId)}`
  );
  return data;
}

export async function deleteAnalysisById(
  analysisId: string
): Promise<DeleteResponse> {
  const { data } = await apiClient.delete<DeleteResponse>(
    `/api/v1/matching/${encodeURIComponent(analysisId)}`
  );
  return data;
}

export async function fetchSkillGaps(
  analysisId: string
): Promise<SkillGapResponse> {
  const { data } = await apiClient.get<SkillGapResponse>(
    `/api/v1/matching/${encodeURIComponent(analysisId)}/skill-gaps`
  );
  return data;
}

export async function generateAnalysisImprovement(
  analysisId: string
): Promise<ImprovementReportResponse> {
  const { data } = await apiClient.post<ImprovementReportResponse>(
    `/api/v1/improvements/analysis/${encodeURIComponent(analysisId)}`
  );
  return data;
}

export async function fetchAnalysisImprovement(
  analysisId: string
): Promise<ImprovementReportResponse> {
  const { data } = await apiClient.get<ImprovementReportResponse>(
    `/api/v1/improvements/analysis/${encodeURIComponent(analysisId)}`
  );
  return data;
}
