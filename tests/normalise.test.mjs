import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { normalise } from '../docs/lib/normalise.js';

const rec = JSON.parse(readFileSync(new URL('./fixtures/records.json', import.meta.url)));

test('scaleup record', () => {
  assert.deepEqual(normalise('scaleup', rec.scaleup), {
    id: 'Ashby:00f66eae-bcd6-45b9-8ad9-e3a2b3ad8b84', view: 'scaleup', title: 'Associate Delivery Engineer',
    employer: 'Hyperexponential Ltd', city: 'London (hybrid)', country: 'UK',
    url: 'https://jobs.ashbyhq.com/hyperexponential/00f66eae-bcd6-45b9-8ad9-e3a2b3ad8b84', site: 'Ashby',
    posted: '2026-09-11', firstSeen: '', salaryText: '', family: 'Software Engineering', level: 'early',
  });
});

test('eu record takes its country and salary', () => {
  const n = normalise('eu', { ...rec.eu, Salary: '€50,000' });
  assert.equal(n.country, 'Finland');
  assert.equal(n.salaryText, '€50,000');
  assert.equal(n.site, 'Greenhouse');
  assert.equal(n.id, 'Greenhouse:6191620004');
});

test('transferable record', () => {
  assert.deepEqual(normalise('transferable', rec.transferable), {
    id: 'Pinpoint:302243', view: 'transferable', title: 'Lead Software Engineer', employer: 'Made Tech Ltd',
    city: 'Remote / UK-wide', country: 'UK',
    url: 'https://made-tech.pinpointhq.com/en/postings/64530251-9d49-4174-8b63-cb3558e28252', site: 'Pinpoint',
    posted: '', firstSeen: '2026-12-05', salaryText: '£70,000–£90,000', family: 'software-dev', level: 'senior',
  });
});

test('unsafe urls are dropped', () => {
  assert.equal(normalise('scaleup', { ...rec.scaleup, 'Apply URL': 'javascript:alert(1)' }).url, '');
  assert.equal(normalise('transferable', { ...rec.transferable, url: 'data:text/html,x' }).url, '');
});

test('missing fields become empty strings', () => {
  const n = normalise('transferable', { id: 'X:1' });
  assert.equal(n.title, '');
  assert.equal(n.salaryText, '');
});

test('UK jobs view reads transferable records under its own view id', () => {
  const n = normalise('ukjobs', rec.transferable);
  assert.equal(n.view, 'ukjobs');
  assert.equal(n.title, 'Lead Software Engineer');
  assert.equal(n.firstSeen, '2026-12-05');
});
