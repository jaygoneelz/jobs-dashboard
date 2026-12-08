// CV -> role-family matcher. Mirrors taxonomy/prototype_match.py. Works in the browser and in Node.
(function (root) {
  const CORE_W = 0.75, SUPPORT_W = 0.25, TITLE_BONUS = 0.15, STRONG_CORE_MIN = 0.75;
  const BANDS = [[0.6, 'Strong'], [0.4, 'Moderate'], [0.2, 'Stretch']];
  const MONTHS = { jan: 1, feb: 2, mar: 3, apr: 4, may: 5, jun: 6, jul: 7, aug: 8, sep: 9, oct: 10, nov: 11, dec: 12 };
  const DATE_RANGE = /((?:19|20)\d{2})\s*(?:-|–|—|to)\s*(?:[a-z]{3,9}\s+)?((?:19|20)\d{2}|present|current|now)/;
  const EDU = /\b(bsc|msc|ba|ma|phd|degree|university|college|school|a-levels|gcse|education)\b/;
  const esc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const cache = new Map();
  const termRe = (t) => {
    if (!cache.has(t)) cache.set(t, new RegExp('(?<![a-z0-9+#])' + esc(t.toLowerCase()) + '(?![a-z0-9+#])'));
    return cache.get(t);
  };

  function yearsOfExperience(low) {
    const pat = /(?:\b([a-z]{3})[a-z]*\s+)?((?:19|20)\d{2})\s*(?:-|–|—|to)\s*(?:\b([a-z]{3})[a-z]*\s+)?((?:19|20)\d{2}|present|current|now)/g;
    const now = new Date();
    const spans = [];
    for (const line of low.split('\n')) {
      if (EDU.test(line)) continue;
      for (const m of line.matchAll(pat)) {
        const start = Number(m[2]) + ((MONTHS[m[1]] || 1) - 1) / 12;
        const end = /present|current|now/.test(m[4]) ? now.getFullYear() + now.getMonth() / 12 : Number(m[4]) + ((MONTHS[m[3]] || 12) - 1) / 12;
        if (end > start) spans.push([start, end]);
      }
    }
    spans.sort((a, b) => a[0] - b[0]);
    let total = 0, cur = null;
    for (const [s, e] of spans) {
      if (cur && s <= cur[1]) cur[1] = Math.max(cur[1], e);
      else { if (cur) total += cur[1] - cur[0]; cur = [s, e]; }
    }
    if (cur) total += cur[1] - cur[0];
    return Math.round(total * 10) / 10;
  }

  const level = (y) => (y < 2 ? 'Entry (0–2 yrs)' : y < 5 ? 'Junior / mid (2–5 yrs)' : 'Experienced (5+ yrs)');

  // Returns only what we keep: matched skill groups with evidence words, experience, and families named in role headings.
  function analyse(text, tax) {
    const low = text.toLowerCase().replace(/\r/g, '');
    const clusters = {};
    for (const c of tax.clusters) {
      const hits = c.keywords.filter((k) => termRe(k).test(low));
      if (hits.length) clusters[c.id] = hits;
    }
    const lines = low.split('\n').filter((l) => l.trim());
    const heads = [...lines.slice(0, 2), ...lines.filter((l) => DATE_RANGE.test(l))].join('\n');
    const fieldFamilies = tax.families.filter((f) => f.titles.some((t) => termRe(t).test(heads))).map((f) => f.id);
    const years = yearsOfExperience(low);
    return { clusters, years, level: level(years), fieldFamilies, analysedAt: new Date().toISOString() };
  }

  function score(profile, tax) {
    const has = profile.clusters || {};
    const cov = (ids) => ids.reduce((n, i) => n + Math.min((has[i] || []).length, 2) / 2, 0) / ids.length;
    const out = [];
    for (const f of tax.families) {
      const field = (profile.fieldFamilies || []).includes(f.id);
      const core = cov(f.core);
      const s = Math.min(1, CORE_W * core + SUPPORT_W * cov(f.support) + (field ? TITLE_BONUS : 0));
      let band = (BANDS.find(([th]) => s >= th) || [])[1] || null;
      if (band === 'Strong' && core < STRONG_CORE_MIN) band = 'Moderate';
      out.push({
        id: f.id, score: Math.round(s * 100) / 100, band, field,
        matched: [...f.core, ...f.support].filter((c) => has[c]),
        missingCore: f.core.filter((c) => !has[c]),
        missingSupport: f.support.filter((c) => !has[c]),
      });
    }
    return out.sort((a, b) => b.score - a.score);
  }

  const api = { analyse, score, termRe, level };
  if (typeof module !== 'undefined') module.exports = api;
  else root.Matcher = api;
})(typeof window !== 'undefined' ? window : globalThis);
