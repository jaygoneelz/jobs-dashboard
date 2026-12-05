import { test } from 'node:test';
import assert from 'node:assert/strict';
import { suScore, trRank } from '../docs/lib/score.js';

const su = { skills: ['Unity', 'C#', 'Blender'], families: ['Games'], level: 'mid' };

test('family match with most skills is Strong', () => {
  const r = suScore({ Family: 'Games', Skills: ['Unity', 'C#'], Seniority: 'Mid' }, su);
  assert.equal(r.tier, 'Strong');
  assert.equal(r.score, 100);
  assert.deepEqual(r.matched, ['Unity', 'C#']);
});

test('no skills listed: family alone gives 60', () => {
  assert.equal(suScore({ Family: 'Games', Skills: [], Seniority: 'Mid' }, su).score, 60);
  assert.equal(suScore({ Family: 'Data', Skills: [], Seniority: 'Mid' }, su).score, 5);
});

test('level mismatch scales the score down', () => {
  const senior = suScore({ Family: 'Games', Skills: ['Unity'], Seniority: 'Senior / Lead' }, su);
  assert.equal(senior.score, 80);
  const early = suScore({ Family: 'Games', Skills: ['Unity'], Seniority: 'Graduate / Junior' }, { ...su, level: 'senior' });
  assert.equal(early.score, 55);
});

test('no profile scores null', () => {
  assert.equal(suScore({ Family: 'Games' }, null), null);
});

test('trRank uses the family score, 0 when unknown', () => {
  const scores = { 'game-dev': { score: 0.8 } };
  assert.equal(trRank({ family: 'game-dev' }, scores), 0.8);
  assert.equal(trRank({ family: 'nope' }, scores), 0);
});
