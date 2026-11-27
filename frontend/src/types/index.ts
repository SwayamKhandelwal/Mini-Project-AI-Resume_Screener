export interface Job {
  id: number;
  title: string;
  description: string;
  required_skills: string[];
  created_at: string;
  application_count?: number;
}

export interface JobCreatePayload {
  title: string;
  description: string;
  required_skills: string[];
}

export interface CandidateRankingItem {
  application_id: number;
  candidate_id: number;
  candidate_name: string;
  candidate_email?: string | null;
  resume_path?: string | null;
  created_at: string;
  skill_score: number;
  semantic_score: number;
  similarity_score: number;
  final_score: number;
  rank: number;
  review_status: string;
  status: string;
  matched_skills: string[];
  missing_skills: string[];
  candidate_skills: string[];
}

export interface JobCandidateRankingResponse {
  job_id: number;
  job_title: string;
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  items: CandidateRankingItem[];
}

export interface ApplicationDetail {
  application_id: number;
  job_id: number;
  job_title: string;
  job_required_skills: string[];
  candidate_id: number;
  candidate_name?: string | null;
  candidate_email?: string | null;
  resume_path?: string | null;
  extracted_text?: string | null;
  skill_score: number;
  semantic_score: number;
  similarity_score: number;
  final_score: number;
  review_status: string;
  status: string;
  matched_skills: string[];
  missing_skills: string[];
  candidate_skills: string[];
  created_at: string;
}

export interface ApplicationStatusResponse {
  application_id: number;
  candidate_id: number;
  job_id: number;
  previous_status: string;
  status: string;
  message: string;
}

export interface ResumeUploadItemResult {
  filename: string;
  status: 'success' | 'failed';
  message: string;
  candidate_id?: number | null;
  candidate_name?: string | null;
  candidate_email?: string | null;
  application_id?: number | null;
  text_length?: number | null;
}

export interface ResumeUploadBatchResponse {
  job_id: number;
  total_received: number;
  successful_count: number;
  failed_count: number;
  results: ResumeUploadItemResult[];
}

export interface BackendHealth {
  status: string;
  service?: string;
  database?: {
    status: string;
    engine?: string;
    error?: string | null;
  };
  gemini_api_configured?: boolean;
  supported_formats?: string[];
  version?: string;
}
