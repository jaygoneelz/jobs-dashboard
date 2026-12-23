// Meaning-based CV matching. The CV is embedded in the browser with the same model the daily sweep uses for
// job fingerprints, so a cosine between them measures how close the work is, not just shared keywords.
import { makeTokenizer } from './wordpiece.js';

export function cvChunks(text, words = 160, step = 100) {
  const w = text.split(/\s+/).filter(Boolean);
  if (w.length <= words) return [w.join(' ')];
  const out = [];
  for (let i = 0; i < Math.max(1, w.length - words + step); i += step) out.push(w.slice(i, i + words).join(' '));
  return out;
}

export function createEmbedder(ort, session, vocab) {
  const tok = makeTokenizer(vocab);
  const needsTypes = session.inputNames.includes('token_type_ids');
  return async (texts) => {
    const out = [];
    for (const t of texts) {
      const ids = tok(t);
      const n = ids.length;
      const big = (a) => new ort.Tensor('int64', BigInt64Array.from(a, BigInt), [1, n]);
      const feed = { input_ids: big(ids), attention_mask: big(ids.map(() => 1)) };
      if (needsTypes) feed.token_type_ids = big(ids.map(() => 0));
      const res = await session.run(feed);
      const h = res[session.outputNames[0]].data;
      const dim = h.length / n;
      const v = new Float32Array(dim);
      for (let i = 0; i < n; i++) for (let d = 0; d < dim; d++) v[d] += h[i * dim + d] / n;
      const norm = Math.hypot(...v) || 1;
      out.push(v.map((x) => x / norm));
    }
    return out;
  };
}

export function readVectors(meta, buffer) {
  const data = new Int8Array(buffer);
  const { dim, ids } = meta;
  const norms = new Float32Array(ids.length);
  for (let r = 0; r < ids.length; r++) {
    let s = 0;
    for (let d = 0; d < dim; d++) s += data[r * dim + d] ** 2;
    norms[r] = Math.sqrt(s) || 1;
  }
  return { ids, dim, data, norms };
}

// Each role scores the mean of its two best CV chunks, so one strong section of a long CV counts.
export function similarities(cvVecs, store) {
  const { ids, dim, data, norms } = store;
  const out = new Map();
  for (let r = 0; r < ids.length; r++) {
    const sims = cvVecs.map((v) => {
      let s = 0;
      for (let d = 0; d < dim; d++) s += data[r * dim + d] * v[d];
      return s / norms[r];
    }).sort((a, b) => b - a);
    const top = sims.slice(0, 2);
    out.set(ids[r], top.reduce((a, b) => a + b, 0) / top.length);
  }
  return out;
}

// Without graph optimisation the browser lands closest to the sweep's native runtime (cosine ~0.9996).
export const SESSION = { executionProviders: ['wasm'], graphOptimizationLevel: 'disabled' };

// Uncompressed size: GitHub Pages compresses the download, so the response can't report the size the stream adds up to.
export const MODEL_BYTES = 22972370;

export async function readWithProgress(res, total, onProgress) {
  if (!res.ok) throw new Error(`Model download failed (${res.status})`);
  if (!res.body || !onProgress) return new Uint8Array(await res.arrayBuffer());
  const reader = res.body.getReader();
  const parts = [];
  let got = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    parts.push(value);
    got += value.length;
    onProgress(Math.min(1, got / total));
  }
  const out = new Uint8Array(got);
  let at = 0;
  for (const part of parts) { out.set(part, at); at += part.length; }
  return out;
}

let model;
let listener = null;
export function loadModel(base = new URL('../', import.meta.url), onProgress = null) {
  listener = onProgress;
  model ??= (async () => {
    const ort = await import('../vendor/ort/ort.wasm.min.mjs');
    ort.env.wasm.numThreads = 1;
    ort.env.wasm.proxy = false;
    ort.env.wasm.wasmPaths = new URL('vendor/ort/', base).href;
    const [tj, session] = await Promise.all([
      fetch(new URL('models/minilm/tokenizer.json', base)).then((r) => r.json()),
      fetch(new URL('models/minilm/onnx/model_quantized.onnx', base))
        .then((r) => readWithProgress(r, MODEL_BYTES, (f) => listener?.(f)))
        .then((bytes) => ort.InferenceSession.create(bytes, SESSION)),
    ]);
    return createEmbedder(ort, session, tj.model.vocab);
  })();
  model.catch(() => { model = undefined; });
  return model;
}

const stores = {};
export function loadVectors(view, base = new URL('../', import.meta.url)) {
  stores[view] ??= Promise.all([
    fetch(new URL(`data/${view}/vectors.json`, base)).then((r) => r.json()),
    fetch(new URL(`data/${view}/vectors.bin`, base)).then((r) => r.arrayBuffer()),
  ]).then(([m, b]) => readVectors(m, b));
  stores[view].catch(() => { delete stores[view]; });
  return stores[view];
}
