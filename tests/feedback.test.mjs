import { test } from 'node:test';
import assert from 'node:assert/strict';
import { penalty, noteFor, REASONS, CAP } from '../docs/lib/feedback.js';
import { normalise } from '../docs/lib/normalise.js';

const role = (o) => ({ id: 'x', title: 'Data Analyst', employer: 'Acme Ltd', city: 'Leeds', family: 'Data & Analytics', level: 'mid', ...o });
const note = (reason, o) => noteFor(role(o), reason);

test('reasons offered', () => {
  assert.deepEqual(REASONS.map((r) => r.id), ['field', 'senior', 'junior', 'place', 'employer', 'other']);
});

test('normalised roles carry a level', () => {
  assert.equal(normalise('scaleup', { Seniority: 'Senior / Lead' }).level, 'senior');
  assert.equal(normalise('transferable', { seniority: 'Graduate / Junior' }).level, 'early');
  assert.equal(normalise('transferable', {}).level, 'mid');
});

test('wrong kind of work sinks the same role type and similar titles', () => {
  const n = [note('field', { title: 'Senior Data Analyst', family: 'Data & Analytics' })];
  assert.ok(penalty(role({ title: 'Data Analyst' }), n) > penalty(role({ title: 'Insight Lead' }), n));
  assert.ok(penalty(role({ title: 'Insight Lead' }), n) > 0);
  assert.equal(penalty(role({ title: 'Barista', family: 'Hospitality' }), n), 0);
});

test('too senior sinks that level and above, too junior that level and below', () => {
  const s = [note('senior', { level: 'mid' })];
  assert.ok(penalty(role({ level: 'senior', family: 'X', title: 'A' }), s) > 0);
  assert.ok(penalty(role({ level: 'mid', family: 'X', title: 'A' }), s) > 0);
  assert.equal(penalty(role({ level: 'early', family: 'X', title: 'A' }), s), 0);
  const j = [note('junior', { level: 'early' })];
  assert.ok(penalty(role({ level: 'early' }), j) > 0);
  assert.equal(penalty(role({ level: 'mid' }), j), 0);
});

test('place and employer', () => {
  assert.ok(penalty(role({ city: 'Leeds' }), [note('place', { city: 'Leeds' })]) > 0);
  assert.equal(penalty(role({ city: 'York' }), [note('place', { city: 'Leeds' })]), 0);
  assert.ok(penalty(role({ employer: 'ACME Limited' }), [note('employer', { employer: 'Acme Ltd' })]) >= 0.2);
  assert.equal(penalty(role(), [note('other')]), 0);
});

test('feedback adds up but is capped', () => {
  const many = Array.from({ length: 20 }, () => note('field'));
  assert.equal(penalty(role(), many), CAP);
});
