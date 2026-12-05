import { makeStore, migrate, trackerToggle, resolveSaved } from './lib/store.js';
import { normalise } from './lib/normalise.js';
import { pickToday, VIEW_ORDER } from './lib/today.js';
import { buildProfile, readCvFile } from './lib/cv.js';
import { suScore, trRank } from './lib/score.js';
import scaleup from './views/scaleup.js';
import transferable from './views/transferable.js';
import eu from './views/eu.js';

const VIEWS = { scaleup, transferable, eu };
const LABEL = { scaleup: 'Scale-up UK', transferable: 'Transferable UK', eu: 'Countries EU' };
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const store = makeStore();
const todayIso = () => new Date().toISOString().slice(0, 10);
const fmtDate = (iso) => (iso ? new Date(iso.slice(0, 10) + 'T00:00:00Z').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' }) : '');

const S = { status: {}, raw: {}, byId: {}, norm: {}, tracker: {}, cv: null, vocab: null, tax: null, trScores: null, current: null, ctx: null };
const cache = new Map();

function getJson(path, force = false) {
  if (force) cache.delete(path);
  if (!cache.has(path)) {
    cache.set(path, fetch(path, force ? { cache: 'no-store' } : { cache: 'no-cache' })
      .then((r) => (r.ok ? r.json() : null))
      .catch(() => null));
  }
  return cache.get(path);
}

function el(tag, attrs = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v == null || v === false) continue;
    if (k === 'class') e.className = v;
    else if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else e.setAttribute(k, v === true ? '' : v);
  }
  for (const kid of kids.flat(Infinity)) if (kid != null && kid !== false) e.append(kid.nodeType ? kid : String(kid));
  return e;
}

async function loadData(force = false) {
  const [status, ...lists] = await Promise.all([
    getJson('data/status.json', force),
    ...VIEW_ORDER.map((v) => getJson(`data/${v}/jobs.json`, force)),
  ]);
  S.status = status || { views: {} };
  VIEW_ORDER.forEach((v, i) => {
    S.raw[v] = Array.isArray(lists[i]) ? lists[i] : null;
    S.norm[v] = (S.raw[v] || []).map((r) => normalise(v, r));
    S.byId[v] = new Map((S.raw[v] || []).map((r, k) => [S.norm[v][k].id, r]));
  });
}

async function loadMatchers() {
  if (S.vocab && S.tax) return;
  [S.vocab, S.tax] = await Promise.all([getJson('skills.json'), getJson('taxonomy/taxonomy.json')]);
}

function rescoreTransfer() {
  S.trScores = null;
  if (!S.cv?.tr || !S.tax || !window.Matcher) return;
  S.trScores = {};
  window.Matcher.score(S.cv.tr, S.tax).forEach((r) => { S.trScores[r.id] = r; });
}

// Header and toggle

function sweepDate() {
  const dates = Object.values(S.status.views || {}).map((v) => v?.refreshed_at || '').filter(Boolean).sort();
  const seen = VIEW_ORDER.flatMap((v) => S.norm[v].map((j) => j.firstSeen)).filter(Boolean).sort();
  return (S.status.updated_at || dates.at(-1) || seen.at(-1) || '').slice(0, 10);
}

function renderHeader() {
  const when = S.status.updated_at ? new Date(S.status.updated_at) : null;
  $('#jd-updated').textContent = when
    ? `Daily sweep ${when.toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })}`
    : 'Daily sweep not run yet';
  for (const v of VIEW_ORDER) {
    const s = S.status.views?.[v];
    const w = $(`.switch [data-view=${v}] .when`);
    const fresh = s?.ok !== false && s?.refreshed_at;
    w.textContent = !S.raw[v] ? 'no data yet' : fresh ? `updated ${fmtDate(s.refreshed_at)}` : s?.ok === false ? 'not refreshed today' : '';
    w.classList.toggle('stale', !S.raw[v] || s?.ok === false);
  }
  const n = Object.keys(S.tracker).length;
  $('#jd-mylist-count').textContent = n ? `(${n})` : '';
}

// Routing

