import { test } from 'node:test';
import assert from 'node:assert/strict';
import { annualRange, visaPay, VISA_PAY } from '../docs/lib/salary.js';

test('reads annual ranges in the formats the sources use', () => {
  assert.deepEqual(annualRange('£40,000 - £55,000'), { min: 40000, max: 55000 });
  assert.deepEqual(annualRange('£90000–£110000'), { min: 90000, max: 110000 });
  assert.deepEqual(annualRange('£65,000 to £90,000'), { min: 65000, max: 90000 });
  assert.deepEqual(annualRange('£28,815'), { min: 28815, max: 28815 });
  assert.deepEqual(annualRange('£35k-£45k'), { min: 35000, max: 45000 });
  assert.deepEqual(annualRange('£103,300.00-140,200.00'), { min: 103300, max: 140200 });
  assert.deepEqual(annualRange('£42,000 - £50,000 per year'), { min: 42000, max: 50000 });
  assert.deepEqual(annualRange('£150k–£1'), { min: 150000, max: 150000 });
});

test('ignores hourly or daily pay and empty text', () => {
  assert.equal(annualRange('£27.68–£32.14 per hour'), null);
  assert.equal(annualRange('£450 per day'), null);
  assert.equal(annualRange(''), null);
  assert.equal(annualRange('Competitive'), null);
});

test('thresholds match the current Home Office figures', () => {
  assert.equal(VISA_PAY.skilled.general, 41700);
  assert.equal(VISA_PAY.skilled.newEntrant, 33400);
  assert.equal(VISA_PAY.scaleup.general, 39100);
});

test('only flags pay that is below the minimum across the whole range', () => {
  assert.equal(visaPay('£28,000–£30,000', 'skilled').below, true);
  assert.equal(visaPay('£28,000–£30,000', 'skilled').belowNewEntrant, true);
  assert.equal(visaPay('£35,000–£40,000', 'skilled').belowNewEntrant, false);
  assert.equal(visaPay('£35,000–£45,000', 'skilled'), null);
  assert.equal(visaPay('£38,000', 'scaleup').below, true);
  assert.equal(visaPay('£40,000', 'scaleup'), null);
  assert.equal(visaPay('', 'scaleup'), null);
});
