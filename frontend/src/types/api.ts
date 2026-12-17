export interface MatchWeights {
  skill: number;
  semantic: number;
  experience: number;
  coverage: number;
  education: number;
}

export interface User {
  id: string;
  email: string;
  full_name: string;
  company_name?: string | null;
  is_active: boolean;
  match_weights: MatchWeights;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface Job {
  id: string;
  user_id: string;
  title: string;
  department?: string | null;
  location?: string | null;
  employment_type: string;
  description: string;
  required_skills: string[];
  optional_skills: string[];
  min_experience_years: number;
  education_requirement?: string | null;
  structured_requirements: Record<string, unknown>;
  status: "active" | "closed" | "draft";
  applicant_count: number;
  shortlisted_count: number;
  created_at: string;
  updated_at: string;
}

export interface ExtractedSkill {
  id: string;
  skill_name: string;
  normalized_name: string;
  category: string;
  proficiency_level: string;
  years_used?: number | null;
  evidence_snippet?: string | null;
}

export interface CandidateMatchSummary {
  id: string;
  job_id: string;
  job_title?: string | null;
  overall_score: number;
  skill_score: number;
  semantic_score: number;
  experience_score: number;
  education_score: number;
  coverage_score: number;
  weights_used: Record<string, number>;
  matched_required_skills: string[];
  missing_required_skills: string[];
  matched_optional_skills: string[];
  explanation: string;
  evidence_citations: Array<{ skill: string; snippet: string }>;
  recruiter_override_score?: number | null;
  recruiter_decision: "pending" | "shortlisted" | "hold" | "declined";
  override_reason?: string | null;
  updated_at: string;
}

export interface CandidateListItem {
  id: string;
  resume_id: string;
  full_name: string;
  email?: string | null;
  phone?: string | null;
  location?: string | null;
  summary: string;
  total_experience_years: number;
  status: "new" | "shortlisted" | "reviewed" | "archived";
  skills: ExtractedSkill[];
  top_match?: CandidateMatchSummary | null;
  created_at: string;
}

export interface CandidateDetail extends CandidateListItem {
  education: Array<{ degree?: string; institution?: string; field_of_study?: string; graduation_year?: string }>;
  work_experience: Array<{ role?: string; company?: string; duration?: string; highlights?: string[] }>;
  projects: Array<{ name?: string; description?: string; technologies?: string[] }>;
  certifications: string[];
  recruiter_notes?: string | null;
  analyses: Array<{
    id: string;
    agent_pipeline_version: string;
    analysis_mode: string;
    strengths: string[];
    gaps_and_risks: string[];
    ai_disclaimer: string;
    created_at: string;
  }>;
  matches: CandidateMatchSummary[];
  original_filename?: string | null;
  raw_text_preview?: string | null;
  updated_at: string;
}

export interface ResumeUploadResult {
  filename: string;
  status: "processed" | "duplicate" | "failed";
  duplicate: boolean;
  resume_id?: string | null;
  candidate_id?: string | null;
  processing_job_id?: string | null;
  message: string;
}

export interface BatchUploadResponse {
  total_files: number;
  processed_count: number;
  duplicate_count: number;
  failed_count: number;
  results: ResumeUploadResult[];
}

export interface ProcessingJob {
  id: string;
  resume_id?: string | null;
  job_id?: string | null;
  task_type: string;
  status: string;
  progress: number;
  message: string;
  error_detail?: string | null;
  created_at: string;
  updated_at: string;
}

export interface CandidateCompareResponse {
  job_id?: string | null;
  job_title?: string | null;
  candidates: Array<{
    candidate_id: string;
    full_name: string;
    total_experience_years: number;
    education: Array<Record<string, string>>;
    projects_count: number;
    top_projects: string[];
    skills: string[];
    match_score?: number | null;
    effective_score?: number | null;
    matched_required_skills: string[];
    missing_required_skills: string[];
    explanation: string;
    recruiter_decision: string;
  }>;
  ai_comparison_summary: string;
  ai_disclaimer: string;
}

export interface RagQueryResponse {
  question: string;
  answer: string;
  mode: string;
  citations: Array<{
    candidate_id: string;
    candidate_name: string;
    resume_id: string;
    section_type: string;
    relevance_score: number;
    excerpt: string;
  }>;
  ai_disclaimer: string;
}

export interface RagStatus {
  indexed_chunks: number;
  indexed_candidates: number;
  embedding_backend: string;
  llm_backend: string;
}

export interface DashboardOverview {
  total_resumes_processed: number;
  active_jobs: number;
  total_jobs: number;
  total_candidates: number;
  shortlisted_candidates: number;
  average_match_score: number;
  candidates_per_job: Array<{
    job_id: string;
    title: string;
    status: string;
    applicants: number;
    shortlisted: number;
    avg_score: number;
  }>;
  processing_status_summary: Record<string, number>;
  recent_processing_jobs: Array<{
    id: string;
    status: string;
    progress: number;
    message: string;
    created_at: string;
  }>;
  recent_activity: Array<{
    id: string;
    action: string;
    resource_type: string;
    resource_id?: string | null;
    details: Record<string, unknown>;
    created_at: string;
  }>;
  top_skills: Array<{ skill: string; count: number }>;
  ai_provider_status: {
    llm_backend: string;
    embedding_backend: string;
  };
}

export interface InsightsResponse {
  total_candidates: number;
  total_matches: number;
  average_match_score: number;
  score_distribution: Array<{ range: string; count: number }>;
  top_candidate_skills: Array<{ skill: string; count: number }>;
  skill_supply_vs_demand: Array<{
    skill: string;
    demand_count: number;
    supply_count: number;
    gap: number;
  }>;
  decision_breakdown: Array<{ decision: string; count: number }>;
  responsible_ai_notice: string;
}