function route() {
  const h = location.hash.slice(1);
  const view = VIEWS[h] ? h : (VIEWS[store.get('view')] ? store.get('view') : 'scaleup');
  if (h !== view) history.replaceState(null, '', '#' + view);
  showMyList(false);
  mount(view);
}

function mount(view) {
  if (S.current === view && $('#jd-view').dataset.view === view) return;
  if (S.current && VIEWS[S.current]) { try { VIEWS[S.current].unmount(); } catch {} }
  if (S.ctx) S.ctx._dead = true;
  S.current = view;
  store.set('view', view);
  $$('.switch [data-view]').forEach((b) => b.setAttribute('aria-current', String(b.dataset.view === view)));
  const host = $('#jd-view');
  host.replaceChildren();
  host.dataset.view = view;
  if (!S.raw[view]) {
    host.append(el('p', { class: 'empty notice' }, "This dashboard hasn't been refreshed yet. Try again after the next daily update."));
    return;
  }
  S.ctx = makeCtx(view);
  VIEWS[view].mount(host, S.ctx);
}

function makeCtx(view) {
  const subs = { profile: [], tracker: [] };
  const ctx = {
    view,
    _dead: false,
    subs,
    data: (path) => getJson(`data/${view}/${path}`),
    asset: (path) => getJson(path),
    status: S.status.views?.[view] || null,
    normalise: (r) => normalise(view, r),
    profile: () => S.cv,
    onProfile: (cb) => subs.profile.push(cb),
    updateProfile(patch) {
      S.cv = { ...S.cv, ...patch };
      store.set('cv', S.cv);
      renderToday();
    },
    isTracked: (id) => S.tracker[id],
    toggle: (job, kind) => toggleTrack(job, kind),
    onTracker: (cb) => subs.tracker.push(cb),
    filters: {
      get: (fallback = {}) => store.get(`filters.${view}`, fallback),
      set: (v) => store.set(`filters.${view}`, v),
    },
  };
  return ctx;
}

function notify(kind) {
  if (!S.ctx || S.ctx._dead) return;
  for (const cb of S.ctx.subs[kind]) { try { cb(); } catch (e) { console.error(e); } }
}

// Tracker

function toggleTrack(job, kind) {
  S.tracker = trackerToggle(S.tracker, job, kind, todayIso());
  store.set('tracker', S.tracker);
  renderHeader();
  renderToday();
  if (!$('#jd-mylist').hidden) renderMyList();
  notify('tracker');
}

function row(job, { showView = false } = {}) {
  const t = S.tracker[job.id] || {};
  const listed = S.byId[job.view]?.has(job.id);
  const place = [job.employer, job.city, job.view === 'eu' && job.country && !job.city.includes(job.country) ? job.country : ''].filter(Boolean).join(' · ');
  const meta = [job.salaryText, job.posted ? `Posted ${fmtDate(job.posted)}` : ''].filter(Boolean).join(' · ');
  return el('li', { class: 'today-row', 'data-id': job.id },
    el('div', { class: 'tr-main' },
      el('p', { class: 'tr-title' }, job.title || 'Untitled role'),
      el('p', { class: 'tr-org' }, place),
      el('p', { class: 'tr-meta' },
        showView ? el('span', { class: 'badge' }, LABEL[job.view] || job.view) : null,
        showView && !listed ? el('span', { class: 'badge stale' }, 'No longer listed') : null,
        t.applied ? el('span', { class: 'badge strong' }, `Applied ${fmtDate(t.applied)}`) : null,
        meta ? ' ' + meta : '')),
    el('div', { class: 'tr-actions' },
      el('button', { class: 'star' + (t.saved ? ' on' : ''), 'aria-pressed': String(!!t.saved), 'aria-label': t.saved ? 'Remove from My list' : 'Save role', onclick: () => toggleTrack(job, 'saved') }, t.saved ? '★' : '☆'),
      showView ? el('button', { class: 'btn ghost small' + (t.applied ? ' done' : ''), onclick: () => toggleTrack(job, 'applied') }, t.applied ? 'Applied ✓' : 'Mark applied') : null,
      job.url ? el('a', { class: 'btn small', href: job.url, target: '_blank', rel: 'noopener', 'aria-label': `Apply for ${job.title} on ${job.site || 'the original site'}` }, 'Apply ↗') : null));
}

