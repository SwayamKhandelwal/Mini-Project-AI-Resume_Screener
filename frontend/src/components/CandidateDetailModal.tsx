import React, { useState, useEffect } from 'react';
import {
  X,
  Mail,
  Calendar,
  Briefcase,
  AlertCircle,
} from 'lucide-react';
import { getApplicationDetail, updateApplicationStatus } from '../api/client';
import { ApplicationDetail } from '../types';

interface CandidateDetailModalProps {
  applicationId: number | null;
  onClose: () => void;
  onStatusUpdated?: (applicationId: number, newStatus: string) => void;
}

const formatStatusLabel = (status: string) =>
  status
    .toLowerCase()
    .split('_')
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(' ');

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
      setActiveTab('overview');
      try {
        const data = await getApplicationDetail(applicationId);
        setDetail(data);
      } catch (err: any) {
        setError(
          err.response?.data?.detail ||
            err.message ||
            'Failed to load candidate evaluation details.'
        );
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
      alert(err.response?.data?.detail || 'Failed to update review stage.');
    } finally {
      setUpdating(false);
    }
  };

  return (
    <div className="drawer-overlay" onClick={onClose}>
      <div className="drawer-panel" onClick={(e) => e.stopPropagation()}>
        {/* Header */}
        <div className="drawer-header">
          <div>
            <div className="drawer-title-row">
              <h2>
                {detail?.candidate_name || `Candidate #${detail?.candidate_id || applicationId}`}
              </h2>
              {detail && (
                <span className={`status-pill status-${detail.status.toLowerCase()}`}>
                  {formatStatusLabel(detail.status)}
                </span>
              )}
            </div>
            <div className="drawer-meta">
              {detail?.candidate_email && (
                <span className="drawer-meta-item">
                  <Mail size={13} /> {detail.candidate_email}
                </span>
              )}
              {detail?.created_at && (
                <span className="drawer-meta-item">
                  <Calendar size={13} />{' '}
                  {new Date(detail.created_at).toLocaleDateString(undefined, {
                    month: 'short',
                    day: 'numeric',
                    year: 'numeric',
                  })}
                </span>
              )}
              {detail?.job_title && (
                <span className="drawer-meta-item">
                  <Briefcase size={13} /> {detail.job_title}
                </span>
              )}
            </div>
          </div>
          <button className="icon-btn" onClick={onClose} aria-label="Close drawer">
            <X size={18} />
          </button>
        </div>

        {/* Tabs */}
        <div className="drawer-tabs">
          <button
            className={`drawer-tab ${activeTab === 'overview' ? 'active' : ''}`}
            onClick={() => setActiveTab('overview')}
          >
            Evaluation &amp; Skills
          </button>
          <button
            className={`drawer-tab ${activeTab === 'resume' ? 'active' : ''}`}
            onClick={() => setActiveTab('resume')}
          >
            Parsed Resume
          </button>
        </div>

        {/* Body */}
        {loading ? (
          <div className="loading-state">
            <div className="spinner" />
            <p>Loading candidate evaluation...</p>
          </div>
        ) : error ? (
          <div className="alert alert-error" style={{ margin: '20px 24px' }}>
            <AlertCircle size={16} />
            <span>{error}</span>
          </div>
        ) : detail ? (
          <div className="drawer-body">
            {activeTab === 'overview' ? (
              <>
                <div className="score-summary-grid">
                  <div className="score-metric-box">
                    <div className="score-metric-label">Overall Match</div>
                    <div className="score-metric-val">
                      {(Math.round(detail.final_score * 10) / 10).toFixed(1)}%
                    </div>
                    <div className="score-metric-hint">60% skill · 40% semantic</div>
                  </div>

                  <div className="score-metric-box">
                    <div className="score-metric-label">Skill Coverage</div>
                    <div className="score-metric-val">
                      {Math.round(detail.skill_score)}%
                    </div>
                    <div className="score-metric-hint">
                      {detail.matched_skills.length} of {detail.job_required_skills.length} required
                    </div>
                  </div>

                  <div className="score-metric-box">
                    <div className="score-metric-label">Semantic Fit</div>
                    <div className="score-metric-val">
                      {(Math.round(detail.semantic_score * 10) / 10).toFixed(1)}%
                    </div>
                    <div className="score-metric-hint">MiniLM cosine</div>
                  </div>
                </div>

                <div>
                  <div className="drawer-section-title">
                    Matched Required Skills ({detail.matched_skills.length})
                  </div>
                  <div className="tag-cloud">
                    {detail.matched_skills.length > 0 ? (
                      detail.matched_skills.map((skill) => (
                        <span key={skill} className="skill-tag skill-matched">
                          ✓ {skill}
                        </span>
                      ))
                    ) : (
                      <span className="text-muted" style={{ fontSize: '12.5px' }}>
                        No required skills matched.
                      </span>
                    )}
                  </div>
                </div>

                <div>
                  <div className="drawer-section-title">
                    Missing Required Skills ({detail.missing_skills.length})
                  </div>
                  <div className="tag-cloud">
                    {detail.missing_skills.length > 0 ? (
                      detail.missing_skills.map((skill) => (
                        <span key={skill} className="skill-tag skill-missing">
                          × {skill}
                        </span>
                      ))
                    ) : (
                      <span className="text-success" style={{ fontSize: '12.5px' }}>
                        All required skills matched.
                      </span>
                    )}
                  </div>
                </div>

                {detail.candidate_skills && detail.candidate_skills.length > 0 && (
                  <div>
                    <div className="drawer-section-title">
                      All Extracted Skills ({detail.candidate_skills.length})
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
              </>
            ) : (
              <div>
                <div className="resume-meta-bar">
                  <span>
                    File:{' '}
                    <code className="mono" style={{ color: 'var(--ink)' }}>
                      {detail.resume_path || 'Uploaded PDF'}
                    </code>
                  </span>
                  <span>Extracted via PyMuPDF</span>
                </div>
                {detail.extracted_text ? (
                  <pre className="resume-text-block">{detail.extracted_text}</pre>
                ) : (
                  <p className="text-muted" style={{ fontSize: '13px' }}>
                    No parsed text available for this candidate.
                  </p>
                )}
              </div>
            )}
          </div>
        ) : null}

        {/* Footer: Recruiter Decision Controls */}
        <div className="drawer-footer">
          <span className="drawer-footer-label">Recruiter Decision</span>
          <div className="drawer-footer-actions">
            <button
              type="button"
              className={`btn btn-sm btn-review ${detail?.status === 'UNDER_REVIEW' ? 'btn-active' : ''}`}
              onClick={() => handleStatusChange('UNDER_REVIEW')}
              disabled={updating || detail?.status === 'UNDER_REVIEW'}
            >
              Under Review
            </button>
            <button
              type="button"
              className={`btn btn-sm btn-reject ${detail?.status === 'REJECTED' ? 'btn-active' : ''}`}
              onClick={() => handleStatusChange('REJECTED')}
              disabled={updating || detail?.status === 'REJECTED'}
            >
              Reject
            </button>
            <button
              type="button"
              className={`btn btn-sm btn-shortlist ${detail?.status === 'SHORTLISTED' ? 'btn-active' : ''}`}
              onClick={() => handleStatusChange('SHORTLISTED')}
              disabled={updating || detail?.status === 'SHORTLISTED'}
            >
              Shortlist
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
