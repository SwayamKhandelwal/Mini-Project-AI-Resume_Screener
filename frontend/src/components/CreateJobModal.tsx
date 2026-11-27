import React, { useState } from 'react';
import { X, Plus, Sparkles, AlertCircle } from 'lucide-react';
import { createJob } from '../api/client';
import { Job } from '../types';

interface CreateJobModalProps {
  isOpen: boolean;
  onClose: () => void;
  onJobCreated: (newJob: Job) => void;
}

export const CreateJobModal: React.FC<CreateJobModalProps> = ({
  isOpen,
  onClose,
  onJobCreated,
}) => {
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [skillInput, setSkillInput] = useState('');
  const [skills, setSkills] = useState<string[]>(['Python', 'FastAPI', 'PostgreSQL']);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!isOpen) return null;

  const handleAddSkill = () => {
    const trimmed = skillInput.trim();
    if (trimmed && !skills.includes(trimmed)) {
      setSkills([...skills, trimmed]);
      setSkillInput('');
    }
  };

  const handleRemoveSkill = (skillToRemove: string) => {
    setSkills(skills.filter((s) => s !== skillToRemove));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim()) {
      setError('Job title is required.');
      return;
    }
    if (description.trim().length < 10) {
      setError('Description must be at least 10 characters long.');
      return;
    }

    setLoading(true);
    setError(null);

    try {
      const newJob = await createJob({
        title: title.trim(),
        description: description.trim(),
        required_skills: skills,
      });
      onJobCreated(newJob);
      onClose();
      // Reset form
      setTitle('');
      setDescription('');
      setSkills(['Python', 'FastAPI', 'PostgreSQL']);
    } catch (err: any) {
      const msg = err.response?.data?.detail || err.message || 'Failed to create job.';
      setError(typeof msg === 'string' ? msg : JSON.stringify(msg));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-content" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <div className="modal-title-group">
            <div className="modal-icon">
              <Sparkles size={18} color="#a855f7" />
            </div>
            <h2>Post a New Job Role</h2>
          </div>
          <button className="icon-close-btn" onClick={onClose} disabled={loading}>
            <X size={20} />
          </button>
        </div>

        {error && (
          <div className="alert alert-error">
            <AlertCircle size={18} />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="modal-form">
          <div className="form-group">
            <label htmlFor="job-title">Job Title *</label>
            <input
              id="job-title"
              type="text"
              placeholder="e.g. Senior Backend Engineer"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              disabled={loading}
              required
            />
          </div>

          <div className="form-group">
            <label htmlFor="job-desc">Job Description *</label>
            <textarea
              id="job-desc"
              rows={4}
              placeholder="Detail the role responsibilities, team context, and expected background..."
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              disabled={loading}
              required
            />
          </div>

          <div className="form-group">
            <label>Required Technical Skills</label>
            <div className="skill-input-row">
              <input
                type="text"
                placeholder="e.g. Docker, AWS, React (Press Add)"
                value={skillInput}
                onChange={(e) => setSkillInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') {
                    e.preventDefault();
                    handleAddSkill();
                  }
                }}
                disabled={loading}
              />
              <button
                type="button"
                className="btn btn-secondary"
                onClick={handleAddSkill}
                disabled={!skillInput.trim() || loading}
              >
                <Plus size={16} />
                <span>Add Skill</span>
              </button>
            </div>

            <div className="tag-cloud">
              {skills.map((skill) => (
                <span key={skill} className="skill-tag">
                  {skill}
                  <button
                    type="button"
                    className="tag-remove-btn"
                    onClick={() => handleRemoveSkill(skill)}
                    disabled={loading}
                  >
                    ×
                  </button>
                </span>
              ))}
            </div>
          </div>

          <div className="modal-actions">
            <button
              type="button"
              className="btn btn-secondary"
              onClick={onClose}
              disabled={loading}
            >
              Cancel
            </button>
            <button
              type="submit"
              className="btn btn-primary"
              disabled={loading}
            >
              {loading ? 'Creating Role...' : 'Create Job Posting'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
