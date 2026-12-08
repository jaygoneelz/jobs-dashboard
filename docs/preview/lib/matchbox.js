// How a role's kind of work fits the CV, for the detail pane on Transferable and UK jobs.
function node(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text != null) e.textContent = text;
  return e;
}

export function matchBox(r, clusterName) {
  if (!r) return null;
  const box = node('div', 'match-box');
  const band = r.band || 'Weak';
  box.append(node('p', null, `${band} match for this kind of work`));
  const meter = node('div', `meter ${band.toLowerCase()}`);
  const fill = node('span');
  fill.style.width = `${Math.round(Math.max(0, Math.min(1, r.score)) * 100)}%`;
  meter.append(fill);
  box.append(meter);
  const has = (r.matched || []).map(clusterName).filter(Boolean);
  const missing = (r.missingCore || []).map(clusterName).filter(Boolean);
  if (has.length) {
    const p = node('p', 'skills-ok', 'From your CV: ');
    has.forEach((n) => p.append(node('span', 'pill ok', n)));
    box.append(p);
  }
  if (missing.length) {
    const p = node('p', 'skills-gap', 'Not shown in your CV: ');
    missing.forEach((n) => p.append(node('span', 'pill', n)));
    box.append(p);
  }
  return box;
}

const FIT = { Strong: 'Close match', Good: 'Related work', Some: 'Some overlap', Low: 'Distant' };

// How this particular role fits, from the meaning ranking. Null when the CV has no meaning fingerprint.
export function roleFit(r) {
  if (!r) return null;
  const box = node('div', 'match-box');
  box.append(node('p', null, `${FIT[r.tier]}: fit score ${r.score} out of 100, judged on what the work involves as well as skills`));
  const meter = node('div', `meter ${r.tier.toLowerCase()}`);
  const fill = node('span');
  fill.style.width = `${Math.max(0, Math.min(100, r.score))}%`;
  meter.append(fill);
  box.append(meter);
  return box;
}

export function reqBadges(j, r, cvYears = 0, { sponsor = true } = {}) {
  const out = [];
  if (r && (r.tier === 'Strong' || r.tier === 'Good')) out.push(node('span', `badge ${r.tier === 'Strong' ? 'strong' : 'good'}`, FIT[r.tier]));
  const years = j.req?.years;
  if (years && years > cvYears) {
    const b = node('span', 'badge warn', `Asks for ${years}+ years`);
    b.title = `The advert asks for ${years} or more years of experience; your CV shows about ${Math.round(cvYears)}.`;
    out.push(b);
  }
  if (sponsor && j.req?.no_sponsor) {
    const b = node('span', 'badge nospons', 'Says no visa sponsorship');
    b.title = 'The advert says the employer can’t sponsor a visa for this role.';
    out.push(b);
  }
  return out;
}
