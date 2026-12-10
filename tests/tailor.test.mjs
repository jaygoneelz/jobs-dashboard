import test from 'node:test';
import assert from 'node:assert/strict';
import { tailorNotes } from '../docs/lib/tailor.js';

const role = { title: 'Gameplay Programmer', employer: 'Studio Ltd' };

test('leads with advert skills the CV already has, in the advert order', () => {
  const n = tailorNotes({ ...role, advertSkills: ['C++', 'Unity', 'Git'], cvSkills: ['Git', 'Unity', 'Python'] });
  assert.deepEqual(n.lead, ['Unity', 'Git']);
  assert.deepEqual(n.add, ['C++']);
});

test('matches skills without caring about case', () => {
  const n = tailorNotes({ ...role, advertSkills: ['unity'], cvSkills: ['Unity'] });
  assert.deepEqual(n.lead, ['unity']);
  assert.deepEqual(n.add, []);
});

test('falls back to role-type skills when the advert has no skill list', () => {
  const n = tailorNotes({ ...role, has: ['Programming'], missing: ['Testing'] });
  assert.deepEqual(n.lead, ['Programming']);
  assert.deepEqual(n.add, ['Testing']);
  assert.equal(n.basis, 'type');
});

test('flags a years gap and states the years when the CV meets them', () => {
  assert.match(tailorNotes({ ...role, needYears: 5, cvYears: 2 }).checks.join(' '), /asks for 5\+ years; your CV shows about 2/);
  assert.match(tailorNotes({ ...role, needYears: 2, cvYears: 4 }).checks.join(' '), /say so near the top/);
  assert.equal(tailorNotes({ ...role }).checks.some((c) => /years/.test(c)), false);
});

test('warns about no sponsorship only when the advert says so', () => {
  assert.match(tailorNotes({ ...role, noSponsor: true }).checks.join(' '), /no visa sponsorship/);
  assert.equal(tailorNotes({ ...role }).checks.length, 1);
});

test('keeps lists short and writes a plain-text copy', () => {
  const many = Array.from({ length: 12 }, (_, i) => `S${i}`);
  const n = tailorNotes({ ...role, advertSkills: many, cvSkills: many.slice(0, 9) });
  assert.equal(n.lead.length, 6);
  assert.match(n.text, /^Tailoring notes: Gameplay Programmer at Studio Ltd\n/);
  assert.match(n.text, /Lead with: S0, S1/);
  assert.match(n.text, /Add if true: S9, S10, S11/);
});

test('returns nothing to show when there is nothing to say', () => {
  assert.equal(tailorNotes({ ...role, advertSkills: [], cvSkills: [] }).empty, true);
});