// Today strip

function renderToday() {
  const day = sweepDate();
  const rank = S.cv ? (job) => {
    const raw = S.byId[job.view]?.get(job.id);
    if (!raw) return 0;
    if (job.view === 'transferable') return trRank(raw, S.trScores);
    return (suScore(raw, S.cv.su)?.score ?? 0) / 100;
  } : undefined;
  const groups = day ? pickToday(S.norm, S.status, day, rank) : [];
  $('#jd-today-h').textContent = day === todayIso() ? 'New today' : day ? `New on ${fmtDate(day)}` : 'New today';
  const total = groups.reduce((n, g) => n + g.jobs.length + g.more, 0);
  $('#jd-today-n').textContent = total ? ` · ${total} new` : '';
  const box = $('#jd-today-groups');
  if (!groups.length) {
    box.replaceChildren(el('p', { class: 'hint' }, 'No new roles in the latest sweep.'));
    return;
  }
  box.replaceChildren(...groups.map((g) => el('div', { class: 'today-group', 'data-view': g.view },
    el('h3', {}, LABEL[g.view], el('span', { class: 'count' }, ` · ${g.jobs.length + g.more} new`), S.cv ? el('span', { class: 'count' }, ' · best matches first') : null),
    el('ul', { class: 'today-list' }, g.jobs.map((j) => row(j))),
    g.more ? el('button', { class: 'btn ghost small more', onclick: () => { location.hash = g.view; } }, `+${g.more} more in ${LABEL[g.view]}`) : null)));
}

// My list

function showMyList(on) {
  $('#jd-mylist').hidden = !on;
  $('#jd-today').hidden = on;
  $('#jd-view').hidden = on;
  $('#jd-cv').hidden = on;
  $('#jd-mylist-btn').setAttribute('aria-pressed', String(on));
  if (on) renderMyList();
}

function myListJobs() {
  return resolveSaved(S.tracker, S.byId)
    .map(({ id, view, raw, entry }) => (raw ? normalise(view, raw) : { ...entry.job, id, view }))
    .sort((a, b) => (S.tracker[b.id].at || '').localeCompare(S.tracker[a.id].at || ''));
}

function renderMyList() {
  const jobs = myListJobs();
  const ul = $('#jd-mylist-rows');
  ul.replaceChildren(...jobs.map((j) => row(j, { showView: true })));
  if (!jobs.length) ul.append(el('li', { class: 'empty' }, 'Tap ☆ on any role to save it here.'));
}

