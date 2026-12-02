import React from 'react';

interface ScoreBadgeProps {
  score: number;
  label?: string;
  size?: 'sm' | 'md' | 'lg';
  showBar?: boolean;
}

export const ScoreBadge: React.FC<ScoreBadgeProps> = ({
  score,
  label,
  size = 'md',
  showBar = false,
}) => {
  const rounded = Math.round(score * 10) / 10;
  const clamped = Math.max(0, Math.min(100, rounded));

  const barColor =
    clamped >= 70 ? 'var(--brand)' : clamped >= 45 ? '#D97706' : '#EF4444';

  if (showBar) {
    return (
      <div className="score-bar-cell">
        <span className="score-bar-value tabular">{clamped.toFixed(1)}%</span>
        <div className="score-bar-track">
          <div
            className="score-bar-fill"
            style={{ width: `${clamped}%`, backgroundColor: barColor }}
          />
        </div>
      </div>
    );
  }

  const toneClass =
    clamped >= 70 ? 'score-high' : clamped >= 45 ? 'score-medium' : 'score-low';

  return (
    <span className={`score-pill ${toneClass} score-${size} tabular`}>
      {label && <span className="score-pill-label">{label}:</span>}
      {clamped.toFixed(1)}%
    </span>
  );
};
