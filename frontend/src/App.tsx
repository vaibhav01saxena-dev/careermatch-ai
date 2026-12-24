import { lazy, Suspense } from "react";
import { ErrorBoundary } from "./components/ErrorBoundary";
import { SkeletonRows } from "./components/Skeleton";
import { ToastContainer } from "./components/ToastContainer";
import { useCareerMatchState } from "./hooks/useCareerMatchState";
import { DashboardLayout } from "./layouts/DashboardLayout";

const DashboardPage = lazy(() =>
  import("./pages/DashboardPage").then((m) => ({ default: m.DashboardPage }))
);
const NewAnalysisPage = lazy(() =>
  import("./pages/NewAnalysisPage").then((m) => ({ default: m.NewAnalysisPage }))
);
const MatchingResultsPage = lazy(() =>
  import("./pages/MatchingResultsPage").then((m) => ({
    default: m.MatchingResultsPage,
  }))
);
const ResumeLibraryPage = lazy(() =>
  import("./pages/ResumeLibraryPage").then((m) => ({
    default: m.ResumeLibraryPage,
  }))
);
const HistoryPage = lazy(() =>
  import("./pages/HistoryPage").then((m) => ({ default: m.HistoryPage }))
);
const SettingsPage = lazy(() =>
  import("./pages/SettingsPage").then((m) => ({ default: m.SettingsPage }))
);

export function App() {
  const state = useCareerMatchState();

  return (
    <ErrorBoundary>
      <DashboardLayout
        activePage={state.activePage}
        onNavigate={state.setActivePage}
        backendHealth={state.backendHealth}
        connectionStatus={state.connectionStatus}
        healthError={state.healthError}
        modelStatus={state.modelStatus}
        isCheckingModel={state.isCheckingModel}
        onRefreshModelStatus={() => void state.refreshModelStatus()}
        onRetryConnection={() => void state.refreshHealth()}
        errorMessage={state.errorMessage}
        onClearError={state.clearError}
      >
        <Suspense fallback={<SkeletonRows count={4} />}>
          {state.activePage === "dashboard" && (
            <DashboardPage
              totalResumes={state.totalResumes}
              totalHistory={state.totalHistory}
              resumes={state.resumes}
              history={state.history}
              frequentMissingSkills={state.frequentMissingSkills}
              isUploading={state.isUploading}
              demoMode={Boolean(state.backendHealth?.demo_mode)}
              onNavigate={state.setActivePage}
              onUploadFromWorkspace={async (file) => {
                const uploaded = await state.handleUploadResume(file);
                if (uploaded) {
                  state.setActivePage("new-analysis");
                }
              }}
              onSelectResume={(id) => state.handleSelectResume(id, true)}
              onOpenAnalysis={state.handleOpenAnalysis}
            />
          )}
          {state.activePage === "new-analysis" && (
            <NewAnalysisPage
              resumes={state.resumes}
              resumeUpload={state.resumeUpload}
              resumeSkills={state.resumeSkills}
              jobAnalysis={state.jobAnalysis}
              uploadProgress={state.uploadProgress}
              isUploading={state.isUploading}
              isAnalyzingJob={state.isAnalyzingJob}
              isMatching={state.isMatching}
              demoMode={Boolean(state.backendHealth?.demo_mode)}
              onUpload={state.handleUploadResume}
              onSelectExistingResume={(id) =>
                state.handleSelectResume(id, false)
              }
              onAnalyzeJob={state.handleAnalyzeJob}
              onRunMatch={state.handleRunMatch}
            />
          )}
          {state.activePage === "resumes" && (
            <ResumeLibraryPage
              resumes={state.resumes}
              totalResumes={state.totalResumes}
              page={state.resumesPage}
              search={state.resumesSearch}
              isLoadingResumes={state.isLoadingResumes}
              demoMode={Boolean(state.backendHealth?.demo_mode)}
              onSearchChange={state.setResumesSearch}
              onSearchSubmit={(q) => {
                state.setResumesPage(0);
                void state.refreshResumes(0, q);
              }}
              onPageChange={(nextPage) => {
                state.setResumesPage(nextPage);
                void state.refreshResumes(nextPage, state.resumesSearch);
              }}
              onSelectResume={(id) => state.handleSelectResume(id, true)}
              onDeleteResume={state.handleDeleteResume}
              onClearSessionData={state.handleClearSessionData}
              onGoToUpload={() => state.setActivePage("new-analysis")}
            />
          )}
          {state.activePage === "matching" && (
            <MatchingResultsPage
              matchResult={state.matchResult}
              skillGaps={state.skillGaps}
              resumeUpload={state.resumeUpload}
              resumeSkills={state.resumeSkills}
              jobAnalysis={state.jobAnalysis}
              improvementReport={state.improvementReport}
              isLoadingGaps={state.isLoadingGaps}
              isGeneratingImprovement={state.isGeneratingImprovement}
              onGenerateImprovement={(id) =>
                void state.handleGenerateImprovement(id)
              }
              onNavigate={state.setActivePage}
            />
          )}
          {state.activePage === "history" && (
            <HistoryPage
              history={state.history}
              totalHistory={state.totalHistory}
              page={state.historyPage}
              isLoadingHistory={state.isLoadingHistory}
              search={state.historySearch}
              methodFilter={state.historyMethod}
              sortBy={state.historySortBy}
              sortOrder={state.historySortOrder}
              onSearchChange={state.setHistorySearch}
              onMethodFilterChange={state.setHistoryMethod}
              onSortByChange={state.setHistorySortBy}
              onSortOrderChange={state.setHistorySortOrder}
              onPageChange={(nextPage) => {
                state.setHistoryPage(nextPage);
                void state.refreshHistory({ page: nextPage });
              }}
              onApplyFilters={() => {
                state.setHistoryPage(0);
                void state.refreshHistory({ page: 0 });
              }}
              onOpenAnalysis={state.handleOpenAnalysis}
              onDeleteAnalysis={state.handleDeleteAnalysis}
              onNavigate={state.setActivePage}
            />
          )}
          {state.activePage === "settings" && (
            <SettingsPage
              rootInfo={state.rootInfo}
              backendHealth={state.backendHealth}
              connectionStatus={state.connectionStatus}
              healthError={state.healthError}
              modelStatus={state.modelStatus}
              isCheckingModel={state.isCheckingModel}
              demoMode={Boolean(state.backendHealth?.demo_mode)}
              onRefreshHealth={() => void state.refreshHealth()}
              onRefreshModel={() => void state.refreshModelStatus()}
              onClearSessionData={state.handleClearSessionData}
            />
          )}
        </Suspense>
      </DashboardLayout>
      <ToastContainer toasts={state.toasts} onDismiss={state.dismissToast} />
    </ErrorBoundary>
  );
}

export default App;
