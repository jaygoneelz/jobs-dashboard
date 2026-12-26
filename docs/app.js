// Never run inside another site's frame (GitHub Pages can't send frame-ancestors or X-Frame-Options).
if (window.top !== window.self) {
  document.documentElement.hidden = true;
  try { window.top.location.replace(window.location.href); } catch {}
  throw new Error('Framed');
}

import { makeStore, migrate, trackerToggle, trackerSet, resolveSaved, stageOf, followUpDue, listed, STAGES } from './lib/store.js';
import { visit } from './lib/seen.js';
import { startTour } from './lib/tour.js';
import { normalise } from './lib/normalise.js';
import { placeLabel } from './lib/places.js';
import { buildProfile, readCvFile } from './lib/cv.js';
import { meaningFor, fingerprintCv } from './lib/smart.js';
import scaleup from './views/scaleup.js';
import transferable from './views/transferable.js';
import eu from './views/eu.js';
import ukjobs from './views/ukjobs.js';

const VIEWS = { scaleup, transferable, eu, ukjobs };
// UK jobs shows Transferable's daily data without any visa framing.
const DATA_OF = { ukjobs: 'transferable' };
const dataOf = (v) => DATA_OF[v] || v;
const VIEW_ORDER = ['scaleup', 'transferable', 'eu'];
const LABEL = { scaleup: 'Scale-up', transferable: 'Transferable', eu: 'Europe', ukjobs: 'UK jobs' };
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const store = makeStore();
const todayIso = () => new Date().toISOString().slice(0, 10);
const fmtDate = (iso) => (iso ? new Date(iso.slice(0, 10) + 'T00:00:00Z').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' }) : '');

const S = { failed: false, status: {}, raw: {}, byId: {}, anyId: {}, norm: {}, tracker: {}, cv: null, vocab: null, tax: null, current: null, ctx: null };
const cache = new Map();
// Paths that failed to download (offline, server error), as opposed to files that don't exist yet.
const failed = new Set();

function getJson(path, force = false, priority = 'auto') {
  if (force) cache.delete(path);
  if (!cache.has(path)) {
    failed.delete(path);
    cache.set(path, fetch(path, { cache: force ? 'no-store' : 'no-cache', priority })
      .then((r) => {
        if (r.ok) return r.json();
        if (r.status !== 404) failed.add(path);
        return null;
      })
      .catch(() => { failed.add(path); return null; }));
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

function startingView() {
  const v = location.hash.slice(1).split('/')[0];
  return VIEWS[v] ? v : (VIEWS[store.get('view')] ? store.get('view') : 'scaleup');
}

async function loadData(force = false) {
  // The dashboard on screen first; the others (for counts and My list) at low priority.
  const first = dataOf(startingView());
  const [status, ...lists] = await Promise.all([
    getJson('data/status.json', force, 'high'),
    ...VIEW_ORDER.map((v) => getJson(`data/${v}/jobs.json`, force, v === first ? 'high' : 'low')),
  ]);
  S.status = status || { views: {} };
  S.failed = failed.has('data/status.json') || VIEW_ORDER.some((v) => failed.has(`data/${v}/jobs.json`));
  VIEW_ORDER.forEach((v, i) => {
    S.raw[v] = Array.isArray(lists[i]) ? lists[i] : null;
    S.norm[v] = (S.raw[v] || []).map((r) => normalise(v, r));
    S.byId[v] = new Map((S.raw[v] || []).map((r, k) => [S.norm[v][k].id, r]));
    // Roles merged from copies keep their old ids, so anything saved under them still resolves.
    S.anyId[v] = new Map(S.byId[v]);
    for (const r of S.raw[v] || []) for (const a of r.also || []) if (!S.anyId[v].has(a)) S.anyId[v].set(a, r);
  });
  S.byId.ukjobs = S.byId.transferable;
  S.anyId.ukjobs = S.anyId.transferable;
}

async function loadMatchers() {
  if (S.vocab && S.tax) return;
  [S.vocab, S.tax] = await Promise.all([getJson('skills.json'), getJson('taxonomy/taxonomy.json')]);
}

// Header and toggle

// Transferable is about kinds of work, so its tab counts role families; UK jobs counts the same openings.
function countLabel(view, rows) {
  if (view === 'transferable') {
    const n = new Set(rows.map((r) => r.family).filter(Boolean)).size;
    return `${n} role famil${n === 1 ? 'y' : 'ies'}`;
  }
  return `${rows.length.toLocaleString('en-GB')} roles`;
}

function renderHeader() {
  const when = S.status.updated_at ? new Date(S.status.updated_at) : null;
  $('#jd-updated').textContent = S.failed && !when ? 'Couldn’t reach the server'
    : when
    ? `Updated ${when.toLocaleString('en-GB', { day: 'numeric', month: 'short' })}, ${when.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' })}`
    : 'First daily update not run yet';
  for (const view of Object.keys(VIEWS)) {
    const v = dataOf(view);
    const s = S.status.views?.[v];
    const w = $(`.switch [data-view=${view}] .when`);
    const fresh = s?.ok !== false && s?.refreshed_at;
    w.textContent = !S.raw[v] ? (S.failed ? 'Couldn’t load' : 'No data yet') : fresh ? `Updated ${fmtDate(s.refreshed_at)}` : s?.ok === false ? 'Not refreshed today' : '';
    w.classList.toggle('stale', !S.raw[v] || s?.ok === false);
    $(`.switch [data-view=${view}] .n`).textContent = S.raw[v] ? countLabel(view, S.raw[v]) : '';
  }
  const n = Object.values(S.tracker).filter(listed).length;
  const due = Object.values(S.tracker).filter((t) => followUpDue(t, todayIso())).length;
  $('#jd-mylist-due').hidden = !due;
  $('#jd-mylist-due').textContent = due ? `${due} to follow up` : '';
  $('#jd-mylist-count').textContent = n ? `(${n})` : '';
}

// Routing

function route() {
  const h = location.hash.slice(1);
  const [v, ...rest] = h.split('/');
  let shared = null;
  try { shared = rest.length ? decodeURIComponent(rest.join('/')) : null; } catch {}
  const view = VIEWS[v] ? v : (VIEWS[store.get('view')] ? store.get('view') : 'scaleup');
  if (v !== view) history.replaceState(null, '', '#' + view);
  showMyList(false);
  mount(view, shared);
}

function mount(view, shared = null) {
  if (S.current === view && $('#jd-view').dataset.view === view && !shared) return;
  if (S.current && VIEWS[S.current]) { try { VIEWS[S.current].unmount(); } catch {} }
  if (S.ctx) S.ctx._dead = true;
  S.current = view;
  store.set('view', view);
  $$('.switch [data-view]').forEach((b) => b.setAttribute('aria-current', String(b.dataset.view === view)));
  const host = $('#jd-view');
  host.replaceChildren();
  host.dataset.view = view;
  if (!S.raw[dataOf(view)]) {
    host.append(S.failed
      ? el('div', { class: 'empty notice', role: 'alert' },
        el('p', { class: 'empty-title' }, 'Couldn’t load the jobs'),
        el('p', {}, 'Check your connection, then try again. Nothing you saved has been lost.'),
        el('p', { class: 'empty-actions' }, el('button', { type: 'button', class: 'btn', onclick: retry }, 'Try again')))
      : el('p', { class: 'empty notice' }, "This dashboard hasn't been refreshed yet. Try again after the next daily update."));
    return;
  }
  S.ctx = makeCtx(view, shared);
  VIEWS[view].mount(host, S.ctx);
}

function freshFor(view) {
  const ids = [...(S.byId[dataOf(view)]?.keys() || [])];
  const r = visit(store.get(`seen.${view}`, null), ids, Date.now());
  store.set(`seen.${view}`, r.state);
  return { ready: !!r.state.base, isNew: r.isNew, count: r.count };
}

function shareLink(view, id) {
  return `${location.origin}${location.pathname}#${view}/${encodeURIComponent(id)}`;
}

async function share(view, job, btn) {
  const url = shareLink(view, job.id);
  const done = (t) => { const old = btn.textContent; btn.textContent = t; setTimeout(() => { btn.textContent = old; }, 2000); };
  if (navigator.share && matchMedia('(pointer: coarse)').matches) {
    try { await navigator.share({ title: `${job.title} at ${job.employer}`, url }); return; } catch (e) { if (e.name === 'AbortError') return; }
  }
  try { await navigator.clipboard.writeText(url); done('Link copied'); } catch { btn.title = url; done('Copy failed'); }
}

function makeCtx(view, shared = null) {
  const subs = { profile: [], tracker: [] };
  const ctx = {
    view,
    _dead: false,
    subs,
    data: (path) => getJson(`data/${dataOf(view)}/${path}`),
    asset: (path) => getJson(path),
    status: S.status.views?.[dataOf(view)] || null,
    normalise: (r) => normalise(view, r),
    profile: () => S.cv,
    meaning: () => meaningFor(dataOf(view), S.cv),
    onProfile: (cb) => subs.profile.push(cb),
    updateProfile(patch) {
      S.cv = { ...S.cv, ...patch };
      store.set('cv', S.cv);
    },
    isTracked: (id) => S.tracker[id],
    toggle: (job, kind) => toggleTrack(job, kind),
    setTrack: (job, patch) => setTrack(job, patch),
    isHidden: (id) => !!S.tracker[id]?.hidden,
    notFor: (id) => S.tracker[id]?.notFor || null,
    notes: () => Object.values(S.tracker).map((t) => t.notFor).filter(Boolean),
    hiddenCount: () => Object.entries(S.tracker).filter(([id, t]) => t.hidden && S.byId[dataOf(view)]?.has(id)).length,
    fresh: freshFor(view),
    shared,
    feed: FEED[view],
    label: LABEL[view],
    closeShared: () => history.replaceState(null, '', '#' + view),
    share: (job, btn) => share(view, job, btn),
    prefs: {
      get: (k, fallback) => store.get(`${k}.${view}`, fallback),
      set: (k, v) => store.set(`${k}.${view}`, v),
    },
    onTracker: (cb) => subs.tracker.push(cb),
    filters: {
      get: (fallback = {}) => store.get(`filters.${view}`, fallback),
      set: (v) => store.set(`filters.${view}`, v),
    },
  };
  return ctx;
}

// info.meaningOnly: same CV, only its meaning fingerprint changed, so views keep the filters the user picked.
function notify(kind, info = {}) {
  if (!S.ctx || S.ctx._dead) return;
  for (const cb of S.ctx.subs[kind]) { try { cb(info); } catch (e) { console.error(e); } }
}

// Tracker

function setTrack(job, patch) {
  S.tracker = trackerSet(S.tracker, job, patch, todayIso());
  store.set('tracker', S.tracker);
  renderHeader();
  if (!$('#jd-mylist').hidden) renderMyList();
  notify('tracker');
}

function toggleTrack(job, kind) {
  S.tracker = trackerToggle(S.tracker, job, kind, todayIso());
  store.set('tracker', S.tracker);
  renderHeader();
  if (!$('#jd-mylist').hidden) renderMyList();
  notify('tracker');
}

function stageSelect(job, t) {
  const sel = el('select', { 'aria-label': `Stage for ${job.title || 'this role'}`, onchange: (e) => setTrack(job, { stage: e.target.value }) },
    ...STAGES.map((s) => el('option', { value: s.id, selected: stageOf(t) === s.id }, s.label)));
  return el('label', { class: 'stage' }, sel);
}

function noteBox(job, t) {
  const ta = el('textarea', { rows: 3, 'aria-label': `Note for ${job.title || 'this role'}`, placeholder: 'Contacts, interview dates, what to follow up on', maxlength: 2000 });
  ta.value = t.note || '';
  ta.addEventListener('change', () => setTrack(job, { note: ta.value.trim() }));
  return el('details', { class: 'note', open: !!t.note }, el('summary', {}, t.note ? 'Note' : 'Add a note'), ta);
}

function row(job, { showView = false } = {}) {
  const t = S.tracker[job.id] || {};
  const listedNow = S.anyId[dataOf(job.view)]?.has(job.id);
  const place = [job.employer, job.view === 'eu' ? placeLabel(job.city, job.country) : job.city].filter(Boolean).join(' · ');
  const meta = [job.salaryText, job.posted ? `Posted ${fmtDate(job.posted)}` : ''].filter(Boolean).join(' · ');
  const stage = stageOf(t);
  const due = followUpDue(t, todayIso());
  const since = t.stageAt && stage !== 'saved' ? `${STAGES.find((s) => s.id === stage).label} ${fmtDate(t.stageAt)}` : t.applied ? `Applied ${fmtDate(t.applied)}` : '';
  return el('li', { class: 'list-row' + (due ? ' follow-due' : ''), 'data-id': job.id },
    el('div', { class: 'tr-main' },
      el('p', { class: 'tr-title' }, job.title || 'Untitled role'),
      el('p', { class: 'tr-org' }, place),
      el('p', { class: 'tr-meta' },
        showView ? el('span', { class: `badge route route-${job.view}` }, LABEL[job.view] || job.view) : null,
        showView && !listedNow ? el('span', { class: 'badge stale' }, 'No longer listed') : null,
        since ? el('span', { class: 'badge' + (stage === 'offer' ? ' strong' : stage === 'rejected' ? ' stale' : '') }, since) : null,
        meta ? ' ' + meta : ''),
      due ? el('p', { class: 'follow-up' }, `It's been ${Math.round((Date.parse(todayIso()) - Date.parse(t.followedUp || t.applied)) / 864e5)} days with no reply. A short, polite follow-up is worth sending. `,
        el('button', { type: 'button', class: 'btn ghost small', onclick: () => setTrack(job, { followedUp: todayIso() }) }, 'I followed up')) : null,
      noteBox(job, t)),
    el('div', { class: 'tr-actions' },
      stageSelect(job, t),
      el('button', { class: 'star' + (t.saved ? ' on' : ''), 'aria-pressed': String(!!t.saved), 'aria-label': `Remove ${job.title || 'role'} from My list`, onclick: () => setTrack(job, { saved: false, applied: null, stage: undefined, note: '' }) }, '★'),
      job.url ? el('a', { class: 'btn small', href: job.url, target: '_blank', rel: 'noopener', 'aria-label': `Open the advert for ${job.title} on ${job.site || 'the original site'}` }, 'Advert ↗') : null));
}

// My list

function showMyList(on) {
  $('#jd-mylist').hidden = !on;
  $('#jd-view').hidden = on;
  $('#jd-cv').hidden = on;
  $('#jd-mylist-btn').setAttribute('aria-pressed', String(on));
  if (on) renderMyList();
}

function myListJobs() {
  return resolveSaved(Object.fromEntries(Object.entries(S.tracker).filter(([, t]) => listed(t))), S.anyId)
    .map(({ id, view, raw, entry }) => (raw ? { ...normalise(view, raw), id } : { ...entry.job, id, view }))
    .sort((a, b) => (followUpDue(S.tracker[b.id], todayIso()) - followUpDue(S.tracker[a.id], todayIso()))
      || (S.tracker[b.id].at || '').localeCompare(S.tracker[a.id].at || ''));
}

let stageFilter = '';

function renderMyList() {
  const all = myListJobs();
  const count = (id) => all.filter((j) => stageOf(S.tracker[j.id]) === id).length;
  const tab = (id, label, n) => el('button', { type: 'button', class: 'chip', 'aria-pressed': String(stageFilter === id), onclick: () => { stageFilter = id; renderMyList(); } }, `${label} (${n})`);
  $('#jd-stage-tabs').replaceChildren(tab('', 'All', all.length), ...STAGES.filter((s) => count(s.id)).map((s) => tab(s.id, s.label, count(s.id))));
  if (stageFilter && !count(stageFilter)) stageFilter = '';
  const jobs = stageFilter ? all.filter((j) => stageOf(S.tracker[j.id]) === stageFilter) : all;
  const ul = $('#jd-mylist-rows');
  ul.replaceChildren(...jobs.map((j) => row(j, { showView: true })));
  if (!all.length) ul.append(el('li', { class: 'empty' }, 'Nothing here yet. Tap ☆ on any role to save it, then track it from applied to offer.'));
}

function exportMyList() {
  const cols = ['Dashboard', 'Title', 'Employer', 'City', 'Country', 'Salary', 'Posted', 'Stage', 'Stage date', 'Applied', 'Followed up', 'Note', 'Apply URL'];
  const cell = (v) => { let s = String(v ?? ''); if (/^[=+\-@]/.test(s)) s = "'" + s; return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; };
  const lines = myListJobs().map((j) => {
    const t = S.tracker[j.id];
    return [LABEL[j.view], j.title, j.employer, j.city, j.country, j.salaryText, j.posted, STAGES.find((s) => s.id === stageOf(t)).label, t.stageAt || '', t.applied || '', t.followedUp || '', t.note || '', j.url].map(cell).join(',');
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
  ukjobs: (f) => ({ ...f, family: '', match: '' }),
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
  // On phones a returning visitor without a CV sees a one-line prompt, so the jobs start on the first screen.
  $('#jd-cv').classList.toggle('compact', !S.cv && !S.cvOpen);
  $('#jd-cv-empty').hidden = !!S.cv;
  $('#jd-cv-loaded').hidden = !S.cv;
  $('#jd-smart-hint').hidden = !!store.get('model.ready');
  if (!S.cv) return;
  $('#jd-cv-name').textContent = S.cv.label || 'your CV';
  const skills = S.cv.su?.skills?.length || 0;
  const groups = Object.keys(S.cv.tr?.clusters || {}).length;
  const how = S.cv.fp ? ', ranked by what the work involves' : '';
  $('#jd-cv-summary').textContent = `${skills} skills and ${groups} skill groups found${how}. Only these stay on this device, not your CV.`;
}

// Builds the CV's meaning fingerprint after the skills ranking is already showing, so the download never blocks it.
async function addFingerprint(text, p) {
  cvStatus('Reading your CV for meaning…' + (store.get('model.ready') ? '' : ' The first time downloads about 20 MB.'));
  let shown = -1;
  const progress = (f) => {
    // Tens only: the status line is read out by screen readers.
    const pct = Math.floor(f * 10) * 10;
    if (pct === shown || S.cv !== p) return;
    shown = pct;
    cvStatus(pct < 100 ? `Downloading the matching model: ${pct}%. Roles are ranked by skills until it's ready.` : 'Reading your CV for meaning…');
  };
  try {
    const fp = await fingerprintCv(text, store.get('model.ready') ? null : progress);
    if (S.cv !== p) return;
    store.set('model.ready', 1);
    S.cv = { ...p, fp };
    store.set('cv', S.cv);
    cvStatus('');
    renderCv();
    notify('profile', { meaningOnly: true });
  } catch {
    if (S.cv === p) cvStatus('Matching by meaning couldn’t start here, so roles are ranked by skills only.');
  }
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
  renderCv();
  notify('profile');
  if (store.get('smart', true)) addFingerprint(text, p);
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
  const smart = $('#jd-smart');
  smart.onchange = () => {
    store.set('smart', smart.checked);
    if (!S.cv) return;
    if (!smart.checked && S.cv.fp) {
      const { fp, ...rest } = S.cv;
      S.cv = rest;
      store.set('cv', S.cv);
      cvStatus('Ranking by skills only.');
      renderCv();
      notify('profile', { meaningOnly: true });
    } else if (smart.checked && !S.cv.fp) {
      cvStatus('Matching by meaning starts with your next CV. Remove this one and add it again, or pick a sample.');
    }
  };
  $('#jd-cv-upload').addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); $('#jd-cv-file').click(); } });
  $('#jd-cv-open').onclick = () => { S.cvOpen = true; renderCv(); $('#jd-cv-upload').focus(); };
  $('#jd-cv-clear').onclick = () => {
    S.cv = null;
    store.del('cv');
    resetCvFilters();
    renderCv();
    cvStatus('CV profile removed from this browser.');
    notify('profile');
  };
  $$('.switch [data-view]').forEach((b) => b.addEventListener('click', () => {
    if (location.hash === '#' + b.dataset.view) route(); else location.hash = b.dataset.view;
  }));
  $('#jd-mylist-btn').onclick = () => showMyList($('#jd-mylist').hidden);
  $('#jd-tour-btn').onclick = () => { showMyList(false); tour(); };
  for (const b of document.querySelectorAll('[data-sample]')) b.onclick = () => useSample(b.dataset.sample, b.textContent);
  $('#jd-mylist-export').onclick = exportMyList;
  $('#jd-refresh').onclick = retry;
  window.addEventListener('hashchange', route);
}

async function retry() {
  const btn = $('#jd-refresh');
  btn.classList.add('spin');
  await loadData(true);
  btn.classList.remove('spin');
  renderHeader();
  const v = S.current; S.current = null; mount(v);
}

function tour() {
  startTour({ onDone: () => store.set('tour.done', 1) });
}

const FEED = { scaleup: 'scaleup', transferable: 'uk', ukjobs: 'uk', eu: 'europe' };

async function useSample(name, label) {
  cvStatus(`Loading the ${label.toLowerCase()} sample…`);
  try {
    const r = await fetch(`samples/${name}.txt`);
    if (!r.ok) throw new Error();
    await useText(await r.text(), `Sample CV: ${label}`);
  } catch { cvStatus('Couldn’t load the sample. Check your connection and try again.'); }
}

async function init() {
  const view = startingView();
  // Set before the data arrives, so the box doesn't flick from off to on.
  const smart = $('#jd-smart');
  smart.checked = store.get('smart', !navigator.connection?.saveData);
  store.set('smart', smart.checked);
  if (store.get('visited') || store.get('tour.done')) document.documentElement.classList.add('returning');
  store.set('visited', 1);
  if (view === 'transferable' || view === 'ukjobs' || store.get('cv')) getJson('taxonomy/taxonomy.json', false, 'high');
  if (store.get('cv')) getJson('skills.json');
  await loadData();
  const sets = Object.fromEntries(VIEW_ORDER.map((v) => [v, new Set(S.byId[v].keys())]));
  const m = migrate(localStorage, sets);
  S.tracker = m.tracker;
  S.cv = m.cv;
  if (!store.get('cvFiltersClean')) { resetCvFilters(); store.set('cvFiltersClean', 1); }
  bind();
  renderHeader();
  renderCv();
  route();
  // First visit gets the tour; automated browsers (tests, crawlers) don't.
  if (!store.get('tour.done') && !navigator.webdriver) setTimeout(() => tour(), 900);
  if ('serviceWorker' in navigator) navigator.serviceWorker.register('sw.js').catch(() => {});
}

init().catch((e) => {
  console.error(e);
  $('main').prepend(el('p', { class: 'empty notice' }, 'Something went wrong loading the dashboard: ' + e.message));
});
