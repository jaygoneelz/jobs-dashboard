import { test } from 'node:test';
import assert from 'node:assert/strict';
import { encodeFp, decodeFp, blend, tierOf, rank } from '../docs/lib/smart.js';

test('a CV fingerprint survives storage with its direction intact', () => {
  const v = Float32Array.from({ length: 384 }, (_, i) => Math.sin(i));
  const n = Math.hypot(...v);
  const back = decodeFp(JSON.parse(JSON.stringify(encodeFp([v.map((x) => x / n)]))));
  const cos = back[0].reduce((s, x, i) => s + (x * v[i]) / n, 0);
  assert.equal(back.length, 1);
  assert.ok(cos > 0.9999, String(cos));
});

test('family fit nudges and a years gap docks the meaning score', () => {
  assert.equal(blend({ sim: 0.5 }), 0.5);
  assert.ok(Math.abs(blend({ sim: 0.5, fit: 1 }) - 0.6) < 1e-9);
  assert.ok(Math.abs(blend({ sim: 0.5, needYears: 7, cvYears: 3 }) - 0.26) < 1e-9);
  assert.equal(blend({ sim: 0.5, needYears: 2, cvYears: 3 }), 0.5);
});

test('tiers need a real fit, so a CV with no relevant roles gets no Strong match', () => {
  assert.equal(tierOf(0.5), 'Strong');
  assert.equal(tierOf(0.4), 'Good');
  assert.equal(tierOf(0.33), 'Some');
  assert.equal(tierOf(0.2), 'Low');
});

test('rank gives each role a tier and an absolute fit score', () => {
  const r = rank([['a', 0.6], ['b', 0.33], ['c', 0.05]]);
  assert.deepEqual(r.get('a'), { score: 100, tier: 'Strong', raw: 0.6 });
  assert.equal(r.get('b').tier, 'Some');
  assert.equal(r.get('b').score, 40);
  assert.equal(r.get('c').score, 0);
});
