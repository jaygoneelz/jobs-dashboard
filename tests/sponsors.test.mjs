import { test } from 'node:test';
import assert from 'node:assert/strict';
import { normName, searchRegister, openingsFor } from '../docs/lib/sponsors.js';

const rows = [
  ['Reach plc', 'London', 'SU', 'A'],
  ['Reach Fleet Ltd', 'Leeds', 'S', 'A'],
  ['Telegraph Media Group Limited', 'London', 'S', 'A'],
  ['The Economist Newspaper Limited', 'London', 'S', 'A'],
  ['Guardian News and Media Ltd.', 'London', 'S', 'A'],
  ['Atnahs Pharma UK Ltd T/A Pharmanovia', 'London', 'S', 'A'],
];

test('normName matches the scraper: drops legal words and uses the trading name', () => {
  assert.equal(normName('The Economist Newspaper Limited'), 'economist newspaper');
  assert.equal(normName('Atnahs Pharma UK Ltd T/A Pharmanovia'), 'pharmanovia');
  assert.equal(normName('Guardian News & Media Ltd.'), 'guardian news and media');
});

test('search finds every word in any order, best match first', () => {
  assert.deepEqual(searchRegister(rows, 'reach').map((r) => r[0]), ['Reach plc', 'Reach Fleet Ltd']);
  assert.deepEqual(searchRegister(rows, 'media telegraph').map((r) => r[0]), ['Telegraph Media Group Limited']);
  assert.deepEqual(searchRegister(rows, 'guardian &').map((r) => r[0]), ['Guardian News and Media Ltd.']);
  assert.deepEqual(searchRegister(rows, 'pharmanovia').map((r) => r[0]), ['Atnahs Pharma UK Ltd T/A Pharmanovia']);
});

test('search ignores too-short queries and caps results', () => {
  assert.deepEqual(searchRegister(rows, 'r'), []);
  assert.equal(searchRegister(rows, 'l', 2).length, 0);
  assert.equal(searchRegister([...rows, ...rows], 'london', 3).length, 0);
  assert.equal(searchRegister([...rows, ...rows], 'reach', 3).length, 3);
});

test('openings are matched to a sponsor by normalised employer name', () => {
  const jobs = [{ employer: 'Reach plc' }, { employer: 'Reach Fleet Ltd' }, { employer: 'Telegraph Media Group Limited' }];
  assert.equal(openingsFor(jobs, 'Reach plc').length, 1);
  assert.equal(openingsFor(jobs, 'REACH PLC').length, 1);
});
