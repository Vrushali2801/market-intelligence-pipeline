export default function Tabs({ active, onChange, cardCount }) {
  return (
    <div className="tabs-wrap">
      <div className="tab-list">
        <button className={`tab-btn${active === 'cards' ? ' active' : ''}`} onClick={() => onChange('cards')}>
          📋 &nbsp;Trend Cards{' '}
          <span style={{ fontSize: 11, background: '#f1f5f9', padding: '1px 7px', borderRadius: 20, marginLeft: 4 }}>
            {cardCount || ''}
          </span>
        </button>
        <button className={`tab-btn${active === 'analytics' ? ' active' : ''}`} onClick={() => onChange('analytics')}>
          📊 &nbsp;Analytics
        </button>
        <button className={`tab-btn${active === 'traces' ? ' active' : ''}`} onClick={() => onChange('traces')}>
          🔍 &nbsp;LLM Traces
        </button>
      </div>
    </div>
  );
}
