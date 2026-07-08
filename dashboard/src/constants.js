export const HORIZON = {
  '1-2 years': { color: '#059669', bg: '#ecfdf5', border: '#a7f3d0', label: 'Near-term' },
  '3-5 years': { color: '#d97706', bg: '#fffbeb', border: '#fde68a', label: 'Mid-term' },
  '5+ years': { color: '#dc2626', bg: '#fef2f2', border: '#fecaca', label: 'Long-term' },
};

export const ACTION = {
  Monitor: { color: '#2563eb', bg: '#eff6ff', border: '#bfdbfe' },
  Investigate: { color: '#d97706', bg: '#fffbeb', border: '#fde68a' },
  Pilot: { color: '#7c3aed', bg: '#f5f3ff', border: '#ddd6fe' },
  'Act Now': { color: '#dc2626', bg: '#fef2f2', border: '#fecaca' },
};

export function pct(v) {
  return v != null ? Math.round(v * 100) + '%' : '—';
}
