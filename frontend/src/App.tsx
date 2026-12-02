import React, { useState, useEffect } from 'react';
import { Navigation, PageTab } from './components/Navigation';
import { JobsPage } from './pages/JobsPage';
import { UploadPage } from './pages/UploadPage';
import { RankingsPage } from './pages/RankingsPage';
import { Job, BackendHealth } from './types';
import { checkHealth } from './api/client';
import './style.css';

export default function App() {
  const [activeTab, setActiveTab] = useState<PageTab>('jobs');
  const [selectedJob, setSelectedJob] = useState<Job | null>(null);
  const [health, setHealth] = useState<BackendHealth | null>(null);
  const [theme, setTheme] = useState<'dark' | 'light'>(() => {
    const saved = localStorage.getItem('hirebench-theme');
    return saved === 'light' ? 'light' : 'dark';
  });

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem('hirebench-theme', theme);
  }, [theme]);

  const toggleTheme = () => {
    setTheme((prev) => (prev === 'dark' ? 'light' : 'dark'));
  };

  useEffect(() => {
    const fetchHealth = async () => {
      try {
        const data = await checkHealth();
        setHealth(data);
      } catch (err) {
        console.warn('Backend health check could not reach API:', err);
        setHealth(null);
      }
    };

    fetchHealth();
    const interval = setInterval(fetchHealth, 30000);
    return () => clearInterval(interval);
  }, []);

  const handleSelectJobForRankings = (job: Job) => {
    setSelectedJob(job);
    setActiveTab('rankings');
  };

  const handleSelectJobForUpload = (job: Job) => {
    setSelectedJob(job);
    setActiveTab('upload');
  };

  return (
    <div className="app-shell">
      <Navigation
        activeTab={activeTab}
        setActiveTab={setActiveTab}
        selectedJob={selectedJob}
        health={health}
        theme={theme}
        onToggleTheme={toggleTheme}
      />

      <main className="app-main">
        {activeTab === 'jobs' && (
          <JobsPage
            onSelectJobForRankings={handleSelectJobForRankings}
            onSelectJobForUpload={handleSelectJobForUpload}
          />
        )}

        {activeTab === 'upload' && (
          <UploadPage
            selectedJob={selectedJob}
            onSelectJob={setSelectedJob}
            onNavigateToRankings={handleSelectJobForRankings}
          />
        )}

        {activeTab === 'rankings' && (
          <RankingsPage
            selectedJob={selectedJob}
            onSelectJob={setSelectedJob}
            onNavigateToUpload={handleSelectJobForUpload}
          />
        )}
      </main>
    </div>
  );
}
