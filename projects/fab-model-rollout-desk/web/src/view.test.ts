import { expect, test } from 'vitest';
import { choose, decades, fresh, nearest, restore, typed } from './view';

test('damaged or missing settings fall back to the sample', () => {
  for (const bad of [null, '', '{', '5', '{"work":1}', '{"work":[],"promised":[],"eng":"x","ds":1}'])
    expect(restore(bad)).toEqual(fresh());
  expect(restore(JSON.stringify({ ...fresh(), eng: 3 })).eng).toBe(3);
});

test('an empty field is not zero days', () => {
  expect(typed('', 200)).toBeNull();
  expect(typed('-1', 200)).toBeNull();
  expect(typed('201', 200)).toBeNull();
  expect(typed('abc', 200)).toBeNull();
  expect(typed('0', 200)).toBe(0);
  expect(typed(' 2,5 ', 200)).toBe(2.5);
});

test('choosing work for one fab leaves the others alone', () => {
  const work = ['window', 'own:dun', 'raise:brack'];
  expect(choose(work, 'brack', ['window', 'own:brack'], true)).toEqual(['own:dun', 'window', 'own:brack']);
  expect(choose(work, 'brack', [], true)).toEqual(['own:dun']);
  expect(choose(work, 'dun', [], false)).toEqual(['window', 'raise:brack']);
});

test('the score axis covers both ends', () => {
  expect(decades([0.5, 30, 2400])).toEqual([0.1, 1, 10, 100, 1000, 10000]);
  expect(decades([10, 10])).toEqual([10, 100]);
});

test('the pointer finds the nearest reading', () => expect(nearest([0, 1, 2, 3], 1.6)).toBe(2));
