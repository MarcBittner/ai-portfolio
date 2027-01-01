import { describe, expect, it } from 'vitest';
import type { Bar, Look } from './api';
import { add, barText, craftClass, endText, headline, place, reason, restore, signed } from './view';

const bar: Bar = { step: 'Review C++', person: 'C++ senior', craft: 'Engineer', works: false, from: 6, to: 11 };

describe('the roadmap in words', () => {
  it('places a bar from the start of its first day to the end of its last', () => {
    expect(place(bar, 75)).toEqual({ left: `${(5 / 75) * 100}%`, width: `${(6 / 75) * 100}%` });
  });
  it('says who a step waits for', () => {
    expect(barText(bar)).toBe('Review C++ waits for C++ senior, days 6 to 11, week 2 to 3');
  });
  it('counts stopped items apart', () => {
    const item = (status: string, paused = false) => ({ status, paused });
    const look = { items: [item('on track'), item('likely to miss'), item('stopped', true)], loss: 440.6 } as unknown as Look;
    expect(headline(look)).toBe('1 of 3 items are on track for their release. 1 stopped. $441k is at risk.');
  });
  it('has words for a team without a queue', () => {
    expect(reason({ busiest: null } as Look)).toContain('Nobody waits');
  });
  it('names the longest queue, one item or more', () => {
    const busiest = { name: 'Ana', items: ['X'], waiting: 1, asked: 43.2, has: 36 };
    expect(reason({ busiest } as unknown as Look)).toBe('Longest queue: Ana. 1 item waits 1 day in total. They are asked for 43 days of work and have 36.');
  });
  it('tells less from more', () => {
    expect([signed(44.3), signed(-55.1), signed(0.2)]).toEqual(['$44k less at risk', '$55k more at risk', 'no change']);
  });
  it('does not call an unfinished item done', () => {
    expect(endText({ paused: false, end: null } as never)).toBe('Not done in the weeks shown');
  });
  it('gives an unknown craft its own colour', () => {
    expect([craftClass('data scientist'), craftClass('Firmware')]).toEqual(['craft-0', 'craft-other']);
  });
});

describe('what is kept in the tab', () => {
  it('replaces a cost typed again and keeps other changes', () => {
    const stop = { type: 'pause', item: 'A' };
    const once = add([stop], { type: 'cost', item: 'A', cost: 5 });
    expect(add(once, { type: 'cost', item: 'A', cost: 50 })).toEqual([stop, { type: 'cost', item: 'A', cost: 50 }]);
    expect(add(once, { type: 'cost', item: 'B', cost: 50 })).toHaveLength(3);
  });
  it.each([null, '', '{', '{"changes":3}', '[]', '{"plan":null,"changes":[],"most":99}'])('starts fresh from %s', (text) => {
    expect(restore(text)).toEqual({ plan: null, changes: [], most: 3 });
  });
});
