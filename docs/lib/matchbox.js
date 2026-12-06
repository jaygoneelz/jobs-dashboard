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
