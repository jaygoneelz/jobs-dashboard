export const VIEW_ORDER = ['scaleup', 'transferable', 'eu'];

export function pickToday(byView, status, today, rank, cap = 8) {
  const groups = [];
  for (const view of VIEW_ORDER) {
    if (!byView[view] || status?.views?.[view]?.ok === false) continue;
    const fresh = byView[view].filter((j) => j.firstSeen === today);
    if (!fresh.length) continue;
    const sorted = rank
      ? [...fresh].sort((a, b) => rank(b) - rank(a))
      : [...fresh].sort((a, b) => (b.posted || '').localeCompare(a.posted || ''));
    groups.push({ view, jobs: sorted.slice(0, cap), more: Math.max(0, fresh.length - cap) });
  }
  return groups;
}
