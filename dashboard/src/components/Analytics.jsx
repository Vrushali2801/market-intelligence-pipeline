import { useEffect, useRef } from 'react';
import Chart from 'chart.js/auto';

const HORIZON_COLORS = { '1-2 years': '#059669', '3-5 years': '#d97706', '5+ years': '#dc2626' };

export default function Analytics({ cards }) {
  const horizonCanvasRef = useRef(null);
  const scoreCanvasRef = useRef(null);
  const horizonChartRef = useRef(null);
  const scoreChartRef = useRef(null);

  useEffect(() => {
    if (!cards || !cards.length) return;

    const horizonCounts = {};
    cards.forEach((c) => {
      horizonCounts[c.time_horizon] = (horizonCounts[c.time_horizon] || 0) + 1;
    });

    if (horizonChartRef.current) horizonChartRef.current.destroy();
    horizonChartRef.current = new Chart(horizonCanvasRef.current, {
      type: 'doughnut',
      data: {
        labels: Object.keys(horizonCounts),
        datasets: [{
          data: Object.values(horizonCounts),
          backgroundColor: Object.keys(horizonCounts).map((k) => HORIZON_COLORS[k] || '#6366f1'),
          borderWidth: 0,
          hoverOffset: 6,
        }],
      },
      options: {
        plugins: { legend: { position: 'bottom', labels: { color: '#64748b', font: { family: 'Inter', size: 12 } } } },
        cutout: '60%',
      },
    });

    const buckets = Array(10).fill(0);
    cards.forEach((c) => {
      const b = Math.min(9, Math.floor((c.relevance_score || 0) * 10));
      buckets[b]++;
    });

    if (scoreChartRef.current) scoreChartRef.current.destroy();
    scoreChartRef.current = new Chart(scoreCanvasRef.current, {
      type: 'bar',
      data: {
        labels: ['0–10%', '10–20%', '20–30%', '30–40%', '40–50%', '50–60%', '60–70%', '70–80%', '80–90%', '90–100%'],
        datasets: [{ data: buckets, backgroundColor: '#2563eb', borderRadius: 6, borderSkipped: false }],
      },
      options: {
        plugins: { legend: { display: false } },
        scales: {
          x: { grid: { color: '#f1f5f9' }, ticks: { color: '#94a3b8', font: { size: 10 } } },
          y: { grid: { color: '#f1f5f9' }, ticks: { color: '#94a3b8', stepSize: 1 } },
        },
      },
    });

    return () => {
      horizonChartRef.current?.destroy();
      scoreChartRef.current?.destroy();
      horizonChartRef.current = null;
      scoreChartRef.current = null;
    };
  }, [cards]);

  if (!cards || !cards.length) {
    return (
      <div className="panel empty">
        <div className="empty-icon">📊</div>
        <div className="empty-title">No data yet</div>
        <div className="empty-sub">Run the pipeline to generate analytics.</div>
      </div>
    );
  }

  return (
    <div className="charts-grid">
      <div className="panel chart-panel">
        <div className="chart-title">Time Horizon Distribution</div>
        <canvas ref={horizonCanvasRef}></canvas>
      </div>
      <div className="panel chart-panel">
        <div className="chart-title">Relevance Score Distribution</div>
        <canvas ref={scoreCanvasRef}></canvas>
      </div>
    </div>
  );
}
