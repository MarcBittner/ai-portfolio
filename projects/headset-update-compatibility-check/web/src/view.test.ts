import { describe, expect, it } from 'vitest';
import { meaning, oldFirst, pretty } from './view';

describe('what the page shows', () => {
  it('spreads JSON over lines and leaves other text alone', () => {
    expect(pretty('{"a":1}')).toBe('{\n  "a": 1\n}');
    expect(pretty('no class')).toBe('no class');
  });

  it('says what a status code means', () => {
    expect(meaning(409)).toContain('clashes with what is stored');
    expect(meaning(503)).toBe('503');
  });

  it('puts the older app first', () => {
    expect(oldFirst([{ app: '4.2' }, { app: '3.8' }]).map((r) => r.app)).toEqual(['3.8', '4.2']);
  });
});
