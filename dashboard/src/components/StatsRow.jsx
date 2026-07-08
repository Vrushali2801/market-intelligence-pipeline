import { pct } from '../constants.js';

export default function StatsRow({ avgRelevance, avgFaithfulness, flaggedCount }) {
  return (
    <div className="stats-row">
      <div className="panel stat-card">
        <div className="stat-label">Avg Relevance Score</div>
        <div className="stat-value">{avgRelevance != null ? pct(avgRelevance) : '—'}</div>
        <div className="stat-desc">Across cards in this run</div>
      </div>
      <div className="panel stat-card">
        <div className="stat-label">Avg Faithfulness</div>
        <div className="stat-value">{avgFaithfulness != null ? pct(avgFaithfulness) : '—'}</div>
        <div className="stat-desc">LLM self-evaluation</div>
      </div>
      <div className="panel stat-card">
        <div className="stat-label">Flagged for Review</div>
        <div className="stat-value">{flaggedCount != null ? flaggedCount : '—'}</div>
        <div className="stat-desc">Low quality cards</div>
      </div>
    </div>
  );
}
