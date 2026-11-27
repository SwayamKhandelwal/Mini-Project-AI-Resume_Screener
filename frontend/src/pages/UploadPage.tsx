import React, { useState, useEffect, useRef } from 'react';
import {
  UploadCloud,
  FileText,
  CheckCircle2,
  XCircle,
  AlertCircle,
  Users,
  Briefcase,
  Trash2,
  ArrowRight,
  ShieldAlert,
} from 'lucide-react';
import { getJobs, uploadResumes } from '../api/client';
import { Job, ResumeUploadBatchResponse } from '../types';

interface UploadPageProps {
  selectedJob: Job | null;
  onSelectJob: (job: Job) => void;
  onNavigateToRankings: (job: Job) => void;
}

const MAX_FILE_SIZE_MB = 10;
const MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024;

export const UploadPage: React.FC<UploadPageProps> = ({
  selectedJob,
  onSelectJob,
  onNavigateToRankings,
}) => {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [loadingJobs, setLoadingJobs] = useState(true);
  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [uploadResults, setUploadResults] = useState<ResumeUploadBatchResponse | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const fetchJobs = async () => {
      setLoadingJobs(true);
      try {
        const data = await getJobs();
        setJobs(data);
        if (!selectedJob && data.length > 0) {
          onSelectJob(data[0]);
        }
      } catch (err: any) {
        setError('Failed to load job listings. Please check backend connection.');
      } finally {
        setLoadingJobs(false);
      }
    };

    fetchJobs();
  }, []);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files) {
      const incoming = Array.from(e.target.files);
      // Filter for PDF only
      const validPdfs = incoming.filter((f) => f.name.toLowerCase().endsWith('.pdf'));
      if (validPdfs.length < incoming.length) {
        alert('Only PDF documents (.pdf) are supported in this phase.');
      }
      setSelectedFiles((prev) => [...prev, ...validPdfs]);
      setUploadResults(null);
    }
  };

  const handleRemoveFile = (index: number) => {
    setSelectedFiles(selectedFiles.filter((_, i) => i !== index));
  };

  const handleClearAll = () => {
    setSelectedFiles([]);
    setUploadResults(null);
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  };

  // Check if any file exceeds maximum size limit
  const oversizedFiles = selectedFiles.filter((f) => f.size > MAX_FILE_SIZE_BYTES);

  const handleUpload = async () => {
    if (!selectedJob) {
      setError('Please select a target job opening before uploading resumes.');
      return;
    }

    if (selectedFiles.length === 0) {
      setError('Please choose at least one PDF resume file to upload.');
      return;
    }

    if (oversizedFiles.length > 0) {
      setError(`Some files exceed the maximum allowed size of ${MAX_FILE_SIZE_MB}MB. Please remove them.`);
      return;
    }

    setUploading(true);
    setError(null);
    setUploadResults(null);

    try {
      const result = await uploadResumes(selectedJob.id, selectedFiles);
      setUploadResults(result);
      setSelectedFiles([]);
      if (fileInputRef.current) {
        fileInputRef.current.value = '';
      }
    } catch (err: any) {
      const msg = err.response?.data?.detail || err.message || 'Error occurred during resume upload.';
      setError(typeof msg === 'string' ? msg : JSON.stringify(msg));
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="page-container">
      <div className="page-header-row">
        <div>
          <h2 className="page-title">Batch Resume Upload & Ingestion</h2>
          <p className="page-subtitle">
            Upload multiple PDF candidate resumes. The backend extracts text using PyMuPDF, normalizes skills, and indexes semantic vectors.
          </p>
        </div>
      </div>

      {error && (
        <div className="alert alert-error">
          <AlertCircle size={18} />
          <span>{error}</span>
        </div>
      )}

      {/* Target Job Selection */}
      <div className="filter-card upload-job-selector-card">
        <div className="job-selector-header">
          <Briefcase size={20} color="#a855f7" />
          <div>
            <strong>Target Job Requisition:</strong>
            <p className="text-muted" style={{ fontSize: '13px' }}>
              Resumes uploaded here will be screened and ranked against this role's requirements.
            </p>
          </div>
        </div>

        {loadingJobs ? (
          <div className="text-muted">Loading available jobs...</div>
        ) : jobs.length === 0 ? (
          <div className="alert alert-warning" style={{ margin: 0 }}>
            <span>No jobs created yet. Please create a job from the Jobs Dashboard first.</span>
          </div>
        ) : (
          <select
            className="styled-select"
            value={selectedJob?.id || ''}
            onChange={(e) => {
              const j = jobs.find((item) => item.id === Number(e.target.value));
              if (j) onSelectJob(j);
            }}
          >
            {jobs.map((j) => (
              <option key={j.id} value={j.id}>
                {j.title} (ID #{j.id}) — {j.required_skills.join(', ')}
              </option>
            ))}
          </select>
        )}
      </div>

      {/* File Upload Drop Area */}
      <div className="upload-dropzone-container">
        <div
          className="upload-dropzone"
          onClick={() => fileInputRef.current?.click()}
        >
          <input
            type="file"
            ref={fileInputRef}
            onChange={handleFileChange}
            multiple
            accept=".pdf"
            style={{ display: 'none' }}
          />
          <div className="dropzone-icon-circle">
            <UploadCloud size={32} color="#a855f7" />
          </div>
          <h3>Select PDF Resumes for Ingestion</h3>
          <p className="text-muted">
            Click to browse or drag and drop multiple PDF files. Maximum size: <strong>10MB</strong> per file.
          </p>
          <span className="btn btn-secondary btn-sm" style={{ marginTop: '10px' }}>
            Choose Files
          </span>
        </div>
      </div>

      {/* Selected Files List */}
      {selectedFiles.length > 0 && (
        <div className="selected-files-panel">
          <div className="selected-files-header">
            <h4>
              Selected Resumes ({selectedFiles.length} file{selectedFiles.length > 1 ? 's' : ''})
            </h4>
            <button className="btn btn-sm btn-secondary" onClick={handleClearAll} disabled={uploading}>
              Clear All
            </button>
          </div>

          <div className="file-items-list">
            {selectedFiles.map((file, idx) => {
              const isOversized = file.size > MAX_FILE_SIZE_BYTES;
              const sizeKB = Math.round(file.size / 1024);
              const sizeFormatted = sizeKB > 1024 ? `${(sizeKB / 1024).toFixed(2)} MB` : `${sizeKB} KB`;

              return (
                <div key={`${file.name}-${idx}`} className={`file-item-card ${isOversized ? 'file-item-error' : ''}`}>
                  <FileText size={20} color={isOversized ? '#ef4444' : '#a855f7'} />
                  <div className="file-item-details">
                    <span className="file-item-name">{file.name}</span>
                    <span className="file-item-size text-muted">{sizeFormatted}</span>
                  </div>
                  {isOversized && (
                    <span className="file-error-badge">
                      <ShieldAlert size={14} /> Exceeds 10MB
                    </span>
                  )}
                  <button
                    className="icon-remove-btn"
                    onClick={() => handleRemoveFile(idx)}
                    disabled={uploading}
                    title="Remove File"
                  >
                    <Trash2 size={16} />
                  </button>
                </div>
              );
            })}
          </div>

          <div className="upload-actions-bar">
            <button
              className="btn btn-primary btn-lg"
              onClick={handleUpload}
              disabled={uploading || oversizedFiles.length > 0 || !selectedJob}
            >
              {uploading ? (
                <>
                  <div className="spinner-sm" />
                  <span>Parsing and Indexing Resumes...</span>
                </>
              ) : (
                <>
                  <UploadCloud size={18} />
                  <span>Upload & Screen {selectedFiles.length} Resume{selectedFiles.length > 1 ? 's' : ''}</span>
                </>
              )}
            </button>
          </div>
        </div>
      )}

      {/* Upload Results Summary & Per-file Details */}
      {uploadResults && (
        <div className="upload-results-panel">
          <div className="upload-results-banner">
            <div>
              <h3>Processing Completed for Job #{uploadResults.job_id}</h3>
              <p className="text-muted">
                Received: <strong>{uploadResults.total_received}</strong> | 
                Successful: <strong className="text-success">{uploadResults.successful_count}</strong> | 
                Failed: <strong className="text-danger">{uploadResults.failed_count}</strong>
              </p>
            </div>
            {selectedJob && (
              <button
                className="btn btn-primary"
                onClick={() => onNavigateToRankings(selectedJob)}
              >
                <span>View Candidate Rankings</span>
                <ArrowRight size={16} />
              </button>
            )}
          </div>

          <div className="results-grid">
            {uploadResults.results.map((res, index) => (
              <div
                key={`${res.filename}-${index}`}
                className={`result-item-card ${res.status === 'success' ? 'result-success' : 'result-failed'}`}
              >
                <div className="result-header">
                  {res.status === 'success' ? (
                    <CheckCircle2 size={18} color="#22c55e" />
                  ) : (
                    <XCircle size={18} color="#ef4444" />
                  )}
                  <strong className="result-filename">{res.filename}</strong>
                  <span className={`result-status-badge ${res.status}`}>
                    {res.status.toUpperCase()}
                  </span>
                </div>

                <p className="result-msg">{res.message}</p>

                {res.candidate_name && (
                  <div className="result-candidate-info">
                    <span>Identified Candidate: <strong>{res.candidate_name}</strong></span>
                    {res.candidate_email && <span className="text-muted">({res.candidate_email})</span>}
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
