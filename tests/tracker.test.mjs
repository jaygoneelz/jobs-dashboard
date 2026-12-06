import { test } from 'node:test';
import assert from 'node:assert/strict';
import { trackerToggle, trackerSet, stageOf, followUpDue, listed, STAGES } from '../docs/lib/store.js';
import { visit } from '../docs/lib/seen.js';

const job = { id: 'a1', view: 'scaleup', title: 'Engineer' };

test('stages run saved, applied, interview, offer, rejected', () => {
  assert.deepEqual(STAGES.map((s) => s.id), ['saved', 'applied', 'interview', 'offer', 'rejected']);
});

test('old entries without a stage read as saved or applied', () => {
  assert.equal(stageOf({ saved: true }), 'saved');
  assert.equal(stageOf({ saved: true, applied: '2026-12-01' }), 'applied');
  assert.equal(stageOf({ stage: 'interview', applied: '2026-12-01' }), 'interview');
});

test('moving to a stage stamps its date and keeps the applied date', () => {
  let t = trackerSet({}, job, { stage: 'applied' }, '2026-12-01');
  assert.equal(t.a1.applied, '2026-12-01');
  t = trackerSet(t, job, { stage: 'interview' }, '2026-12-09');
  assert.equal(t.a1.stage, 'interview');
  assert.equal(t.a1.stageAt, '2026-12-09');
  assert.equal(t.a1.applied, '2026-12-01');
  assert.ok(t.a1.saved);
});

test('notes are kept and an entry with nothing left is removed', () => {
  let t = trackerSet({}, job, { note: 'Spoke to Sam' }, '2026-12-01');
  assert.equal(t.a1.note, 'Spoke to Sam');
  t = trackerSet(t, job, { note: '' }, '2026-12-01');
  assert.equal(t.a1, undefined);
});

test('hiding is separate from saving and hidden roles are not in My list', () => {
  let t = trackerSet({}, job, { hidden: true }, '2026-12-01');
  assert.equal(t.a1.hidden, true);
  assert.equal(listed(t.a1), false);
  t = trackerToggle(t, job, 'saved', '2026-12-01');
  assert.equal(listed(t.a1), true);
  t = trackerSet(t, job, { hidden: false }, '2026-12-01');
  assert.equal(t.a1.saved, true);
});

test('marking applied with the old toggle still sets the applied stage', () => {
  const t = trackerToggle({}, job, 'applied', '2026-12-01');
  assert.equal(stageOf(t.a1), 'applied');
});

test('follow-up is due 10 days after applying with no later stage', () => {
  const e = { stage: 'applied', applied: '2026-11-20' };
  assert.equal(followUpDue(e, '2026-11-29'), false);
  assert.equal(followUpDue(e, '2026-11-30'), true);
  assert.equal(followUpDue({ ...e, stage: 'interview' }, '2026-12-30'), false);
  assert.equal(followUpDue({ ...e, followedUp: '2026-11-30' }, '2026-12-05'), false);
  assert.equal(followUpDue({ ...e, followedUp: '2026-11-30' }, '2026-12-10'), true);
});

test('first visit marks nothing new; a later visit marks roles not seen before', () => {
  const day = 864e5;
  const a = visit(null, ['x', 'y'], 0);
  assert.equal(a.isNew('x'), false);
  const b = visit(a.state, ['x', 'y', 'z'], day);
  assert.equal(b.isNew('z'), true);
  assert.equal(b.isNew('x'), false);
  assert.equal(b.count, 1);
  const again = visit(b.state, ['x', 'y', 'z'], day + 60e3);
  assert.equal(again.isNew('z'), true, 'a reload within the same visit keeps the same baseline');
  const next = visit(again.state, ['x', 'y', 'z'], 3 * day);
  assert.equal(next.isNew('z'), false);
});
