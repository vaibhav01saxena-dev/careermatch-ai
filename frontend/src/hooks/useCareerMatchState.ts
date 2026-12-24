import { useCallback, useEffect, useRef, useState } from "react";
import { AxiosError } from "axios";
import type { ToastItem } from "../components/ToastContainer";
import {
  analyzeJobDescription,
  analyzeMatch,
  checkBackendHealth,
  deleteAnalysisById,
  deleteCurrentSession,
  deleteResumeById,
  ensurePublicSession,
  extractApiErrorMessage,
  extractResumeSkills,
  fetchAnalysisDetail,
  fetchAnalysisHistory,
  fetchAnalysisImprovement,
  fetchModelStatus,
  fetchResumeDetail,
  fetchResumes,
  fetchRootInfo,
  fetchSkillGaps,
  generateAnalysisImprovement,
  uploadResumePdf,
} from "../services/api";
import type {
  AnalysisHistoryItem,
  BackendConnectionStatus,
  HealthResponse,
  ImprovementReportResponse,
  JobAnalyzeRequest,
  JobAnalyzeResponse,
  MatchAnalyzeResponse,
  ModelStatusResponse,
  PageRoute,
  ResumeSummary,
  ResumeUploadResponse,
  RootResponse,
  SkillExtractionResponse,
  SkillGapResponse,
} from "../types/api";

export const PAGE_SIZE = 10;

export interface MissingSkillFrequency {
  skill: string;
  count: number;
}

const PAGE_STORAGE_KEY = "careermatch-active-page";
const ANALYSIS_STORAGE_KEY = "careermatch-active-analysis-id";

