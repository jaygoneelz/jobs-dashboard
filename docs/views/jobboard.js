import { suScore, EARLY } from '../lib/score.js';
import { blend, rank } from '../lib/smart.js';
import { penalty } from '../lib/feedback.js';
import { tailorNotes, tailorBox } from '../lib/tailor.js';
import { makeSplit, WIDE } from '../lib/split.js';
import { makeExtras, makeShared } from '../lib/extras.js';
import { bindFilterToggle, showActive, countActive } from '../lib/filterbar.js';

const TIER_RANK = { Strong: 0, Good: 1, Some: 2, Low: 3 };
const MATCH_MIN = { strong: 0, good: 1, some: 2 };

export const daysAgo = (iso) => (Date.now() - Date.parse(iso + 'T00:00:00Z')) / 864e5;
export const isNew = (j) => j['First Seen'] && daysAgo(j['First Seen']) <= 7;
export const safeUrl = (u) => (/^https?:\/\//.test(u || '') ? u : null);
export const fmtDate = (iso) => (iso ? new Date(iso + 'T00:00:00Z').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }) : '');

export function badge(text, cls = '') {
  const b = document.createElement('span');
  b.className = 'badge ' + cls;
  b.textContent = text;
  return b;
}

function chip(text, on, onClick) {
  const b = document.createElement(onClick ? 'button' : 'span');
  b.className = 'chip' + (on ? ' on' : '');
  b.textContent = text;
  if (onClick) { b.type = 'button'; b.setAttribute('aria-pressed', String(on)); b.onclick = onClick; }
  return b;
}

// "23 sponsors hiring, 24 for graduates and 22 new this week." with each number in bold.
function tally(parts) {
  const out = [];
  parts.forEach(([n, text], i) => {
    if (i) out.push(i === parts.length - 1 ? ' and ' : ', ');
    const b = document.createElement('b');
    b.textContent = n.toLocaleString('en-GB');
    out.push(b, ` ${text}`);
  });
  if (out.length) out.push('.');
  return out;
}

function template(cfg) {
  return `
  <p class="view-meta hint" id="updated"></p>
  <nav class="tabs" role="tablist">
    <button role="tab" class="tab active" data-tab="jobs" aria-selected="true">Jobs</button>
    <button role="tab" class="tab" data-tab="sponsors" aria-selected="false">${cfg.orgTab}</button>
    <button role="tab" class="tab" data-tab="about" aria-selected="false">About</button>
  </nav>
  <section id="tab-jobs" class="panel">
    <h2 class="headline" id="headline"></h2>
    <section class="shared" id="shared" aria-label="Role shared with you" hidden></section>
    <p class="intro">${cfg.intro}</p>
    <div class="cv-panel" id="cv-loaded" hidden>
      <p class="hint">Role types picked from your CV. Tap to add or remove them for this dashboard.</p>
      <div class="chips" id="cv-families" aria-label="Role types"></div>
      <label class="level">Your level
        <select id="cv-level">
          <option value="">Any</option>
          <option value="early">Graduate / junior / intern</option>
          <option value="mid">Mid-level</option>
          <option value="senior">Senior / lead</option>
        </select>
      </label>
      <details class="skills-box">
        <summary>Skills found in your CV (<span id="cv-skill-count">0</span>)</summary>
        <div class="chips small" id="cv-skills"></div>
      </details>
    </div>
    <p class="tally" id="stats"></p>
    <div class="search-row">
      <input type="search" id="q" placeholder="${cfg.searchPlaceholder || 'Search role, company, skill'}" aria-label="Search">
      <button class="btn ghost" id="toggle-filters" type="button" aria-expanded="false" aria-controls="filters">Filters</button>
    </div>
    <div class="filters" id="filters" hidden>
      <label id="match-filter">Match to CV
        <select data-f="match">
          <option value="good">Good match or better</option>
          <option value="strong">Strong only</option>
          <option value="some">Some match or better</option>
          <option value="">All roles</option>
        </select>
      </label>
      <label>Role type <select data-f="family" data-opts="Family"></select></label>
      <label>Seniority
        <select data-f="sen">
          <option value="">Any</option>
          <option value="early">Graduate, junior or intern</option>
          <option value="Graduate / Junior">Graduate / Junior</option>
          <option value="Intern">Intern</option>
          <option value="Mid">Mid</option>
          <option value="Senior / Lead">Senior / Lead</option>
        </select>
      </label>
      ${cfg.filtersHtml}
      <label>Posted
        <select data-f="days">
          <option value="">Any date</option>
          <option value="7">Last 7 days</option>
          <option value="30">Last 30 days</option>
          <option value="90">Last 90 days</option>
        </select>
      </label>
      <label class="check"><input type="checkbox" data-f="newOnly"> New this week only</label>
      <div class="filter-actions">
        <button class="btn ghost" id="reset">Reset</button>
        <button class="btn" id="export">Export CSV</button>
      </div>
    </div>
    <div id="extras"></div>
    <p class="result-line" id="result-line"></p>
    <div class="split"><ul class="cards" id="cards"></ul><aside class="detail" id="detail" tabindex="-1" aria-label="Role details" hidden></aside></div>
  </section>
  <section id="tab-sponsors" class="panel" hidden>
    <div class="search-row">
      <select id="scope" aria-label="Which ${cfg.orgTab.toLowerCase()} to show">${cfg.scopeOptions}</select>
    </div>
    <ul class="sponsors" id="sponsors"></ul>
  </section>
  <section id="tab-about" class="panel" hidden>
    <div class="about">${cfg.about}
      <p id="actions-link"></p>
      <p class="hint" id="meta-detail"></p>
    </div>
  </section>
  <template id="card-tpl">
    <li class="card">
      <div class="card-head">
        <div>
          <h3 class="title"></h3>
          <p class="org"></p>
        </div>
        <button class="star" aria-label="Save role">☆</button>
      </div>
      <div class="badges"></div>
      <p class="skills-line"></p>
      <p class="snippet"></p>
      <div class="card-foot">
        <span class="meta"></span>
        <div class="actions">
          <button class="btn ghost small applied-btn">Mark applied</button>
          <a class="btn small apply" target="_blank" rel="noopener">Apply</a>
        </div>
      </div>
    </li>
  </template>`;
}

