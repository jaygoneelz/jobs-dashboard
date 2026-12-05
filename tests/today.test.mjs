import { test } from 'node:test';
import assert from 'node:assert/strict';
import { pickToday } from '../docs/lib/today.js';

const T = '2026-12-05';
const jobs = (view, n, firstSeen = T) => Array.from({ length: n }, (_, i) => ({ id: `${view}:${i}`, view, firstSeen, posted: `2026-11-${String(10 + (i % 20)).padStart(2, '0')}` }));
const ok = { views: { scaleup: { ok: true }, transferable: { ok: true }, eu: { ok: true } } };

test('caps each view at 8 with a more count', () => {
  const g = pickToday({ transferable: jobs('transferable', 207) }, ok, T);
  assert.equal(g.length, 1);
  assert.equal(g[0].jobs.length, 8);
  assert.equal(g[0].more, 199);
});

test('only roles first seen today', () => {
  const g = pickToday({ scaleup: [...jobs('scaleup', 2), ...jobs('scaleup', 3, '2026-12-04')] }, ok, T);
  assert.equal(g[0].jobs.length, 2);
  assert.equal(g[0].more, 0);
});

test('skips views that failed today and views with nothing new', () => {
  const status = { views: { ...ok.views, eu: { ok: false } } };
  const g = pickToday({ eu: jobs('eu', 3), scaleup: jobs('scaleup', 0) }, status, T);
  assert.deepEqual(g, []);
});

test('ranks by CV score when given, otherwise newest posted first', () => {
  const list = jobs('scaleup', 3);
  const byPosted = pickToday({ scaleup: list }, ok, T)[0].jobs.map((j) => j.id);
  assert.deepEqual(byPosted, ['scaleup:2', 'scaleup:1', 'scaleup:0']);
  const rank = (j) => (j.id === 'scaleup:0' ? 9 : 1);
  assert.equal(pickToday({ scaleup: list }, ok, T, rank)[0].jobs[0].id, 'scaleup:0');
});

test('missing status still shows the view', () => {
  assert.equal(pickToday({ eu: jobs('eu', 1) }, null, T).length, 1);
});
