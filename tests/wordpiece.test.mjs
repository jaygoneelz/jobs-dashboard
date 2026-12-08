import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { makeTokenizer } from '../docs/lib/wordpiece.js';

const vocab = JSON.parse(readFileSync(new URL('../docs/models/minilm/tokenizer.json', import.meta.url))).model.vocab;
const cases = JSON.parse(readFileSync(new URL('./fixtures/wordpiece.json', import.meta.url)));
const tok = makeTokenizer(vocab);

for (const [i, c] of cases.entries()) {
  test(`matches the Python tokenizer: case ${i} (${c.text.slice(0, 24).replace(/\s+/g, ' ')})`, () => {
    assert.deepEqual(tok(c.text), c.ids);
  });
}
