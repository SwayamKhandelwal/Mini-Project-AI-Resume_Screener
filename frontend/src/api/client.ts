import axios from 'axios';
import {
  Job,
  JobCreatePayload,
  JobCandidateRankingResponse,
  ApplicationDetail,
  ApplicationStatusResponse,
  ResumeUploadBatchResponse,
  BackendHealth,
} from '../types';

// Configurable base URL: falls back to relative '/api' which Vite proxies to backend in dev
const RAW_API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || '').trim().replace(/\/+$/, '');

export const apiClient = axios.create({
  baseURL: RAW_API_BASE_URL ? `${RAW_API_BASE_URL}/api` : '/api',
  headers: {
    'Content-Type': 'application/json',
  },
});

// Jobs API
export const getJobs = async (): Promise<Job[]> => {
  const res = await apiClient.get<Job[]>('/jobs');
  return res.data;
};

export const getJobById = async (jobId: number): Promise<Job> => {
  const res = await apiClient.get<Job>(`/jobs/${jobId}`);
  return res.data;
};

export const createJob = async (payload: JobCreatePayload): Promise<Job> => {
  const res = await apiClient.post<Job>('/jobs', payload);
  return res.data;
};

export const deleteJob = async (jobId: number): Promise<{ message: string }> => {
  const res = await apiClient.delete<{ message: string }>(`/jobs/${jobId}`);
  return res.data;
};

// Resume Upload API
export const uploadResumes = async (
  jobId: number,
  files: File[]
): Promise<ResumeUploadBatchResponse> => {
  const formData = new FormData();
  files.forEach((file) => {
    formData.append('files', file);
  });

  const res = await apiClient.post<ResumeUploadBatchResponse>(
    `/jobs/${jobId}/resumes`,
    formData,
    {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    }
  );
  return res.data;
};

// Candidate Ranking & Filtering API
export const getRankedCandidates = async (
  jobId: number,
  params?: {
    page?: number;
    page_size?: number;
    min_score?: number;
    status?: string;
  }
): Promise<JobCandidateRankingResponse> => {
  const res = await apiClient.get<JobCandidateRankingResponse>(
    `/jobs/${jobId}/candidates`,
    { params }
  );
  return res.data;
};

export const recalculateJobScores = async (
  jobId: number
): Promise<void> => {
  await apiClient.post(`/jobs/${jobId}/match`);
};

// Applications & Recruiter Review API
export const getApplicationDetail = async (
  applicationId: number
): Promise<ApplicationDetail> => {
  const res = await apiClient.get<ApplicationDetail>(
    `/applications/${applicationId}`
  );
  return res.data;
};

export const updateApplicationStatus = async (
  applicationId: number,
  status: 'UNDER_REVIEW' | 'SHORTLISTED' | 'REJECTED' | 'APPLIED' | 'SCREENED'
): Promise<ApplicationStatusResponse> => {
  const res = await apiClient.patch<ApplicationStatusResponse>(
    `/applications/${applicationId}/status`,
    { status }
  );
  return res.data;
};

// Health Check API
export const checkHealth = async (): Promise<BackendHealth> => {
  const res = await apiClient.get<BackendHealth>('/health');
  return res.data;
};
