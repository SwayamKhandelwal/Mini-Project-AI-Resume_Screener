import React, { useState } from 'react';
import { X, Plus, AlertCircle } from 'lucide-react';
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
      setError('Role title is required.');
      return;
    }
    if (description.trim().length < 10) {
      setError('Job description must be at least 10 characters long.');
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
      setTitle('');
      setDescription('');
      setSkills(['Python', 'FastAPI', 'PostgreSQL']);
    } catch (err: any) {
      const msg = err.response?.data?.detail || err.message || 'Failed to create role.';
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
            <h2>Create New Role</h2>
            <p className="modal-subtitle">Define responsibilities and required skills for screening.</p>
          </div>
          <button className="icon-btn" onClick={onClose} disabled={loading} aria-label="Close">
            <X size={18} />
          </button>
        </div>

        {error && (
          <div className="alert alert-error" style={{ margin: '16px 24px 0' }}>
            <AlertCircle size={16} />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="modal-form">
          <div className="form-group">
            <label htmlFor="job-title">Role Title</label>
            <input
              id="job-title"
              type="text"
              placeholder="e.g. Senior Java Developer"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              disabled={loading}
              required
            />
          </div>

          <div className="form-group">
            <label htmlFor="job-desc">Job Description</label>
            <textarea
              id="job-desc"
              rows={4}
              placeholder="Outline core responsibilities, architecture expectations, and team stack..."
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              disabled={loading}
              required
            />
          </div>

          <div className="form-group">
            <label>Required Skills</label>
            <div className="skill-input-row">
              <input
                type="text"
                placeholder="Type a skill (e.g. Docker, AWS, React) and press Enter"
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
                <Plus size={15} />
                <span>Add</span>
              </button>
            </div>

            <div className="tag-cloud" style={{ marginTop: '8px' }}>
              {skills.map((skill) => (
                <span key={skill} className="skill-tag">
                  {skill}
                  <button
                    type="button"
                    className="tag-remove-btn"
                    onClick={() => handleRemoveSkill(skill)}
                    disabled={loading}
                    aria-label={`Remove ${skill}`}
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
              {loading ? 'Creating...' : 'Create Role'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
