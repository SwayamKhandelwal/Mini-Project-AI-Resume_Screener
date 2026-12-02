import React from 'react';
import { Briefcase, Upload, Users, Sun, Moon } from 'lucide-react';
import { BackendHealth, Job } from '../types';

export type PageTab = 'jobs' | 'upload' | 'rankings';

interface NavigationProps {
  activeTab: PageTab;
  setActiveTab: (tab: PageTab) => void;
  selectedJob?: Job | null;
  health: BackendHealth | null;
  theme: 'dark' | 'light';
  onToggleTheme: () => void;
}

export const Navigation: React.FC<NavigationProps> = ({
  activeTab,
  setActiveTab,
  selectedJob,
  health,
  theme,
  onToggleTheme,
}) => {
  const isHealthy = health?.status === 'healthy';

  return (
    <aside className="sidebar">
      <div className="sidebar-top">
        <div className="sidebar-brand-row">
          <div className="brand-header" onClick={() => setActiveTab('jobs')}>
            <div className="brand-mark">HB</div>
            <div>
              <div className="brand-name">HireBench</div>
              <div className="brand-sub">Recruiting Workspace</div>
            </div>
          </div>

          <button
            type="button"
            className="theme-toggle-btn"
            onClick={onToggleTheme}
            title={theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'}
            aria-label={theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'}
          >
            {theme === 'dark' ? <Sun size={15} /> : <Moon size={15} />}
          </button>
        </div>

        <nav className="sidebar-nav">
          <div className="nav-section-label">Workspace</div>

          <button
            className={`nav-item ${activeTab === 'jobs' ? 'active' : ''}`}
            onClick={() => setActiveTab('jobs')}
          >
            <Briefcase size={16} />
            <span>Open Roles</span>
          </button>

          <button
            className={`nav-item ${activeTab === 'upload' ? 'active' : ''}`}
            onClick={() => setActiveTab('upload')}
          >
            <Upload size={16} />
            <span>Resume Intake</span>
          </button>

          <button
            className={`nav-item ${activeTab === 'rankings' ? 'active' : ''}`}
            onClick={() => setActiveTab('rankings')}
          >
            <Users size={16} />
            <span>Candidate Rankings</span>
          </button>
        </nav>

        {selectedJob && (
          <div className="sidebar-context">
            <div className="nav-section-label">Active Role</div>
            <div className="active-role-card" onClick={() => setActiveTab('rankings')}>
              <div className="active-role-title" title={selectedJob.title}>
                {selectedJob.title}
              </div>
              <div className="active-role-meta">
                {selectedJob.required_skills.length} skills · {selectedJob.application_count ?? 0} applicants
              </div>
            </div>
          </div>
        )}
      </div>

      <div className="sidebar-footer">
        <span className="health-status">
          <span className={`health-dot ${isHealthy ? 'online' : 'offline'}`} />
          <span>{isHealthy ? 'API Healthy' : 'Connecting...'}</span>
        </span>
        <span className="version-tag">v{health?.version || '1.0'}</span>
      </div>
    </aside>
  );
};
