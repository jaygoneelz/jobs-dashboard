import { makeJobBoard, badge, safeUrl, fmtDate } from './jobboard.js';
import { placeLabel } from '../lib/places.js';

const SPONSOR_RE = /recognised sponsor|^[1-9]\d* Irish permits/;
const DK_CA = 'Collective Agreement Scheme (needs SIRI-certified employer + collective agreement)';
const SIRI_NEWS = 'https://nyidanmark.dk/en-GB/News-Front-Page/2026/10/New-work-scheme-at-SIRI-per-1-January-2027';
let thresholdsLoaded = null;

// Same rule as scrapers/eu/update.py: within 8% of the floor counts as borderline.
function payLevel(sal, floor) {
  if (!sal || !floor) return '';
  return sal >= floor ? 'meets' : sal >= floor * 0.92 ? 'near' : 'below';
}

function payBadge(scheme, level) {
  const text = { meets: 'salary meets it', near: 'salary near it', below: 'salary below it' }[level];
  return badge(`${scheme}: ${text}`, level === 'meets' ? 'spons' : level === 'below' ? 'nospons' : '');
}

function renderThresholds(root, thresholds) {
  thresholdsLoaded = thresholds;
  const list = root.querySelector('#thr-list');
  if (!list || !thresholds?.countries) return;
  const eur = (n) => '€' + Math.round(n).toLocaleString('en-GB');
  list.replaceChildren(...Object.entries(thresholds.countries).map(([c, t]) => {
    const li = document.createElement('li');
    const b = document.createElement('b'); b.textContent = `${c}: `;
    const dkk = (n) => 'DKK ' + n.toLocaleString('en-GB');
    let amount = t.annual_eur ? `, ${eur(t.annual_eur)} a year` : t.monthly_eur ? `, ${eur(t.monthly_eur)} a month` : '';
    let std = t.standard_annual_eur ? ` (standard rate ${eur(t.standard_annual_eur)})` : '';
    let rest = '';
    if (t.annual_dkk) {
      amount = `, ${dkk(t.annual_dkk)} a year (about ${eur(t.annual_eur)})`;
      std = '';
      rest = ` Pay Limit Scheme: ${dkk(t.standard_annual_dkk)} a year (about ${eur(t.standard_annual_eur)}), ${t.standard_basis}. Supplementary Pay Limit Scheme: ${dkk(t.supplementary_annual_dkk)} a year (about ${eur(t.supplementary_annual_eur)}), ${t.supplementary_basis}. ${t.eur_rate_basis}. Checked on ${fmtDate(t.checked)}.`;
    }
    li.append(b, document.createTextNode(`${t.route}${amount}${std}. ${t.basis}.${rest} ${t.register}. `));
    const url = safeUrl(t.source);
    if (url) { const a = document.createElement('a'); a.href = url; a.target = '_blank'; a.rel = 'noopener'; a.textContent = 'Source ↗'; li.append(a); }
    return li;
  }));
  list.append(Object.assign(document.createElement('li'), { textContent: `Figures checked on ${fmtDate(thresholds.checked)}.` }));
}

