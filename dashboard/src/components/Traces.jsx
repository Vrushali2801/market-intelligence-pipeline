export default function Traces() {
  return (
    <>
      <div className="panel traces-info">
        <div className="traces-title">LLM Observability — Langfuse</div>
        <div className="traces-sub">
          Every LLM call is traced with prompts, completions, latency, and quality scores.
          Open <a href="http://localhost:3000" target="_blank" rel="noreferrer">localhost:3000 ↗</a> for the full dashboard.
        </div>
        <div className="traces-dots">
          <span className="trace-dot" style={{ '--c': '#059669' }}>relevance_scoring</span>
          <span className="trace-dot" style={{ '--c': '#2563eb' }}>summarisation</span>
          <span className="trace-dot" style={{ '--c': '#7c3aed' }}>trend_card_generation</span>
          <span className="trace-dot" style={{ '--c': '#d97706' }}>faithfulness_check</span>
        </div>
      </div>
      <iframe className="traces-frame" src="http://localhost:3000" title="Langfuse"></iframe>
    </>
  );
}
