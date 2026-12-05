import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { buildProfile } from '../docs/lib/cv.js';

const require = createRequire(import.meta.url);
const read = (p) => readFileSync(new URL('../' + p, import.meta.url), 'utf8');
const deps = () => ({
  vocab: JSON.parse(read('docs/skills.json')),
  tax: JSON.parse(read('docs/taxonomy/taxonomy.json')),
  Matcher: require('../docs/match.js'),
});

test('profile from the sample game-dev CV has both halves', () => {
  const p = buildProfile(read('samples/cv_game_developer.txt'), deps(), 'cv.txt');
  assert.ok(p.su.skills.includes('Unity'));
  assert.ok(p.su.families.length > 0);
  assert.ok(Object.keys(p.tr.clusters).length > 0);
  assert.equal(p.label, 'cv.txt');
});

test('profile never contains the CV text', () => {
  const text = read('samples/cv_game_developer.txt');
  const json = JSON.stringify(buildProfile(text, deps(), 'cv.txt'));
  for (const line of text.split('\n').filter((l) => l.trim().length > 40)) assert.ok(!json.includes(line.trim()), line);
});

test('hospitality CV lands in different families than the game-dev CV', () => {
  const a = buildProfile(read('samples/cv_game_developer.txt'), deps(), 'a');
  const b = buildProfile(read('samples/cv_hospitality_supervisor.txt'), deps(), 'b');
  assert.notDeepEqual(Object.keys(a.tr.clusters).sort(), Object.keys(b.tr.clusters).sort());
});

test('years written as words set the level', () => {
  const text = 'Game developer with five years of experience in Unity and C#. '.repeat(3);
  assert.equal(buildProfile(text, deps(), 'x').su.level, 'mid');
});
