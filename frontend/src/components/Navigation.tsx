import React from 'react';
import { Briefcase, UploadCloud, Users, Sparkles, Activity } from 'lucide-react';
import { BackendHealth } from '../types';

export type PageTab = 'jobs' | 'upload' | 'rankings';

interface NavigationProps {
  activeTab: PageTab;
  setActiveTab: (tab: PageTab) => void;
  selectedJobTitle?: string | null;
  health: BackendHealth | null;
}

export const Navigation: React.FC<NavigationProps> = ({
  activeTab,
  setActiveTab,
  selectedJobTitle,
  health,
}) => {
  return (
    <header className="app-header">
      <div className="header-container">
        <div className="logo-group">
          <div className="logo-icon">
            <Sparkles size={20} color="#a855f7" />
          </div>
          <div>
            <h1 className="logo-title">SmartRecruit AI</h1>
            <p className="logo-subtitle">Intelligent Resume Screening & Ranking</p>
          </div>
        </div>

        <nav className="nav-tabs">
          <button
            className={`nav-btn ${activeTab === 'jobs' ? 'active' : ''}`}
            onClick={() => setActiveTab('jobs')}
          >
            <Briefcase size={17} />
            <span>Jobs Dashboard</span>
          </button>

          <button
            className={`nav-btn ${activeTab === 'upload' ? 'active' : ''}`}
            onClick={() => setActiveTab('upload')}
          >
            <UploadCloud size={17} />
            <span>Upload Resumes</span>
          </button>

          <button
            className={`nav-btn ${activeTab === 'rankings' ? 'active' : ''}`}
            onClick={() => setActiveTab('rankings')}
          >
            <Users size={17} />
            <span>Candidate Rankings</span>
            {selectedJobTitle && (
              <span className="selected-job-pill" title={selectedJobTitle}>
                {selectedJobTitle.length > 20 ? `${selectedJobTitle.slice(0, 20)}...` : selectedJobTitle}
              </span>
            )}
          </button>
        </nav>

        <div className="header-status">
          <div className={`status-indicator ${health?.status === 'healthy' ? 'online' : 'offline'}`} />
          <Activity size={15} style={{ opacity: 0.7 }} />
          <span className="status-text">
            {health ? (health.status === 'healthy' ? 'API Online' : 'API Degraded') : 'Connecting...'}
          </span>
        </div>
      </div>
    </header>
  );
};
