// Notes for tailoring a CV to one role, worked out on the device from the CV's skills and the advert.
const MAX = 6;
const list = (xs) => xs.join(', ');

export function tailorNotes({ title = '', employer = '', advertSkills, cvSkills = [], has = [], missing = [], needYears = 0, cvYears = 0, noSponsor = false }) {
  let lead, add, basis;
  if (advertSkills?.length) {
    const mine = new Set(cvSkills.map((s) => s.toLowerCase()));
    lead = advertSkills.filter((s) => mine.has(s.toLowerCase()));
    add = advertSkills.filter((s) => !mine.has(s.toLowerCase()));
    basis = 'advert';
  } else {
    lead = [...has];
    add = [...missing];
    basis = 'type';
  }
  lead = lead.slice(0, MAX);
  add = add.slice(0, MAX);

  const checks = [];
  const years = Math.round(cvYears);
  if (needYears && needYears > cvYears) checks.push(`It asks for ${needYears}+ years; your CV shows about ${years}. Make dates and your most relevant years easy to find.`);
  else if (needYears) checks.push(`It asks for ${needYears}+ years and your CV shows about ${years}: say so near the top.`);
  if (noSponsor) checks.push('The advert says no visa sponsorship. If you need it, check with the employer before applying.');
  const empty = !lead.length && !add.length && !checks.length;
  if (title) checks.push(`If it honestly fits, use the job title “${title}” in your summary line.`);

  const lines = [`Tailoring notes: ${title}${employer ? ` at ${employer}` : ''}`];
  if (lead.length) lines.push(`Lead with: ${list(lead)}`);
  if (add.length) lines.push(`Add if true: ${list(add)}`);
  checks.forEach((c) => lines.push(`- ${c}`));
  return { lead, add, checks, basis, empty, text: lines.join('\n') };
}

function node(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text != null) e.textContent = text;
  return e;
}

// Open in the detail pane; folded on phone cards so the list stays short.
export function tailorBox(n, { open = true } = {}) {
  if (!n || n.empty) return null;
  const box = node('details', 'tailor');
  box.open = open;
  box.append(node('summary', null, 'Tailor your CV for this role'));
  const src = n.basis === 'advert' ? 'the advert' : 'this kind of work';
  if (n.lead.length) {
    const p = node('p', null, `Lead with these. They're in ${src} and already on your CV: `);
    n.lead.forEach((s) => p.append(node('span', 'pill ok', s)));
    box.append(p);
  }
  if (n.add.length) {
    const p = node('p', null, `${n.basis === 'advert' ? 'The advert also mentions' : 'This work usually needs'} these. Add any you have, with an example: `);
    n.add.forEach((s) => p.append(node('span', 'pill', s)));
    box.append(p);
  }
  if (n.checks.length) {
    const ul = node('ul');
    n.checks.forEach((c) => ul.append(node('li', null, c)));
    box.append(ul);
  }
  const copy = node('button', 'btn ghost small', 'Copy notes');
  copy.type = 'button';
  const said = node('span', 'hint');
  said.setAttribute('role', 'status');
  copy.onclick = async () => {
    try { await navigator.clipboard.writeText(n.text); said.textContent = 'Copied'; }
    catch { said.textContent = 'Couldn’t copy here. Select the notes above instead.'; }
  };
  const row = node('p', 'tailor-actions');
  row.append(copy, ' ', said);
  box.append(row);
  return box;
}
