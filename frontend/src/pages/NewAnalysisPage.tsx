import {
  useRef,
  useState,
  type ChangeEvent,
  type DragEvent,
  type FormEvent,
} from "react";
import {
  ArrowLeft,
  ArrowRight,
  Briefcase,
  Check,
  CheckCircle2,
  FileText,
  FileUp,
  Loader2,
  Play,
} from "lucide-react";
import { Badge } from "../components/Badge";
import { Card } from "../components/Card";
import type {
  ExtractedSkill,
  JobAnalyzeRequest,
  JobAnalyzeResponse,
  ResumeSummary,
  ResumeUploadResponse,
  SkillExtractionResponse,
} from "../types/api";

interface NewAnalysisPageProps {
  resumes: ResumeSummary[];
  resumeUpload: ResumeUploadResponse | null;
  resumeSkills: SkillExtractionResponse | null;
  jobAnalysis: JobAnalyzeResponse | null;
  uploadProgress: number;
  isUploading: boolean;
  isAnalyzingJob: boolean;
  isMatching: boolean;
  demoMode?: boolean;
  onUpload: (file: File) => Promise<ResumeUploadResponse | null>;
  onSelectExistingResume: (documentId: string) => Promise<void>;
  onAnalyzeJob: (payload: JobAnalyzeRequest) => Promise<JobAnalyzeResponse | null>;
  onRunMatch: (documentId?: string, jobId?: string) => Promise<unknown>;
}

const MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024;
const STEPS = [
  { id: 1, label: "Resume" },
  { id: 2, label: "Review Skills" },
  { id: 3, label: "Job Details" },
  { id: 4, label: "Run Match" },
] as const;

function classifyJobSkills(skills: ExtractedSkill[]) {
  const activeSkills = skills.filter(
    (s) => s.mention_context !== "not_required" && s.mention_context !== "negated"
  );
  const required: ExtractedSkill[] = [];
  const preferred: ExtractedSkill[] = [];
  const ambiguous: ExtractedSkill[] = [];
  const unspecified: ExtractedSkill[] = [];

  for (const skill of activeSkills) {
    if (skill.mention_context === "required") {
      required.push(skill);
    } else if (skill.mention_context === "preferred") {
      preferred.push(skill);
    } else if (skill.mention_context === "ambiguous") {
      ambiguous.push(skill);
    } else {
      unspecified.push(skill);
    }
  }
  return { activeSkills, required, preferred, ambiguous, unspecified };
}

function formatJobSkillsSummary(skills: ExtractedSkill[]): string {
  const { activeSkills, required, preferred, ambiguous, unspecified } =
    classifyJobSkills(skills);
  if (activeSkills.length === 0) {
    return "No recognized skills detected";
  }

  const parts: string[] = [];
  if (required.length > 0) {
    parts.push(
      `${required.length} required ${required.length === 1 ? "skill" : "skills"}`
    );
  }
  if (preferred.length > 0) {
    parts.push(
      `${preferred.length} preferred ${preferred.length === 1 ? "skill" : "skills"}`
    );
  }
  if (ambiguous.length > 0) {
    parts.push(
      `${ambiguous.length} ambiguous ${ambiguous.length === 1 ? "skill" : "skills"}`
    );
  }
  if (unspecified.length > 0) {
    const label = parts.length > 0 ? "other" : "detected";
    parts.push(
      `${unspecified.length} ${
        label === "other"
          ? `other ${unspecified.length === 1 ? "skill" : "skills"} detected`
          : `${unspecified.length === 1 ? "skill" : "skills"} detected`
      }`
    );
  }

  return parts.join(" · ");
}

