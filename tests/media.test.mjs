import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { buildProfile } from '../docs/lib/cv.js';

const require = createRequire(import.meta.url);
const M = require('../docs/match.js');
const read = (p) => readFileSync(new URL('../' + p, import.meta.url), 'utf8');
const tax = JSON.parse(read('docs/taxonomy/taxonomy.json'));
const vocab = JSON.parse(read('docs/skills.json'));
const bands = (file) => Object.fromEntries(M.score(M.analyse(read(file), tax), tax).map((r) => [r.id, r.band]));

test('taxonomy has the media families with ONS pay and ESCO links', () => {
  const ids = tax.families.map((f) => f.id);
  for (const id of ['journalist', 'editor', 'pr-comms', 'content-writer', 'social-media', 'broadcast', 'research-policy']) {
    assert.ok(ids.includes(id), id);
    const f = tax.families.find((x) => x.id === id);
    assert.ok(f.salary.median > 20000, id + ' pay');
    assert.match(f.esco.uri, /^http:\/\/data\.europa\.eu\/esco\/occupation\//);
  }
});

test('a journalist CV transfers strongly to journalism, not hospitality', () => {
  const b = bands('samples/cv_journalist.txt');
  assert.equal(b.journalist, 'Strong');
  assert.ok(['Strong', 'Moderate'].includes(b['pr-comms']), 'pr ' + b['pr-comms']);
  assert.ok(['Strong', 'Moderate'].includes(b.editor), 'editor ' + b.editor);
  assert.notEqual(b['hosp-super'], 'Strong');
});

test('the game developer CV is not pulled into journalism', () => {
  const b = bands('samples/cv_game_developer.txt');
  assert.equal(b['game-dev'], 'Strong');
  assert.ok(!['Strong', 'Moderate'].includes(b.journalist), 'journalist ' + b.journalist);
});

test('the hospitality CV still ranks hospitality first', () => {
  const r = M.score(M.analyse(read('samples/cv_hospitality_supervisor.txt'), tax), tax);
  assert.ok(['hosp-super', 'hosp-mgmt'].includes(r[0].id), r[0].id);
});

test('Scale-up and EU vocabulary reads a journalist CV as media', () => {
  const p = buildProfile(read('samples/cv_journalist.txt'), { vocab, tax, Matcher: M }, 'j');
  assert.equal(p.su.families[0], 'Media & Communications');
  for (const s of ['Journalism', 'Broadcasting', 'Public relations']) assert.ok(p.su.skills.includes(s), s);
});
