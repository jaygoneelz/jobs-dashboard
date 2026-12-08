import { makeJobBoard, badge, fmtDate } from './jobboard.js';

export default makeJobBoard({
  id: 'scaleup',
  label: 'Scale-up UK',
  visaRoute: 'scaleup',
  emptyHint: 'tech, product and engineering roles',
  where: 'at Scale-up visa sponsors',
  orgFile: 'sponsors.json',
  orgTab: 'Sponsors',
  defaults: { match: 'good', family: '', sen: '', city: '', emp: '', source: '', permit: '', days: '', newOnly: false, q: '' },
  intro: 'Every UK job at companies licensed to sponsor <b>Scale-up visas</b>, from their own careers sites and major job boards. Updated every day.',
  filtersHtml: `
      <label>City <select data-f="city" data-opts="City Group"></select></label>
      <label>Employer <select data-f="emp" data-opts="Employer"></select></label>
      <label>Source
        <select data-f="source">
          <option value="">All sources</option>
          <option value="Company careers site">Company careers sites</option>
          <option value="Reed">Reed</option>
        </select>
      </label>
      <label>Permit signal
        <select data-f="permit">
          <option value="">Any</option>
          <option value="Sponsorship mentioned">Ad mentions sponsorship</option>
          <option value="Licensed sponsor (not stated in ad)">Not stated in ad</option>
          <option value="Right-to-work required">Right-to-work wording</option>
          <option value="No sponsorship stated">Says no sponsorship</option>
        </select>
      </label>`,
  scopeOptions: `
        <option value="">All Scale-up sponsors</option>
        <option value="hiring">With open UK roles</option>
        <option value="none">No roles found right now</option>
        <option value="New">New on the register</option>`,
  about: `
      <h2>What this is</h2>
      <p>A free list of open UK jobs at every company on the Home Office register licensed to sponsor the <b>Scale-up visa</b>. That visa needs only six months of sponsorship from an approved fast-growing UK business. After that you can change employer without a new sponsor. Check the rules on <a href="https://www.gov.uk/scale-up-worker-visa" target="_blank" rel="noopener">GOV.UK</a>.</p>
      <h2>Where the jobs come from</h2>
      <p>Every day the list is rebuilt from the latest sponsor register, the companies' own careers sites (Greenhouse, Ashby, Workable, Workday, Teamtailor, Recruitee, Pinpoint, SmartRecruiters, Factorial and others), and the Reed job board's official API. A role found on both a company site and a job board appears once, with the company's own link. "Apply" always takes you to the original ad. Sponsor list from the <a href="https://www.gov.uk/government/publications/register-of-licensed-sponsors-workers" target="_blank" rel="noopener">Home Office register</a>.</p>
      <h2>CV matching</h2>
      <p>When you add your CV, your browser reads it and picks out role types and skills from a fixed list. Each role is scored on whether it's a role type you chose and how many of its listed skills appear in your CV, adjusted for your level. Your CV isn't uploaded or sent anywhere. Only the role types, skills and level are remembered on this device, and "Remove CV" clears them.</p>
      <p>It's keyword matching, so treat it as a sorting aid rather than a verdict. Roles with only a short description are matched mostly on role type.</p>
      <h2>Visa wording</h2>
      <p>Every employer here holds a Scale-up licence, but each role must still meet the route's skill and salary rules, and an employer can choose not to sponsor a particular role. The "permit signal" only reflects what the ad says. Always confirm with the employer.</p>
      <h2>Good to know</h2>
      <p>This site isn't affiliated with the Home Office, GOV.UK or any employer listed, and nothing here is immigration or legal advice. Some careers sites can't be checked automatically. Roles from those stay listed with a "not re-checked since" date and drop off after 14 days.</p>`,
  rolesLabel: 'UK roles',
  hiringLabel: 'Hiring sponsors',
  extraStats: () => [],
  matchExtra: (j, f) => !f.permit || j['Permit Signal'] === f.permit,
  hayExtra: () => [],
  orgLine: (j) => `${j.Employer} · ${j.City || j['City Group'] || 'UK'}`,
  salary: (j) => j['Salary (GBP)'],
  badges(j) {
    const p = j['Permit Signal'];
    if (!p) return [];
    return [badge(p === 'Licensed sponsor (not stated in ad)' ? 'Licensed sponsor' : p, p === 'Sponsorship mentioned' ? 'spons' : p === 'No sponsorship stated' ? 'nospons' : '')];
  },
  metaText(meta) {
    const when = meta.updated_at ? new Date(meta.updated_at) : null;
    const failed = (meta.sources_failed || []).length;
    const portals = (meta.portals || []).length ? ` Job boards searched: ${meta.portals.join(', ')} (${meta.portal_roles} roles).` : '';
    return {
      updated: when ? `Updated ${when.toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })} · register ${fmtDate(meta.register_date)}` : '',
      detail: `Last update: ${meta.sources_ok ?? '?'} company careers sites checked${failed ? `, ${failed} not reachable (${meta.sources_failed.join(', ')})` : ''}.${portals} ${meta.closed_since_last_run ?? 0} roles closed since the previous update.`,
    };
  },
  orgInScope: (s, scope) => !scope
    || (scope === 'hiring' && (s['UK jobs'] || 0) > 0)
    || (scope === 'none' && !(s['UK jobs'] || 0))
    || (scope === 'New' && s['In scope'] === 'New'),
  orgSort: (a, b) => (b['UK jobs'] || 0) - (a['UK jobs'] || 0) || a.Sponsor.localeCompare(b.Sponsor),
  org: (s) => ({
    name: s.Sponsor,
    line1: [s.Sector !== 'Unknown' ? s.Sector : '', s['Town/City'], `${s['UK jobs'] || 0} UK roles`].filter(Boolean).join(' · '),
    line2: s.Notes || '',
    url: s['Careers URL'],
    linkText: 'Careers page ↗',
  }),
  csvCols: ['Job ID', 'Title', 'Employer', 'City', 'Salary (GBP)', 'Date Posted', 'First Seen', 'Apply URL', 'Family', 'Seniority', 'Skills', 'Permit Signal', 'ATS', 'JD Snippet'],
  csvName: 'scaleup-uk-roles',
});
