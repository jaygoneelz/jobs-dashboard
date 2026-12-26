import { test } from 'node:test';
import assert from 'node:assert/strict';
import { countActive } from '../docs/lib/filterbar.js';

test('countActive ignores the search box, empty values and defaults', () => {
  assert.equal(countActive({ q: 'unity', family: '', city: 'Leeds', newOnly: false }), 1);
  assert.equal(countActive({ match: 'good', family: 'dev', newOnly: true }, { match: 'good', newOnly: false }), 2);
  assert.equal(countActive({}), 0);
});
