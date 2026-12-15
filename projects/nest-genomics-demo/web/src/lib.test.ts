import { describe, expect, it } from 'vitest';
import { clock, money, newKey, sigLine, stateIndex } from './lib';

describe('lib', () => {
  it('orders the state machine', () => {
    expect(stateIndex('draft')).toBe(0);
    expect(stateIndex('resulted')).toBe(4);
    expect(stateIndex('nope')).toBe(-1);
  });
  it('formats money and time', () => {
    expect(money(24900)).toBe('$249.00');
    expect(clock('2026-12-15T09:30:12.000Z')).toBe('2026-12-15 09:30');
  });
  it('makes distinct idempotency keys and a webhook snippet', () => {
    expect(newKey()).not.toBe(newKey());
    expect(sigLine('QF')).toContain('x-lab-code: QF');
  });
});
