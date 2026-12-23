// Ranking by meaning: the stored CV fingerprint against each view's job fingerprints, nudged by the old
// skills/family fit and docked when an advert asks for more years than the CV shows.

// Cut-offs on the blended score, set from judged fits: good fits scored 0.40+, poor ones mostly under 0.33.
// They're absolute so a CV with nothing relevant on a dashboard isn't told its least-bad role is a Strong match.
export const CLOSE = 0.45;
export const RELATED = 0.38;
export const SOME = 0.3;
const FLOOR = 0.15;
const TOP = 0.6;

export function encodeFp(vecs) {
  return vecs.map((v) => {
    const peak = Math.max(...v.map(Math.abs)) || 1;
    const q = Int8Array.from(v, (x) => Math.round((x / peak) * 127));
    return btoa(String.fromCharCode(...new Uint8Array(q.buffer)));
  });
}

export function decodeFp(fp) {
  return (fp || []).map((s) => {
    const q = new Int8Array(Uint8Array.from(atob(s), (c) => c.charCodeAt(0)).buffer);
    const n = Math.hypot(...q) || 1;
    return Float32Array.from(q, (x) => x / n);
  });
}

export function blend({ sim, fit = 0, needYears = 0, cvYears = 0 }) {
  return sim + 0.1 * fit - 0.06 * Math.max(0, needYears - cvYears);
}

export function tierOf(score) {
  return score >= CLOSE ? 'Strong' : score >= RELATED ? 'Good' : score >= SOME ? 'Some' : 'Low';
}

// [[id, blended]] → Map id → { score: 0–100 fit score, tier, raw }
export function rank(pairs) {
  const pct = (s) => Math.round(Math.max(0, Math.min(1, (s - FLOOR) / (TOP - FLOOR))) * 100);
  return new Map(pairs.map(([id, s]) => [id, { score: pct(s), tier: tierOf(s), raw: s }]));
}

// Promise<Map id → similarity> for a view's roles, or null when the CV has no fingerprint or the files are missing.
export async function meaningFor(dataView, cv) {
  if (!cv?.fp?.length) return null;
  try {
    const m = await import('./meaning.js');
    return m.similarities(decodeFp(cv.fp), await m.loadVectors(dataView));
  } catch {
    return null;
  }
}

export async function fingerprintCv(text, onProgress = null) {
  const m = await import('./meaning.js');
  const embed = await m.loadModel(undefined, onProgress);
  return encodeFp(await embed(m.cvChunks(text)));
}
