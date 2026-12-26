import { makeSplit, WIDE } from '../lib/split.js';
import { matchBox, roleFit, reqBadges } from '../lib/matchbox.js';
import { blend, rank } from '../lib/smart.js';
import { penalty } from '../lib/feedback.js';
import { tailorNotes, tailorBox } from '../lib/tailor.js';
import { makeExtras, makeShared } from '../lib/extras.js';
import { inCity, cityLabel, urlFor, cityCounts, placesList } from '../lib/places.js';
import { bindFilterToggle, showActive, countActive } from '../lib/filterbar.js';

const PAGE = 40;
const BAND_RANK = { Strong: 3, Moderate: 2, Stretch: 1 };
const FILTERS = ['uk-q', 'uk-family', 'uk-match', 'uk-seniority', 'uk-city', 'uk-salary', 'uk-days', 'uk-source'];
const KEY = { 'uk-q': 'q', 'uk-family': 'family', 'uk-match': 'match', 'uk-seniority': 'sen', 'uk-city': 'city', 'uk-salary': 'salary', 'uk-days': 'days', 'uk-source': 'source' };

const fmtDate = (iso) => (iso ? new Date(iso + 'T00:00:00Z').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }) : '');
const daysAgo = (iso) => (Date.now() - Date.parse(iso + 'T00:00:00Z')) / 864e5;
const safeUrl = (u) => (/^https?:\/\//i.test(u || '') ? u : null);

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

const TEMPLATE = `
<div class="v-tr v-uk">
  <h2 class="headline" id="headline"></h2>
  <section class="shared" id="shared" aria-label="Role shared with you" hidden></section>
  <p class="intro">Every UK opening we track, across all kinds of work, matched to your CV. For anyone who doesn't need a sponsored work visa: UK and Irish citizens, settled or pre-settled status, Graduate visa and dependant visa holders.</p>
  <section class="board">
    <div class="search-row">
      <input id="uk-q" type="search" placeholder="Search role, company, skill" aria-label="Search">
      <button class="btn ghost" id="uk-toggle" type="button" aria-expanded="false" aria-controls="uk-filters">Filters</button>
    </div>
    <div class="filters" id="uk-filters" hidden>
      <label>Match to your CV<select id="uk-match">
        <option value="">All jobs</option><option value="Strong">Strong matches</option><option value="Moderate">Strong or moderate</option><option value="Stretch">Strong, moderate or stretch</option>
      </select></label>
      <label>Kind of work<select id="uk-family"></select></label>
      <label>Seniority<select id="uk-seniority"></select></label>
      <label>City<select id="uk-city"></select></label>
      <label>Salary at least<select id="uk-salary">
        <option value="">Any (incl. not stated)</option><option value="20000">£20,000</option><option value="25000">£25,000</option><option value="30000">£30,000</option><option value="40000">£40,000</option><option value="50000">£50,000</option>
      </select></label>
      <label>Date<select id="uk-days">
        <option value="">Any time</option><option value="new">New today (latest daily update)</option><option value="7">Posted in the last 7 days</option><option value="30">Posted in the last 30 days</option>
      </select></label>
      <label>Source<select id="uk-source"></select></label>
      <div class="filter-actions">
        <button class="btn ghost" id="uk-reset" type="button">Reset</button>
        <button class="btn" id="uk-export" type="button">Export CSV</button>
      </div>
    </div>
    <div id="extras"></div>
    <p class="result-line"><span id="uk-count"></span><span id="uk-hint"></span></p>
    <div class="split"><ul id="uk-jobs" class="jobs"></ul><aside class="detail" id="detail" tabindex="-1" aria-label="Role details" hidden></aside></div>
    <button class="btn wide" id="uk-more" type="button" hidden>Show more</button>
  </section>
  <p class="muted small">Openings come from employers' own job boards, the Reed job board, NHS Jobs and UK university job feeds, refreshed daily. Matching uses the same skills taxonomy as the Transferable dashboard, so treat it as a guide. Every Apply button opens the original advert.</p>
</div>`;

let root = null, ctx = null, S = null;
let split = null, xf = null, showShared = () => {};
const shown = new Map();
const $ = (s, scope = root) => scope.querySelector(s);
const live = () => root && ctx && !ctx._dead;

function rescore() {
  const tr = ctx.profile()?.tr;
  S.scores = {};
  if (tr && window.Matcher) window.Matcher.score(tr, S.tax).forEach((r) => { S.scores[r.id] = r; });
}

async function refreshMeaning() {
  const tr = ctx.profile()?.tr;
  const sims = tr ? await ctx.meaning() : null;
  if (!live()) return;
  if (ctx.profile()?.tr !== tr) return;
  const notes = ctx.notes();
  S.ranked = sims && rank(S.jobs.filter((j) => sims.has(j.id)).map((j) => [j.id, blend({
    sim: sims.get(j.id), fit: scoreOf(j.family), needYears: j.req?.years || 0, cvYears: tr.years || 0,
  }) - penalty(ctx.normalise(j), notes)]));
}

const bandOf = (fid) => S.scores[fid]?.band || null;
const scoreOf = (fid) => S.scores[fid]?.score || 0;

function fill() {
  const opts = (id, values, any) => $('#' + id).replaceChildren(el('option', { value: '' }, any), ...values.map(([v, t]) => el('option', { value: v }, t)));
  const count = (key) => S.jobs.reduce((m, j) => m.set(j[key], (m.get(j[key]) || 0) + 1), new Map());
  const fc = count('family');
  opts('uk-family', S.tax.families.filter((f) => fc.get(f.id)).map((f) => [f.id, `${f.name} (${fc.get(f.id)})`]), 'All kinds of work');
  opts('uk-seniority', ['Intern / placement', 'Entry / junior', 'Mid / unspecified', 'Manager', 'Senior / lead'].map((s) => [s, s]), 'Any seniority');
  opts('uk-city', [...cityCounts(S.jobs)].sort((a, b) => b[1] - a[1]).map(([c, n]) => [c, `${c} (${n})`]), 'All UK');
  opts('uk-source', [...count('site')].sort((a, b) => b[1] - a[1]).map(([s, n]) => [s, `${s} (${n})`]), 'All sources');
}

function read() {
  return Object.fromEntries(FILTERS.map((id) => [KEY[id], $('#' + id).value]));
}

function restore() {
  const f = ctx.filters.get({});
  for (const id of FILTERS) {
    const e = $('#' + id), v = f[KEY[id]];
    if (v == null) continue;
    if (e.tagName === 'INPUT' || [...e.options].some((o) => o.value === v)) e.value = v;
  }
}

function matches(j, f) {
  if (f.family && j.family !== f.family) return false;
  if (f.sen && j.seniority !== f.sen) return false;
  if (!inCity(j, f.city)) return false;
  if (f.source && j.site !== f.source) return false;
  if (f.salary && !(j.salary_min >= Number(f.salary))) return false;
  if (f.days === 'new') { if (j.first_seen !== S.newest) return false; }
  else if (f.days && !(daysAgo(j.posted || j.first_seen) <= Number(f.days))) return false;
  if (f.match && (BAND_RANK[bandOf(j.family)] || 0) < BAND_RANK[f.match]) return false;
  if (f.q && !`${j.title} ${j.employer}`.toLowerCase().includes(f.q.toLowerCase())) return false;
  return true;
}

function list() {
  const f = read();
  const ranked = !!ctx.profile()?.tr;
  const fit = (j) => S.ranked?.get(j.id)?.raw ?? -1;
  return S.jobs.filter((j) => xf.pass(j) && matches(j, f)).sort((a, b) => (S.ranked ? fit(b) - fit(a) : 0)
    || (ranked ? scoreOf(b.family) - scoreOf(a.family) : 0)
    || String(b.posted || b.first_seen || '').localeCompare(String(a.posted || a.first_seen || '')));
}

function card(j, full = false) {
  const n = ctx.normalise(j);
  const t = ctx.isTracked(n.id);
  const fam = S.fam[j.family];
  const band = bandOf(j.family);
  const city = $('#uk-city').value;
  const url = safeUrl(urlFor(j, city));
  const pick = full ? null : split.pickButton(n.id, `${j.title}, ${j.employer}`, j.title);
  return el('li', { class: full ? 'job uk-job full' : 'job uk-job', 'data-jid': full ? null : n.id },
    el('div', { class: 'job-main' },
      el('h3', { class: 'job-title uk-title' }, pick || j.title),
      el('p', { class: 'job-meta' }, [j.employer, cityLabel(j, city), j.salary, j.posted ? `posted ${fmtDate(j.posted)}` : j.first_seen ? `first seen ${fmtDate(j.first_seen)}` : ''].filter(Boolean).join(' · ')),
      el('p', { class: 'badges' },
        band ? el('span', { class: `badge match ${band.toLowerCase()}` }, `${band} match`) : null,
        fam ? el('span', { class: 'badge' }, fam.name) : null,
        j.seniority ? el('span', { class: 'badge' }, j.seniority) : null,
        ...reqBadges(j, S.ranked?.get(j.id), ctx.profile()?.tr?.years, { sponsor: false }),
        ...xf.badges(j)),
      full ? placesList(j, safeUrl) : null,
      full ? roleFit(S.ranked?.get(j.id)) : null,
      full ? matchBox(S.scores[j.family], (c) => S.cl[c]?.name) : null,
      ctx.profile() && (full || !matchMedia(WIDE).matches) ? tailorBox(tailorNotes({ title: j.title, employer: j.employer, has: (S.scores[j.family]?.matched || []).map((c) => S.cl[c]?.name).filter(Boolean), missing: (S.scores[j.family]?.missingCore || []).map((c) => S.cl[c]?.name).filter(Boolean), needYears: j.req?.years || 0, cvYears: ctx.profile()?.tr?.years || 0 }), { open: full }) : null),
    el('div', { class: 'job-actions' },
      url ? el('a', { class: 'btn primary', href: url, target: '_blank', rel: 'noopener', 'aria-label': `Apply on ${j.site}: ${j.title} at ${j.employer} (opens the original advert)` }, `Apply on ${j.site} ↗`) : null,
      el('button', { class: 'btn save', type: 'button', onclick: () => ctx.toggle(n, 'saved') }, t?.saved ? 'Saved ✓' : 'Save'),
      el('button', { class: 'btn applied', type: 'button', onclick: () => ctx.toggle(n, 'applied') }, t?.applied ? `Applied ${fmtDate(t.applied)}` : 'Mark applied'),
      ...xf.actions(n)));
}

function render() {
  if (!live()) return;
  const rows = list();
  const has = !!ctx.profile()?.tr;
  $('#uk-match').disabled = !has;
  $('#uk-match').title = has ? '' : 'Add your CV above to filter by match';
  $('#uk-count').textContent = `${rows.length.toLocaleString('en-GB')} of ${S.jobs.length.toLocaleString('en-GB')} openings`;
  $('#uk-hint').textContent = has ? ', best matches to your CV first' : ', newest first';
  showActive($('#uk-toggle'), countActive(read()));
  const ul = $('#uk-jobs');
  const page = rows.slice(0, S.shown);
  shown.clear();
  page.forEach((j) => shown.set(ctx.normalise(j).id, j));
  ul.replaceChildren(...page.map((j) => card(j)));
  if (!rows.length) ul.append(emptyState());
  split.sync([...shown.keys()]);
  const total = S.jobs.length.toLocaleString('en-GB');
  const fit = !has ? 0 : S.ranked
    ? [...S.ranked.values()].filter((r) => r.tier === 'Strong' || r.tier === 'Good').length
    : S.jobs.filter((j) => (BAND_RANK[bandOf(j.family)] || 0) >= 2).length;
  $('#headline').textContent = has
    ? `${fit.toLocaleString('en-GB')} ${fit === 1 ? 'opening fits' : 'openings fit'} your CV, from ${total} across the UK`
    : `${total} UK openings for people who don't need a sponsored visa`;
  xf.update();
  showShared();
  $('#uk-more').hidden = rows.length <= S.shown;
}

// Name what emptied the list and offer the one step that brings roles back.
function emptyState() {
  const q = $('#uk-q').value.trim();
  const clear = (text, fn) => el('p', { class: 'empty-actions' }, el('button', { class: 'btn small', type: 'button', onclick: fn }, text));
  return q
    ? el('li', { class: 'empty' }, `No openings match “${q}”. Try fewer or different words.`, clear('Clear search', () => { $('#uk-q').value = ''; onFilter(); $('#uk-q').focus(); }))
    : el('li', { class: 'empty' }, 'No openings match these filters.', clear('Reset filters', () => $('#uk-reset').click()));
}

function onFilter() { ctx.filters.set(read()); S.shown = PAGE; render(); }

function exportCsv() {
  const cols = [['Title', 'title'], ['Employer', 'employer'], ['Kind of work', (j) => S.fam[j.family]?.name], ['Match', (j) => bandOf(j.family) || ''],
    ['Seniority', 'seniority'], ['City', 'city'], ['Salary', 'salary'], ['Posted', (j) => j.posted || ''], ['First seen', 'first_seen'], ['Source', 'site'], ['Apply URL', 'url']];
  const cell = (v) => { let s = String(v ?? ''); if (/^[=+\-@]/.test(s)) s = "'" + s; return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; };
  const csv = [cols.map((c) => c[0]).join(','), ...list().map((j) => cols.map(([, k]) => cell(typeof k === 'function' ? k(j) : j[k])).join(','))].join('\r\n');
  const a = el('a', { href: URL.createObjectURL(new Blob(['﻿' + csv], { type: 'text/csv' })), download: `uk-jobs-${new Date().toISOString().slice(0, 10)}.csv` });
  document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

async function load() {
  const [tax, jobs] = await Promise.all([ctx.asset('taxonomy/taxonomy.json'), ctx.data('jobs.json')]);
  if (!live()) return;
  S.tax = tax; S.jobs = jobs || [];
  S.newest = S.jobs.reduce((m, j) => (j.first_seen > m ? j.first_seen : m), '');
  tax.families.forEach((f) => { S.fam[f.id] = f; });
  tax.clusters.forEach((c) => { S.cl[c.id] = c; });
  rescore();
  await refreshMeaning();
  if (!live()) return;
  fill(); restore();
  for (const id of FILTERS) $('#' + id).addEventListener(id === 'uk-q' ? 'input' : 'change', onFilter);
  $('#uk-reset').addEventListener('click', () => { for (const id of FILTERS) $('#' + id).value = ''; onFilter(); });
  $('#uk-export').addEventListener('click', exportCsv);
  bindFilterToggle($('#uk-toggle'), $('#uk-filters'));
  $('#uk-more').addEventListener('click', () => { S.shown += PAGE; render(); });
  ctx.onTracker(async () => { await refreshMeaning(); render(); });
  ctx.onProfile(async (info) => {
    rescore();
    await refreshMeaning();
    if (!live()) return;
    if (!info?.meaningOnly) { $('#uk-family').value = ''; $('#uk-match').value = ''; }
    onFilter();
  });
  render();
}

export default {
  id: 'ukjobs',
  label: 'UK jobs',
  mount(el_, c) {
    root = el_; ctx = c;
    S = { tax: null, fam: {}, cl: {}, jobs: [], scores: {}, shown: PAGE, newest: '', ranked: null };
    root.innerHTML = TEMPLATE;
    split = makeSplit({
      list: $('#uk-jobs'), pane: $('#detail'),
      detail: (id) => (shown.has(id) ? card(shown.get(id), true) : null),
      onWideChange: () => { if (S.tax) render(); },
    });
    xf = makeExtras(ctx, { id: (j) => ctx.normalise(j).id, onChange: () => { if (S.tax) render(); } });
    xf.mount($('#extras'));
    showShared = makeShared(ctx, $('#shared'), {
      find: (id) => S.jobs.find((j) => ctx.normalise(j).id === id) || null,
      render: (j) => card(j, true),
      pick: (id) => { if (shown.has(id)) split.pick(id, false); },
    });
    load().catch((e) => { if (live()) $('#uk-jobs').replaceChildren(el('li', { class: 'empty muted' }, 'Could not load this dashboard. ' + e.message)); });
  },
  unmount() { if (split) split.destroy(); split = null; root = null; ctx = null; },
};
