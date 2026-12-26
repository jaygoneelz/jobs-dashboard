import { searchRegister, openingsFor } from '../lib/sponsors.js';
import { makeSplit, WIDE } from '../lib/split.js';
import { matchBox, roleFit, reqBadges } from '../lib/matchbox.js';
import { blend, rank } from '../lib/smart.js';
import { penalty } from '../lib/feedback.js';
import { tailorNotes, tailorBox } from '../lib/tailor.js';
import { makeExtras, makeShared } from '../lib/extras.js';
import { inCity, cityLabel, urlFor, cityCounts, placesList } from '../lib/places.js';
import { bindFilterToggle, showActive, countActive } from '../lib/filterbar.js';

const PAGE = 40;
const ROUTES = { S: 'Skilled Worker', U: 'Scale-up' };
const BAND_RANK = { Strong: 3, Moderate: 2, Stretch: 1 };
const FILTER_IDS = ['f-q', 'f-family', 'f-strength', 'f-seniority', 'f-city', 'f-salary', 'f-days', 'f-source', 'f-sponsor'];

const gbp = (n) => '£' + Math.round(n).toLocaleString('en-GB');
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
<div class="v-tr">
  <h2 class="headline" id="headline"></h2>
  <section class="shared" id="shared" aria-label="Role shared with you" hidden></section>
  <p class="intro">See which UK role families your experience carries over to, including ones outside your job title. For each one you get the skills that transfer, what your CV doesn't show yet, typical pay, and live openings.</p>
  <details class="note small"><summary>How matching works</summary><p>A guide, not a verdict. Matching uses an open skills taxonomy and, when matching by meaning is on, a small language model that runs in your browser to compare what the work involves. It can still miss things a person would spot.</p></details>

  <section id="profile-section" class="card" hidden>
    <h2>From your CV</h2>
    <div id="profile"></div>
  </section>

  <section id="families-section" class="card">
    <div class="section-head">
      <h2>Role families</h2>
      <label class="inline">Show
        <select id="fam-band">
          <option value="Stretch">Strong, moderate and stretch</option>
          <option value="Moderate">Strong and moderate</option>
          <option value="Strong">Strong only</option>
          <option value="all" id="fam-all">All role families</option>
        </select>
      </label>
    </div>
    <p class="muted" id="fam-intro"></p>
    <div id="families" class="families"></div>
  </section>

  <section id="jobs-section" class="card">
    <h2>Live UK openings</h2>
    <p class="muted" id="meta"></p>
    <div class="search-row">
      <input id="f-q" type="search" placeholder="Search role, company, skill" aria-label="Search openings">
      <button class="btn ghost" id="toggle-filters" type="button" aria-expanded="false" aria-controls="filters">Filters</button>
    </div>
    <div class="filters" id="filters" hidden>
      <label>Role family<select id="f-family"></select></label>
      <label>Transfer strength<select id="f-strength">
        <option value="">Any</option><option value="Strong">Strong</option><option value="Moderate+">Strong or moderate</option><option value="Stretch+">Strong, moderate or stretch</option>
      </select></label>
      <label>Seniority<select id="f-seniority"></select></label>
      <label>City<select id="f-city"></select></label>
      <label>Salary at least<select id="f-salary">
        <option value="">Any (incl. not stated)</option><option value="25000">£25,000</option><option value="30000">£30,000</option><option value="33400">£33,400 (Skilled Worker new-entrant floor)</option><option value="41700">£41,700 (Skilled Worker general threshold)</option><option value="50000">£50,000</option>
      </select></label>
      <label>Date posted<select id="f-days">
        <option value="">Any time</option><option value="new">New today (latest daily update)</option><option value="1">Posted in the last 24 hours</option><option value="7">Last 7 days</option><option value="14">Last 14 days</option><option value="30">Last 30 days</option>
      </select></label>
      <label>Source<select id="f-source"></select></label>
      <label>Visa sponsorship<select id="f-sponsor">
        <option value="">All jobs, sponsored or not</option><option value="yes">Licensed sponsors only</option><option value="no">Not on the sponsor register (e.g. Graduate visa)</option>
      </select></label>
      <div class="filter-actions">
        <button class="btn ghost" id="reset" type="button">Reset</button>
        <button class="btn" id="export" type="button">Export CSV</button>
      </div>
    </div>
    <div id="extras"></div>
    <p class="result-line"><span id="count"></span> <button class="btn small ghost" id="clear-employer" type="button" hidden>Show all employers</button></p>
    <p class="muted small" id="sponsor-note" hidden>On a Graduate visa you can take any role, but if you plan to switch to a Skilled Worker visa later, the employer will need to be on the register. “Licensed sponsor” means the employer's name matches the Home Office register of licensed sponsors (Skilled Worker or Scale-up route). It doesn't mean this role will be sponsored: check the advert and confirm visa details on <a href="https://www.gov.uk/skilled-worker-visa" target="_blank" rel="noopener">gov.uk</a>.</p>
    <div class="split"><ul id="jobs" class="jobs"></ul><aside class="detail" id="detail" tabindex="-1" aria-label="Role details" hidden></aside></div>
    <button class="btn wide" id="more" type="button" hidden>Show more</button>
  </section>

  <section id="sponsors-section" class="card">
    <h2>Visa sponsors</h2>
    <p class="muted">Openings below come from employers on the Home Office register of licensed sponsors <em>and</em> from employers who aren't on it. If you need a work visa, filter to licensed sponsors. If you don't (for example on a Graduate visa or with settled status), every role is open to you. Search the full register to check any employer and see its open roles here.</p>
    <label class="sp-search"><span class="small muted">Employer name</span><input id="sp-q" type="search" placeholder="e.g. Reach, Guardian, NHS, Deloitte" autocomplete="off"></label>
    <p class="muted small" id="sp-status" role="status"></p>
    <ul id="sp-results" class="sp-results"></ul>
    <p class="muted small">Being on the register means the employer can sponsor, not that every role will be. Check the advert and the rules on <a href="https://www.gov.uk/skilled-worker-visa" target="_blank" rel="noopener">gov.uk</a>.</p>
  </section>

  <section class="card" id="about">
    <h2>Sources, privacy and credits</h2>
    <details>
      <summary>Where the numbers come from</summary>
      <ul>
        <li><strong>Skills taxonomy:</strong> <span id="tax-counts">skill groups and role families</span>, each linked to an ESCO occupation and its essential skills, an O*NET occupation code and a UK SOC 2020 code. <a href="https://github.com/jaygoneelz/jobs-dashboard/blob/main/scrapers/transferable/TAXONOMY.md" target="_blank" rel="noopener">Full design and scoring rules</a>.</li>
        <li><strong>Pay:</strong> full-time gross annual pay for each family's SOC 2020 group, from ONS ASHE 2026 provisional, Table 14.7a (published 22 October 2026). The lower quartile covers everyone in that occupation, not only new starters, so treat it as the lower end of typical pay rather than a starting salary.</li>
        <li><strong>Openings:</strong> employers' own public job boards (Greenhouse, Lever, Ashby, Workable, SmartRecruiters, Teamtailor, Recruitee, Pinpoint, Workday) the official Reed API, the NHS Jobs search feed and the job feeds of 26 UK universities. Internal-only roles are left out. Refreshed daily. Every Apply button opens the original advert and names the site.</li>
        <li><strong>Salary filter thresholds:</strong> £41,700 is the Skilled Worker general salary threshold and £33,400 the reduced floor for new entrants, as published on <a href="https://www.gov.uk/skilled-worker-visa/your-job" target="_blank" rel="noopener">gov.uk</a> (checked 2 Dec 2026). The going rate for each occupation can be higher, so check gov.uk.</li>
        <li><strong>Visa sponsors:</strong> the latest Home Office <a href="https://www.gov.uk/government/publications/register-of-licensed-sponsors-workers" target="_blank" rel="noopener">register of licensed sponsors</a>, Skilled Worker and Scale-up routes, matched by employer name.</li>
      </ul>
    </details>
    <details>
      <summary>Privacy</summary>
      <p>Your CV is read with pdf.js or mammoth inside this page. Its text is never sent anywhere and is discarded after analysis. When matching by meaning is on, a small language model downloaded from this site reads the CV in your browser and keeps a list of numbers summarising it, alongside the skills below; the text itself still isn’t kept. Only the matched skill groups, the words that matched, your experience band, and your saved or applied roles are kept, in this browser's local storage. <em>Remove CV</em> deletes the profile; clearing site data deletes everything. The page loads no analytics or third-party scripts.</p>
    </details>
    <details>
      <summary>Credits and licences</summary>
      <ul>
        <li>This service uses the ESCO classification of the European Commission.</li>
        <li>Includes information from the O*NET 30.3 Database by the U.S. Department of Labor, Employment and Training Administration (USDOL/ETA), used under the CC BY 4.0 licence. Adapted: occupation codes only. O*NET® is a trademark of USDOL/ETA.</li>
        <li>Contains public sector information licensed under the Open Government Licence v3.0 (ONS ASHE, ONS SOC 2020, Home Office register of licensed sponsors).</li>
        <li>Job data from <a href="https://www.reed.co.uk" target="_blank" rel="noopener">reed.co.uk</a> where shown.</li>
        <li>PDF reading by pdf.js (Apache 2.0); DOCX reading by mammoth.js (BSD 2-Clause).</li>
      </ul>
    </details>
  </section>

  <template id="job-tpl">
    <li class="job">
      <div class="job-main">
        <h3 class="job-title"></h3>
        <p class="job-meta"></p>
        <p class="badges"></p>
      </div>
      <div class="job-actions">
        <a class="btn primary apply" target="_blank" rel="noopener"></a>
        <button class="btn save" type="button">Save</button>
        <button class="btn applied" type="button">Mark applied</button>
      </div>
    </li>
  </template>
