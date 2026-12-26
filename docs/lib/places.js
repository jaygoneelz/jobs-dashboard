// Roles merged from copies posted in several towns carry places: [[city, url], ...].
export const placesOf = (j) => (Array.isArray(j.places) && j.places.length > 1 ? j.places : null);

export function inCity(j, city) {
  if (!city) return true;
  const p = placesOf(j);
  return j.city === city || !!(p && p.some(([c]) => c === city));
}

export function cityLabel(j, city) {
  const p = placesOf(j);
  if (!p) return j.city || '';
  return city && inCity(j, city) ? `${city} and ${p.length - 1} other location${p.length === 2 ? '' : 's'}` : `${p.length} locations`;
}

export function urlFor(j, city) {
  const p = placesOf(j);
  const hit = p && city && p.find(([c]) => c === city);
  return hit ? hit[1] : j.url;
}

export function cityCounts(jobs) {
  const m = new Map();
  for (const j of jobs) {
    const cities = placesOf(j) ? new Set(placesOf(j).map(([c]) => c)) : new Set([j.city]);
    for (const c of cities) if (c) m.set(c, (m.get(c) || 0) + 1);
  }
  return m;
}

// Every place with its own advert link, for the full role view.
export function placesList(j, safeUrl) {
  const p = placesOf(j);
  if (!p) return null;
  const d = document.createElement('details');
  d.className = 'places';
  const s = document.createElement('summary');
  s.textContent = `Advertised in ${p.length} locations`;
  const ul = document.createElement('ul');
  for (const [c, u] of p) {
    const li = document.createElement('li');
    const href = safeUrl(u);
    if (href) { const a = document.createElement('a'); a.href = href; a.target = '_blank'; a.rel = 'noopener'; a.textContent = c; li.append(a); } else li.textContent = c;
    ul.append(li);
  }
  d.append(s, ul);
  return d;
}

// "City, Country" with the country named once, whatever the careers site already put in the city field.
export function placeLabel(city, country) {
  const parts = String(city || '').split(',').map((s) => s.trim()).filter((s, i, a) => s && s !== a[i - 1]);
  if (!country) return parts.join(', ');
  const lc = country.toLowerCase();
  if (parts.length > 1 && parts[0].toLowerCase() === lc) parts.push(parts.shift());
  const has = parts.some((p) => new RegExp(`\\b${lc.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}\\b`, 'i').test(p));
  return (has ? parts : [...parts, country]).join(', ');
}
