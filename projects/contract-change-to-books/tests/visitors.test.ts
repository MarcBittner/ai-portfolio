import { expect, test } from 'bun:test';
import { MAX_VISITORS, Visitors } from '../src/lib/server/visitors';

const CHANGE = { seats: 6, effective: '2026-09-16', expectedCents: 211_068 };

test('one visitor does not see what another one posted', () => {
  const visitors = new Visitors();
  visitors.write('a').postChange(CHANGE);
  expect(visitors.read('a').state().stage).toBe('match');
  expect(visitors.read('b').state().stage).toBe('change');
  visitors.write('b').postChange(CHANGE);
  expect(visitors.read('b').state().stage).toBe('match');
});

test('reset touches one visitor only', () => {
  const visitors = new Visitors();
  visitors.write('a').postChange(CHANGE);
  visitors.write('b').postChange(CHANGE);
  visitors.forget('a');
  expect(visitors.read('a').state().stage).toBe('change');
  expect(visitors.read('b').state().stage).toBe('match');
});

test('looking does not take a place, and the visitor who has been idle longest goes first', () => {
  const visitors = new Visitors();
  visitors.write('first').postChange(CHANGE);
  visitors.write('second').postChange(CHANGE);
  for (let i = 0; i < MAX_VISITORS * 2; i++) visitors.read(`crawler-${i}`);
  visitors.read('first');
  for (let i = 0; i < MAX_VISITORS - 1; i++) visitors.write(`v${i}`);
  expect(visitors.size).toBe(MAX_VISITORS);
  expect(visitors.read('first').state().stage).toBe('match');
  expect(visitors.read('second').state().stage).toBe('change');
});
