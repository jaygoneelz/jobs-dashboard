import test from 'node:test';
import assert from 'node:assert/strict';
import { closingLabel } from '../docs/lib/closing.js';

const today = new Date(2026, 11, 24, 15, 30);

test('says how soon a role closes, in words', () => {
  assert.deepEqual(closingLabel('2026-12-24', today), { text: 'Closes today', urgent: true });
  assert.deepEqual(closingLabel('2026-12-25', today), { text: 'Closes tomorrow', urgent: true });
  assert.deepEqual(closingLabel('2026-12-27', today), { text: 'Closes in 3 days', urgent: true });
  assert.deepEqual(closingLabel('2026-12-30', today), { text: 'Closes in 6 days', urgent: false });
  assert.deepEqual(closingLabel('2027-01-05', today), { text: 'Closes 5 Jan', urgent: false });
});

test('says nothing for distant, missing or broken dates', () => {
  assert.equal(closingLabel('2027-01-07', today), null);
  assert.equal(closingLabel('', today), null);
  assert.equal(closingLabel(undefined, today), null);
  assert.equal(closingLabel('5 Jan', today), null);
});

test('flags a closing date that has passed', () => {
  assert.deepEqual(closingLabel('2026-12-23', today), { text: 'Closing date passed', urgent: true });
});

test('counts calendar days across the clock change', () => {
  const march = new Date(2027, 2, 27, 23, 0);
  assert.equal(closingLabel('2027-03-29', march).text, 'Closes in 2 days');
});
