// "New since your last visit". A visit is a session; reloads within GAP keep the same baseline.
const GAP = 6 * 3600e3;

export function visit(prev, ids, now = Date.now()) {
  let state;
  if (!prev || !Array.isArray(prev.ids)) state = { at: now, ids, base: null };
  else if (now - prev.at > GAP) state = { at: now, ids, base: prev.ids };
  else state = { at: now, ids, base: prev.base };
  const base = state.base ? new Set(state.base) : null;
  const isNew = (id) => !!base && !base.has(id);
  return { state, isNew, count: base ? ids.filter(isNew).length : 0 };
}
