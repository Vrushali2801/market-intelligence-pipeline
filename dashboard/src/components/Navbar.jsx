export default function Navbar() {
  return (
    <nav className="navbar">
      <div className="navbar-brand">
        <div className="navbar-logo">📡</div>
        <span className="navbar-title">MarketIntel</span>
        <span className="navbar-badge">BETA</span>
      </div>
      <div className="navbar-links">
        <a className="navbar-link" href="http://localhost:8000/docs" target="_blank" rel="noreferrer">API Docs</a>
        <a className="navbar-link" href="http://localhost:5678" target="_blank" rel="noreferrer">n8n</a>
        <a className="navbar-link" href="http://localhost:3000" target="_blank" rel="noreferrer">Langfuse</a>
        <span className="status-dot">Live</span>
      </div>
    </nav>
  );
}
