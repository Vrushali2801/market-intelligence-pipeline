import TrendCard from './TrendCard.jsx';
import { pct } from '../constants.js';

const EMPTY_INITIAL = {
  icon: '🔍',
  title: 'No trend cards yet',
  sub: (
    <>Enter domain keywords and click <strong>Run Pipeline</strong> to fetch and analyse live news articles.</>
  ),
};

const EMPTY_FILTERED = {
  icon: '🔍',
  title: 'No trend cards found',
  sub: 'Try different keywords or lower the relevance threshold. Click Run Pipeline to fetch fresh articles.',
};

function EmptyState({ state }) {
  return (
    <div className="panel empty">
      <div className="empty-icon">{state.icon}</div>
      <div className="empty-title">{state.title}</div>
      <div className="empty-sub">{state.sub}</div>
    </div>
  );
}

export default function TrendCardList({ cards, keywords, minScore, cached, hasRun }) {
  if (!cards || cards.length === 0) {
    return <EmptyState state={hasRun ? EMPTY_FILTERED : EMPTY_INITIAL} />;
  }

  return (
    <>
      <p className="cards-meta">
        <strong>{cards.length}</strong> card{cards.length !== 1 ? 's' : ''}
        &nbsp;·&nbsp; relevance ≥ {pct(minScore)}
        &nbsp;·&nbsp; <em>{keywords.join(', ')}</em>
        {cached && (
          <>
            &nbsp;·&nbsp;
            <span style={{ background: '#f1f5f9', color: '#64748b', fontSize: 11, fontWeight: 600, padding: '2px 8px', borderRadius: 20, border: '1px solid #e2e8f0' }}>
              💾 Saved from previous run
            </span>
          </>
        )}
      </p>
      <div>
        {cards.map((card) => (
          <TrendCard key={card.id} card={card} />
        ))}
      </div>
    </>
  );
}
