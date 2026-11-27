import React, { useState, useEffect } from 'react';
import {
  Briefcase,
  Plus,
  Users,
  UploadCloud,
  Calendar,
  Sparkles,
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
      setError(err.response?.data?.detail || err.message || 'Failed to fetch job postings.');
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
        `Are you sure you want to delete '${job.title}'? This will delete all candidate applications associated with this job.`
      )
    ) {
      return;
    }

    setDeletingId(job.id);
    try {
      await deleteJob(job.id);
      setJobs(jobs.filter((j) => j.id !== job.id));
    } catch (err: any) {
      alert(err.response?.data?.detail || 'Failed to delete job.');
    } finally {
      setDeletingId(null);
    }
  };

  const filteredJobs = jobs.filter((job) =>
    job.title.toLowerCase().includes(searchQuery.toLowerCase()) ||
    job.description.toLowerCase().includes(searchQuery.toLowerCase()) ||
    job.required_skills.some((s) => s.toLowerCase().includes(searchQuery.toLowerCase()))
  );

  return (
    <div className="page-container">
      {/* Top Banner */}
      <div className="page-header-row">
        <div>
          <h2 className="page-title">Job Openings & Requisitions</h2>
          <p className="page-subtitle">
            Manage your open positions, inspect application counts, and screen candidates.
          </p>
        </div>
        <div style={{ display: 'flex', gap: '10px' }}>
          <button className="btn btn-secondary" onClick={fetchJobs} disabled={loading}>
            <RefreshCw size={16} className={loading ? 'animate-spin' : ''} />
            <span>Refresh</span>
          </button>
          <button className="btn btn-primary" onClick={() => setIsModalOpen(true)}>
            <Plus size={18} />
            <span>Post New Job</span>
          </button>
        </div>
      </div>

      {/* Search and stats bar */}
      <div className="filter-card">
        <div className="search-box">
          <Search size={18} className="search-icon" />
          <input
            type="text"
            placeholder="Search roles by title, keyword, or required skill..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
          />
        </div>
        <div className="stats-pill">
          <span>Total Roles: <strong>{jobs.length}</strong></span>
        </div>
      </div>

      {/* Error state */}
      {error && (
        <div className="alert alert-error">
          <AlertCircle size={18} />
          <span>{error}</span>
          <button className="btn btn-sm btn-secondary" onClick={fetchJobs} style={{ marginLeft: 'auto' }}>
            Retry
          </button>
        </div>
      )}

      {/* Loading state */}
      {loading ? (
        <div className="loading-state">
          <div className="spinner" />
          <p>Loading open job requisitions...</p>
        </div>
      ) : filteredJobs.length === 0 ? (
        /* Empty state */
        <div className="empty-state">
          <div className="empty-icon-wrap">
            <Briefcase size={36} color="#a855f7" />
          </div>
          <h3>No Job Postings Found</h3>
          <p>
            {searchQuery
              ? 'No jobs match your current search query. Try clearing your search.'
              : 'Get started by creating your first job opening to screen candidates.'}
          </p>
          {!searchQuery && (
            <button className="btn btn-primary" onClick={() => setIsModalOpen(true)}>
              <Plus size={16} />
              <span>Create First Job</span>
            </button>
          )}
        </div>
      ) : (
        /* Jobs Grid */
        <div className="jobs-grid">
          {filteredJobs.map((job) => (
            <div key={job.id} className="job-card">
              <div className="job-card-header">
                <div className="job-badge">
                  <Sparkles size={14} color="#a855f7" />
                  <span>Job ID #{job.id}</span>
                </div>
                <button
                  className="icon-delete-btn"
                  title="Delete Job"
                  onClick={() => handleDeleteJob(job)}
                  disabled={deletingId === job.id}
                >
                  <Trash2 size={16} />
                </button>
              </div>

              <h3 className="job-card-title">{job.title}</h3>
              <p className="job-card-desc">
                {job.description.length > 140
                  ? `${job.description.slice(0, 140)}...`
                  : job.description}
              </p>

              {/* Skills Tags */}
              <div className="tag-cloud job-card-skills">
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

              {/* Card Meta & Actions */}
              <div className="job-card-meta">
                <div className="meta-item">
                  <Calendar size={14} />
                  <span>{new Date(job.created_at).toLocaleDateString()}</span>
                </div>
                <div className="meta-item app-count-item">
                  <Users size={14} />
                  <span>
                    <strong>{job.application_count ?? 0}</strong> candidates applied
                  </span>
                </div>
              </div>

              <div className="job-card-actions">
                <button
                  className="btn btn-sm btn-secondary"
                  onClick={() => onSelectJobForUpload(job)}
                >
                  <UploadCloud size={14} />
                  <span>Upload Resumes</span>
                </button>
                <button
                  className="btn btn-sm btn-primary"
                  onClick={() => onSelectJobForRankings(job)}
                >
                  <Users size={14} />
                  <span>View Rankings</span>
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Modal */}
      <CreateJobModal
        isOpen={isModalOpen}
        onClose={() => setIsModalOpen(false)}
        onJobCreated={handleJobCreated}
      />
    </div>
  );
};