export default makeJobBoard({
  id: 'eu',
  label: 'Countries EU',
  emptyHint: 'games, tech and media roles',
  where: 'in Germany, Ireland, Finland, the Netherlands, Denmark and Gibraltar',
  orgFile: 'employers.json',
  extraFile: 'thresholds.json',
  orgTab: 'Employers',
  defaults: { match: 'good', family: '', sen: '', country: '', city: '', emp: '', source: '', visa: '', thr: '', lang: '', days: '', newOnly: false, q: '' },
  intro: "Games, tech, media and communications roles in <b>Germany, Ireland, Finland, the Netherlands and Denmark</b>, plus iGaming and tech roles in <b>Gibraltar</b>, from employers' own job boards. Each role shows its visa signal, the language it needs, and whether the advertised salary meets the work-permit threshold. Updated every day.",
  filtersHtml: `
      <label>Country <select data-f="country" data-opts="Country"></select></label>
      <label>City <select data-f="city" data-opts="City Group"></select></label>
      <label>Employer <select data-f="emp" data-opts="Employer"></select></label>
      <label>Source
        <select data-f="source">
          <option value="">All sources</option>
          <option value="Company careers site">Company careers sites</option>
          <option value="jobs.ac.uk">jobs.ac.uk (Irish universities)</option>
        </select>
      </label>
      <label>Visa signal
        <select data-f="visa">
          <option value="">Any</option>
          <option value="sponsor">Known sponsor (IND or Irish permits)</option>
          <option value="help">Ad mentions visa or relocation help</option>
          <option value="notno">Hide ads that say no sponsorship</option>
        </select>
      </label>
      <label>Salary vs threshold
        <select data-f="thr">
          <option value="">Any</option>
          <option value="Meets threshold">Meets threshold</option>
          <option value="ok">Meets or borderline</option>
          <option value="notbelow">Hide below threshold</option>
          <option value="No salary in ad">No salary in ad</option>
        </select>
      </label>
      <label>Language
        <select data-f="lang">
          <option value="">Any</option>
          <option value="en">Hide roles needing German, Dutch, Finnish or Danish</option>
        </select>
      </label>`,
  scopeOptions: `
        <option value="">All employers</option>
        <option value="hiring">With open roles</option>
        <option value="none">No roles found right now</option>
        <option value="Germany">Germany</option>
        <option value="Ireland">Ireland</option>
        <option value="Finland">Finland</option>
        <option value="Netherlands">Netherlands</option>
        <option value="Denmark">Denmark</option>
        <option value="Gibraltar">Gibraltar</option>`,
  about: `
      <h2>What this is</h2>
      <p>A free list of open games, tech, media and communications roles in Germany, Ireland, Finland, the Netherlands and Denmark, and all roles at the iGaming and sports tech employers covered in Gibraltar, built for applicants who need a work permit. Media and communications roles in Germany, the Netherlands, Finland and Denmark often need the local language: use the Language filter to hide those. Each role shows whether the employer is a known visa sponsor and whether the advertised salary meets the national work-permit threshold.</p>
      <h2>Where the jobs come from</h2>
      <p>Every day the list is rebuilt from employers' public job-board feeds (Greenhouse, Lever, Ashby, Personio, Recruitee, Teamtailor, Workable, SmartRecruiters), plus Irish universities' listings on jobs.ac.uk, read from its public search pages. No site that forbids automated access or uses bot checks is read. "Apply" always takes you to the original ad.</p>
      <h2>Visa signals</h2>
      <p><b>Netherlands:</b> the employer is checked against the <a href="https://ind.nl/en/public-register-recognised-sponsors/public-register-work" target="_blank" rel="noopener">IND public register of recognised sponsors</a>. Only recognised sponsors can hire through the highly skilled migrant route. <b>Ireland:</b> the employer is checked against the government's <a href="https://enterprise.gov.ie/en/what-we-do/workplace-and-skills/employment-permits/statistics/" target="_blank" rel="noopener">list of companies issued employment permits</a> this year. <b>Germany and Finland</b> have no public sponsor register, so any employer can hire you if the role meets the rules. <b>Gibraltar</b> isn't in the EU: the employer applies for a work permit for the specific post, and British, EU, EEA and Swiss nationals don't need one. Gibraltar pay is in pounds, so the euro salary check doesn't apply there. <b>Denmark</b> has no public sponsor register either. From 1 January 2027 its new <a href="${SIRI_NEWS}" target="_blank" rel="noopener">Collective Agreement Scheme</a> lets SIRI-certified employers hire citizens of 16 countries, including the UK, US and India, from DKK 322,000 a year, but only in jobs covered by a Danish collective agreement. It isn't a job-seeker visa. A Danish role shows "Ad mentions a collective agreement or SIRI certification" only when its ad says so, and "Certification unconfirmed" otherwise, so ask the employer. The ad's own wording (visa or relocation help, or "no sponsorship") is shown too.</p>
      <h2>Salary thresholds</h2>
      <ul class="thr-list" id="thr-list"></ul>
      <p>The check uses the lowest salary in the ad, converted to a yearly figure. Danish roles show two results: the Collective Agreement Scheme floor and the Pay Limit Scheme floor, which is open to any employer. Danish pay is in kroner, converted at the fixed rate of DKK 7.46038 per euro. "Borderline" means within 8% of the floor. Most ads don't list pay, so many roles show "No salary in ad". These floors change every year: confirm with the official agency before you rely on them.</p>
      <h2>CV matching</h2>
      <p>When you add your CV, your browser reads it and picks out role types and skills from a fixed list. Each role is scored on whether it's a role type you chose and how many of its listed skills appear in your CV, adjusted for your level. Your CV isn't uploaded or sent anywhere. Only the role types, skills and level are remembered on this device, and "Remove CV" clears them.</p>
      <h2>Good to know</h2>
      <p>This site isn't affiliated with any government agency or employer listed, and nothing here is immigration or legal advice. Roles from boards that fail a check stay listed with a "not re-checked since" date and drop off after 14 days.</p>`,
  hiringLabel: 'employers hiring',
  extraStats: (jobs) => [[jobs.filter((j) => j.Threshold === 'Meets threshold').length, 'paying enough for a work permit']],
  matchExtra(j, f) {
    if (f.country && j.Country !== f.country) return false;
    if (f.visa === 'sponsor' && !SPONSOR_RE.test(j.Visa || '')) return false;
    if (f.visa === 'help' && j['Ad Signal'] !== 'Ad mentions visa or relocation help') return false;
    if (f.visa === 'notno' && j['Ad Signal'] === 'Ad says no sponsorship') return false;
    if (f.thr === 'ok' && !['Meets threshold', 'Borderline'].includes(j.Threshold)) return false;
    if (f.thr === 'notbelow' && j.Threshold === 'Below threshold') return false;
    if (f.thr && !['ok', 'notbelow'].includes(f.thr) && j.Threshold !== f.thr) return false;
    if (f.lang === 'en' && /required|^Ad in/.test(j.Language || '')) return false;
    return true;
  },
  hayExtra: (j) => [j.Country],
  orgLine: (j) => `${j.Employer} · ${placeLabel(j.City, j.Country)}`,
  salary: (j) => j.Salary,
  badges(j) {
    const out = [];
    const v = j.Visa || '';
    if (v) out.push(badge(v, SPONSOR_RE.test(v) || v.startsWith('Ad mentions a collective') ? 'spons' : /^Not on IND|^No Irish/.test(v) ? 'nospons' : ''));
    const a = j['Ad Signal'];
    if (a && a !== 'Not stated in ad') out.push(badge(a, a.includes('help') ? 'spons' : a.includes('no sponsorship') ? 'nospons' : ''));
    const th = j.Threshold;
    const dk = thresholdsLoaded?.countries?.Denmark;
    if (j.Country === 'Denmark' && dk) {
      const sal = j['Salary EUR (annual min)'];
      if (sal) out.push(payBadge(DK_CA, payLevel(sal, dk.annual_eur)), payBadge('Pay Limit Scheme', payLevel(sal, dk.standard_annual_eur)));
    } else if (th && th !== 'No salary in ad') out.push(badge(th === 'Meets threshold' ? 'Salary meets permit threshold' : th === 'Borderline' ? 'Salary near permit threshold' : 'Salary below permit threshold', th === 'Meets threshold' ? 'spons' : th === 'Below threshold' ? 'nospons' : ''));
    if (j.Language) out.push(badge(j.Language, 'nospons'));
    return out;
  },
  metaText(meta) {
    const failed = (meta.boards_failed || []).length;
    const regs = Object.entries(meta.register_errors || {}).map(([k, v]) => `${k} register not reachable (${v}).`).join(' ');
    return {
      updated: '',
      detail: `Last update: ${meta.boards_ok ?? '?'} employer job boards checked${failed ? `, ${failed} not reachable (${meta.boards_failed.join(', ')})` : ''}. ${meta.closed_since_last_run ?? 0} roles closed since the previous update. ${regs}`,
    };
  },
  afterLoad: renderThresholds,
  orgInScope: (s, scope) => !scope
    || (scope === 'hiring' && (s.Roles || 0) > 0)
    || (scope === 'none' && !(s.Roles || 0))
    || s.Country === scope,
  orgSort: (a, b) => (b.Roles || 0) - (a.Roles || 0) || a.Employer.localeCompare(b.Employer),
  org: (s) => ({
    name: s.Employer,
    line1: [s.Country, s.ATS, `${s.Roles || 0} roles`].filter(Boolean).join(' · '),
    line2: [s.Register, s.Status === 'ok' ? '' : 'Board not reachable on the last update'].filter(Boolean).join(' · '),
    url: s.Board,
    linkText: 'Job board ↗',
  }),
  csvCols: ['Job ID', 'Title', 'Employer', 'City', 'Country', 'Salary', 'Salary EUR (annual min)', 'Threshold', 'Visa', 'Ad Signal', 'Language', 'Date Posted', 'First Seen', 'Apply URL', 'Family', 'Seniority', 'Skills', 'Source', 'JD Snippet'],
  csvName: 'eu-games-tech-roles',
});
