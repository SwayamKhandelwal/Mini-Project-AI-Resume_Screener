import React, { useState, useEffect } from 'react';
import {
  Users,
  Briefcase,
  Filter,
  RefreshCw,
  Eye,
  CheckCircle2,
  XCircle,
  AlertCircle,
  ChevronLeft,
  ChevronRight,
  Sparkles,
  SlidersHorizontal,
} from 'lucide-react';
import { getJobs, getRankedCandidates, recalculateJobScores } from '../api/client';
import { Job, CandidateRankingItem, JobCandidateRankingResponse } from '../types';
import { ScoreBadge } from '../components/ScoreBadge';
import { CandidateDetailModal } from '../components/CandidateDetailModal';

interface RankingsPageProps {
  selectedJob: Job | null;
  onSelectJob: (job: Job) => void;
  onNavigateToUpload: (job: Job) => void;
}

export const RankingsPage: React.FC<RankingsPageProps> = ({
  selectedJob,
  onSelectJob,
  onNavigateToUpload,
}) => {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [loadingJobs, setLoadingJobs] = useState(true);
  const [rankingData, setRankingData] = useState<JobCandidateRankingResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [recalculating, setRecalculating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Filter & Pagination States
  const [page, setPage] = useState<number>(1);
  const [pageSize, setPageSize] = useState<number>(10);
  const [minScore, setMinScore] = useState<number>(0);
  const [statusFilter, setStatusFilter] = useState<string>('ALL');

  // Modal State
  const [activeApplicationId, setActiveApplicationId] = useState<number | null>(null);

  // Fetch available jobs on mount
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
        setError('Failed to load jobs list.');
      } finally {
        setLoadingJobs(false);
      }
    };

    fetchJobs();
  }, []);

  // Fetch rankings when selected job, pagination, or filters change
  const fetchRankings = async (targetPage = page) => {
    if (!selectedJob) return;

    setLoading(true);
    setError(null);

    try {
      const params: any = {
        page: targetPage,
        page_size: pageSize,
      };
      if (minScore > 0) {
        params.min_score = minScore;
      }
      if (statusFilter !== 'ALL') {
        params.status = statusFilter;
      }

      const data = await getRankedCandidates(selectedJob.id, params);
      setRankingData(data);
    } catch (err: any) {
      setError(err.response?.data?.detail || err.message || 'Failed to fetch candidate rankings.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (selectedJob) {
      fetchRankings(1);
      setPage(1);
    }
  }, [selectedJob?.id, minScore, statusFilter, pageSize]);

  const handlePageChange = (newPage: number) => {
    setPage(newPage);
    fetchRankings(newPage);
  };

  const handleRecalculate = async () => {
    if (!selectedJob) return;
    setRecalculating(true);
    try {
      await recalculateJobScores(selectedJob.id);
      await fetchRankings(page);
    } catch (err: any) {
      alert(err.response?.data?.detail || 'Failed to recalculate match scores.');
    } finally {
      setRecalculating(false);
    }
  };

  const handleStatusUpdated = () => {
    fetchRankings(page);
  };

  return (
    <div className="page-container">
      {/* Header */}
      <div className="page-header-row">
        <div>
          <h2 className="page-title">Candidate Rankings & Explainability</h2>
          <p className="page-subtitle">
            AI-powered leaderboard combining skill coverage (60%) and dense semantic similarity (40%).
          </p>
        </div>

        {selectedJob && (
          <div style={{ display: 'flex', gap: '10px' }}>
            <button
              className="btn btn-secondary"
              onClick={handleRecalculate}
              disabled={recalculating || loading}
              title="Re-run matching engine across all candidates for this job"
            >
              <RefreshCw size={16} className={recalculating ? 'animate-spin' : ''} />
              <span>{recalculating ? 'Recalculating...' : 'Recalculate Scores'}</span>
            </button>
            <button
              className="btn btn-primary"
              onClick={() => onNavigateToUpload(selectedJob)}
            >
              <span>Upload More Resumes</span>
            </button>
          </div>
        )}
      </div>

      {error && (
        <div className="alert alert-error">
          <AlertCircle size={18} />
          <span>{error}</span>
        </div>
      )}

      {/* Job selector & Filter Card */}
      <div className="filter-card">
        <div className="filter-row">
          {/* Job dropdown */}
          <div className="filter-control-group">
            <label>
              <Briefcase size={15} /> Select Job:
            </label>
            {loadingJobs ? (
              <span>Loading jobs...</span>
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
                    {j.title} (#{j.id})
                  </option>
                ))}
              </select>
            )}
          </div>

          {/* Review status filter */}
          <div className="filter-control-group">
            <label>
              <Filter size={15} /> Review Status:
            </label>
            <select
              className="styled-select"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
            >
              <option value="ALL">All Statuses</option>
              <option value="APPLIED">Applied (Unscreened)</option>
              <option value="SCREENED">Screened</option>
              <option value="UNDER_REVIEW">Under Review</option>
              <option value="SHORTLISTED">Shortlisted</option>
              <option value="REJECTED">Rejected</option>
            </select>
          </div>

          {/* Min Score filter */}
          <div className="filter-control-group">
            <label>
              <SlidersHorizontal size={15} /> Min Match Score: <strong>{minScore}%</strong>
            </label>
            <input
              type="range"
              min="0"
              max="95"
              step="5"
              value={minScore}
              onChange={(e) => setMinScore(Number(e.target.value))}
              className="styled-slider"
            />
          </div>

          {/* Per Page */}
          <div className="filter-control-group">
            <label>Per Page:</label>
            <select
              className="styled-select"
              style={{ width: '80px' }}
              value={pageSize}
              onChange={(e) => setPageSize(Number(e.target.value))}
            >
              <option value={5}>5</option>
              <option value={10}>10</option>
              <option value={20}>20</option>
              <option value={50}>50</option>
            </select>
          </div>
        </div>

        {/* Required skills preview for selected job */}
        {selectedJob && (
          <div className="job-req-skills-strip">
            <span className="text-muted" style={{ fontSize: '12px' }}>Required Skills for Role:</span>
            {selectedJob.required_skills.map((s) => (
              <span key={s} className="skill-tag" style={{ fontSize: '11px', padding: '2px 8px' }}>
                {s}
              </span>
            ))}
          </div>
        )}
      </div>

      {/* Main Table / State */}
      {loading ? (
        <div className="loading-state">
          <div className="spinner" />
          <p>Retrieving and sorting candidates...</p>
        </div>
      ) : !selectedJob ? (
        <div className="empty-state">
          <p>Select a job from above to inspect candidate rankings.</p>
        </div>
      ) : rankingData?.items.length === 0 ? (
        <div className="empty-state">
          <div className="empty-icon-wrap">
            <Users size={36} color="#a855f7" />
          </div>
          <h3>No Candidates Found</h3>
          <p>
            {minScore > 0 || statusFilter !== 'ALL'
              ? 'No candidates matched the current score or status filter. Try lowering the threshold.'
              : 'No candidates have applied to this job posting yet.'}
          </p>
          <button
            className="btn btn-primary"
            onClick={() => onNavigateToUpload(selectedJob)}
          >
            Upload Resumes for this Job
          </button>
        </div>
      ) : (
        /* Rankings Table */
        <div className="table-wrapper">
          <table className="rankings-table">
            <thead>
              <tr>
                <th style={{ width: '60px' }}>Rank</th>
                <th>Candidate Details</th>
                <th style={{ width: '130px' }}>Final Score</th>
                <th style={{ width: '110px' }}>Skill Match</th>
                <th style={{ width: '110px' }}>Semantic</th>
                <th>Matched Skills</th>
                <th>Missing Skills</th>
                <th style={{ width: '130px' }}>Review Status</th>
                <th style={{ width: '110px', textAlign: 'center' }}>Action</th>
              </tr>
            </thead>
            <tbody>
              {rankingData?.items.map((cand) => (
                <tr key={cand.application_id} className="candidate-row">
                  {/* Rank */}
                  <td>
                    <span className={`rank-badge ${cand.rank === 1 ? 'rank-gold' : cand.rank === 2 ? 'rank-silver' : cand.rank === 3 ? 'rank-bronze' : ''}`}>
                      #{cand.rank}
                    </span>
                  </td>

                  {/* Candidate Name & Email */}
                  <td>
                    <div className="candidate-name-cell">
                      <strong className="cand-name">
                        {cand.candidate_name || `Candidate #${cand.candidate_id}`}
                      </strong>
                      <span className="cand-email text-muted">
                        {cand.candidate_email || 'No email provided'}
                      </span>
                    </div>
                  </td>

                  {/* Final Score */}
                  <td>
                    <ScoreBadge score={cand.final_score} size="md" />
                  </td>

                  {/* Skill Score */}
                  <td>
                    <span className="sub-score-text">{cand.skill_score}%</span>
                  </td>

                  {/* Semantic Score */}
                  <td>
                    <span className="sub-score-text">{cand.semantic_score}%</span>
                  </td>

                  {/* Matched Skills */}
                  <td>
                    <div className="tag-cloud-sm">
                      {cand.matched_skills.slice(0, 3).map((s) => (
                        <span key={s} className="skill-tag skill-matched-sm">
                          ✓ {s}
                        </span>
                      ))}
                      {cand.matched_skills.length > 3 && (
                        <span className="skill-tag skill-more-sm">
                          +{cand.matched_skills.length - 3}
                        </span>
                      )}
                      {cand.matched_skills.length === 0 && (
                        <span className="text-muted" style={{ fontSize: '12px' }}>None</span>
                      )}
                    </div>
                  </td>

                  {/* Missing Skills */}
                  <td>
                    <div className="tag-cloud-sm">
                      {cand.missing_skills.slice(0, 2).map((s) => (
                        <span key={s} className="skill-tag skill-missing-sm">
                          ✕ {s}
                        </span>
                      ))}
                      {cand.missing_skills.length > 2 && (
                        <span className="skill-tag skill-more-sm">
                          +{cand.missing_skills.length - 2}
                        </span>
                      )}
                      {cand.missing_skills.length === 0 && (
                        <span className="text-success" style={{ fontSize: '12px' }}>None</span>
                      )}
                    </div>
                  </td>

                  {/* Review Status */}
                  <td>
                    <span className={`status-pill status-${cand.status.toLowerCase()}`}>
                      {cand.status}
                    </span>
                  </td>

                  {/* Actions */}
                  <td style={{ textAlign: 'center' }}>
                    <button
                      className="btn btn-sm btn-primary"
                      onClick={() => setActiveApplicationId(cand.application_id)}
                      title="Inspect Candidate Details & Update Status"
                    >
                      <Eye size={14} />
                      <span>Review</span>
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>

          {/* Pagination Bar */}
          {rankingData && rankingData.total_pages > 1 && (
            <div className="pagination-bar">
              <span className="pagination-info">
                Showing page <strong>{rankingData.page}</strong> of{' '}
                <strong>{rankingData.total_pages}</strong> ({rankingData.total} candidates total)
              </span>

              <div className="pagination-buttons">
                <button
                  className="btn btn-sm btn-secondary"
                  onClick={() => handlePageChange(rankingData.page - 1)}
                  disabled={rankingData.page <= 1}
                >
                  <ChevronLeft size={16} />
                  <span>Previous</span>
                </button>
                <button
                  className="btn btn-sm btn-secondary"
                  onClick={() => handlePageChange(rankingData.page + 1)}
                  disabled={rankingData.page >= rankingData.total_pages}
                >
                  <span>Next</span>
                  <ChevronRight size={16} />
                </button>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Candidate Detail Modal */}
      <CandidateDetailModal
        applicationId={activeApplicationId}
        onClose={() => setActiveApplicationId(null)}
        onStatusUpdated={handleStatusUpdated}
      />
    </div>
  );
};
