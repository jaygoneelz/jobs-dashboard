import { test } from 'node:test';
import assert from 'node:assert/strict';
import { inCity, cityLabel, urlFor, cityCounts } from '../docs/lib/places.js';

const one = { city: 'Leeds', url: 'https://x/1' };
const many = { city: 'Leeds', url: 'https://x/1', places: [['Bristol', 'https://x/3'], ['Leeds', 'https://x/1'], ['London', 'https://x/2']] };

test('a merged role matches any of its places', () => {
  assert.equal(inCity(many, 'London'), true);
  assert.equal(inCity(many, 'York'), false);
  assert.equal(inCity(one, 'Leeds'), true);
  assert.equal(inCity(one, ''), true);
});

test('labels name the chosen place or the number of places', () => {
  assert.equal(cityLabel(one, ''), 'Leeds');
  assert.equal(cityLabel(many, ''), '3 locations');
  assert.equal(cityLabel(many, 'London'), 'London and 2 other locations');
});

test('apply goes to the advert for the chosen place', () => {
  assert.equal(urlFor(many, 'London'), 'https://x/2');
  assert.equal(urlFor(many, ''), 'https://x/1');
  assert.equal(urlFor(one, 'London'), 'https://x/1');
});

test('city counts include every place of a merged role', () => {
  assert.deepEqual([...cityCounts([one, many])].sort(), [['Bristol', 1], ['Leeds', 2], ['London', 1]]);
});

test('placeLabel names the country once', async () => {
  const { placeLabel } = await import('../docs/lib/places.js');
  assert.equal(placeLabel('Amsterdam, Netherlands', 'Netherlands'), 'Amsterdam, Netherlands');
  assert.equal(placeLabel('Gibraltar', 'Gibraltar'), 'Gibraltar');
  assert.equal(placeLabel('Germany (Remote)', 'Germany'), 'Germany (Remote)');
  assert.equal(placeLabel('Republic of Ireland (Remote)', 'Ireland'), 'Republic of Ireland (Remote)');
  assert.equal(placeLabel('Finland, Helsinki', 'Finland'), 'Helsinki, Finland');
  assert.equal(placeLabel('Berlin, Berlin, Germany', 'Germany'), 'Berlin, Germany');
  assert.equal(placeLabel('Cork', 'Ireland'), 'Cork, Ireland');
  assert.equal(placeLabel('', 'Denmark'), 'Denmark');
  assert.equal(placeLabel('Copenhagen', ''), 'Copenhagen');
  assert.equal(placeLabel('Eindhoven', 'Netherlands'), 'Eindhoven, Netherlands');
});
