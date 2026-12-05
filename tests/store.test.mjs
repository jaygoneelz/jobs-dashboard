import { test } from 'node:test';
import assert from 'node:assert/strict';
import { migrate, trackerToggle, makeStore, resolveSaved } from '../docs/lib/store.js';

function memRaw(init = {}) {
  const m = new Map(Object.entries(init));
  return {
    getItem: (k) => (m.has(k) ? m.get(k) : null),
    setItem: (k, v) => m.set(k, String(v)),
    removeItem: (k) => m.delete(k),
    has: (k) => m.has(k),
  };
}
const mem = (obj) => memRaw(Object.fromEntries(Object.entries(obj).map(([k, v]) => [k, JSON.stringify(v)])));
const sets = (o = {}) => ({ scaleup: new Set(o.scaleup), eu: new Set(o.eu), transferable: new Set(o.transferable) });

test('old trackers are split by dataset', () => {
  const ls = mem({
    tracker: { 'Ashby:a': { saved: true, snapshot: { Title: 'X', Employer: 'E', 'Apply URL': 'https://a', City: 'London' } },
               'Greenhouse:g': { applied: '2026-12-01', snapshot: { Title: 'G' } } },
    'tsj.tracker': { 'Pinpoint:p': { saved: true, id: 'Pinpoint:p', title: 'Y', url: 'https://p' } },
  });
  const { tracker } = migrate(ls, sets({ scaleup: ['Ashby:a'], eu: ['Greenhouse:g'], transferable: ['Pinpoint:p'] }));
  assert.equal(tracker['Ashby:a'].view, 'scaleup');
  assert.equal(tracker['Ashby:a'].saved, true);
  assert.equal(tracker['Ashby:a'].job.title, 'X');
  assert.equal(tracker['Ashby:a'].job.url, 'https://a');
  assert.equal(tracker['Greenhouse:g'].view, 'eu');
  assert.equal(tracker['Greenhouse:g'].applied, '2026-12-01');
  assert.equal(tracker['Pinpoint:p'].view, 'transferable');
  assert.equal(tracker['Pinpoint:p'].job.title, 'Y');
});

test('an id in both old trackers keeps saved and the latest applied date', () => {
  const ls = mem({
    tracker: { 'Ashby:a': { saved: true, snapshot: { Title: 'X' } } },
    'tsj.tracker': { 'Ashby:a': { applied: '2026-12-03', id: 'Ashby:a', title: 'X' } },
  });
  const { tracker } = migrate(ls, sets({ scaleup: ['Ashby:a'], transferable: ['Ashby:a'] }));
  assert.equal(Object.keys(tracker).length, 1);
  assert.equal(tracker['Ashby:a'].saved, true);
  assert.equal(tracker['Ashby:a'].applied, '2026-12-03');
});

test('a closed role is kept, its view guessed from where it was stored', () => {
  const ls = mem({ tracker: { 'Lever:z': { saved: true, snapshot: { Title: 'Gone' } } },
                   'tsj.tracker': { 'Lever:q': { saved: true, title: 'Gone too' } } });
  const { tracker } = migrate(ls, sets());
  assert.equal(tracker['Lever:z'].view, 'scaleup');
  assert.equal(tracker['Lever:q'].view, 'transferable');
});

test('garbage old values do not throw', () => {
  for (const bad of ['null', '"x"', '[1,2]', '{bad json', '{"A:1": null, "A:2": "x"}']) {
    const r = migrate(memRaw({ tracker: bad, 'tsj.tracker': bad, cvProfile: bad, 'tsj.profile': bad }), sets());
    assert.deepEqual(r.tracker, {});
  }
});

test('old CV profiles carry over into both halves', () => {
  const ls = mem({ cvProfile: { label: 'cv.pdf', skills: ['Unity'], families: ['Games'], level: 'mid' },
                   'tsj.profile': { clusters: { design: 2 }, years: 3, level: 'mid' } });
  const { cv } = migrate(ls, sets());
  assert.deepEqual(cv.su.skills, ['Unity']);
  assert.deepEqual(cv.tr.clusters, { design: 2 });
});

test('runs once and never deletes old keys', () => {
  const ls = mem({ tracker: { 'Ashby:a': { saved: true, snapshot: { Title: 'X' } } }, 'tsj.tracker': {} });
  migrate(ls, sets({ scaleup: ['Ashby:a'] }));
  ls.setItem('tracker', JSON.stringify({ 'Ashby:b': { saved: true } }));
  const second = migrate(ls, sets({ scaleup: ['Ashby:a', 'Ashby:b'] }));
  assert.deepEqual(Object.keys(second.tracker), ['Ashby:a']);
  assert.ok(ls.has('tracker') && ls.has('tsj.tracker'));
  assert.equal(ls.getItem('jd.migrated'), '1');
});

test('store prefixes keys with jd. and swallows storage errors', () => {
  const ls = memRaw();
  const s = makeStore(ls);
  s.set('view', 'eu');
  assert.equal(ls.getItem('jd.view'), '"eu"');
  assert.equal(s.get('view'), 'eu');
  const broken = makeStore({ getItem() { throw new Error('blocked'); }, setItem() { throw new Error('full'); }, removeItem() {} });
  assert.equal(broken.get('x', 7), 7);
  assert.doesNotThrow(() => broken.set('x', 1));
});

test('toggle adds, marks applied with today, and removes when both cleared', () => {
  const job = { id: 'Ashby:a', view: 'scaleup', title: 'X' };
  let t = trackerToggle({}, job, 'saved', '2026-12-05');
  assert.equal(t['Ashby:a'].saved, true);
  t = trackerToggle(t, job, 'applied', '2026-12-05');
  assert.equal(t['Ashby:a'].applied, '2026-12-05');
  t = trackerToggle(t, job, 'saved', '2026-12-05');
  t = trackerToggle(t, job, 'applied', '2026-12-05');
  assert.deepEqual(t, {});
});

test('saved roles are re-attributed to whichever view lists them now', () => {
  const tracker = { 'Greenhouse:g': { view: 'scaleup', saved: true, job: { id: 'Greenhouse:g', view: 'scaleup', title: 'Old' } } };
  const lists = { scaleup: new Map(), eu: new Map([['Greenhouse:g', { Title: 'Live' }]]), transferable: new Map() };
  const [r] = resolveSaved(tracker, lists);
  assert.equal(r.view, 'eu');
  assert.deepEqual(r.raw, { Title: 'Live' });
  const [gone] = resolveSaved({ 'X:1': { view: 'transferable', saved: true, job: { id: 'X:1' } } }, lists);
  assert.equal(gone.view, 'transferable');
  assert.equal(gone.raw, null);
});
