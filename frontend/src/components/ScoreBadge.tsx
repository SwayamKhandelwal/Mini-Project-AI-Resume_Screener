import React from 'react';

interface ScoreBadgeProps {
  score: number;
  label?: string;
  size?: 'sm' | 'md' | 'lg';
}

export const ScoreBadge: React.FC<ScoreBadgeProps> = ({ score, label, size = 'md' }) => {
  const rounded = Math.round(score * 10) / 10;

  // Determine color scheme based on match score
  let bgClass = 'bg-slate-800 text-slate-300 border-slate-700';
  let badgeStyle = {
    backgroundColor: 'rgba(239, 68, 68, 0.15)',
    color: '#f87171',
    borderColor: 'rgba(239, 68, 68, 0.4)',
  };

  if (score >= 80) {
    badgeStyle = {
      backgroundColor: 'rgba(34, 197, 94, 0.15)',
      color: '#4ade80',
      borderColor: 'rgba(34, 197, 94, 0.4)',
    };
  } else if (score >= 50) {
    badgeStyle = {
      backgroundColor: 'rgba(245, 158, 11, 0.15)',
      color: '#fbbf24',
      borderColor: 'rgba(245, 158, 11, 0.4)',
    };
  }

  const padding = size === 'sm' ? '3px 8px' : size === 'lg' ? '6px 14px' : '4px 10px';
  const fontSize = size === 'sm' ? '12px' : size === 'lg' ? '16px' : '13px';

  return (
    <span
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        gap: '4px',
        padding,
        fontSize,
        fontWeight: 600,
        borderRadius: '9999px',
        border: '1px solid',
        ...badgeStyle,
      }}
    >
      {label && <span style={{ opacity: 0.8, fontWeight: 400 }}>{label}:</span>}
      {rounded}%
    </span>
  );
};