function exportMyList() {
  const cols = ['Dashboard', 'Title', 'Employer', 'City', 'Country', 'Salary', 'Posted', 'Saved', 'Applied', 'Apply URL'];
  const cell = (v) => { let s = String(v ?? ''); if (/^[=+\-@]/.test(s)) s = "'" + s; return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; };
  const lines = myListJobs().map((j) => {
    const t = S.tracker[j.id];
    return [LABEL[j.view], j.title, j.employer, j.city, j.country, j.salaryText, j.posted, t.saved ? 'yes' : '', t.applied || '', j.url].map(cell).join(',');
  });
  const a = el('a', { href: URL.createObjectURL(new Blob(['﻿' + [cols.join(','), ...lines].join('\r\n')], { type: 'text/csv' })), download: `my-jobs-${todayIso()}.csv` });
  document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

// CV

const CV_FILTERS = {
  transferable: (f) => ({ ...f, 'f-family': '', 'f-strength': '' }),
  scaleup: (f) => ({ ...f, family: '', match: 'good' }),
  eu: (f) => ({ ...f, family: '', match: 'good' }),
};

// Filters picked from one CV's results mean nothing for the next, on every dashboard, mounted or not.
function resetCvFilters() {
  for (const [view, reset] of Object.entries(CV_FILTERS)) {
    const saved = store.get(`filters.${view}`, null);
    if (saved) store.set(`filters.${view}`, reset(saved));
  }
}

function cvStatus(t) { $('#jd-cv-status').textContent = t; }

function renderCv() {
  $('#jd-cv-empty').hidden = !!S.cv;
  $('#jd-cv-loaded').hidden = !S.cv;
  if (!S.cv) return;
  $('#jd-cv-name').textContent = S.cv.label || 'your CV';
  const skills = S.cv.su?.skills?.length || 0;
  const groups = Object.keys(S.cv.tr?.clusters || {}).length;
  $('#jd-cv-summary').textContent = `${skills} skills and ${groups} skill groups found. Only these are kept on this device, not your CV.`;
}

async function useText(text, label) {
  if (!text || text.trim().length < 80) { cvStatus('That CV looks empty. If it’s a scanned PDF, paste the text instead.'); return; }
  await loadMatchers();
  const p = buildProfile(text, { vocab: S.vocab, tax: S.tax, Matcher: window.Matcher }, label);
  if (!p.su.skills.length && !p.su.families.length && !Object.keys(p.tr.clusters || {}).length) {
    cvStatus('No recognisable skills or role types found. Try pasting the text.');
    return;
  }
  S.cv = p;
  store.set('cv', p);
  resetCvFilters();
  $('#jd-cv-text').value = '';
  $('#jd-cv-paste').hidden = true;
  cvStatus('');
  rescoreTransfer();
  renderCv();
  renderToday();
  notify('profile');
}

function bind() {
  $('#jd-cv-file').addEventListener('change', async (e) => {
    const file = e.target.files[0];
    e.target.value = '';
    if (!file) return;
    cvStatus(`Reading ${file.name}…`);
    try { await useText(await readCvFile(file), file.name); } catch (err) { cvStatus(err.message || 'Couldn’t read that file. Try a PDF or paste the text.'); }
  });
  $('#jd-cv-paste-toggle').onclick = (e) => {
    const box = $('#jd-cv-paste');
    box.hidden = !box.hidden;
    e.currentTarget.setAttribute('aria-expanded', String(!box.hidden));
  };
  $('#jd-cv-analyse').onclick = () => useText($('#jd-cv-text').value, 'pasted CV');
  $('#jd-cv-clear').onclick = () => {
    S.cv = null; S.trScores = null;
    store.del('cv');
    resetCvFilters();
    renderCv(); renderToday();
    cvStatus('CV profile removed from this browser.');
    notify('profile');
  };
  $$('.switch [data-view]').forEach((b) => b.addEventListener('click', () => {
    if (location.hash === '#' + b.dataset.view) route(); else location.hash = b.dataset.view;
  }));
  $('#jd-mylist-btn').onclick = () => showMyList($('#jd-mylist').hidden);
  $('#jd-mylist-export').onclick = exportMyList;
  $('#jd-today').open = store.get('todayOpen', true);
  $('#jd-today').addEventListener('toggle', (e) => store.set('todayOpen', e.currentTarget.open));
  $('#jd-refresh').onclick = async () => {
    const btn = $('#jd-refresh');
    btn.classList.add('spin');
    await loadData(true);
    btn.classList.remove('spin');
    renderHeader(); renderToday();
    const v = S.current; S.current = null; mount(v);
  };
  window.addEventListener('hashchange', route);
}

async function init() {
  await loadData();
  const sets = Object.fromEntries(VIEW_ORDER.map((v) => [v, new Set(S.byId[v].keys())]));
  const m = migrate(localStorage, sets);
  S.tracker = m.tracker;
  S.cv = m.cv;
  if (!store.get('cvFiltersClean')) { resetCvFilters(); store.set('cvFiltersClean', 1); }
  if (S.cv?.tr) { await loadMatchers(); rescoreTransfer(); }
  bind();
  renderHeader();
  renderCv();
  renderToday();
  route();
  if ('serviceWorker' in navigator) navigator.serviceWorker.register('sw.js').catch(() => {});
}

init().catch((e) => {
  console.error(e);
  $('main').prepend(el('p', { class: 'empty notice' }, 'Something went wrong loading the dashboard: ' + e.message));
});
