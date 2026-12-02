import React, { useState, useEffect, useRef } from 'react';
import {
  Upload,
  FileText,
  AlertCircle,
  Trash2,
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
      } catch {
        setError('Failed to load open roles. Please verify the backend connection.');
      } finally {
        setLoadingJobs(false);
      }
    };

    fetchJobs();
  }, []);

  const addIncomingFiles = (incoming: File[]) => {
    setSelectedFiles((prev) => {
      const existingNames = new Set(prev.map((f) => `${f.name}-${f.size}`));
      const unique = incoming.filter((f) => !existingNames.has(`${f.name}-${f.size}`));
      return [...prev, ...unique];
    });
    setUploadResults(null);
    setError(null);
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files) {
      addIncomingFiles(Array.from(e.target.files));
      e.target.value = '';
    }
  };

  const handleDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      addIncomingFiles(Array.from(e.dataTransfer.files));
    }
  };

  const handleRemoveFile = (index: number) => {
    setSelectedFiles((prev) => prev.filter((_, i) => i !== index));
  };

  const handleClearAll = () => {
    setSelectedFiles([]);
    setUploadResults(null);
    setError(null);
  };

  const oversizedFiles = selectedFiles.filter((f) => f.size > MAX_FILE_SIZE_BYTES);

  const handleUpload = async () => {
    if (!selectedJob) {
      setError('Select a target role before uploading resumes.');
      return;
    }
    if (selectedFiles.length === 0) {
      setError('Select at least one PDF file to upload.');
      return;
    }
    if (oversizedFiles.length > 0) {
      setError(`Remove files larger than ${MAX_FILE_SIZE_MB} MB before uploading.`);
      return;
    }

    setUploading(true);
    setError(null);
    setUploadResults(null);

    try {
      const res = await uploadResumes(selectedJob.id, selectedFiles);
      setUploadResults(res);
      if (res.successful_count > 0) {
        setSelectedFiles([]);
      }
    } catch (err: any) {
      setError(
        err.response?.data?.detail ||
          err.message ||
          'An unexpected error occurred while uploading resumes.'
      );
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="page-container page-container-narrow">
      <div className="page-header-row">
        <div>
          <h1 className="page-title">Resume Intake</h1>
          <p className="page-subtitle">
            Batch-upload candidate PDFs to parse text, extract skills, and index them against a role.
          </p>
        </div>
      </div>

      {error && (
        <div className="alert alert-error">
          <AlertCircle size={16} />
          <span>{error}</span>
        </div>
      )}

      <div className="upload-card">
        <div className="upload-role-row">
          <div style={{ flex: 1, minWidth: '240px' }}>
            <label className="upload-field-label">Target Requisition</label>
            {loadingJobs ? (
              <div className="text-muted" style={{ fontSize: '13px' }}>
                Loading roles...
              </div>
            ) : jobs.length === 0 ? (
              <div className="alert alert-warning">
                <span>No open roles found. Create a role from Open Roles first.</span>
              </div>
            ) : (
              <select
                className="styled-select"
                style={{ width: '100%' }}
                value={selectedJob?.id || ''}
                onChange={(e) => {
                  const j = jobs.find((item) => item.id === Number(e.target.value));
                  if (j) onSelectJob(j);
                }}
              >
                {jobs.map((j) => (
                  <option key={j.id} value={j.id}>
                    {j.title} ({j.required_skills.length} required skills)
                  </option>
                ))}
              </select>
            )}
          </div>
          <div className="text-muted" style={{ fontSize: '12px' }}>
            Accepted: <span className="mono" style={{ color: 'var(--ink)' }}>.pdf</span> · Max{' '}
            {MAX_FILE_SIZE_MB} MB per file
          </div>
        </div>

        <div
          className="upload-dropzone"
          onClick={() => fileInputRef.current?.click()}
          onDragOver={(e) => e.preventDefault()}
          onDrop={handleDrop}
        >
          <input
            type="file"
            ref={fileInputRef}
            onChange={handleFileChange}
            multiple
            accept=".pdf"
            style={{ display: 'none' }}
          />
          <div className="dropzone-icon">
            <Upload size={18} />
          </div>
          <h3>Drop PDF resumes here, or click to browse</h3>
          <p>Duplicate applications and unreadable scanned PDFs are reported per file.</p>
        </div>

        {/* Selected Files Queue */}
        {selectedFiles.length > 0 && (
          <div className="file-list" style={{ marginTop: '4px' }}>
            <div className="upload-results-header">
              <span>
                Queued ({selectedFiles.length} file{selectedFiles.length === 1 ? '' : 's'})
              </span>
              <button
                className="link-btn"
                onClick={handleClearAll}
                disabled={uploading}
                style={{ color: 'var(--ink-muted)' }}
              >
                Clear queue
              </button>
            </div>

            {selectedFiles.map((file, idx) => {
              const isOversized = file.size > MAX_FILE_SIZE_BYTES;
              const sizeKB = Math.round(file.size / 1024);
              const sizeFormatted =
                sizeKB > 1024 ? `${(sizeKB / 1024).toFixed(2)} MB` : `${sizeKB} KB`;

              return (
                <div
                  key={`${file.name}-${idx}`}
                  className={`file-row ${isOversized ? 'file-row-error' : ''}`}
                >
                  <div className="file-row-left">
                    <FileText size={15} className="text-muted" />
                    <span className="file-row-name">{file.name}</span>
                    <span className="text-muted tabular">{sizeFormatted}</span>
                    {isOversized && (
                      <span className="file-error-tag">Exceeds {MAX_FILE_SIZE_MB} MB</span>
                    )}
                  </div>
                  <button
                    className="icon-btn icon-btn-danger"
                    onClick={() => handleRemoveFile(idx)}
                    disabled={uploading}
                    title="Remove file"
                  >
                    <Trash2 size={14} />
                  </button>
                </div>
              );
            })}

            <div style={{ display: 'flex', justifyContent: 'flex-end', paddingTop: '8px' }}>
              <button
                className="btn btn-primary"
                onClick={handleUpload}
                disabled={uploading || oversizedFiles.length > 0 || !selectedJob}
              >
                {uploading ? (
                  <>
                    <div className="spinner-sm" />
                    <span>Processing {selectedFiles.length} file(s)...</span>
                  </>
                ) : (
                  <span>
                    Upload &amp; Parse {selectedFiles.length} Resume
                    {selectedFiles.length === 1 ? '' : 's'}
                  </span>
                )}
              </button>
            </div>
          </div>
        )}

        {/* Per-File Batch Results */}
        {uploadResults && (
          <div className="file-list" style={{ paddingTop: '8px', borderTop: '1px solid var(--line)' }}>
            <div className="upload-results-header">
              <span>
                Batch Result · {uploadResults.successful_count} parsed,{' '}
                {uploadResults.failed_count} rejected
              </span>
              {selectedJob && uploadResults.successful_count > 0 && (
                <button
                  className="link-btn"
                  onClick={() => onNavigateToRankings(selectedJob)}
                >
                  View Candidate Rankings &rarr;
                </button>
              )}
            </div>

            {uploadResults.results.map((item, idx) => {
              const ok = item.status === 'success';
              return (
                <div key={`${item.filename}-${idx}`} className="file-row">
                  <div className="file-row-left">
                    <span className={`result-dot ${ok ? 'ok' : 'fail'}`} />
                    <span className="file-row-name">{item.filename}</span>
                    <span className="text-muted">
                      {ok
                        ? `${item.candidate_name || 'Candidate'} · ${item.text_length ?? 0} chars extracted`
                        : item.message}
                    </span>
                  </div>
                  <span
                    className={ok ? 'text-success' : 'text-danger'}
                    style={{ fontWeight: 500, flexShrink: 0 }}
                  >
                    {ok ? 'Parsed' : 'Rejected'}
                  </span>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
};
