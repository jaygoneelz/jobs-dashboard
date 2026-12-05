import { normalise } from './normalise.js';

const PREFIX = 'jd.';
const isObj = (v) => v && typeof v === 'object' && !Array.isArray(v);

export function makeStore(ls = globalThis.localStorage) {
  return {
    get(key, fallback) {
      try { return JSON.parse(ls.getItem(PREFIX + key)) ?? fallback; } catch { return fallback; }
    },
    set(key, value) {
      try { value == null ? ls.removeItem(PREFIX + key) : ls.setItem(PREFIX + key, JSON.stringify(value)); } catch {}
    },
    del(key) {
      try { ls.removeItem(PREFIX + key); } catch {}
    },
  };
}

function readOld(ls, key) {
  try {
    const v = JSON.parse(ls.getItem(key));
    return isObj(v) ? v : null;
  } catch {
    return null;
  }
}

const later = (a, b) => (!a ? b || null : !b ? a : a > b ? a : b);

function merge(into, id, entry) {
  const prev = into[id];
  if (!prev) { into[id] = entry; return; }
  into[id] = { ...prev, saved: prev.saved || entry.saved, applied: later(prev.applied, entry.applied) };
}

export function migrate(ls, datasets) {
  const store = makeStore(ls);
  if (ls.getItem(PREFIX + 'migrated') === '1') {
    return { tracker: store.get('tracker', {}), cv: store.get('cv', null) };
  }
  const viewOf = (id, guess) => ['scaleup', 'eu', 'transferable'].find((v) => datasets[v]?.has(id)) || guess;
  const tracker = {};

  for (const [id, t] of Object.entries(readOld(ls, 'tracker') || {})) {
    if (!isObj(t) || !(t.saved || t.applied)) continue;
    const view = viewOf(id, 'scaleup');
    const snap = isObj(t.snapshot) ? t.snapshot : {};
    const job = view === 'transferable'
      ? normalise(view, { id, title: snap.Title, employer: snap.Employer, url: snap['Apply URL'], city: snap.City })
      : normalise(view, { ...snap, 'Job ID': id });
    merge(tracker, id, { view, saved: !!t.saved, applied: t.applied || null, at: '', job });
  }
  for (const [id, t] of Object.entries(readOld(ls, 'tsj.tracker') || {})) {
    if (!isObj(t) || !(t.saved || t.applied)) continue;
    const view = viewOf(id, 'transferable');
    const job = { ...normalise('transferable', { ...t, id }), view };
    merge(tracker, id, { view, saved: !!t.saved, applied: t.applied || null, at: '', job });
  }

  const su = readOld(ls, 'cvProfile');
  const tr = readOld(ls, 'tsj.profile');
  const cv = su || tr ? { label: su?.label || '', savedAt: su?.savedAt || '', su: su || null, tr: tr || null } : null;

  store.set('tracker', tracker);
  if (cv) store.set('cv', cv);
  try { ls.setItem(PREFIX + 'migrated', '1'); } catch {}
  return { tracker, cv };
}

export function trackerToggle(tracker, job, kind, today) {
  const t = { ...tracker };
  const cur = { view: job.view, saved: false, applied: null, ...(t[job.id] || {}) };
  if (kind === 'saved') cur.saved = !cur.saved;
  else cur.applied = cur.applied ? null : today;
  if (!cur.saved && !cur.applied) delete t[job.id];
  else t[job.id] = { ...cur, at: new Date().toISOString(), job };
  return t;
}

export function resolveSaved(tracker, lists) {
  return Object.entries(tracker).map(([id, t]) => {
    const view = lists[t.view]?.has(id) ? t.view : ['scaleup', 'eu', 'transferable'].find((v) => lists[v]?.has(id)) || t.view;
    return { id, view, raw: lists[view]?.get(id) ?? null, entry: t };
  });
}