</div>`;

let root = null, ctx = null;
let S = null;
let split = null, xf = null, showShared = () => {};
const shown = new Map();

const $ = (s, scope = root) => scope.querySelector(s);
const $$ = (s) => [...root.querySelectorAll(s)];
const live = () => root && ctx && !ctx._dead;

function rescore() {
  S.profile = ctx.profile()?.tr || null;
  S.scores = {};
  if (S.profile && S.tax && window.Matcher) window.Matcher.score(S.profile, S.tax).forEach((r) => { S.scores[r.id] = r; });
}

async function refreshMeaning() {
  const p = S.profile;
  const sims = p ? await ctx.meaning() : null;
  if (!live()) return;
  if (S.profile !== p) return;
  const notes = ctx.notes();
  S.ranked = sims && rank(S.jobs.filter((j) => sims.has(j.id)).map((j) => [j.id, blend({
    sim: sims.get(j.id), fit: S.scores[j.family]?.score || 0, needYears: j.req?.years || 0, cvYears: S.profile.years || 0,
  }) - penalty(ctx.normalise(j), notes)]));
}

function renderProfile() {
  const box = $('#profile');
  $('#profile-section').hidden = !S.profile;
  box.replaceChildren();
  if (!S.profile) return;
  const p = S.profile;
  const groups = Object.entries(p.clusters).sort((a, b) => b[1].length - a[1].length);
  const field = (p.fieldFamilies || []).filter((id) => S.fam[id]);
  box.append(
    el('p', {}, el('strong', {}, 'Experience: '), `${p.level} (about ${p.years} years from the dates on your CV)`,
      field.length ? ' · ' : '', field.length ? el('strong', {}, 'Your field: ') : '', field.map((id) => S.fam[id].name).join(', ')),
    el('p', { class: 'muted small' }, 'Skill groups found (hover or tap for the words that matched):'),
    el('div', { class: 'chips' }, groups.filter(([id]) => S.cl[id]).map(([id, words]) => el('span', { class: 'chip', title: words.join(', '), tabindex: '0' }, S.cl[id].name, el('span', { class: 'chip-n' }, words.length)))),
  );
}

function openings(fid) {
  const list = S.jobs.filter((j) => j.family === fid);
  return { all: list.length, sponsor: list.filter((j) => j.sponsor).length };
}

function salaryLine(f) {
  const s = f.salary;
  return el('p', { class: 'salary' },
    el('span', { class: 'pay' }, gbp(s.median)), el('span', { class: 'muted' }, ' typical full-time pay'),
    s.p25 ? el('span', { class: 'muted small quartile' }, `Lower quartile ${gbp(s.p25)}`) : null);
}

function sourcesLine(f) {
  const s = f.salary;
  return el('p', { class: 'small muted' }, 'Pay: ', el('a', { href: s.source_url, target: '_blank', rel: 'noopener' }, 'ONS ASHE 2026 provisional'),
    `, SOC ${f.soc} ${s.soc_title}, published ${fmtDate(s.published)}${s.p25 ? '' : ' (lower quartile not published: sample too small)'}. Skills: ESCO `,
    el('a', { href: f.esco.uri, target: '_blank', rel: 'noopener' }, f.esco.label), ` (ISCO ${f.esco.isco}) · O*NET ${f.onet || 'no direct match'}.`);
}

function renderFamilies() {
  const box = $('#families');
  box.replaceChildren();
  const min = $('#fam-band').value;
  const scored = !!S.profile;
  $('#fam-intro').textContent = scored
    ? 'Ranked by how much of each family’s core and supporting skills your CV shows. “Not shown in your CV” means no matching words were found, not that you lack the skill.'
    : 'Add your CV above to rank these by fit. Until then, families with the most openings come first.';
  let fams = S.tax.families.slice();
  if (!scored) {
    const n = S.jobs.reduce((m, j) => m.set(j.family, (m.get(j.family) || 0) + 1), new Map());
    fams.sort((a, b) => (n.get(b.id) || 0) - (n.get(a.id) || 0));
  }
  if (scored) {
    fams.sort((a, b) => S.scores[b.id].score - S.scores[a.id].score);
    if (min !== 'all') fams = fams.filter((f) => (BAND_RANK[S.scores[f.id].band] || 0) >= BAND_RANK[min]);
  }
  if (!fams.length) { box.append(el('p', { class: 'muted' }, 'No families at this strength. Try showing more.')); return; }
  for (const f of fams) box.append(familyCard(f, scored ? S.scores[f.id] : null));
}

function familyCard(f, r) {
  const o = openings(f.id);
  const head = el('div', { class: 'fam-head' },
    el('h3', {}, f.name),
    r && r.band ? el('span', { class: `band ${r.band.toLowerCase()}` }, r.band) : r ? el('span', { class: 'band weak' }, 'Weak match') : null,
    r && r.field ? el('span', { class: 'tag' }, 'Your field') : null);
  const kids = [head, salaryLine(f)];
  if (r) {
    const fill = el('span');
    fill.style.width = `${Math.round(r.score * 100)}%`;
    kids.push(el('div', { class: 'meter', title: `Score ${r.score.toFixed(2)}` }, fill));
    if (r.matched.length) {
      kids.push(el('p', {}, el('strong', {}, 'Why it transfers: '),
        r.matched.map((c, i) => [i ? '; ' : '', el('span', { class: f.core.includes(c) ? 'core' : '' }, S.cl[c].name), ` (${(S.profile.clusters[c] || []).slice(0, 3).join(', ')})`])));
    }
    const missing = [...r.missingCore, ...r.missingSupport];
    if (missing.length) {
      kids.push(el('details', { class: 'gaps' },
        el('summary', {}, el('strong', {}, 'Not shown in your CV: '), missing.map((c) => S.cl[c].name + (r.missingCore.includes(c) ? ' (core)' : '')).join(', ')),
        el('ul', {}, missing.map((c) => el('li', {}, el('strong', {}, S.cl[c].name + ': '), 'ESCO skills such as ', S.cl[c].esco_skills.slice(0, 4).join(', '), '. Example CV words: ', S.cl[c].keywords.slice(0, 5).join(', '), '.')))));
    }
  }
  kids.push(
    el('details', { class: 'esco' }, el('summary', {}, 'What employers look for'),
      el('p', { class: 'small' }, f.esco.essential_skills.join(' · ')),
      sourcesLine(f)),
    el('div', { class: 'fam-foot' },
      el('span', { class: 'openings' }, el('strong', {}, o.all.toLocaleString('en-GB')), ` live ${o.all === 1 ? 'opening' : 'openings'}`,
        o.sponsor ? el('span', { class: 'muted small sub' }, `${o.sponsor} at licensed sponsors`) : null),
      o.all ? el('button', { class: 'btn small-btn', type: 'button', onclick: () => showFamily(f.id) }, 'Show openings') : null));
  return el('article', { class: 'fam' }, kids);
}

function showFamily(fid) {
  $('#f-family').value = fid;
  onFilter();
  $('#jobs-section').scrollIntoView({ behavior: 'smooth' });
}

function fillFilters() {
  const opts = (sel, values, any) => { $(sel).replaceChildren(el('option', { value: '' }, any), ...values.map(([v, t]) => el('option', { value: v }, t))); };
  const count = (key) => S.jobs.reduce((m, j) => m.set(j[key], (m.get(j[key]) || 0) + 1), new Map());
  const fc = count('family');
  opts('#f-family', S.tax.families.map((f) => [f.id, `${f.name} (${fc.get(f.id) || 0})`]), 'All role families');
  opts('#f-seniority', ['Intern / placement', 'Entry / junior', 'Mid / unspecified', 'Manager', 'Senior / lead'].map((s) => [s, s]), 'Any seniority');
  opts('#f-city', [...cityCounts(S.jobs)].sort((a, b) => b[1] - a[1]).map(([c, n]) => [c, `${c} (${n})`]), 'All UK');
  opts('#f-source', [...count('site')].sort((a, b) => b[1] - a[1]).map(([s, n]) => [s, `${s} (${n})`]), 'All sources');
}

function readFilters() {
  const f = {};
  for (const id of FILTER_IDS) { const e = $('#' + id); f[id] = e.type === 'checkbox' ? e.checked : e.value; }
  return f;
}

function restoreFilters() {
  const f = ctx.filters.get({});
  for (const id of FILTER_IDS) {
    const e = $('#' + id);
    if (!(id in f)) continue;
    if (e.type === 'checkbox') e.checked = !!f[id];
    else if ([...(e.options || [])].some((o) => o.value === f[id]) || e.tagName === 'INPUT') e.value = f[id];
  }
}

const strengthOf = (fid) => (S.scores[fid] ? S.scores[fid].band : null);

function matches(j, f) {
  if (S.employer && openingsFor([j], S.employer).length === 0) return false;
  if (f['f-family'] && j.family !== f['f-family']) return false;
  if (f['f-seniority'] && j.seniority !== f['f-seniority']) return false;
  if (!inCity(j, f['f-city'])) return false;
  if (f['f-source'] && j.site !== f['f-source']) return false;
  if (f['f-sponsor'] === 'yes' && !j.sponsor) return false;
  if (f['f-sponsor'] === 'no' && j.sponsor) return false;
  if (f['f-salary'] && !(j.salary_min >= Number(f['f-salary']))) return false;
  if (f['f-days'] === 'new') { if (j.first_seen !== S.newest) return false; }
  else if (f['f-days'] && !(daysAgo(j.posted || j.first_seen) <= Number(f['f-days']))) return false;
  if (f['f-strength']) {
    const b = BAND_RANK[strengthOf(j.family)] || 0;
    const need = { Strong: 3, 'Moderate+': 2, 'Stretch+': 1 }[f['f-strength']];
    if (b < need) return false;
  }
  if (f['f-q']) {
    const q = f['f-q'].toLowerCase();
    if (!`${j.title} ${j.employer}`.toLowerCase().includes(q)) return false;
  }
  return true;
}

function filtered() {
  const f = readFilters();
  const fit = (j) => S.ranked?.get(j.id)?.raw ?? -1;
  return S.jobs.filter((j) => xf.pass(j) && matches(j, f)).sort((a, b) => fit(b) - fit(a)
    || (BAND_RANK[strengthOf(b.family)] || 0) - (BAND_RANK[strengthOf(a.family)] || 0)
    || String(b.posted || b.first_seen || '').localeCompare(String(a.posted || a.first_seen || '')));
}

function onFilter(e) { if (e && e.isTrusted) S.employer = null; ctx.filters.set(readFilters()); S.shown = PAGE; renderJobs(); }

function renderMeta() {
  const m = S.meta;
  if (!m.updated) { $('#meta').textContent = 'No openings data yet: the first daily refresh hasn’t run.'; return; }
  const portals = (m.portals || []).map((p) => `${p.name}: ${p.status === 'ok' ? p.roles + ' roles' : p.status}`).join(' · ');
  const reg = m.register && m.register.date ? ` Sponsor register dated ${fmtDate(m.register.date)}.` : '';
  $('#meta').textContent = `${m.roles} openings, updated ${new Date(m.updated).toLocaleString('en-GB', { dateStyle: 'medium', timeStyle: 'short' })}. Employer boards read: ${m.boards.ok} of ${m.boards.total}. ${portals}.${reg}`;
}

function emptyState() {
  const q = $('#f-q').value.trim();
  const clear = (text, fn) => el('p', { class: 'empty-actions' }, el('button', { class: 'btn small', type: 'button', onclick: fn }, text));
  return q
    ? el('li', { class: 'empty' }, `No openings match “${q}”. Try fewer or different words.`, clear('Clear search', () => { $('#f-q').value = ''; onFilter(); $('#f-q').focus(); }))
    : el('li', { class: 'empty' }, 'No openings match these filters.', clear('Reset filters', () => $('#reset').click()));
}

function renderJobs() {
  if (!live()) return;
  const list = filtered();
  const ul = $('#jobs');
  ul.replaceChildren();
  $('#sponsor-note').hidden = !$('#f-sponsor').value;
  $('#f-strength').disabled = !S.profile;
  $('#f-strength').title = S.profile ? '' : 'Add your CV to filter by transfer strength';
  const fam = S.fam[$('#f-family').value];
  $('#count').textContent = `${list.length.toLocaleString('en-GB')} of ${S.jobs.length.toLocaleString('en-GB')} openings`
    + (fam ? ` in ${fam.name}` : '') + (S.employer ? ` at ${S.employer}` : '');
  $('#clear-employer').hidden = !S.employer;
  showActive($('#toggle-filters'), countActive(Object.fromEntries(FILTER_IDS.map((id) => [id, $('#' + id).value])), {}, ['f-q']));
  if (!list.length) ul.append(emptyState());
  shown.clear();
  list.slice(0, S.shown).forEach((j) => { shown.set(ctx.normalise(j).id, j); ul.append(jobCard(j)); });
  split.sync([...shown.keys()]);
  renderHeadline();
  xf.update();
  showShared();
  $('#more').hidden = list.length <= S.shown;
}

function renderHeadline() {
  const n = S.jobs.length.toLocaleString('en-GB');
  if (!S.profile) { $('#headline').textContent = `${n} UK openings, grouped by the kinds of work your skills carry over to`; return; }
  const fit = S.ranked
    ? [...S.ranked.values()].filter((r) => r.tier === 'Strong' || r.tier === 'Good').length
    : S.jobs.filter((j) => (BAND_RANK[strengthOf(j.family)] || 0) >= 2).length;
  $('#headline').textContent = `${fit.toLocaleString('en-GB')} ${fit === 1 ? 'opening fits' : 'openings fit'} your CV, from ${n} across the UK`;
}

function jobCard(j, full = false) {
  const li = $('#job-tpl').content.firstElementChild.cloneNode(true);
  const fam = S.fam[j.family];
  const band = strengthOf(j.family);
  const id = ctx.normalise(j).id;
  const pick = full ? null : split.pickButton(id, `${j.title}, ${j.employer}`, j.title);
  if (pick) $('.job-title', li).append(pick); else $('.job-title', li).textContent = j.title;
  if (full) {
    li.classList.add('full');
    const rf = roleFit(S.ranked?.get(j.id));
    if (rf) $('.job-main', li).append(rf);
    const box = matchBox(S.scores[j.family], (c) => S.cl[c]?.name);
    if (box) $('.job-main', li).append(box);
  } else li.dataset.jid = id;
  if (S.profile && (full || !matchMedia(WIDE).matches)) {
    const tb = tailorBox(tailorNotes({ title: j.title, employer: j.employer, has: (S.scores[j.family]?.matched || []).map((c) => S.cl[c]?.name).filter(Boolean), missing: (S.scores[j.family]?.missingCore || []).map((c) => S.cl[c]?.name).filter(Boolean), needYears: j.req?.years || 0, cvYears: S.profile.years || 0, noSponsor: !!j.req?.no_sponsor }), { open: full });
    if (tb) $('.job-main', li).append(tb);
  }
  $('.job-meta', li).textContent = [j.employer, cityLabel(j, $('#f-city').value), j.salary, j.posted ? `posted ${fmtDate(j.posted)}` : j.first_seen ? `first seen ${fmtDate(j.first_seen)}` : ''].filter(Boolean).join(' · ');
  const b = $('.badges', li);
  if (fam) b.append(el('span', { class: 'badge' }, fam.name));
  if (band) b.append(el('span', { class: `badge ${band.toLowerCase()}` }, `${band} transfer`));
  b.append(...reqBadges(j, S.ranked?.get(j.id), S.profile?.years));
  if (j.seniority) b.append(el('span', { class: 'badge' }, j.seniority));
  if (j.sponsor) b.append(el('span', { class: 'badge sponsor', title: 'Employer name matches the Home Office register of licensed sponsors' }, `Licensed sponsor (${j.sponsor})`));
  else b.append(el('span', { class: 'badge nosponsor', title: 'Not on the Home Office register, so it can’t sponsor a work visa. Open to you if you don’t need sponsorship, for example on a Graduate visa.' }, 'Not on sponsor register'));
  b.append(...xf.badges(j));
  if (full) { const vn = xf.note(j); if (vn) b.after(vn); }
  const a = $('.apply', li);
  const url = safeUrl(urlFor(j, $('#f-city').value));
  if (full) { const pl = placesList(j, safeUrl); if (pl) $('.job-main', li).append(pl); }
  if (url) { a.href = url; a.textContent = `Apply on ${j.site} ↗`; a.setAttribute('aria-label', `Apply on ${j.site}: ${j.title} at ${j.employer} (opens the original advert)`); } else a.remove();
  const n = ctx.normalise(j);
  const t = ctx.isTracked(n.id);
  const save = $('.save', li), applied = $('.applied', li);
  applied.after(...xf.actions(n));
  save.textContent = t && t.saved ? 'Saved ✓' : 'Save';
  applied.textContent = t && t.applied ? `Applied ${fmtDate(t.applied)}` : 'Mark applied';
  save.addEventListener('click', () => ctx.toggle(n, 'saved'));
  applied.addEventListener('click', () => ctx.toggle(n, 'applied'));
  return li;
}

function exportCsv() {
  const rows = filtered();
  const tracked = (j, k) => ctx.isTracked(j.id)?.[k];
  const cols = [['Title', 'title'], ['Employer', 'employer'], ['Role family', (j) => (S.fam[j.family] || {}).name], ['Transfer strength', (j) => strengthOf(j.family) || ''],
    ['Seniority', 'seniority'], ['City', 'city'], ['Salary', 'salary'], ['Posted', (j) => j.posted || ''], ['First seen', 'first_seen'],
    ['Licensed sponsor', 'sponsor'], ['Source', 'site'], ['Apply URL', 'url'], ['Saved', (j) => (tracked(j, 'saved') ? 'yes' : '')],
    ['Applied', (j) => tracked(j, 'applied') || '']];
  const cell = (v) => { let s = String(v ?? ''); if (/^[=+\-@]/.test(s)) s = "'" + s; return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; };
  const csv = [cols.map((c) => c[0]).join(','), ...rows.map((j) => cols.map(([, k]) => cell(typeof k === 'function' ? k(j) : j[k])).join(','))].join('\r\n');
  const a = el('a', { href: URL.createObjectURL(new Blob(['﻿' + csv], { type: 'text/csv' })), download: `uk-transferable-jobs-${new Date().toISOString().slice(0, 10)}.csv` });
  document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

let register = null;

async function loadRegister() {
  if (!register) register = ctx.data('register.json');
  return register;
}

async function sponsorSearch() {
  const q = $('#sp-q').value.trim();
  const ul = $('#sp-results');
  if (q.replace(/\W/g, '').length < 2) { ul.replaceChildren(); $('#sp-status').textContent = ''; return; }
  $('#sp-status').textContent = 'Searching the register…';
  const reg = await loadRegister();
  if (!live() || $('#sp-q').value.trim() !== q) return;
  if (!reg) { $('#sp-status').textContent = 'The register copy isn’t available yet. It arrives with the next daily update.'; return; }
  const hits = searchRegister(reg.rows, q);
  $('#sp-status').textContent = hits.length
    ? `${hits.length === 30 ? 'First 30' : hits.length} ${hits.length === 1 ? 'match' : 'matches'} on the register dated ${fmtDate(reg.date)}.`
    : `No employer matching “${q}” on the register dated ${fmtDate(reg.date)}. Try a shorter or different name: the register uses legal company names.`;
  ul.replaceChildren(...hits.map(([name, town, routes, rating]) => {
    const n = openingsFor(S.jobs, name).length;
    return el('li', {},
      el('div', {}, el('span', { class: 'sp-name' }, name),
        el('span', { class: 'muted small' }, ' · ', [town, [...routes].map((r) => ROUTES[r]).join(' and '), rating ? `${rating}-rated` : ''].filter(Boolean).join(' · '))),
      n ? el('button', { class: 'btn small-btn sp-open', type: 'button', onclick: () => showEmployer(name) }, `Show ${n} ${n === 1 ? 'opening' : 'openings'}`)
        : el('span', { class: 'muted small' }, 'No openings tracked here'));
  }));
}

function showEmployer(name) {
  for (const id of FILTER_IDS) { const e = $('#' + id); if (e.type === 'checkbox') e.checked = false; else e.value = ''; }
  S.employer = name;
  onFilter();
  $('#jobs-section').scrollIntoView({ behavior: 'smooth' });
}

function bind() {
  let st;
  $('#sp-q').addEventListener('input', () => { clearTimeout(st); st = setTimeout(sponsorSearch, 200); });
  $('#fam-band').addEventListener('change', renderFamilies);
  for (const id of FILTER_IDS) $('#' + id).addEventListener(id === 'f-q' ? 'input' : 'change', onFilter);
  $('#clear-employer').addEventListener('click', () => { S.employer = null; renderJobs(); });
  $('#reset').addEventListener('click', () => { S.employer = null; for (const id of FILTER_IDS) { const e = $('#' + id); if (e.type === 'checkbox') e.checked = false; else e.value = ''; } onFilter(); });
  $('#export').addEventListener('click', exportCsv);
  bindFilterToggle($('#toggle-filters'), $('#filters'));
  $('#more').addEventListener('click', () => { S.shown += PAGE; renderJobs(); });
  ctx.onTracker(async () => { await refreshMeaning(); renderJobs(); });
  ctx.onProfile(async (info) => {
    rescore();
    await refreshMeaning();
    if (!live()) return;
    // Family and strength come from the previous CV's results, so they don't carry over to a new one.
    if (!info?.meaningOnly) {
      $('#f-family').value = '';
      $('#f-strength').value = '';
    }
    renderProfile(); renderFamilies(); onFilter();
  });
}

async function load() {
  const [tax, jobs, meta] = await Promise.all([ctx.asset('taxonomy/taxonomy.json'), ctx.data('jobs.json'), ctx.data('meta.json')]);
  if (!live()) return;
  S.tax = tax; S.jobs = jobs || []; S.meta = meta || {};
  S.newest = S.jobs.reduce((m, j) => (j.first_seen > m ? j.first_seen : m), '');
  tax.families.forEach((f) => { S.fam[f.id] = f; });
  tax.clusters.forEach((c) => { S.cl[c.id] = c; });
  $('#fam-all').textContent = `All ${tax.families.length} role families`;
  $('#tax-counts').textContent = `${tax.clusters.length} skill groups and ${tax.families.length} role families`;
  rescore();
  await refreshMeaning();
  if (!live()) return;
  fillFilters();
  restoreFilters();
  bind();
  renderProfile(); renderFamilies(); renderMeta(); renderJobs();
}

export default {
  id: 'transferable',
  label: 'Transferable UK',
  mount(el_, c) {
    root = el_; ctx = c;
    S = { tax: null, fam: {}, cl: {}, jobs: [], meta: {}, profile: null, scores: {}, shown: PAGE, employer: null, ranked: null };
    register = null;
    root.innerHTML = TEMPLATE;
    split = makeSplit({
      list: $('#jobs'), pane: $('#detail'),
      detail: (id) => (shown.has(id) ? jobCard(shown.get(id), true) : null),
      onWideChange: () => { if (S.tax) renderJobs(); },
    });
    xf = makeExtras(ctx, {
      id: (j) => ctx.normalise(j).id,
      salary: (j) => j.salary || '',
      route: (j) => (j.sponsor ? 'skilled' : null),
      visa: true,
      onChange: () => { if (S.tax) renderJobs(); },
    });
    xf.mount($('#extras'));
    showShared = makeShared(ctx, $('#shared'), {
      find: (id) => S.jobs.find((j) => ctx.normalise(j).id === id) || null,
      render: (j) => jobCard(j, true),
      pick: (id) => { if (shown.has(id)) split.pick(id, false); },
    });
    load().catch((e) => { if (live()) $('#families').replaceChildren(el('p', { class: 'muted' }, 'Could not load this dashboard. ' + e.message)); });
  },
  unmount() { if (split) split.destroy(); split = null; root = null; ctx = null; },
};