export function NewAnalysisPage({
  resumes,
  resumeUpload,
  resumeSkills,
  jobAnalysis,
  uploadProgress,
  isUploading,
  isAnalyzingJob,
  isMatching,
  demoMode = false,
  onUpload,
  onSelectExistingResume,
  onAnalyzeJob,
  onRunMatch,
}: NewAnalysisPageProps) {
  const [step, setStep] = useState<number>(resumeUpload ? 2 : 1);
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);

  const [title, setTitle] = useState(jobAnalysis?.title ?? "");
  const [company, setCompany] = useState(jobAnalysis?.company ?? "");
  const [description, setDescription] = useState("");
  const [jobError, setJobError] = useState<string | null>(null);

  const validateAndUpload = async (file: File | undefined) => {
    if (!file || isUploading) return;
    setUploadError(null);
    if (!file.name.toLowerCase().endsWith(".pdf")) {
      setUploadError("Only PDF (.pdf) files are supported.");
      return;
    }
    if (file.size === 0) {
      setUploadError("The selected PDF file is empty.");
      return;
    }
    const maxBytes = demoMode ? 5 * 1024 * 1024 : MAX_FILE_SIZE_BYTES;
    const maxMbLabel = demoMode ? "5 MB" : "10 MB";
    if (file.size > maxBytes) {
      setUploadError(`File exceeds the ${maxMbLabel} maximum size limit.`);
      return;
    }

    const uploaded = await onUpload(file);
    if (uploaded) {
      setStep(2);
    }
  };

  const handleFileChange = (e: ChangeEvent<HTMLInputElement>) => {
    void validateAndUpload(e.target.files?.[0]);
    e.target.value = "";
  };

  const handleDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setIsDragging(false);
    void validateAndUpload(e.dataTransfer.files?.[0]);
  };

  const handleJobSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (isAnalyzingJob) return;
    setJobError(null);

    if (!title.trim()) {
      setJobError("Job title is required.");
      return;
    }
    if (!description.trim()) {
      setJobError("Job description text is required.");
      return;
    }

    const analyzed = await onAnalyzeJob({
      title: title.trim(),
      company: company.trim() || null,
      description: description.trim(),
    });
    if (analyzed) {
      setStep(4);
    }
  };

  const groupedJobSkills = jobAnalysis
    ? classifyJobSkills(jobAnalysis.extracted_skills)
    : null;

  return (
    <div className="space-y-6">
      {/* Header + Compact Stepper */}
      <div className="flex flex-col gap-4 border-b border-[var(--border-subtle)] pb-5 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <p className="eyebrow">Analysis Setup</p>
          <h1 className="mt-1 font-serif text-[32px] font-normal leading-[1.15] tracking-[-0.015em] text-[var(--text-primary)] sm:text-[36px]">
            Prepare Resume &amp; Role Comparison
          </h1>
          <p className="mt-1 text-[13.5px] text-[var(--text-secondary)]">
            Extract candidate skills from your PDF and pair them with a target
            job description.
          </p>
        </div>

        <ol className="grid grid-cols-2 gap-1.5 sm:flex sm:items-center">
          {STEPS.map((item) => {
            const active = step === item.id;
            const completed =
              (item.id === 1 && Boolean(resumeUpload) && step > 1) ||
              (item.id === 2 && Boolean(resumeUpload) && step > 2) ||
              (item.id === 3 && Boolean(jobAnalysis) && step > 3);
            const reachable =
              item.id === 1 ||
              (item.id === 2 && Boolean(resumeUpload)) ||
              (item.id === 3 && Boolean(resumeUpload)) ||
              (item.id === 4 && Boolean(resumeUpload) && Boolean(jobAnalysis));

            return (
              <li key={item.id}>
                <button
                  type="button"
                  disabled={!reachable}
                  onClick={() => reachable && setStep(item.id)}
                  className={`flex w-full items-center gap-2 rounded-md border px-2.5 py-1.5 text-[12px] font-medium transition-colors ${
                    active
                      ? "border-[var(--accent)] bg-[var(--accent-tint)] text-[var(--accent-on-tint)]"
                      : completed
                      ? "border-[var(--border-strong)] bg-[var(--bg-surface)] text-[var(--text-primary)]"
                      : "border-[var(--border-subtle)] bg-[var(--bg-surface)] text-[var(--text-muted)] disabled:cursor-not-allowed disabled:opacity-70"
                  }`}
                >
                  <span
                    className={`flex h-4 w-4 shrink-0 items-center justify-center rounded-[3px] text-[10px] font-semibold ${
                      active
                        ? "bg-[var(--accent)] text-white"
                        : completed
                        ? "bg-[var(--accent-tint)] text-[var(--accent)]"
                        : "bg-[var(--bg-elevated)] text-[var(--text-muted)]"
                    }`}
                  >
                    {completed ? <Check className="h-2.5 w-2.5" /> : item.id}
                  </span>
                  <span className="truncate">{item.label}</span>
                </button>
              </li>
            );
          })}
        </ol>
      </div>

      {/* Step 1: Upload or Select Existing Resume */}
      {step === 1 && (
        <div className="grid gap-6 lg:grid-cols-12">
          <Card className="p-5 lg:col-span-7">
            <h2 className="text-[14.5px] font-semibold text-[var(--text-primary)]">
              Upload Candidate Resume (PDF)
            </h2>
            <p className="mt-0.5 text-[12.5px] text-[var(--text-secondary)]">
              {demoMode
                ? "Max 5 MB · Max 10 pages · Processed on hosted backend in your private session."
                : "Max 10 MB · Max 20 pages · Extracts text and technical skills locally."}
            </p>

            <div
              onDragOver={(e) => {
                e.preventDefault();
                setIsDragging(true);
              }}
              onDragLeave={() => setIsDragging(false)}
              onDrop={handleDrop}
              className={`mt-4 flex flex-col items-center justify-center rounded-md border border-dashed px-6 py-10 text-center transition-colors ${
                isDragging
                  ? "border-[var(--accent)] bg-[var(--accent-tint)]/60"
                  : "border-[var(--border-strong)] bg-[var(--bg-canvas)]/55 hover:border-[var(--accent)]"
              }`}
            >
              <div className="flex h-10 w-10 items-center justify-center rounded-md bg-[var(--accent-tint)] text-[var(--accent)]">
                {isUploading ? (
                  <Loader2 className="h-5 w-5 animate-spin" />
                ) : (
                  <FileUp className="h-5 w-5" strokeWidth={1.75} />
                )}
              </div>
              <p className="mt-3 font-serif text-[22px] font-normal text-[var(--text-primary)]">
                Drop PDF resume here or browse
              </p>
              <p className="mt-0.5 text-[12px] text-[var(--text-muted)]">
                Text-based PDFs recommended for accurate extraction
              </p>

              <input
                ref={inputRef}
                type="file"
                accept=".pdf,application/pdf"
                onChange={handleFileChange}
                className="hidden"
              />
              <button
                type="button"
                disabled={isUploading}
                onClick={() => inputRef.current?.click()}
                className="mt-4 inline-flex h-9 items-center rounded-md bg-[var(--accent)] px-4 text-[13px] font-medium text-[var(--accent-ink)] transition-colors hover:bg-[var(--accent-hover)] disabled:opacity-50"
              >
                {isUploading ? "Uploading..." : "Select PDF File"}
              </button>

              {isUploading && (
                <div className="mt-5 w-full max-w-sm">
                  <div className="flex justify-between text-[11.5px] tabular-nums text-[var(--text-secondary)]">
                    <span>Uploading &amp; extracting...</span>
                    <span>{uploadProgress}%</span>
                  </div>
                  <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-[var(--bg-elevated)]">
                    <div
                      className="h-full bg-[var(--accent)] transition-all"
                      style={{ width: `${uploadProgress}%` }}
                    />
                  </div>
                </div>
              )}
            </div>

            {uploadError && (
              <p
                role="alert"
                className="mt-3 text-[13px] font-medium text-[var(--error)]"
              >
                {uploadError}
              </p>
            )}

            {demoMode && (
              <div
                data-testid="public-privacy-notice"
                className="mt-4 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-4 py-3 text-[12px] leading-relaxed text-[var(--text-secondary)]"
              >
                <p className="font-semibold text-[var(--text-primary)]">
                  Public Session Privacy Notice
                </p>
                <p className="mt-1">
                  Uploaded resumes are processed on the hosted backend and
                  temporarily stored under your private anonymous session. All
                  files and analysis records are scheduled for automatic
                  deletion after session expiration (60 minutes), and you can
                  manually delete your data anytime from the Resume Library or
                  Settings. Resume content is not sent to external generative AI
                  APIs; avoid uploading unnecessary sensitive personal
                  information.
                </p>
              </div>
            )}
          </Card>

          <Card className="overflow-hidden lg:col-span-5">
            <div className="border-b border-[var(--border-subtle)] px-5 py-3.5">
              <h3 className="text-[13.5px] font-semibold text-[var(--text-primary)]">
                Or Select Saved Resume
              </h3>
              <p className="mt-0.5 text-[12px] text-[var(--text-muted)]">
                Reuse a persisted document from your library
              </p>
            </div>
            {resumes.length === 0 ? (
              <p className="px-5 py-8 text-center text-[13px] text-[var(--text-secondary)]">
                No saved resumes available yet.
              </p>
            ) : (
              <div className="max-h-96 divide-y divide-[var(--border-subtle)] overflow-y-auto">
                {resumes.slice(0, 8).map((r) => (
                  <button
                    key={r.document_id}
                    type="button"
                    onClick={async () => {
                      await onSelectExistingResume(r.document_id);
                      setStep(2);
                    }}
                    className="flex w-full items-center justify-between gap-3 px-5 py-3 text-left transition-colors hover:bg-[var(--bg-canvas)]"
                  >
                    <div className="min-w-0">
                      <p className="truncate text-[13px] font-medium text-[var(--text-primary)]">
                        {r.original_filename}
                      </p>
                      <p className="mt-0.5 text-[12px] tabular-nums text-[var(--text-muted)]">
                        {r.page_count}p · {r.total_skills} skills
                        {r.is_sample ? " · Sample" : ""}
                      </p>
                    </div>
                    <span className="shrink-0 text-[12.5px] font-medium text-[var(--accent)]">
                      Use
                    </span>
                  </button>
                ))}
              </div>
            )}
          </Card>
        </div>
      )}

      {/* Step 2: Review Extracted Content & Skills */}
      {step === 2 && resumeUpload && (
        <div className="space-y-5">
          <Card className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-center gap-3">
              <CheckCircle2 className="h-4 w-4 shrink-0 text-[var(--success)]" />
              <div>
                <h2 className="text-[14.5px] font-semibold text-[var(--text-primary)]">
                  {resumeUpload.original_filename}
                </h2>
                <p className="text-[12px] text-[var(--text-muted)]">
                  Status: {resumeUpload.status} · Pages:{" "}
                  {resumeUpload.total_pages}
                </p>
              </div>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => setStep(1)}
                className="inline-flex h-8 items-center gap-1.5 rounded-md border border-[var(--border-strong)] bg-[var(--bg-surface)] px-3 text-[12.5px] font-medium text-[var(--text-primary)] transition-colors hover:bg-[var(--bg-elevated)]"
              >
                <ArrowLeft className="h-3.5 w-3.5" />
                <span>Change PDF</span>
              </button>
              <button
                type="button"
                onClick={() => setStep(3)}
                className="inline-flex h-8 items-center gap-1.5 rounded-md bg-[var(--accent)] px-3.5 text-[12.5px] font-medium text-[var(--accent-ink)] transition-colors hover:bg-[var(--accent-hover)]"
              >
                <span>Continue to Job Details</span>
                <ArrowRight className="h-3.5 w-3.5" />
              </button>
            </div>
          </Card>

          {resumeUpload.message && (
            <div className="rounded-md border border-[var(--warning-border)] bg-[var(--warning-tint)] px-4 py-2.5 text-[12.5px] text-[var(--warning-on-tint)]">
              {resumeUpload.message}
            </div>
          )}

          <div className="grid gap-6 lg:grid-cols-12">
            <div className="paper-sheet flex flex-col overflow-hidden rounded-lg lg:col-span-7">
              <div className="flex items-center gap-2 border-b border-[var(--border-subtle)] px-4 py-2.5">
                <FileText className="h-3.5 w-3.5 text-[var(--accent)]" />
                <span className="text-[12.5px] font-semibold text-[var(--text-primary)]">
                  Extracted Document Preview
                </span>
              </div>
              <pre className="max-h-[440px] overflow-y-auto whitespace-pre-wrap bg-[var(--bg-surface)] p-5 font-sans text-[13px] leading-[1.7] text-[var(--text-primary)]">
                {resumeUpload.extracted_text || "No extractable text found."}
              </pre>
            </div>

            <Card className="h-fit p-5 lg:col-span-5">
              <div className="flex items-center justify-between border-b border-[var(--border-subtle)] pb-2.5">
                <h3 className="text-[13.5px] font-semibold text-[var(--text-primary)]">
                  Extracted Skills ({resumeSkills?.total_skills ?? 0})
                </h3>
                <span className="text-[11.5px] text-[var(--text-muted)]">
                  Taxonomy match
                </span>
              </div>
              <div className="mt-3.5 flex flex-wrap gap-1.5">
                {resumeSkills && resumeSkills.skills.length > 0 ? (
                  resumeSkills.skills.map((s) => (
                    <Badge key={s.name} variant="slate">
                      {s.name} ({s.occurrences}x)
                    </Badge>
                  ))
                ) : (
                  <p className="text-[13px] text-[var(--text-secondary)]">
                    No recognized taxonomy skills detected.
                  </p>
                )}
              </div>
            </Card>
          </div>
        </div>
      )}

      {/* Step 3: Job Description Input */}
      {step === 3 && (
        <div className="grid gap-6 lg:grid-cols-12">
          <Card className="p-5 sm:p-6 lg:col-span-8">
            <form onSubmit={handleJobSubmit} className="space-y-4">
              <div className="flex items-center justify-between border-b border-[var(--border-subtle)] pb-3">
                <div className="flex items-center gap-2">
                  <Briefcase className="h-4 w-4 text-[var(--accent)]" />
                  <h2 className="text-[14.5px] font-semibold text-[var(--text-primary)]">
                    Target Job Description
                  </h2>
                </div>
                <button
                  type="button"
                  onClick={() => setStep(2)}
                  className="text-[12.5px] font-medium text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                >
                  &larr; Back to Skills
                </button>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label
                    htmlFor="wizard-job-title"
                    className="block text-[12px] font-semibold text-[var(--text-primary)]"
                  >
                    Job Title *
                  </label>
                  <input
                    id="wizard-job-title"
                    type="text"
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                    placeholder="e.g. Senior Python & ML Engineer"
                    className="mt-1.5 h-10 w-full rounded-md border border-[var(--border-strong)] bg-[var(--bg-surface)] px-3 text-[13.5px] text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:border-[var(--accent)] focus:outline-none"
                  />
                </div>
                <div>
                  <label
                    htmlFor="wizard-company"
                    className="block text-[12px] font-semibold text-[var(--text-primary)]"
                  >
                    Company Name (Optional)
                  </label>
                  <input
                    id="wizard-company"
                    type="text"
                    value={company}
                    onChange={(e) => setCompany(e.target.value)}
                    placeholder="e.g. Stripe"
                    className="mt-1.5 h-10 w-full rounded-md border border-[var(--border-strong)] bg-[var(--bg-surface)] px-3 text-[13.5px] text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:border-[var(--accent)] focus:outline-none"
                  />
                </div>
              </div>

              <div>
                <div className="flex items-center justify-between">
                  <label
                    htmlFor="wizard-description"
                    className="block text-[12px] font-semibold text-[var(--text-primary)]"
                  >
                    Job Description *
                  </label>
                  {description.trim() && (
                    <span className="text-[11.5px] tabular-nums text-[var(--text-muted)]">
                      {description.trim().split(/\s+/).length} words
                    </span>
                  )}
                </div>
                <textarea
                  id="wizard-description"
                  rows={8}
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Paste the full job description..."
                  className="mt-1.5 w-full rounded-md border border-[var(--border-strong)] bg-[var(--bg-canvas)]/60 p-3.5 text-[13.5px] leading-relaxed text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:border-[var(--accent)] focus:bg-[var(--bg-surface)] focus:outline-none"
                />
              </div>

              {jobError && (
                <p
                  role="alert"
                  className="text-[13px] font-medium text-[var(--error)]"
                >
                  {jobError}
                </p>
              )}

              <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
                <p className="text-[12px] text-[var(--text-muted)]">
                  Required, preferred, and not-required skills are parsed before
                  matching.
                </p>
                <button
                  type="submit"
                  disabled={isAnalyzingJob}
                  className="inline-flex h-10 items-center gap-2 rounded-md bg-[var(--accent)] px-5 text-[13.5px] font-medium text-[var(--accent-ink)] transition-colors hover:bg-[var(--accent-hover)] disabled:opacity-50"
                >
                  {isAnalyzingJob && (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  )}
                  <span>Analyze Job &amp; Continue</span>
                  <ArrowRight className="h-3.5 w-3.5" />
                </button>
              </div>
            </form>
          </Card>

          {resumeUpload && (
            <Card className="h-fit p-5 lg:col-span-4">
              <p className="eyebrow">Active Resume</p>
              <p className="mt-1.5 truncate text-[14px] font-semibold text-[var(--text-primary)]">
                {resumeUpload.original_filename}
              </p>
              <p className="mt-0.5 text-[12px] tabular-nums text-[var(--text-muted)]">
                {resumeSkills?.total_skills ?? 0} extracted skills
              </p>
              <div className="mt-3 flex flex-wrap gap-1.5">
                {resumeSkills?.skills.slice(0, 12).map((s) => (
                  <Badge key={s.name} variant="slate">
                    {s.name}
                  </Badge>
                ))}
              </div>
            </Card>
          )}
        </div>
      )}

      {/* Step 4: Confirm & Run AI Matching */}
      {step === 4 && resumeUpload && jobAnalysis && groupedJobSkills && (
        <Card className="mx-auto max-w-3xl space-y-5 p-6">
          <div className="flex items-center justify-between border-b border-[var(--border-subtle)] pb-3">
            <h2 className="font-serif text-[26px] font-normal leading-tight text-[var(--text-primary)]">
              Ready to Run AI Matching
            </h2>
            <button
              type="button"
              onClick={() => setStep(3)}
              className="text-[12.5px] font-medium text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            >
              &larr; Edit Job
            </button>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="rounded-md border border-[var(--border-subtle)] bg-[var(--bg-canvas)]/70 p-4">
              <p className="eyebrow">Selected Resume</p>
              <p className="mt-1.5 break-words text-[14px] font-semibold text-[var(--text-primary)]">
                {resumeUpload.original_filename}
              </p>
              <p className="mt-1 text-[12px] tabular-nums text-[var(--text-secondary)]">
                {resumeSkills?.total_skills ?? 0} extracted skills
              </p>
            </div>

            <div className="rounded-md border border-[var(--border-subtle)] bg-[var(--bg-canvas)]/70 p-4">
              <p className="eyebrow">Target Job</p>
              <p className="mt-1.5 break-words text-[14px] font-semibold text-[var(--text-primary)]">
                {jobAnalysis.title}
                {jobAnalysis.company ? ` — ${jobAnalysis.company}` : ""}
              </p>
              <p
                data-testid="job-skills-summary"
                className="mt-1 font-mono text-[12px] text-[var(--text-secondary)]"
              >
                {formatJobSkillsSummary(jobAnalysis.extracted_skills)}
              </p>
            </div>
          </div>

          {/* Transparent Required vs Preferred / Ambiguous Breakdown */}
          {groupedJobSkills.activeSkills.length > 0 && (
            <div className="grid gap-4 border-t border-[var(--border-subtle)] pt-4 sm:grid-cols-2">
              {groupedJobSkills.required.length > 0 && (
                <div>
                  <p className="text-[12px] font-semibold text-[var(--text-primary)]">
                    Required Skills (Essential)
                  </p>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {groupedJobSkills.required.map((s) => (
                      <Badge key={s.name} variant="emerald">
                        {s.name}
                      </Badge>
                    ))}
                  </div>
                </div>
              )}

              {groupedJobSkills.preferred.length > 0 && (
                <div>
                  <p className="text-[12px] font-semibold text-[var(--text-primary)]">
                    Preferred Skills (Optional)
                  </p>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {groupedJobSkills.preferred.map((s) => (
                      <Badge key={s.name} variant="slate">
                        {s.name}
                      </Badge>
                    ))}
                  </div>
                </div>
              )}

              {groupedJobSkills.ambiguous.length > 0 && (
                <div>
                  <p className="text-[12px] font-semibold text-[var(--text-primary)]">
                    Ambiguous Skills (Verify)
                  </p>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {groupedJobSkills.ambiguous.map((s) => (
                      <Badge key={s.name} variant="amber">
                        {s.name}
                      </Badge>
                    ))}
                  </div>
                </div>
              )}

              {groupedJobSkills.unspecified.length > 0 && (
                <div>
                  <p className="text-[12px] font-semibold text-[var(--text-primary)]">
                    Other Detected Skills
                  </p>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {groupedJobSkills.unspecified.map((s) => (
                      <Badge key={s.name} variant="slate">
                        {s.name}
                      </Badge>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}

          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[var(--border-subtle)] pt-4">
            <p className="text-[12px] text-[var(--text-muted)]">
              Generates similarity score, evidence highlights, and skill gap
              report.
            </p>
            <button
              type="button"
              disabled={isMatching}
              onClick={() =>
                void onRunMatch(resumeUpload.document_id, jobAnalysis.job_id)
              }
              className="inline-flex h-10 items-center gap-2 rounded-md bg-[var(--accent)] px-5 text-[13.5px] font-medium text-[var(--accent-ink)] transition-colors hover:bg-[var(--accent-hover)] disabled:opacity-50"
            >
              {isMatching ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Play className="h-3.5 w-3.5" />
              )}
              <span>{isMatching ? "Running Analysis..." : "Run AI Matching"}</span>
            </button>
          </div>
        </Card>
      )}
    </div>
  );
}
