export default function ProgressBanner({ visible, title, sub, pctVal, onDismiss }) {
  if (!visible) return null;
  return (
    <div className="progress-banner">
      <div className="progress-spinner"></div>
      <div className="progress-text">
        <div className="progress-title">{title}</div>
        <div className="progress-sub">{sub}</div>
        <div className="progress-bar-wrap">
          <div className="progress-bar-fill" style={{ width: `${pctVal * 100}%` }}></div>
        </div>
      </div>
      <button className="btn btn-secondary" style={{ height: 34, fontSize: 12 }} onClick={onDismiss}>
        Dismiss
      </button>
    </div>
  );
}