export function makeJobBoard(cfg) {
  let root = null, ctx = null;
  let jobs = [], orgs = [], meta = {}, vocab = null, extra = null;
  let filters = { ...cfg.defaults };
  let profile = null;
  let ranked = null;
  let qt, split = null, xf = null, showShared = () => {};
  const shown = new Map();

  const $ = (s, el = root) => el.querySelector(s);
  const $$ = (s, el = root) => [...el.querySelectorAll(s)];
  const live = () => root && ctx && !ctx._dead;

  function readProfile() {
    profile = ctx.profile()?.su || null;
  }

  function score(j) {
    const base = suScore(j, profile);
    const r = base && ranked?.get(j['Job ID']);
    return r ? { ...base, score: r.score, tier: r.tier, meaning: true } : base;
  }

  // Meaning similarity for every role with a fingerprint; roles added since the last sweep keep the skills score.
  async function refreshMeaning() {
    const p = profile;
    const sims = p ? await ctx.meaning() : null;
    if (!live()) return;
    if (profile !== p) return;
    const years = ctx.profile()?.tr?.years || 0;
    const notes = ctx.notes();
    ranked = sims && rank(jobs.filter((j) => sims.has(j['Job ID'])).map((j) => [j['Job ID'],
      blend({ sim: sims.get(j['Job ID']), fit: suScore(j, profile).score / 100, cvYears: years }) - penalty(ctx.normalise(j), notes)]));
  }

  function setProfile(su) {
    const cv = ctx.profile();
    ctx.updateProfile({ su: { ...cv.su, ...su } });
    readProfile();
  }

  function renderMeta() {
    const m = cfg.metaText(meta);
    $('#updated').textContent = m.updated;
    $('#meta-detail').textContent = m.detail;
    const gh = location.hostname.match(/^([^.]+)\.github\.io$/);
    const repo = location.pathname.split('/').filter(Boolean)[0];
    if (gh && repo) {
      const a = document.createElement('a');
      a.href = `https://github.com/${gh[1]}/${repo}/actions/workflows/update.yml`;
      a.target = '_blank'; a.rel = 'noopener';
      a.textContent = 'Open "Update jobs" on GitHub and press Run workflow';
      $('#actions-link').replaceChildren(document.createTextNode('Maintainer: '), a, document.createTextNode(' to refresh outside the daily schedule.'));
    }
  }

  function renderProfile() {
    $('#cv-loaded').hidden = !profile;
    $('#tab-jobs').classList.toggle('has-cv', !!profile);
    $('#match-filter').hidden = !profile;
    if (!profile || !vocab) return;
    $('#cv-families').replaceChildren(...Object.keys(vocab.families).map((f) => chip(f, profile.families.includes(f), () => {
      const fams = profile.families.includes(f) ? profile.families.filter((x) => x !== f) : [...profile.families, f];
      setProfile({ families: fams });
      renderProfile();
      render();
    })));
    $('#cv-level').value = profile.level || '';
    $('#cv-skill-count').textContent = profile.skills.length;
    $('#cv-skills').replaceChildren(...profile.skills.map((s) => chip(s, true)));
  }

  function fillOptions() {
    $$('select[data-opts]').forEach((sel) => {
      const field = sel.dataset.opts;
      const label = { Family: 'Any role type', 'City Group': 'Any city', Employer: 'Any employer', Country: 'Any country' }[field];
      const vals = [...new Set(jobs.map((j) => j[field]).filter(Boolean))].sort();
      sel.replaceChildren(new Option(label, ''), ...vals.map((v) => new Option(v, v)));
    });
    syncControls();
  }

  function syncControls() {
    $$('[data-f]').forEach((el) => {
      if (el.type === 'checkbox') el.checked = !!filters[el.dataset.f];
      else el.value = filters[el.dataset.f] ?? '';
    });
    $('#q').value = filters.q;
  }

  function matches(j, sc) {
    const f = filters;
    if (!xf.pass(j)) return false;
    if (profile && f.match && TIER_RANK[sc.tier] > MATCH_MIN[f.match]) return false;
    if (f.family && j.Family !== f.family) return false;
    if (f.sen === 'early' && !EARLY.includes(j.Seniority)) return false;
    if (f.sen && f.sen !== 'early' && j.Seniority !== f.sen) return false;
    if (f.city && j['City Group'] !== f.city) return false;
    if (f.emp && j.Employer !== f.emp) return false;
    if (f.source && (j.Source || 'Company careers site') !== f.source) return false;
    if (!cfg.matchExtra(j, f)) return false;
    if (f.days && !(j['Date Posted'] && daysAgo(j['Date Posted']) <= Number(f.days))) return false;
    if (f.newOnly && !isNew(j)) return false;
    if (f.q) {
      const hay = [j.Title, j.Employer, j.Family, (j.Skills || []).join(' '), j['JD Snippet'], j.City, ...cfg.hayExtra(j)].join(' ').toLowerCase();
      if (!f.q.toLowerCase().split(/\s+/).filter(Boolean).every((w) => hay.includes(w))) return false;
    }
    return true;
  }

  const scored = () => jobs.map((j) => ({ j, sc: score(j) }));

  function sortRows(rows) {
    return rows.sort((a, b) =>
      (profile ? b.sc.score - a.sc.score : 0) ||
      (isNew(b.j) - isNew(a.j)) ||
      String(b.j['Date Posted'] || '').localeCompare(String(a.j['Date Posted'] || '')));
  }

  function card(j, sc, full = false) {
    const li = $('#card-tpl').content.firstElementChild.cloneNode(true);
    const n = ctx.normalise(j);
    const t = ctx.isTracked(n.id) || {};
    const pick = full ? null : split.pickButton(n.id, `${j.Title}, ${j.Employer}`, j.Title);
    if (pick) $('.title', li).append(pick); else $('.title', li).textContent = j.Title;
    if (full) li.classList.add('full'); else li.dataset.jid = n.id;
    $('.org', li).textContent = cfg.orgLine(j);
    const badges = $('.badges', li);
    if (isNew(j)) badges.append(badge('New', 'new'));
    if (sc) badges.append(badge(`${sc.tier} match · ${sc.score}${sc.meaning ? '/100' : '%'}`, sc.tier === 'Strong' ? 'strong' : sc.tier === 'Good' ? 'good' : ''));
    if (j.Family) badges.append(badge(j.Family));
    if (j.Seniority) badges.append(badge(j.Seniority));
    cfg.badges(j).forEach((b) => badges.append(b));
    if (j.Stale) badges.append(badge(`Not re-checked since ${fmtDate(j['Last Seen'])}`, 'stale'));
    badges.append(...xf.badges(j));
    if (full) { const vn = xf.note(j); if (vn) badges.after(vn); }
    if (full && sc) {
      const box = document.createElement('div');
      box.className = 'match-box';
      const p = document.createElement('p');
      p.textContent = sc.meaning ? `${sc.tier} match: fit score ${sc.score} out of 100, judged on what the work involves as well as skills` : `${sc.tier} match: ${sc.score}%`;
      const m = document.createElement('div');
      m.className = `meter ${sc.tier.toLowerCase()}`;
      const fill = document.createElement('span');
      fill.style.width = `${Math.max(0, Math.min(100, sc.score))}%`;
      m.append(fill);
      box.append(p, m);
      badges.after(box);
    }
    if (profile && (full || !matchMedia(WIDE).matches)) {
      const tb = tailorBox(tailorNotes({ title: j.Title, employer: j.Employer, advertSkills: j.Skills || [], cvSkills: profile.skills, cvYears: ctx.profile()?.tr?.years || 0 }), { open: full });
      if (tb) { $('.card-foot', li).before(tb); li.classList.add('tailored'); }
    }
    const skills = j.Skills || [];
    const sl = $('.skills-line', li);
    if (sc && sc.matched.length) sl.textContent = `Your skills: ${sc.matched.join(', ')}` + (skills.length > sc.matched.length ? ` · Also asks for: ${skills.filter((s) => !sc.matched.includes(s)).slice(0, 5).join(', ')}` : '');
    else if (skills.length) sl.textContent = `Skills: ${skills.slice(0, 8).join(', ')}`;
    else sl.remove();
    const snip = j['JD Snippet'] || '';
    $('.snippet', li).textContent = full ? snip : snip.slice(0, 220) + (snip.length > 220 ? '…' : '');
    $('.meta', li).textContent = [cfg.salary(j), j['Date Posted'] ? `Posted ${fmtDate(j['Date Posted'])}` : ''].filter(Boolean).join(' · ') || ' ';
    const apply = $('.apply', li);
    apply.before(...xf.actions(n));
    const url = safeUrl(j['Apply URL']);
    if (url) {
      apply.href = url;
      const src = j.Source || 'Company careers site';
      apply.textContent = src === 'Company careers site' ? 'Apply on company site ↗' : `Apply on ${src} ↗`;
    } else apply.remove();
    const star = $('.star', li);
    star.textContent = t.saved ? '★' : '☆';
    star.classList.toggle('on', !!t.saved);
    star.setAttribute('aria-pressed', String(!!t.saved));
    star.onclick = () => ctx.toggle(n, 'saved');
    const ab = $('.applied-btn', li);
    ab.textContent = t.applied ? `Applied ${fmtDate(t.applied)}` : 'Mark applied';
    ab.classList.toggle('done', !!t.applied);
    ab.onclick = () => ctx.toggle(n, 'applied');
    return li;
  }

  function emptyButton(text, onClick) {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'btn small';
    b.textContent = text;
    b.onclick = onClick;
    return b;
  }

  // Name what actually emptied the list: the search, the filters, or the CV match.
  function emptyState() {
    const li = document.createElement('li');
    li.className = 'empty';
    const row = document.createElement('p');
    row.className = 'empty-actions';
    const sel = $('#filters [data-f="match"]');
    if (filters.q) {
      li.append(`No roles match “${filters.q}”. Try fewer or different words.`);
      row.append(emptyButton('Clear search', () => { $('#q').value = ''; setFilter('q', ''); $('#q').focus(); }));
      li.append(row);
      return li;
    }
    const cvOnly = ctx.profile() && sel && sel.value && scored().some(({ j, sc }) => matches(j, { ...sc, tier: 'Strong' }));
    if (!cvOnly) {
      li.append('No roles match these filters.');
      row.append(emptyButton('Reset filters', () => $('#reset').click()));
      li.append(row);
      return li;
    }
    const p = document.createElement('p');
    p.textContent = `None of these roles is a good match for your CV yet. This dashboard is mostly ${cfg.emptyHint || 'one kind of work'}. You can see every role here, or try Transferable, which covers many more kinds of work, including media, hospitality and admin.`;
    const all = document.createElement('button');
    all.type = 'button';
    all.className = 'btn small';
    all.textContent = 'Show all roles';
    all.onclick = () => { sel.value = ''; sel.dispatchEvent(new Event('change', { bubbles: true })); };
    const tr = document.createElement('a');
    tr.className = 'btn ghost small';
    tr.href = '#transferable';
    tr.textContent = 'Open Transferable';
    row.append(all, ' ', tr);
    li.append(p, row);
    return li;
  }

  function render() {
    if (!live()) return;
    const all = scored();
    const rows = sortRows(all.filter(({ j, sc }) => matches(j, sc)));
    const cards = $('#cards');
    shown.clear();
    rows.forEach((r) => shown.set(ctx.normalise(r.j).id, r));
    cards.replaceChildren(...rows.map(({ j, sc }) => card(j, sc)));
    if (!rows.length) cards.replaceChildren(emptyState());
    split.sync([...shown.keys()]);
    xf.update();
    showShared();
    $('#result-line').textContent = `${rows.length} of ${jobs.length} roles` + (profile ? ', best matches first' : ', newest first');
    showActive($('#toggle-filters'), countActive(filters, cfg.defaults));
    const early = jobs.filter((j) => EARLY.includes(j.Seniority)).length;
    const fresh = jobs.filter(isNew).length;
    const good = profile ? all.filter(({ sc }) => sc.tier === 'Strong' || sc.tier === 'Good').length : null;
    const total = jobs.length.toLocaleString('en-GB');
    $('#headline').textContent = profile
      ? `${good.toLocaleString('en-GB')} ${good === 1 ? 'role fits' : 'roles fit'} your CV, from ${total} ${cfg.where}`
      : `${total} ${jobs.length === 1 ? 'role' : 'roles'} ${cfg.where}`;
    $('#stats').replaceChildren(...tally([
      profile ? [good, good === 1 ? 'strong or good match' : 'strong or good matches'] : [new Set(jobs.map((j) => j.Employer)).size, cfg.hiringLabel],
      [early, 'for graduates, juniors or interns'],
      ...cfg.extraStats(jobs),
      [fresh, 'new this week'],
    ]));
  }

  function renderOrgs() {
    const scope = $('#scope').value;
    const list = orgs.filter((s) => cfg.orgInScope(s, scope)).sort(cfg.orgSort);
    $('#sponsors').replaceChildren(...list.map((s) => {
      const li = document.createElement('li');
      li.className = 'sponsor';
      const o = cfg.org(s);
      const h = document.createElement('h3'); h.textContent = o.name;
      const p1 = document.createElement('p'); p1.textContent = o.line1;
      const p2 = document.createElement('p'); p2.textContent = o.line2;
      li.append(h, p1, p2);
      const url = safeUrl(o.url);
      if (url) {
        const a = document.createElement('a'); a.href = url; a.target = '_blank'; a.rel = 'noopener'; a.textContent = o.linkText;
        const p3 = document.createElement('p'); p3.append(a); li.append(p3);
      }
      return li;
    }));
    if (!list.length) $('#sponsors').innerHTML = `<li class="empty">No ${cfg.orgTab.toLowerCase()} in this group.</li>`;
  }

  function exportCsv() {
    const cols = cfg.csvCols;
    const extraCols = profile ? ['Match', 'Match %', 'Your matching skills'] : [];
    const cell = (v) => { let s = String(v ?? ''); if (/^[=+\-@]/.test(s)) s = "'" + s; return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; };
    const rows = sortRows(scored().filter(({ j, sc }) => matches(j, sc)));
    const lines = rows.map(({ j, sc }) => [
      ...cols.map((c) => cell(Array.isArray(j[c]) ? j[c].join('; ') : j[c])),
      ...(profile ? [cell(sc.tier), cell(sc.score), cell(sc.matched.join('; '))] : []),
    ].join(','));
    const csv = [[...cols, ...extraCols].join(','), ...lines].join('\n');
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv' }));
    a.download = `${cfg.csvName}-${new Date().toISOString().slice(0, 10)}.csv`;
    document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }

  function setFilter(key, value) {
    filters = { ...filters, [key]: value };
    ctx.filters.set(filters);
    render();
  }

  function bind() {
    $$('[data-f]').forEach((el) => el.addEventListener('change', () => setFilter(el.dataset.f, el.type === 'checkbox' ? el.checked : el.value)));
    $('#q').addEventListener('input', (e) => { clearTimeout(qt); qt = setTimeout(() => setFilter('q', e.target.value.trim()), 200); });
    $('#reset').onclick = () => { filters = { ...cfg.defaults }; ctx.filters.set(filters); syncControls(); render(); };
    $('#export').onclick = exportCsv;
    $('#scope').onchange = renderOrgs;
    bindFilterToggle($('#toggle-filters'), $('#filters'));
    $$('.tab').forEach((t) => t.addEventListener('click', () => {
      $$('.tab').forEach((x) => { x.classList.toggle('active', x === t); x.setAttribute('aria-selected', String(x === t)); });
      $$('.panel').forEach((p) => { p.hidden = p.id !== `tab-${t.dataset.tab}`; });
    }));
    $('#cv-level').onchange = (e) => { setProfile({ level: e.target.value }); render(); };
    ctx.onTracker(async () => { await refreshMeaning(); render(); });
    ctx.onProfile(async (info) => {
      readProfile();
      await refreshMeaning();
      if (!live()) return;
      // Role type and match level were picked for the previous CV, so a new CV starts from the defaults.
      if (!info?.meaningOnly) {
        filters = { ...filters, family: '', match: cfg.defaults.match };
        ctx.filters.set(filters);
      }
      syncControls();
      renderProfile();
      render();
    });
  }

  async function load() {
    const [j, o, m, v, x] = await Promise.all([
      ctx.data('jobs.json'), ctx.data(cfg.orgFile), ctx.data('meta.json'), ctx.asset('skills.json'),
      cfg.extraFile ? ctx.data(cfg.extraFile) : null,
    ]);
    if (!live()) return;
    jobs = j || []; orgs = o || []; meta = m || {}; vocab = v; extra = x;
    renderMeta();
    if (cfg.afterLoad) cfg.afterLoad(root, extra);
    renderProfile();
    fillOptions();
    await refreshMeaning();
    if (!live()) return;
    render();
    renderOrgs();
  }

  return {
    id: cfg.id,
    label: cfg.label,
    mount(el, c) {
      root = el; ctx = c;
      root.innerHTML = template(cfg);
      split = makeSplit({
        list: $('#cards'), pane: $('#detail'),
        detail: (id) => { const r = shown.get(id); return r ? card(r.j, r.sc, true) : null; },
        onWideChange: render,
      });
      xf = makeExtras(ctx, {
        id: (j) => ctx.normalise(j).id,
        salary: (j) => j['Salary (GBP)'] || '',
        route: () => cfg.visaRoute || null,
        visa: !!cfg.visaRoute,
        onChange: render,
      });
      xf.mount($('#extras'));
      showShared = makeShared(ctx, $('#shared'), {
        find: (id) => jobs.find((x) => ctx.normalise(x).id === id) || null,
        render: (j) => card(j, score(j), true),
        pick: (id) => { if (shown.has(id)) split.pick(id, false); },
      });
      filters = { ...cfg.defaults, ...ctx.filters.get({}) };
      readProfile();
      bind();
      load().catch((e) => {
        if (!live()) return;
        const li = document.createElement('li');
        li.className = 'empty';
        li.textContent = `Could not load this dashboard. ${e.message}`;
        $('#cards').replaceChildren(li);
      });
    },
    unmount() { clearTimeout(qt); if (split) split.destroy(); split = null; root = null; ctx = null; },
  };
}
