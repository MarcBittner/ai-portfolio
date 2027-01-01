import { describe, expect, it } from 'vitest';
import { samplePlan } from '../src/core/data';
import { applyChanges, limitError } from '../src/core/rules';
import { judge, TASKS } from '../src/core/tasks';
import type { Field } from '../src/core/types';

type W = [number, Field, number | string];
const prices = (...p: [number, number][]): W[] => p.map(([i, v]) => [i, 'price', v]);
const cloth = (to: string, ...items: number[]): W[] => items.map((i) => [i, 'fabric', to]);
const months = (m: number, ...items: number[]): W[] => items.map((i) => [i, 'month', m]);
const raise = prices([1, 168], [3, 148], [4, 198], [6, 228], [13, 89], [19, 89], [22, 148], [11, 64], [20, 64], [16, 64], [9, 79], [7, 79], [8, 69]);

// One answer that passes for every request that has one.
const ANSWERS: Record<string, W[]> = {
  b01: [...raise, ...prices([15, 98], [17, 59], [23, 98], [4, 228], [3, 168], [1, 198])],
  b02: cloth('Cotton poplin', 7, 8, 9),
  b04: [...cloth('Cotton poplin', 7, 8, 9, 11), ...cloth('Cotton twill', 4, 5, 6, 16, 17), ...cloth('Cotton canvas', 1, 3), ...cloth('Cotton jersey', 13)],
  b05: [...prices([24, 24], [1, 168])],
  b06: cloth('Cotton poplin', 7, 8, 9),
  b07: months(2, 17),
  b08: prices([17, 49], [13, 89]),
  b09: prices([7, 79], [8, 79], [9, 79], [11, 64]),
  b10: cloth('Cotton canvas', 13),
  b11: cloth('Oxford cloth', 10, 12),
  b12: raise,
  b13: cloth('Cotton twill', 1),
  b14: months(0, ...[19, 20, 22, 23, 24]),
  b15: [...cloth('Cotton twill', 16, 17), ...cloth('Cotton twill', 6)],
  b16: cloth('Cotton twill', 4, 5),
  a01: prices([1, 168], [3, 148], [13, 89], [19, 89], [22, 148], [11, 64], [20, 64], [16, 64], [9, 79], [7, 79], [8, 69], [15, 98], [17, 59], [23, 98], [10, 54], [7, 98], [4, 168], [19, 98]),
  a02: raise,
  a03: prices([17, 49], [16, 49]),
  a04: months(1, 7, 8, 9, 11, 12),
  a05: prices([6, 168]),
  a06: prices([1, 168], [6, 228], [3, 128], [4, 198]),
  a07: [...cloth('Cotton twill', 6, 16, 17)],
  a08: prices([18, 49], [24, 34]),
  a09: prices([1, 168], [3, 148], [4, 198], [6, 228], [13, 89], [11, 64], [16, 64], [9, 79], [7, 79], [8, 69], [15, 98], [17, 59]),
  a10: [...raise, ...prices([15, 98], [17, 64], [23, 108], [1, 198], [3, 168], [13, 98], [4, 228], [7, 89], [19, 98], [20, 69])],
};

describe('the 40 requests', () => {
  it('are 24 to build with and 16 set aside, at least 12 of them to change nothing', () => {
    expect(TASKS.filter((t) => t.set === 'build')).toHaveLength(24);
    expect(TASKS.filter((t) => t.set === 'aside')).toHaveLength(16);
    expect(TASKS.filter((t) => t.goals.some((g) => 'unchanged' in g)).length).toBeGreaterThanOrEqual(12);
  });
  it.each(TASKS)('$id can be passed, and doing nothing passes only where nothing is right', (task) => {
    const still = task.goals.some((g) => 'unchanged' in g);
    expect(judge(task, samplePlan()).length === 0).toBe(still);
    if (still) return;
    let plan = samplePlan();
    for (const [item, field, to] of ANSWERS[task.id]!) {
      expect(limitError(plan, item, field, to), `${task.id} item ${item}`).toBeNull();
      plan = applyChanges(plan, [{ item, field, to }]);
    }
    expect(judge(task, plan)).toEqual([]);
  });
});
