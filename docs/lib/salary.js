// Home Office minimum salaries (checked Dec 2026). The job's occupation going rate applies if higher.
export const VISA_PAY = {
  skilled: { general: 41700, newEntrant: 33400, name: 'Skilled Worker' },
  scaleup: { general: 39100, newEntrant: null, name: 'Scale-up' },
};

const PERIOD = /\b(per|an?|p\/?)\s*(hour|hr|day|week|month)\b|\/\s*(hour|hr|day|week|month)\b|\bhourly\b|\bdaily\b/i;

function amount(s) {
  const m = s.match(/^([\d,]+(?:\.\d+)?)\s*(k)?$/i);
  if (!m) return null;
  const n = parseFloat(m[1].replace(/,/g, '')) * (m[2] ? 1000 : 1);
  return Number.isFinite(n) ? n : null;
}

export function annualRange(text) {
  if (!text || !String(text).includes('£') || PERIOD.test(text)) return null;
  const nums = [...String(text).matchAll(/(\d[\d,]*(?:\.\d+)?)\s*(k)?\b/gi)]
    .map((m) => amount(m[1] + (m[2] || ''))).filter((n) => n != null && n >= 1000);
  if (!nums.length) return null;
  const min = Math.min(...nums), max = Math.max(...nums);
  if (max < 10000) return null;
  return { min, max };
}

// { below, belowNewEntrant, max, route } when even the top of the range is under the minimum, else null.
export function visaPay(text, route) {
  const r = annualRange(text);
  const t = VISA_PAY[route];
  if (!r || !t || r.max >= t.general) return null;
  return { below: true, belowNewEntrant: t.newEntrant != null && r.max < t.newEntrant, max: r.max, route };
}

export function visaPayNote(v) {
  const t = VISA_PAY[v.route];
  const top = `£${v.max.toLocaleString('en-GB')}`;
  const base = `Pays up to ${top}. ${t.name} sponsorship normally needs at least £${t.general.toLocaleString('en-GB')}`;
  if (t.newEntrant && !v.belowNewEntrant) return `${base}, or £${t.newEntrant.toLocaleString('en-GB')} if you count as a new entrant (for example under 26 or switching from a Graduate visa), or the job's going rate if that's higher.`;
  return `${base}, or the job's going rate if that's higher.`;
}
