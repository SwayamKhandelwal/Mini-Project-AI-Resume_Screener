import React, { useState, useEffect } from 'react';
import {
  Briefcase,
  Plus,
  Trash2,
  AlertCircle,
  RefreshCw,
  Search,
} from 'lucide-react';
import { getJobs, deleteJob } from '../api/client';
import { Job } from '../types';
import { CreateJobModal } from '../components/CreateJobModal';

interface JobsPageProps {
  onSelectJobForRankings: (job: Job) => void;
  onSelectJobForUpload: (job: Job) => void;
}

export const JobsPage: React.FC<JobsPageProps> = ({
  onSelectJobForRankings,
  onSelectJobForUpload,
}) => {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [deletingId, setDeletingId] = useState<number | null>(null);

  const fetchJobs = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await getJobs();
      setJobs(data);
    } catch (err: any) {
      setError(err.response?.data?.detail || err.message || 'Failed to fetch open roles.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchJobs();
  }, []);

  const handleJobCreated = (newJob: Job) => {
    setJobs([newJob, ...jobs]);
  };

  const handleDeleteJob = async (job: Job) => {
    if (
      !window.confirm(
        `Delete '${job.title}'? This will also remove all candidate applications associated with this role.`
      )
    ) {
      return;
    }

    setDeletingId(job.id);
    try {
      await deleteJob(job.id);
      setJobs(jobs.filter((j) => j.id !== job.id));
    } catch (err: any) {
      alert(err.response?.data?.detail || 'Failed to delete role.');
    } finally {
      setDeletingId(null);
    }
  };

  const filteredJobs = jobs.filter(
    (job) =>
      job.title.toLowerCase().includes(searchQuery.toLowerCase()) ||
      job.description.toLowerCase().includes(searchQuery.toLowerCase()) ||
      job.required_skills.some((s) => s.toLowerCase().includes(searchQuery.toLowerCase()))
  );

  const totalApplicants = jobs.reduce((sum, j) => sum + (j.application_count ?? 0), 0);
  const activeWithApplicants = jobs.filter((j) => (j.application_count ?? 0) > 0).length;

  return (
    <div className="page-container">
      <div className="page-header-row">
        <div>
          <h1 className="page-title">Open Roles</h1>
          <p className="page-subtitle">
            Manage job requisitions, required skills, and incoming candidate pipelines.
          </p>
        </div>
        <div className="header-actions">
          <button className="btn btn-secondary" onClick={fetchJobs} disabled={loading}>
            <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
            <span>Refresh</span>
          </button>
          <button className="btn btn-primary" onClick={() => setIsModalOpen(true)}>
            <Plus size={15} />
            <span>New Role</span>
          </button>
        </div>
      </div>

      {/* KPI Summary Strip */}
      <div className="kpi-strip">
        <div className="kpi-card">
          <div className="kpi-label">Open Requisitions</div>
          <div className="kpi-value">{jobs.length}</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Total Applicants</div>
          <div className="kpi-value">{totalApplicants}</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Active Pipelines</div>
          <div className="kpi-value kpi-value-accent">{activeWithApplicants}</div>
        </div>
      </div>

      {error && (
        <div className="alert alert-error">
          <AlertCircle size={16} />
          <span>{error}</span>
          <button
            className="btn btn-sm btn-secondary"
            onClick={fetchJobs}
            style={{ marginLeft: 'auto' }}
          >
            Retry
          </button>
        </div>
      )}

      {loading ? (
        <div className="loading-state">
          <div className="spinner" />
          <p>Loading open roles...</p>
        </div>
      ) : filteredJobs.length === 0 ? (
        <div className="empty-state">
          <div className="empty-icon-wrap">
            <Briefcase size={20} />
          </div>
          <h3>No open roles found</h3>
          <p>
            {searchQuery
              ? 'No roles match your current filter. Try clearing the search box.'
              : 'Create your first role to start uploading and ranking candidate resumes.'}
          </p>
          {!searchQuery && (
            <button className="btn btn-primary" onClick={() => setIsModalOpen(true)}>
              <Plus size={15} />
              <span>Create First Role</span>
            </button>
          )}
        </div>
      ) : (
        <div className="surface-panel">
          <div className="panel-toolbar">
            <div className="search-box">
              <Search size={15} className="search-icon" />
              <input
                type="text"
                placeholder="Filter roles by title, keyword, or skill..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
              />
            </div>
            <span className="text-muted tabular" style={{ fontSize: '12px' }}>
              Showing {filteredJobs.length} of {jobs.length} role{jobs.length === 1 ? '' : 's'}
            </span>
          </div>

          <div className="roles-list">
            {filteredJobs.map((job) => (
              <div key={job.id} className="role-row">
                <div className="role-row-main">
                  <div className="role-title-line">
                    <span className="role-title">{job.title}</span>
                    <span className="role-date">
                      · Posted{' '}
                      {new Date(job.created_at).toLocaleDateString(undefined, {
                        month: 'short',
                        day: 'numeric',
                      })}
                    </span>
                  </div>
                  <p className="role-desc">{job.description}</p>
                  <div className="tag-cloud role-skills">
                    {job.required_skills.slice(0, 5).map((skill) => (
                      <span key={skill} className="skill-tag">
                        {skill}
                      </span>
                    ))}
                    {job.required_skills.length > 5 && (
                      <span className="skill-tag skill-more">
                        +{job.required_skills.length - 5} more
                      </span>
                    )}
                  </div>
                </div>

                <div className="role-row-right">
                  <div className="role-stat">
                    <div className="role-stat-num">{job.application_count ?? 0}</div>
                    <div className="role-stat-label">
                      {(job.application_count ?? 0) === 1 ? 'applicant' : 'applicants'}
                    </div>
                  </div>

                  <div className="role-actions">
                    <button
                      className="btn btn-sm btn-secondary"
                      onClick={() => onSelectJobForUpload(job)}
                    >
                      Upload PDFs
                    </button>
                    <button
                      className="btn btn-sm btn-primary"
                      onClick={() => onSelectJobForRankings(job)}
                    >
                      View Pipeline
                    </button>
                    <button
                      className="icon-btn icon-btn-danger"
                      title="Delete role"
                      onClick={() => handleDeleteJob(job)}
                      disabled={deletingId === job.id}
                      aria-label={`Delete ${job.title}`}
                    >
                      <Trash2 size={15} />
                    </button>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      <CreateJobModal
        isOpen={isModalOpen}
        onClose={() => setIsModalOpen(false)}
        onJobCreated={handleJobCreated}
      />
    </div>
  );
};
