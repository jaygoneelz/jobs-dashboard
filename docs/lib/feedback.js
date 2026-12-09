// "Not for me": a dismissed role, with a reason, lowers similar roles in the ranking. Stored on this device only.
export const REASONS = [
  { id: 'field', label: 'Wrong kind of work' },
  { id: 'senior', label: 'Too senior' },
  { id: 'junior', label: 'Too junior' },
  { id: 'place', label: 'Wrong location' },
  { id: 'employer', label: 'Not this employer' },
  { id: 'other', label: 'Something else' },
];
export const CAP = 0.3;

const RANK = { early: 0, mid: 1, senior: 2 };
const STOP = new Set(['senior', 'junior', 'lead', 'head', 'principal', 'graduate', 'trainee', 'assistant', 'and', 'of', 'the', 'ii', 'iii', 'i']);
const org = (s) => (s || '').toLowerCase().replace(/\b(ltd|limited|plc|llp|inc|group|uk|the)\b|[^a-z0-9]+/g, ' ').trim().replace(/\s+/g, ' ');
const words = (s) => new Set((s || '').toLowerCase().split(/[^a-z0-9+#]+/).filter((w) => w.length > 1 && !STOP.has(w)));

function overlap(a, b) {
  const x = words(a), y = words(b);
  if (!x.size || !y.size) return 0;
  let n = 0;
  for (const w of x) if (y.has(w)) n++;
  return n / Math.min(x.size, y.size);
}

export function noteFor(job, reason) {
  return { reason, title: job.title, employer: job.employer, city: job.city, family: job.family, level: job.level || 'mid' };
}

export function penalty(job, notes = []) {
  let p = 0;
  for (const n of notes) {
    if (n.reason === 'field') {
      if (job.family && job.family === n.family) p += 0.04;
      p += 0.06 * Math.min(1, overlap(job.title, n.title) / 0.5);
    } else if (n.reason === 'senior') {
      if (RANK[job.level || 'mid'] >= RANK[n.level]) p += 0.03;
    } else if (n.reason === 'junior') {
      if (RANK[job.level || 'mid'] <= RANK[n.level]) p += 0.03;
    } else if (n.reason === 'place') {
      if (job.city && job.city === n.city) p += 0.05;
    } else if (n.reason === 'employer') {
      if (org(job.employer) && org(job.employer) === org(n.employer)) p += 0.3;
    }
  }
  return Math.min(CAP, Math.round(p * 1000) / 1000);
}
