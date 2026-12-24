export type PageRoute =
  | "dashboard"
  | "new-analysis"
  | "resumes"
  | "matching"
  | "history"
  | "settings";

export type BackendConnectionStatus = "starting" | "connected" | "unreachable";

export interface RootResponse {
  name: string;
  version: string;
  status: string;
  demo_mode?: boolean;
}

export interface HealthResponse {
  status: string;
  api_status: string;
  demo_mode?: boolean;
}

export interface ModelStatusResponse {
  ready: boolean;
  model_name: string;
  semantic_available: boolean;
  backend: string | null;
  cached_locally: boolean;
  message: string;
}

export interface PageText {
  page_number: number;
  text: string;
  has_text: boolean;
}

export interface ResumeUploadResponse {
  document_id: string;
  original_filename: string;
  status: "uploaded" | "processing" | "ready" | "failed";
  total_pages: number;
  extracted_text: string;
  pages: PageText[];
  message: string | null;
  error: string | null;
}

export type SkillMentionContext =
  | "positive"
  | "negated"
  | "learning"
  | "required"
  | "preferred"
  | "not_required"
  | "ambiguous";

export interface ExtractedSkill {
  name: string;
  category: string;
  matched_text: string[];
  occurrences: number;
  pages: number[];
  mention_context?: SkillMentionContext;
  evidence_snippets?: string[];
}

export interface SkillExtractionResponse {
  document_id: string;
  total_skills: number;
  skills: ExtractedSkill[];
  categories: Record<string, string[]>;
  status: string;
}

export interface SessionStatusResponse {
  active: boolean;
  demo_mode: boolean;
  ttl_minutes: number;
  expires_at: string | null;
  resume_count: number;
  analysis_count: number;
}

export interface SessionDeleteResponse {
  status: string;
  deleted_resumes: number;
  deleted_jobs: number;
  deleted_analyses: number;
  deleted_reports: number;
}

export interface ResumeSummary {
  document_id: string;
  original_filename: string;
  page_count: number;
  total_skills: number;
  processing_status: string;
  is_sample?: boolean;
  created_at: string;
}

export interface ResumeListResponse {
  total: number;
  limit: number;
  offset: number;
  items: ResumeSummary[];
}

export interface ResumeDetailResponse {
  document_id: string;
  original_filename: string;
  page_count: number;
  extracted_text: string;
  extracted_skills: ExtractedSkill[];
  processing_status: string;
  error_message: string | null;
  created_at: string;
}

export interface JobAnalyzeRequest {
  title: string;
  company?: string | null;
  description: string;
}

export interface JobAnalyzeResponse {
  job_id: string;
  title: string;
  company: string | null;
  description_length: number;
  extracted_skills: ExtractedSkill[];
  status: string;
}

export interface MatchAnalyzeRequest {
  document_id: string;
  job_id: string;
}

export interface MatchAnalyzeResponse {
  analysis_id: string;
  document_id: string;
  job_id: string;
  tfidf_score: number;
  semantic_score: number | null;
  combined_score: number;
  scoring_method: string;
  semantic_available: boolean;
  fallback_warning: string | null;
  matching_skills: string[];
  missing_skills: string[];
  score_explanation: string;
  status: string;
}

export interface AnalysisHistoryItem {
  analysis_id: string;
  document_id: string;
  resume_filename: string;
  job_id: string;
  job_title: string;
  company: string | null;
  tfidf_score: number;
  semantic_score: number | null;
  combined_score: number;
  scoring_method: string;
  semantic_available: boolean;
  matching_skills_count: number;
  missing_skills_count: number;
  status: string;
  created_at: string;
}

export interface AnalysisHistoryListResponse {
  total: number;
  limit: number;
  offset: number;
  items: AnalysisHistoryItem[];
}

export interface AnalysisDetailResponse extends MatchAnalyzeResponse {
  resume_filename: string;
  job_title: string;
  company: string | null;
  created_at: string;
}

export interface PartialSkillMatch {
  required_skill: string;
  related_resume_skill: string;
  relationship: string;
}

export interface MissingSkillPriority {
  skill: string;
  priority: "High Priority" | "Medium Priority" | "Low Priority";
  reason: string;
}

export interface LearningSuggestion {
  skill: string;
  priority: "High Priority" | "Medium Priority" | "Low Priority";
  why_it_matters: string;
  suggested_topic: string;
  suggested_project: string;
}

export interface SkillGapResponse {
  analysis_id: string;
  document_id: string;
  job_id: string;
  matching_skills: string[];
  missing_skills: string[];
  partial_matches: PartialSkillMatch[];
  additional_skills: string[];
  categorized_skills: Record<string, Record<string, string[]>>;
  priority_classification: Record<string, string[]>;
  priority_details: MissingSkillPriority[];
  learning_suggestions: LearningSuggestion[];
  recommendations: string[];
  status: string;
}

export interface DeleteResponse {
  status: string;
  deleted_id: string;
}

export interface ScoreDimension {
  dimension: string;
  score: number;
  weight: number;
  weighted_contribution: number;
  reason: string;
}

export interface ImprovementRecommendation {
  priority: "High Priority" | "Medium Priority" | "Low Priority";
  problem: string;
  evidence: string;
  why_it_matters: string;
  suggested_action: string;
  section: string;
}

export interface BulletImprovement {
  original_bullet: string;
  suggested_bullet: string;
  reason: string;
  uses_placeholder: boolean;
}

export interface LearningRoadmapItem {
  step_order: number;
  skill: string;
  priority: "High Priority" | "Medium Priority" | "Low Priority";
  difficulty: string;
  estimated_duration: string;
  learning_objective: string;
  practical_exercise: string;
  mini_project: string;
}

export interface ImprovementReportResponse {
  report_id: string;
  resume_id: string;
  analysis_id: string | null;
  job_id: string | null;
  overall_quality_score: number;
  score_breakdown: ScoreDimension[];
  strengths: string[];
  weaknesses: string[];
  recommendations: ImprovementRecommendation[];
  bullet_improvements: BulletImprovement[];
  learning_roadmap: LearningRoadmapItem[];
  scoring_methodology: string;
  scoring_method: string;
  created_at: string;
}
