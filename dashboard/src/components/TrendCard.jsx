import { useState } from 'react';
import { HORIZON, ACTION, pct } from '../constants.js';

export default function TrendCard({ card }) {
  const [open, setOpen] = useState(false);
  const h = HORIZON[card.time_horizon] || { color: '#6366f1', bg: '#f5f3ff', border: '#ddd6fe', label: 'Unknown' };
  const a = ACTION[card.recommended_action] || ACTION.Monitor;
  const rel = card.relevance_score || 0;
  const faith = card.faithfulness_score;

  return (
    <div className={`trend-card${open ? ' open' : ''}`}>
      <div className="trend-card-header" onClick={() => setOpen((o) => !o)}>
        <div className="trend-card-title-wrap">
          <div className="horizon-dot" style={{ background: h.color }}></div>
          <span className="trend-card-title">{card.title}</span>
        </div>
        <div className="trend-card-badges">
          {card.needs_review && <span className="badge badge-review">⚠ Needs Review</span>}
          <span className="badge" style={{ background: h.bg, color: h.color, borderColor: h.border }}>
            {card.time_horizon || '—'}
          </span>
          <span className="badge" style={{ background: a.bg, color: a.color, borderColor: a.border }}>
            {card.recommended_action || 'Monitor'}
          </span>
        </div>
        <svg className="chevron" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
          <polyline points="6 9 12 15 18 9" />
        </svg>
      </div>
      <div className="trend-card-body">
        <div className="card-badges-row">
          <span className="badge" style={{ background: h.bg, color: h.color, borderColor: h.border }}>
            ⏱ {card.time_horizon} · {h.label}
          </span>
          <span className="badge" style={{ background: a.bg, color: a.color, borderColor: a.border }}>
            ⚡ {card.recommended_action}
          </span>
          <span className="badge" style={{ background: '#f8fafc', color: '#475569', borderColor: '#e2e8f0' }}>
            🏷 {card.domain || '—'}
          </span>
        </div>

        <div className="score-row">
          <span className="score-label">Relevance</span>
          <div className="score-track">
            <div className="score-fill" style={{ width: `${rel * 100}%` }}></div>
          </div>
          <span className="score-pct">{pct(rel)}</span>
        </div>

        <div className="block-section" style={{ background: '#f8fafc', borderLeft: '4px solid #2563eb' }}>
          <div className="block-section-label" style={{ color: '#2563eb' }}>Summary</div>
          <div className="block-section-text">{card.summary || ''}</div>
        </div>

        <div className="block-section" style={{ background: '#f5f3ff', borderLeft: '4px solid #7c3aed' }}>
          <div className="block-section-label" style={{ color: '#7c3aed' }}>Why It Matters</div>
          <div className="block-section-text">{card.why_it_matters || ''}</div>
        </div>

        <div className="card-footer">
          {faith != null && (
            <span className="faithfulness-tag" style={{ color: faith >= 0.75 ? '#059669' : '#d97706' }}>
              ✓ Faithfulness {pct(faith)}
            </span>
          )}
          {card.url && (
            <a href={card.url} target="_blank" rel="noreferrer">↗ {card.source || 'Read source'}</a>
          )}
        </div>
      </div>
    </div>
  );
}
