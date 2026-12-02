import React, { useState, useEffect } from 'react';
import {
  Users,
  RefreshCw,
  AlertCircle,
  ChevronLeft,
  ChevronRight,
  Plus,
} from 'lucide-react';
import { getJobs, getRankedCandidates, recalculateJobScores } from '../api/client';
import { Job, JobCandidateRankingResponse } from '../types';
import { ScoreBadge } from '../components/ScoreBadge';
import { CandidateDetailModal } from '../components/CandidateDetailModal';

interface RankingsPageProps {
  selectedJob: Job | null;
  onSelectJob: (job: Job) => void;
  onNavigateToUpload: (job: Job) => void;
}

const formatStatusLabel = (status: string) =>
  status
    .toLowerCase()
    .split('_')
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(' ');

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

  const [page, setPage] = useState<number>(1);
  const [pageSize, setPageSize] = useState<number>(10);
  const [minScore, setMinScore] = useState<number>(0);
  const [statusFilter, setStatusFilter] = useState<string>('ALL');
  const [activeApplicationId, setActiveApplicationId] = useState<number | null>(null);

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
        setError('Failed to load open roles.');
      } finally {
        setLoadingJobs(false);
      }
    };

    fetchJobs();
  }, []);

  const fetchRankings = async (targetPage = page) => {
    if (!selectedJob) return;

    setLoading(true);
    setError(null);

    try {
      const params: Record<string, any> = {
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
      setError(
        err.response?.data?.detail || err.message || 'Failed to fetch candidate pipeline.'
      );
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
      <div className="page-header-row">
        <div>
          <div className="page-eyebrow">Candidate Pipeline</div>
          <h1 className="page-title">{selectedJob ? selectedJob.title : 'Select a Role'}</h1>
        </div>

        {selectedJob && (
          <div className="header-actions">
            <button
              className="btn btn-secondary"
              onClick={() => onNavigateToUpload(selectedJob)}
            >
              <Plus size={14} />
              <span>Upload Resumes</span>
            </button>
            <button
              className="btn btn-primary"
              onClick={handleRecalculate}
              disabled={recalculating || loading}
            >
              <RefreshCw size={14} className={recalculating ? 'animate-spin' : ''} />
              <span>{recalculating ? 'Recalculating...' : 'Recalculate Scores'}</span>
            </button>
          </div>
        )}
      </div>

      {error && (
        <div className="alert alert-error">
          <AlertCircle size={16} />
          <span>{error}</span>
        </div>
      )}

      {/* Filter Toolbar */}
      <div className="filter-toolbar">
        <div className="filter-row">
          <div className="filter-controls">
            <label className="filter-group">
              Role
              {loadingJobs ? (
                <span>Loading...</span>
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
                      {j.title}
                    </option>
                  ))}
                </select>
              )}
            </label>

            <label className="filter-group">
              Stage
              <select
                className="styled-select"
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
              >
                <option value="ALL">All stages</option>
                <option value="SHORTLISTED">Shortlisted</option>
                <option value="UNDER_REVIEW">Under Review</option>
                <option value="SCREENED">Screened</option>
                <option value="APPLIED">Applied</option>
                <option value="REJECTED">Rejected</option>
              </select>
            </label>

            <label className="filter-group">
              Min Match:{' '}
              <strong className="tabular" style={{ color: 'var(--ink)', width: '32px' }}>
                {minScore}%
              </strong>
              <input
                type="range"
                min="0"
                max="95"
                step="5"
                value={minScore}
                onChange={(e) => setMinScore(Number(e.target.value))}
                className="styled-slider"
                style={{ width: '110px' }}
              />
            </label>

            <label className="filter-group">
              Rows
              <select
                className="styled-select"
                value={pageSize}
                onChange={(e) => setPageSize(Number(e.target.value))}
              >
                <option value={5}>5</option>
                <option value={10}>10</option>
                <option value={20}>20</option>
                <option value={50}>50</option>
              </select>
            </label>
          </div>

          <span className="text-muted tabular" style={{ fontSize: '12px' }}>
            {rankingData ? `${rankingData.total} candidate${rankingData.total === 1 ? '' : 's'}` : ''}
          </span>
        </div>

        {selectedJob && selectedJob.required_skills.length > 0 && (
          <div className="req-skills-bar">
            <span>Required:</span>
            {selectedJob.required_skills.map((s) => (
              <span key={s} className="skill-tag">
                {s}
              </span>
            ))}
          </div>
        )}
      </div>

      {/* Table / Empty / Loading */}
      {loading ? (
        <div className="loading-state">
          <div className="spinner" />
          <p>Loading candidate pipeline...</p>
        </div>
      ) : !selectedJob ? (
        <div className="empty-state">
          <p>Select a role above to view its candidate pipeline.</p>
        </div>
      ) : rankingData?.items.length === 0 ? (
        <div className="empty-state">
          <div className="empty-icon-wrap">
            <Users size={20} />
          </div>
          <h3>No candidates found</h3>
          <p>
            {minScore > 0 || statusFilter !== 'ALL'
              ? 'No candidates match the current stage or minimum score filter.'
              : 'Upload PDF resumes to start screening candidates for this role.'}
          </p>
          <button
            className="btn btn-primary"
            onClick={() => onNavigateToUpload(selectedJob)}
          >
            Upload Resumes
          </button>
        </div>
      ) : (
        <div className="table-wrapper">
          <table className="pipeline-table">
            <thead>
              <tr>
                <th>Candidate</th>
                <th style={{ width: '165px' }}>Match Score</th>
                <th>Skill / Semantic</th>
                <th>Matched Skills</th>
                <th>Stage</th>
                <th style={{ textAlign: 'right' }}>Action</th>
              </tr>
            </thead>
            <tbody>
              {rankingData?.items.map((cand) => (
                <tr
                  key={cand.application_id}
                  className="pipeline-row"
                  onClick={() => setActiveApplicationId(cand.application_id)}
                >
                  <td>
                    <div className="cand-name">
                      {cand.candidate_name || `Candidate #${cand.candidate_id}`}
                    </div>
                    <div className="cand-email">
                      {cand.candidate_email || 'No email extracted'}
                    </div>
                  </td>

                  <td>
                    <ScoreBadge score={cand.final_score} showBar />
                  </td>

                  <td>
                    <span className="sub-scores tabular">
                      {Math.round(cand.skill_score)}% skill · {Math.round(cand.semantic_score)}% sem
                    </span>
                  </td>

                  <td>
                    <div className="tag-cloud">
                      {cand.matched_skills.slice(0, 3).map((s) => (
                        <span key={s} className="skill-tag">
                          {s}
                        </span>
                      ))}
                      {cand.matched_skills.length > 3 && (
                        <span className="skill-tag skill-more">
                          +{cand.matched_skills.length - 3}
                        </span>
                      )}
                      {cand.matched_skills.length === 0 && (
                        <span className="text-muted" style={{ fontSize: '12px' }}>
                          None
                        </span>
                      )}
                    </div>
                  </td>

                  <td>
                    <span className={`status-pill status-${cand.status.toLowerCase()}`}>
                      {formatStatusLabel(cand.status)}
                    </span>
                  </td>

                  <td style={{ textAlign: 'right' }}>
                    <span className="review-link">Review &rarr;</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>

          {rankingData && rankingData.total_pages > 1 && (
            <div className="pagination-bar">
              <span className="tabular">
                Page <strong>{rankingData.page}</strong> of{' '}
                <strong>{rankingData.total_pages}</strong> ({rankingData.total} total)
              </span>
              <div className="pagination-buttons">
                <button
                  className="btn btn-sm btn-secondary"
                  onClick={() => handlePageChange(rankingData.page - 1)}
                  disabled={rankingData.page <= 1}
                >
                  <ChevronLeft size={14} />
                  <span>Previous</span>
                </button>
                <button
                  className="btn btn-sm btn-secondary"
                  onClick={() => handlePageChange(rankingData.page + 1)}
                  disabled={rankingData.page >= rankingData.total_pages}
                >
                  <span>Next</span>
                  <ChevronRight size={14} />
                </button>
              </div>
            </div>
          )}
        </div>
      )}

      <CandidateDetailModal
        applicationId={activeApplicationId}
        onClose={() => setActiveApplicationId(null)}
        onStatusUpdated={handleStatusUpdated}
      />
    </div>
  );
};
