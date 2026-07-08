export default function ControlBar({
  keywords,
  onKeywordsChange,
  minScore,
  onMinScoreChange,
  flaggedOnly,
  onFlaggedOnlyChange,
  onRunPipeline,
  onClearResults,
}) {
  return (
    <div className="panel control-bar">
      <div className="control-bar-title">Search &amp; Filters</div>
      <div className="control-row">
        <div className="control-group grow">
          <label className="control-label">Domain Keywords (comma-separated)</label>
          <input
            className="control-input"
            type="text"
            value={keywords}
            onChange={(e) => onKeywordsChange(e.target.value)}
            placeholder="e.g. open banking, embedded finance, stablecoin"
          />
        </div>
        <div className="slider-wrap">
          <span className="control-label">Min Relevance</span>
          <div className="slider-row">
            <input
              type="range"
              min="0"
              max="1"
              step="0.05"
              value={minScore}
              onChange={(e) => onMinScoreChange(parseFloat(e.target.value))}
            />
            <span className="slider-val">{Math.round(minScore * 100)}%</span>
          </div>
        </div>
        <label className="toggle-wrap">
          <span className="toggle-label">Flagged only</span>
          <span className="toggle">
            <input
              type="checkbox"
              checked={flaggedOnly}
              onChange={(e) => onFlaggedOnlyChange(e.target.checked)}
            />
            <span className="toggle-slider"></span>
          </span>
        </label>
        <button className="btn btn-primary" onClick={onRunPipeline}>
          <svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor"><path d="M8 5v14l11-7z"/></svg>
          Run Pipeline
        </button>
        <button className="btn btn-secondary" onClick={onClearResults}>
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/><path d="M10 11v6"/><path d="M14 11v6"/></svg>
          Clear Results
        </button>
      </div>
    </div>
  );
}
