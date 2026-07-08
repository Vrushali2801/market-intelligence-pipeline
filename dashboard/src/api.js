export const API = import.meta.env.VITE_API_URL || 'http://localhost:8000';

export async function apiFetch(path, opts = {}) {
  const r = await fetch(API + path, opts);
  if (!r.ok) throw new Error(`${r.status} ${r.statusText}`);
  return r.json();
}
