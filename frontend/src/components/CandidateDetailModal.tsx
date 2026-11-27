import React, { useState, useEffect } from 'react';
import {
  X,
  User,
  Mail,
  FileText,
  Calendar,
  CheckCircle2,
  XCircle,
  Eye,
  AlertCircle,
  Clock,
  ThumbsUp,
  ThumbsDown,
} from 'lucide-react';
import { getApplicationDetail, updateApplicationStatus } from '../api/client';
import { ApplicationDetail } from '../types';
import { ScoreBadge } from './ScoreBadge';

interface CandidateDetailModalProps {
  applicationId: number | null;
  onClose: () => void;
  onStatusUpdated?: (applicationId: number, newStatus: string) => void;
}

export const CandidateDetailModal: React.FC<CandidateDetailModalProps> = ({
  applicationId,
  onClose,
  onStatusUpdated,
}) => {
  const [detail, setDetail] = useState<ApplicationDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [updating, setUpdating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<'overview' | 'resume'>('overview');

  useEffect(() => {
    if (!applicationId) return;

    const fetchDetail = async () => {
      setLoading(true);
      setError(null);
      try {
        const data = await getApplicationDetail(applicationId);
        setDetail(data);
      } catch (err: any) {
        setError(err.response?.data?.detail || err.message || 'Failed to load candidate application details.');
      } finally {
        setLoading(false);
      }
    };

    fetchDetail();
  }, [applicationId]);

  if (!applicationId) return null;

  const handleStatusChange = async (
    newStatus: 'UNDER_REVIEW' | 'SHORTLISTED' | 'REJECTED'
  ) => {
    setUpdating(true);
    try {
      const res = await updateApplicationStatus(applicationId, newStatus);
      if (detail) {
        setDetail({
          ...detail,
          status: res.status,
          review_status: res.status,
        });
      }
      if (onStatusUpdated) {
        onStatusUpdated(applicationId, res.status);
      }
    } catch (err: any) {
      alert(err.response?.data?.detail || 'Failed to update review status.');
    } finally {
      setUpdating(false);
    }
  };

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-content modal-lg" onClick={(e) => e.stopPropagation()}>
        {/* Header */}
        <div className="modal-header">
          <div className="candidate-header-profile">
            <div className="avatar-circle">
              <User size={24} color="#a855f7" />
            </div>
            <div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                <h2 style={{ margin: 0 }}>
                  {detail?.candidate_name || `Candidate #${detail?.candidate_id || applicationId}`}
                </h2>
                {detail && (
                  <span className={`status-pill status-${detail.status.toLowerCase()}`}>
                    {detail.status}
                  </span>
                )}
              </div>
              <div className="candidate-submeta">
                {detail?.candidate_email && (
                  <span className="meta-item">
                    <Mail size={14} /> {detail.candidate_email}
                  </span>
                )}
                <span className="meta-item">
                  <Calendar size={14} /> Applied on{' '}
                  {detail?.created_at ? new Date(detail.created_at).toLocaleDateString() : 'N/A'}
                </span>
                <span className="meta-item">
                  <FileText size={14} /> For: <strong>{detail?.job_title}</strong>
                </span>
              </div>
            </div>
          </div>
          <button className="icon-close-btn" onClick={onClose}>
            <X size={20} />
          </button>
        </div>

        {/* Tab selector */}
        <div className="detail-tabs">
          <button
            className={`detail-tab ${activeTab === 'overview' ? 'active' : ''}`}
            onClick={() => setActiveTab('overview')}
          >
            Match Evaluation & Skills
          </button>
          <button
            className={`detail-tab ${activeTab === 'resume' ? 'active' : ''}`}
            onClick={() => setActiveTab('resume')}
          >
            Parsed Resume Content
          </button>
        </div>

        {loading ? (
          <div className="modal-loading-body">
            <div className="spinner" />
            <p>Loading candidate evaluation details...</p>
          </div>
        ) : error ? (
          <div className="alert alert-error" style={{ margin: '20px' }}>
            <AlertCircle size={18} />
            <span>{error}</span>
          </div>
        ) : detail ? (
          <div className="modal-body-scroll">
            {activeTab === 'overview' ? (
              <div className="evaluation-grid">
                {/* Score breakdown cards */}
                <div className="score-summary-grid">
                  <div className="score-card final-score-card">
                    <span className="score-card-label">Overall Match Score</span>
                    <div className="score-card-value">
                      <ScoreBadge score={detail.final_score} size="lg" />
                    </div>
                    <span className="score-card-hint">
                      Weighted: 60% Skills + 40% Semantic
                    </span>
                  </div>

                  <div className="score-card">
                    <span className="score-card-label">Skill Match Score</span>
                    <div className="score-card-value">
                      <ScoreBadge score={detail.skill_score} size="md" />
                    </div>
                    <span className="score-card-hint">
                      {detail.matched_skills.length} of {detail.job_required_skills.length} required
                    </span>
                  </div>

                  <div className="score-card">
                    <span className="score-card-label">Semantic Similarity</span>
                    <div className="score-card-value">
                      <ScoreBadge score={detail.semantic_score} size="md" />
                    </div>
                    <span className="score-card-hint">
                      Dense vector embeddings via all-MiniLM
                    </span>
                  </div>
                </div>

                {/* Skills breakdown */}
                <div className="skills-section">
                  <h3>Skills Match Breakdown</h3>
                  
                  <div className="skill-category-box matched-box">
                    <div className="skill-cat-title text-success">
                      <CheckCircle2 size={16} />
                      <span>Matched Required Skills ({detail.matched_skills.length})</span>
                    </div>
                    <div className="tag-cloud">
                      {detail.matched_skills.length > 0 ? (
                        detail.matched_skills.map((skill) => (
                          <span key={skill} className="skill-tag skill-matched">
                            ✓ {skill}
                          </span>
                        ))
                      ) : (
                        <span className="text-muted">No required skills were matched</span>
                      )}
                    </div>
                  </div>

                  <div className="skill-category-box missing-box">
                    <div className="skill-cat-title text-danger">
                      <XCircle size={16} />
                      <span>Missing Required Skills ({detail.missing_skills.length})</span>
                    </div>
                    <div className="tag-cloud">
                      {detail.missing_skills.length > 0 ? (
                        detail.missing_skills.map((skill) => (
                          <span key={skill} className="skill-tag skill-missing">
                            ✕ {skill}
                          </span>
                        ))
                      ) : (
                        <span className="text-success" style={{ fontSize: '13px' }}>
                          ✓ Full coverage! All required skills matched.
                        </span>
                      )}
                    </div>
                  </div>

                  {detail.candidate_skills && detail.candidate_skills.length > 0 && (
                    <div className="skill-category-box">
                      <div className="skill-cat-title text-muted">
                        <Eye size={16} />
                        <span>All Extracted Technical Skills ({detail.candidate_skills.length})</span>
                      </div>
                      <div className="tag-cloud">
                        {detail.candidate_skills.map((skill) => (
                          <span key={skill} className="skill-tag">
                            {skill}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              </div>
            ) : (
              <div className="resume-viewer-section">
                <div className="resume-viewer-header">
                  <span>Server File: <code>{detail.resume_path || 'Uploaded Document'}</code></span>
                  <span className="text-muted">Scanned with PyMuPDF</span>
                </div>
                {detail.extracted_text ? (
                  <pre className="resume-text-block">
                    {detail.extracted_text}
                  </pre>
                ) : (
                  <p className="text-muted" style={{ padding: '20px' }}>
                    No raw text extracted or stored for this candidate resume.
                  </p>
                )}
              </div>
            )}
          </div>
        ) : null}

        {/* Recruiter Review Actions */}
        <div className="modal-footer recruiter-actions-bar">
          <div className="recruiter-action-info">
            <strong>Recruiter Decision Controls:</strong>
            <span style={{ fontSize: '12px', opacity: 0.8, marginLeft: '8px' }}>
              Current Status: <code>{detail?.status || 'N/A'}</code>
            </span>
          </div>

          <div className="recruiter-buttons-group">
            <button
              type="button"
              className={`btn btn-review ${detail?.status === 'UNDER_REVIEW' ? 'btn-active' : ''}`}
              onClick={() => handleStatusChange('UNDER_REVIEW')}
              disabled={updating || detail?.status === 'UNDER_REVIEW'}
            >
              <Clock size={16} />
              <span>Mark Under Review</span>
            </button>

            <button
              type="button"
              className={`btn btn-shortlist ${detail?.status === 'SHORTLISTED' ? 'btn-active' : ''}`}
              onClick={() => handleStatusChange('SHORTLISTED')}
              disabled={updating || detail?.status === 'SHORTLISTED'}
            >
              <ThumbsUp size={16} />
              <span>Shortlist Candidate</span>
            </button>

            <button
              type="button"
              className={`btn btn-reject ${detail?.status === 'REJECTED' ? 'btn-active' : ''}`}
              onClick={() => handleStatusChange('REJECTED')}
              disabled={updating || detail?.status === 'REJECTED'}
            >
              <ThumbsDown size={16} />
              <span>Reject Candidate</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
