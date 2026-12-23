import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { SESSION, createEmbedder, cvChunks, readVectors, similarities } from '../docs/lib/meaning.js';

const root = new URL('../docs/', import.meta.url);

async function browserEmbedder() {
  const ort = await import('../docs/vendor/ort/ort.wasm.min.mjs');
  ort.env.wasm.numThreads = 1;
  const session = await ort.InferenceSession.create(readFileSync(new URL('models/minilm/onnx/model_quantized.onnx', root)), SESSION);
  const vocab = JSON.parse(readFileSync(new URL('models/minilm/tokenizer.json', root))).model.vocab;
  return createEmbedder(ort, session, vocab);
}

test('browser embeddings match the sweep\'s Python embeddings', async () => {
  const embed = await browserEmbedder();
  const ref = JSON.parse(readFileSync(new URL('./fixtures/embed_ref.json', import.meta.url)));
  const got = await embed(ref.map((r) => r.text));
  ref.forEach((r, i) => {
    const cos = r.vec.reduce((s, x, d) => s + x * got[i][d], 0);
    assert.ok(cos > 0.999, `cosine ${cos}`);
  });
});

test('CV chunks overlap like the Python version', () => {
  const words = Array.from({ length: 300 }, (_, i) => `w${i}`).join(' ');
  const c = cvChunks(words);
  assert.equal(c.length, 3);
  assert.ok(c[1].startsWith('w100 ') && c[2].endsWith('w299'));
  assert.deepEqual(cvChunks('short cv'), ['short cv']);
});

test('roles score the mean of their two best chunks', () => {
  const store = readVectors({ dim: 2, ids: ['a', 'b'] }, Int8Array.from([127, 0, 0, 127]).buffer);
  const s = similarities([Float32Array.from([1, 0]), Float32Array.from([0.6, 0.8]), Float32Array.from([0, 1])], store);
  assert.ok(Math.abs(s.get('a') - 0.8) < 1e-6);
  assert.ok(Math.abs(s.get('b') - 0.9) < 1e-6);
});

test('a CV ranks the same top roles in the browser as in the sweep', async () => {
  const embed = await browserEmbedder();
  const ref = JSON.parse(readFileSync(new URL('./fixtures/cv_rank_ref.json', import.meta.url)));
  const store = readVectors(JSON.parse(readFileSync(new URL('./fixtures/scaleup_vectors_ref.json', import.meta.url))), (() => { const b = readFileSync(new URL('./fixtures/scaleup_vectors_ref.bin', import.meta.url)); return b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength); })());
  const sims = similarities(await embed(cvChunks(ref.cv)), store);
  const top = [...sims].sort((a, b) => b[1] - a[1]).slice(0, 10).map(([id]) => id);
  const shared = top.filter((id) => ref.top10.includes(id)).length;
  assert.ok(shared >= 9, `only ${shared} of 10 shared`);
});

test('the model size used for download progress matches the file', async () => {
  const { MODEL_BYTES } = await import('../docs/lib/meaning.js');
  const { statSync } = await import('node:fs');
  assert.equal(MODEL_BYTES, statSync(new URL('../docs/models/minilm/onnx/model_quantized.onnx', import.meta.url)).size);
});

test('download progress counts streamed bytes and returns the whole file', async () => {
  const { readWithProgress } = await import('../docs/lib/meaning.js');
  const chunks = [new Uint8Array([1, 2, 3]), new Uint8Array([4, 5])];
  const res = new Response(new ReadableStream({ start(c) { chunks.forEach((x) => c.enqueue(x)); c.close(); } }));
  const seen = [];
  const bytes = await readWithProgress(res, 10, (f) => seen.push(f));
  assert.deepEqual([...bytes], [1, 2, 3, 4, 5]);
  assert.deepEqual(seen, [0.3, 0.5]);
  const capped = [];
  await readWithProgress(new Response(new Uint8Array(20)), 10, (f) => capped.push(f));
  assert.ok(capped.every((f) => f <= 1));
});
