// Mirrors norm_name in scrapers/transferable/update.py so search and job matching agree with the daily update.
const STOP = new Set(['ltd', 'limited', 'llp', 'plc', 'inc', 'uk', 'u', 'k', 'holdings', 'group', 'services', 'the', 'company', 'co',
  'gb', 'europe', 'international', 'llc', 'gmbh', 'branch', 'london']);

export function normName(n) {
  const m = /\b(?:t\/a|trading as)\s+(.+)$/i.exec(n || '');
  const s = (m ? m[1] : n || '').toLowerCase().replace(/&/g, ' and ');
  return (s.match(/[a-z0-9]+/g) || []).filter((w) => !STOP.has(w)).join(' ');
}

const words = (q) => (q.toLowerCase().replace(/&/g, ' and ').match(/[a-z0-9]+/g) || []).filter((w) => !STOP.has(w) && w !== 'and');

export function searchRegister(rows, query, limit = 30) {
  const ws = words(query);
  if (!ws.length || ws.join('').length < 2) return [];
  const hits = [];
  for (const r of rows) {
    const name = normName(r[0]);
    const toks = name.split(' ');
    if (!ws.every((w) => toks.some((t) => t.startsWith(w)))) continue;
    const exact = name === ws.join(' ') ? 0 : name.startsWith(ws[0]) ? 1 : 2;
    hits.push([exact, name.length, r]);
  }
  hits.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  return hits.slice(0, limit).map((h) => h[2]);
}

export function openingsFor(jobs, sponsorName) {
  const key = normName(sponsorName);
  return jobs.filter((j) => normName(j.employer) === key);
}
