import { useCallback, useEffect, useRef, useState } from 'react';
import Navbar from './components/Navbar.jsx';
import ControlBar from './components/ControlBar.jsx';
import ProgressBanner from './components/ProgressBanner.jsx';
import StatsRow from './components/StatsRow.jsx';
import Tabs from './components/Tabs.jsx';
import TrendCardList from './components/TrendCardList.jsx';
import Analytics from './components/Analytics.jsx';
import Traces from './components/Traces.jsx';
import Toast from './components/Toast.jsx';
import { apiFetch } from './api.js';

const MAX_MISSES = 5;
const POLL_INTERVAL_MS = 2000;
const TOAST_DURATION_MS = 3800;

export default function App() {
  const [keywordsInput, setKeywordsInput] = useState('');
  const [minScore, setMinScore] = useState(0.6);
  const [flaggedOnly, setFlaggedOnly] = useState(false);
  const [activeTab, setActiveTab] = useState('cards');

  const [displayedCards, setDisplayedCards] = useState([]);
  const [allRunCards, setAllRunCards] = useState([]);
  const [cached, setCached] = useState(false);
  const [pipelineRanThisSession, setPipelineRanThisSession] = useState(false);
  const [cardsRunId, setCardsRunId] = useState(null);

  const [progress, setProgress] = useState({ visible: false, title: '', sub: '', pctVal: 0 });
  const [toastState, setToastState] = useState({ message: '', type: 'info', show: false });

  const pollTimerRef = useRef(null);
  const toastTimerRef = useRef(null);

  const showToast = useCallback((message, type = 'info') => {
    setToastState({ message, type, show: true });
    clearTimeout(toastTimerRef.current);
    toastTimerRef.current = setTimeout(() => {
      setToastState((s) => ({ ...s, show: false }));
    }, TOAST_DURATION_MS);
  }, []);

  const loadCards = useCallback(async (runIdForCards, cachedFlag = false) => {
    const keywords = keywordsInput.split(',').map((k) => k.trim()).filter(Boolean);
    const params = new URLSearchParams({ limit: 50, min_score: minScore });
    if (runIdForCards) params.set('run_id', runIdForCards);
    if (flaggedOnly) params.set('needs_review', 'true');
    keywords.forEach((k) => params.append('keywords', k));

    try {
      const cards = await apiFetch(`/api/trends?${params}`);
      setDisplayedCards(cards);
      setCached(cachedFlag);
    } catch (e) {
      setDisplayedCards([]);
      showToast(`Could not load cards: ${e.message}`, 'error');
    }
  }, [keywordsInput, minScore, flaggedOnly, showToast]);

  // Keep the latest loadCards available to the polling loop without re-creating the interval.
  const loadCardsRef = useRef(loadCards);
  useEffect(() => {
    loadCardsRef.current = loadCards;
  }, [loadCards]);

  const stopPoll = useCallback(() => {
    clearInterval(pollTimerRef.current);
    pollTimerRef.current = null;
    setProgress((p) => ({ ...p, visible: false }));
  }, []);

  const startPoll = useCallback((runId) => {
    setProgress({ visible: true, title: 'Fetching & analysing articles…', sub: 'Starting', pctVal: 0 });
    let missCount = 0;

    pollTimerRef.current = setInterval(async () => {
      try {
        const s = await apiFetch(`/api/pipeline/status/${runId}`);
        missCount = 0;
        const pctVal = s.total ? s.processed / s.total : 0;
        setProgress({
          visible: true,
          title: 'Fetching & analysing articles…',
          sub: `${s.processed} of ${s.total || '?'} scored`,
          pctVal,
        });

        if (s.status === 'complete') {
          clearInterval(pollTimerRef.current);
          pollTimerRef.current = null;
          setProgress((p) => ({ ...p, visible: false }));

          const msg = s.processed > 0
            ? `✓ Complete — ${s.processed} trend cards generated`
            : '✓ Complete — using saved results from a previous run';
          showToast(msg, 'success');
          setPipelineRanThisSession(true);

          const resolvedCardsRunId = s.cards_run_id || runId;
          setCardsRunId(resolvedCardsRunId);
          const isCachedRun = s.processed === 0;

          try {
            const p = new URLSearchParams({ limit: 200, min_score: 0 });
            p.set('run_id', resolvedCardsRunId);
            const all = await apiFetch(`/api/trends?${p}`);
            setAllRunCards(all);
          } catch {
            setAllRunCards([]);
          }

          loadCardsRef.current(resolvedCardsRunId, isCachedRun);
        } else if (s.status === 'failed') {
          clearInterval(pollTimerRef.current);
          pollTimerRef.current = null;
          setProgress((p) => ({ ...p, visible: false }));
          showToast('Pipeline failed — check backend logs.', 'error');
        }
      } catch {
        missCount++;
        if (missCount >= MAX_MISSES) {
          clearInterval(pollTimerRef.current);
          pollTimerRef.current = null;
          setProgress((p) => ({ ...p, visible: false }));
          showToast('Lost contact with the pipeline run.', 'error');
        }
      }
    }, POLL_INTERVAL_MS);
  }, [showToast]);

  useEffect(() => () => clearInterval(pollTimerRef.current), []);

  const runPipeline = useCallback(async () => {
    const keywords = keywordsInput.split(',').map((k) => k.trim()).filter(Boolean);
    if (!keywords.length) {
      showToast('Please enter at least one keyword.', 'error');
      return;
    }
    try {
      const data = await apiFetch('/api/pipeline/run', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ articles: [], domain_keywords: keywords }),
      });
      showToast('Pipeline started!', 'info');
      startPoll(data.run_id);
    } catch (e) {
      showToast(`Failed to start pipeline: ${e.message}`, 'error');
    }
  }, [keywordsInput, showToast, startPoll]);

  const clearResults = useCallback(() => {
    setDisplayedCards([]);
    setAllRunCards([]);
    setCached(false);
    setPipelineRanThisSession(false);
    setCardsRunId(null);
  }, []);

  // Re-filter when the score slider or flagged toggle changes, but only once a run has produced results.
  useEffect(() => {
    if (pipelineRanThisSession) loadCards(cardsRunId, cached);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [minScore, flaggedOnly]);

  const avgRelevance = displayedCards.length
    ? displayedCards.reduce((s, c) => s + (c.relevance_score || 0), 0) / displayedCards.length
    : null;
  const faithCards = displayedCards.filter((c) => c.faithfulness_score != null);
  const avgFaithfulness = faithCards.length
    ? faithCards.reduce((s, c) => s + c.faithfulness_score, 0) / faithCards.length
    : null;
  const flaggedCount = displayedCards.filter((c) => c.needs_review).length;

  const keywordsList = keywordsInput.split(',').map((k) => k.trim()).filter(Boolean);

  return (
    <>
      <Navbar />
      <div className="main">
        <div className="page-header">
          <h1 className="page-title">Market Intelligence Dashboard</h1>
          <p className="page-subtitle">Multi-agent pipeline · Real-time news analysis · LangGraph + Groq + Langfuse</p>
        </div>

        <ControlBar
          keywords={keywordsInput}
          onKeywordsChange={setKeywordsInput}
          minScore={minScore}
          onMinScoreChange={setMinScore}
          flaggedOnly={flaggedOnly}
          onFlaggedOnlyChange={setFlaggedOnly}
          onRunPipeline={runPipeline}
          onClearResults={clearResults}
        />

        <ProgressBanner
          visible={progress.visible}
          title={progress.title}
          sub={progress.sub}
          pctVal={progress.pctVal}
          onDismiss={stopPoll}
        />

        <StatsRow
          avgRelevance={displayedCards.length ? avgRelevance : null}
          avgFaithfulness={displayedCards.length ? avgFaithfulness : null}
          flaggedCount={displayedCards.length ? flaggedCount : null}
        />

        <Tabs active={activeTab} onChange={setActiveTab} cardCount={displayedCards.length} />

        <div className="tab-panel active">
          {activeTab === 'cards' && (
            <TrendCardList
              cards={displayedCards}
              keywords={keywordsList}
              minScore={minScore}
              cached={cached}
              hasRun={pipelineRanThisSession}
            />
          )}
          {activeTab === 'analytics' && <Analytics cards={allRunCards} />}
          {activeTab === 'traces' && <Traces />}
        </div>
      </div>

      <Toast message={toastState.message} type={toastState.type} show={toastState.show} />
    </>
  );
}