export function useCareerMatchState() {
  useEffect(() => {
    document.documentElement.classList.remove("dark");
    try {
      window.localStorage.removeItem("careermatch-theme");
    } catch {
      // Ignore storage restrictions
    }
  }, []);

  const [activePage, setActivePage] = useState<PageRoute>(() => {
    if (typeof window === "undefined") return "dashboard";
    const saved = window.sessionStorage.getItem(PAGE_STORAGE_KEY);
    if (
      saved === "dashboard" ||
      saved === "new-analysis" ||
      saved === "resumes" ||
      saved === "matching" ||
      saved === "history" ||
      saved === "settings"
    ) {
      return saved;
    }
    return "dashboard";
  });

  useEffect(() => {
    window.sessionStorage.setItem(PAGE_STORAGE_KEY, activePage);
  }, [activePage]);
  const [rootInfo, setRootInfo] = useState<RootResponse | null>(null);
  const [backendHealth, setBackendHealth] = useState<HealthResponse | null>(null);
  const [connectionStatus, setConnectionStatus] =
    useState<BackendConnectionStatus>("starting");
  const [healthError, setHealthError] = useState<string | null>(null);
  const [modelStatus, setModelStatus] = useState<ModelStatusResponse | null>(null);
  const [isCheckingModel, setIsCheckingModel] = useState<boolean>(false);
  const healthInFlightRef = useRef<Promise<void> | null>(null);

  const [resumeUpload, setResumeUpload] = useState<ResumeUploadResponse | null>(null);
  const [resumeSkills, setResumeSkills] = useState<SkillExtractionResponse | null>(null);
  const [resumes, setResumes] = useState<ResumeSummary[]>([]);
  const [totalResumes, setTotalResumes] = useState<number>(0);
  const [resumesPage, setResumesPage] = useState<number>(0);
  const [resumesSearch, setResumesSearch] = useState<string>("");
  const [isLoadingResumes, setIsLoadingResumes] = useState<boolean>(false);

  const [jobAnalysis, setJobAnalysis] = useState<JobAnalyzeResponse | null>(null);
  const [matchResult, setMatchResult] = useState<MatchAnalyzeResponse | null>(null);
  const [skillGaps, setSkillGaps] = useState<SkillGapResponse | null>(null);
  const [improvementReport, setImprovementReport] =
    useState<ImprovementReportResponse | null>(null);
  const [isGeneratingImprovement, setIsGeneratingImprovement] =
    useState<boolean>(false);

  const [history, setHistory] = useState<AnalysisHistoryItem[]>([]);
  const [totalHistory, setTotalHistory] = useState<number>(0);
  const [historyPage, setHistoryPage] = useState<number>(0);
  const [isLoadingHistory, setIsLoadingHistory] = useState<boolean>(false);
  const [frequentMissingSkills, setFrequentMissingSkills] = useState<
    MissingSkillFrequency[]
  >([]);

  const [historySearch, setHistorySearch] = useState<string>("");
  const [historyMethod, setHistoryMethod] = useState<string>("");
  const [historySortBy, setHistorySortBy] = useState<"created_at" | "combined_score">(
    "created_at"
  );
  const [historySortOrder, setHistorySortOrder] = useState<"asc" | "desc">("desc");

  const [uploadProgress, setUploadProgress] = useState<number>(0);
  const [isUploading, setIsUploading] = useState<boolean>(false);
  const [isAnalyzingJob, setIsAnalyzingJob] = useState<boolean>(false);
  const [isMatching, setIsMatching] = useState<boolean>(false);
  const [isLoadingGaps, setIsLoadingGaps] = useState<boolean>(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const dismissToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const addToast = useCallback(
    (type: ToastItem["type"], message: string) => {
      const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
      setToasts((prev) => [...prev, { id, type, message }]);
      window.setTimeout(() => {
        dismissToast(id);
      }, 3000);
    },
    [dismissToast]
  );

  const refreshModelStatus = useCallback(async () => {
    setIsCheckingModel(true);
    try {
      const status = await fetchModelStatus();
      setModelStatus(status);
    } catch {
      setModelStatus(null);
    } finally {
      setIsCheckingModel(false);
    }
  }, []);

  const refreshResumes = useCallback(
    async (page = resumesPage, search = resumesSearch) => {
      setIsLoadingResumes(true);
      try {
        const res = await fetchResumes({
          search: search.trim() || undefined,
          limit: PAGE_SIZE,
          offset: page * PAGE_SIZE,
        });
        setResumes(res.items);
        setTotalResumes(res.total);
      } catch (err) {
        setErrorMessage(extractApiErrorMessage(err));
      } finally {
        setIsLoadingResumes(false);
      }
    },
    [resumesPage, resumesSearch]
  );

  const computeFrequentMissing = useCallback(
    async (items: AnalysisHistoryItem[]) => {
      if (items.length === 0) {
        setFrequentMissingSkills([]);
        return;
      }
      try {
        const details = await Promise.all(
          items.slice(0, 5).map((item) => fetchAnalysisDetail(item.analysis_id))
        );
        const counts = new Map<string, number>();
        for (const detail of details) {
          for (const skill of detail.missing_skills) {
            counts.set(skill, (counts.get(skill) ?? 0) + 1);
          }
        }
        const sorted = Array.from(counts.entries())
          .map(([skill, count]) => ({ skill, count }))
          .sort((a, b) => b.count - a.count || a.skill.localeCompare(b.skill))
          .slice(0, 6);
        setFrequentMissingSkills(sorted);
      } catch {
        setFrequentMissingSkills([]);
      }
    },
    []
  );

  const refreshHistory = useCallback(
    async (overrides?: {
      page?: number;
      search?: string;
      scoring_method?: string;
      sort_by?: "created_at" | "combined_score";
      sort_order?: "asc" | "desc";
    }) => {
      const targetPage = overrides?.page ?? historyPage;
      setIsLoadingHistory(true);
      try {
        const res = await fetchAnalysisHistory({
          search: (overrides?.search ?? historySearch).trim() || undefined,
          scoring_method:
            (overrides?.scoring_method ?? historyMethod).trim() || undefined,
          sort_by: overrides?.sort_by ?? historySortBy,
          sort_order: overrides?.sort_order ?? historySortOrder,
          limit: PAGE_SIZE,
          offset: targetPage * PAGE_SIZE,
        });
        setHistory(res.items);
        setTotalHistory(res.total);
        void computeFrequentMissing(res.items);
      } catch (err) {
        setErrorMessage(extractApiErrorMessage(err));
      } finally {
        setIsLoadingHistory(false);
      }
    },
    [
      historyPage,
      historySearch,
      historyMethod,
      historySortBy,
      historySortOrder,
      computeFrequentMissing,
    ]
  );

  const refreshHealth = useCallback(async () => {
    if (healthInFlightRef.current) {
      return healthInFlightRef.current;
    }

    const run = (async () => {
      const retryDelaysMs = [0, 3000, 5000, 8000, 12000];
      setConnectionStatus("starting");
      setHealthError(null);

      let health: HealthResponse | null = null;
      let root: RootResponse | null = null;
      let lastError: unknown = null;

      for (let attempt = 0; attempt < retryDelaysMs.length; attempt++) {
        if (retryDelaysMs[attempt] > 0) {
          await new Promise((resolve) =>
            window.setTimeout(resolve, retryDelaysMs[attempt])
          );
        }
        try {
          const [h, r] = await Promise.all([
            checkBackendHealth(),
            fetchRootInfo(),
          ]);
          health = h;
          root = r;
          lastError = null;
          break;
        } catch (err) {
          lastError = err;
          const isTransient =
            err instanceof AxiosError &&
            (err.code === "ECONNABORTED" ||
              err.code === "ERR_NETWORK" ||
              (err.response?.status !== undefined &&
                [502, 503, 504].includes(err.response.status)));
          if (!isTransient || attempt === retryDelaysMs.length - 1) {
            break;
          }
        }
      }

      if (!health || !root) {
        setBackendHealth(null);
        setModelStatus(null);
        setConnectionStatus("unreachable");
        setHealthError(extractApiErrorMessage(lastError));
        return;
      }

      setBackendHealth(health);
      setRootInfo(root);
      setConnectionStatus("connected");
      setHealthError(null);
      if (health.demo_mode) {
        await ensurePublicSession();
      }
      await Promise.all([
        refreshModelStatus(),
        refreshResumes(0, ""),
        refreshHistory({ page: 0 }),
      ]);
      const savedAnalysisId = window.sessionStorage.getItem(ANALYSIS_STORAGE_KEY);
      if (savedAnalysisId && window.sessionStorage.getItem(PAGE_STORAGE_KEY) === "matching") {
        try {
          const [detail, gaps] = await Promise.all([
            fetchAnalysisDetail(savedAnalysisId),
            fetchSkillGaps(savedAnalysisId),
          ]);
          setMatchResult(detail);
          setSkillGaps(gaps);
          try {
            const resumeDetail = await fetchResumeDetail(detail.document_id);
            setResumeUpload({
              document_id: resumeDetail.document_id,
              original_filename: resumeDetail.original_filename,
              status:
                resumeDetail.processing_status === "ready" ||
                resumeDetail.processing_status === "failed" ||
                resumeDetail.processing_status === "processing"
                  ? resumeDetail.processing_status
                  : "ready",
              total_pages: resumeDetail.page_count,
              extracted_text: resumeDetail.extracted_text,
              pages: [],
              message: null,
              error: resumeDetail.error_message,
            });
            setResumeSkills({
              document_id: resumeDetail.document_id,
              total_skills: resumeDetail.extracted_skills.length,
              skills: resumeDetail.extracted_skills,
              categories: {},
              status: resumeDetail.processing_status,
            });
          } catch {
            // Ignore optional resume text restore failure
          }
          try {
            const existingReport = await fetchAnalysisImprovement(savedAnalysisId);
            setImprovementReport(existingReport);
          } catch {
            setImprovementReport(null);
          }
        } catch {
          window.sessionStorage.removeItem(ANALYSIS_STORAGE_KEY);
          setActivePage("dashboard");
        }
      }
    })();

    healthInFlightRef.current = run;
    try {
      await run;
    } finally {
      healthInFlightRef.current = null;
    }
  }, [refreshModelStatus, refreshResumes, refreshHistory]);

  useEffect(() => {
    void refreshHealth();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleUploadResume = useCallback(
    async (file: File) => {
      setErrorMessage(null);
      setIsUploading(true);
      setUploadProgress(0);
      try {
        const uploaded = await uploadResumePdf(file, setUploadProgress);
        setResumeUpload(uploaded);
        const extracted = await extractResumeSkills(uploaded.document_id);
        setResumeSkills(extracted);
        setResumesPage(0);
        await refreshResumes(0, resumesSearch);
        addToast("success", `Uploaded "${uploaded.original_filename}" successfully.`);
        return uploaded;
      } catch (err) {
        const msg = extractApiErrorMessage(err);
        setErrorMessage(msg);
        addToast("error", msg);
        return null;
      } finally {
        setIsUploading(false);
      }
    },
    [refreshResumes, resumesSearch, addToast]
  );

  const handleSelectResume = useCallback(
    async (documentId: string, navigateToAnalysis = true) => {
      setErrorMessage(null);
      try {
        const detail = await fetchResumeDetail(documentId);
        setResumeUpload({
          document_id: detail.document_id,
          original_filename: detail.original_filename,
          status: detail.processing_status as ResumeUploadResponse["status"],
          total_pages: detail.page_count,
          extracted_text: detail.extracted_text,
          pages: [],
          message: detail.error_message,
          error: null,
        });
        setResumeSkills({
          document_id: detail.document_id,
          total_skills: detail.extracted_skills.length,
          skills: detail.extracted_skills,
          categories: {},
          status: "completed",
        });
        if (navigateToAnalysis) {
          setActivePage("new-analysis");
        }
        addToast("info", `Selected resume "${detail.original_filename}".`);
      } catch (err) {
        const msg = extractApiErrorMessage(err);
        setErrorMessage(msg);
        addToast("error", msg);
      }
    },
    [addToast]
  );

  const handleDeleteResume = useCallback(
    async (documentId: string) => {
      setErrorMessage(null);
      try {
        await deleteResumeById(documentId);
        if (resumeUpload?.document_id === documentId) {
          setResumeUpload(null);
          setResumeSkills(null);
        }
        if (matchResult?.document_id === documentId) {
          setMatchResult(null);
          setSkillGaps(null);
          setImprovementReport(null);
        }
        await Promise.all([
          refreshResumes(resumesPage, resumesSearch),
          refreshHistory({ page: 0 }),
        ]);
        addToast("success", "Resume and associated analyses deleted.");
      } catch (err) {
        const msg = extractApiErrorMessage(err);
        setErrorMessage(msg);
        addToast("error", msg);
      }
    },
    [resumeUpload, matchResult, resumesPage, resumesSearch, refreshResumes, refreshHistory, addToast]
  );

  const handleAnalyzeJob = useCallback(
    async (payload: JobAnalyzeRequest) => {
      setErrorMessage(null);
      setIsAnalyzingJob(true);
      try {
        const result = await analyzeJobDescription(payload);
        setJobAnalysis(result);
        addToast("success", `Analyzed job "${result.title}".`);
        return result;
      } catch (err) {
        const msg = extractApiErrorMessage(err);
        setErrorMessage(msg);
        addToast("error", msg);
        return null;
      } finally {
        setIsAnalyzingJob(false);
      }
    },
    [addToast]
  );

  const handleRunMatch = useCallback(
    async (documentId?: string, jobId?: string) => {
      const targetDoc = documentId ?? resumeUpload?.document_id;
      const targetJob = jobId ?? jobAnalysis?.job_id;
      if (!targetDoc || !targetJob) {
        const msg =
          "Please upload or select a resume and analyze a job description first.";
        setErrorMessage(msg);
        addToast("error", msg);
        return null;
      }

      setErrorMessage(null);
      setIsMatching(true);
      try {
        const match = await analyzeMatch({
          document_id: targetDoc,
          job_id: targetJob,
        });
        setMatchResult(match);
        window.sessionStorage.setItem(ANALYSIS_STORAGE_KEY, match.analysis_id);
        setImprovementReport(null);

        setIsLoadingGaps(true);
        try {
          const gaps = await fetchSkillGaps(match.analysis_id);
          setSkillGaps(gaps);
        } finally {
          setIsLoadingGaps(false);
        }

        setHistoryPage(0);
        await refreshHistory({ page: 0 });
        setActivePage("matching");
        addToast("success", `Matching completed (${match.combined_score}%).`);
        return match;
      } catch (err) {
        const msg = extractApiErrorMessage(err);
        setErrorMessage(msg);
        addToast("error", msg);
        return null;
      } finally {
        setIsMatching(false);
      }
    },
    [resumeUpload, jobAnalysis, refreshHistory, addToast]
  );

  const handleOpenAnalysis = useCallback(
    async (analysisId: string) => {
      setErrorMessage(null);
      setIsLoadingGaps(true);
      try {
        const [detail, gaps] = await Promise.all([
          fetchAnalysisDetail(analysisId),
          fetchSkillGaps(analysisId),
        ]);
        setMatchResult(detail);
        window.sessionStorage.setItem(ANALYSIS_STORAGE_KEY, detail.analysis_id);
        setSkillGaps(gaps);
        try {
          const resumeDetail = await fetchResumeDetail(detail.document_id);
          setResumeUpload({
            document_id: resumeDetail.document_id,
            original_filename: resumeDetail.original_filename,
            status:
              resumeDetail.processing_status === "ready" ||
              resumeDetail.processing_status === "failed" ||
              resumeDetail.processing_status === "processing"
                ? resumeDetail.processing_status
                : "ready",
            total_pages: resumeDetail.page_count,
            extracted_text: resumeDetail.extracted_text,
            pages: [],
            message: null,
            error: resumeDetail.error_message,
          });
          setResumeSkills({
            document_id: resumeDetail.document_id,
            total_skills: resumeDetail.extracted_skills.length,
            skills: resumeDetail.extracted_skills,
            categories: {},
            status: resumeDetail.processing_status,
          });
        } catch {
          // Keep existing resume state if resume detail is unavailable
        }
        try {
          const existingReport = await fetchAnalysisImprovement(analysisId);
          setImprovementReport(existingReport);
        } catch {
          setImprovementReport(null);
        }
        setActivePage("matching");
      } catch (err) {
        const msg = extractApiErrorMessage(err);
        setErrorMessage(msg);
        addToast("error", msg);
      } finally {
        setIsLoadingGaps(false);
      }
    },
    [addToast]
  );

  const handleGenerateImprovement = useCallback(
    async (analysisId: string) => {
      setErrorMessage(null);
      setIsGeneratingImprovement(true);
      try {
        const report = await generateAnalysisImprovement(analysisId);
        setImprovementReport(report);
        addToast(
          "success",
          `Resume quality report ready (${report.overall_quality_score}%).`
        );
      } catch (err) {
        const msg = extractApiErrorMessage(err);
        setErrorMessage(msg);
        addToast("error", msg);
      } finally {
        setIsGeneratingImprovement(false);
      }
    },
    [addToast]
  );

  const handleDeleteAnalysis = useCallback(
    async (analysisId: string) => {
      setErrorMessage(null);
      try {
        await deleteAnalysisById(analysisId);
        if (matchResult?.analysis_id === analysisId) {
          setMatchResult(null);
          setSkillGaps(null);
          window.sessionStorage.removeItem(ANALYSIS_STORAGE_KEY);
        }
        await refreshHistory({ page: historyPage });
        addToast("success", "Analysis report deleted.");
      } catch (err) {
        const msg = extractApiErrorMessage(err);
        setErrorMessage(msg);
        addToast("error", msg);
      }
    },
    [matchResult, historyPage, refreshHistory, addToast]
  );

  const clearError = useCallback(() => setErrorMessage(null), []);

  const handleClearSessionData = useCallback(async () => {
    setErrorMessage(null);
    try {
      await deleteCurrentSession();
      window.sessionStorage.removeItem(ANALYSIS_STORAGE_KEY);
      setResumeUpload(null);
      setResumeSkills(null);
      setJobAnalysis(null);
      setMatchResult(null);
      setSkillGaps(null);
      setImprovementReport(null);
      await ensurePublicSession();
      setResumesPage(0);
      setHistoryPage(0);
      await Promise.all([refreshResumes(0, ""), refreshHistory({ page: 0 })]);
      addToast("success", "All personal session data deleted.");
    } catch (err) {
      const msg = extractApiErrorMessage(err);
      setErrorMessage(msg);
      addToast("error", msg);
    }
  }, [refreshResumes, refreshHistory, addToast]);

  return {
    activePage,
    setActivePage,
    rootInfo,
    backendHealth,
    connectionStatus,
    healthError,
    refreshHealth,
    modelStatus,
    isCheckingModel,
    refreshModelStatus,
    resumeUpload,
    resumeSkills,
    resumes,
    totalResumes,
    resumesPage,
    setResumesPage,
    resumesSearch,
    setResumesSearch,
    isLoadingResumes,
    refreshResumes,
    handleSelectResume,
    handleDeleteResume,
    jobAnalysis,
    matchResult,
    skillGaps,
    improvementReport,
    isGeneratingImprovement,
    handleGenerateImprovement,
    history,
    totalHistory,
    historyPage,
    setHistoryPage,
    isLoadingHistory,
    frequentMissingSkills,
    historySearch,
    setHistorySearch,
    historyMethod,
    setHistoryMethod,
    historySortBy,
    setHistorySortBy,
    historySortOrder,
    setHistorySortOrder,
    refreshHistory,
    uploadProgress,
    isUploading,
    isAnalyzingJob,
    isMatching,
    isLoadingGaps,
    errorMessage,
    clearError,
    toasts,
    dismissToast,
    handleUploadResume,
    handleAnalyzeJob,
    handleRunMatch,
    handleOpenAnalysis,
    handleDeleteAnalysis,
    handleClearSessionData,
  };
}
