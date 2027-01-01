import { describe, expect, it } from 'vitest';
import { samplePlan } from '../src/core/data';
import { figures, limitError, review, setProblem } from '../src/core/rules';
import type { Change } from '../src/core/types';

const change = (id: number, item: number, field: Change['field'], to: number | string): Change => {
  const it_ = samplePlan()[item - 1]!;
  return { id, item, field, from: it_[field], to, reason: 'test' };
};
// Items 7, 8 and 9 are the only users of the linen blend, 3,460 yards together.
const offLinen = [change(1, 7, 'fabric', 'Cotton poplin'), change(2, 8, 'fabric', 'Cotton poplin'), change(3, 9, 'fabric', 'Cotton poplin')];

describe('figures', () => {
  it('season markup is sales minus cost over sales, not the average of the item markups', () => {
    const plan = samplePlan().slice(0, 2);
    Object.assign(plan[0]!, { price: 100, fabric: 'Cotton jersey', yards: 0, make: 20, pieces: 100 });
    Object.assign(plan[1]!, { price: 100, fabric: 'Cotton jersey', yards: 0, make: 60, pieces: 900 });
    expect(figures(plan).markup).toBeCloseTo(0.44, 10);
    expect((0.8 + 0.4) / 2).not.toBeCloseTo(figures(plan).markup, 2);
  });
  it('the sample season has every fabric at or above the smallest order', () => {
    const f = figures(samplePlan());
    expect(f.short).toEqual([]);
    expect(f.under50).toBe(5);
    expect(f.groupsWithoutUnder50).toEqual([]);
    expect(f.markup).toBeLessThan(0.6);
  });
});

describe('limits', () => {
  const plan = samplePlan();
  it('locks an item already ordered', () => expect(limitError(plan, 2, 'price', 148)).toMatch(/already ordered/));
  it('refuses a price between steps', () => expect(limitError(plan, 1, 'price', 19)).toMatch(/price steps/));
  it('refuses a fabric not in the library', () => expect(limitError(plan, 1, 'fabric', 'Silk')).toMatch(/library/));
  it('refuses a fabric that arrives after delivery', () => expect(limitError(plan, 11, 'fabric', 'Tencel twill')).toMatch(/arrives/));
  it('refuses a delivery before the fabric arrives', () => expect(limitError(plan, 7, 'month', 0)).toMatch(/arrives/));
  it('refuses a cloth that does not suit the item', () => expect(limitError(plan, 1, 'fabric', 'Merino yarn')).toMatch(/not a cloth/));
  it('allows a price on a step', () => expect(limitError(plan, 1, 'price', 168)).toBeNull());
});

describe('a partial yes', () => {
  it('all three off the linen is fine', () => expect(setProblem(samplePlan(), offLinen)).toBeNull());
  it('one of them alone leaves the other two below the smallest order', () => {
    expect(setProblem(samplePlan(), offLinen.slice(1, 2))).toMatch(/Linen blend.*2,380 yards/);
  });
  it('names the changes it needs beside it', () => {
    const r = review(samplePlan(), offLinen, {});
    expect(r.get(1)).toEqual({ state: 'needs', with: [2, 3] });
  });
  it('cannot be pressed once a change it needs was refused', () => {
    const r = review(samplePlan(), offLinen, { 2: 'no' });
    expect(r.get(1)?.state).toBe('blocked');
    expect((r.get(1) as { why: string }).why).toMatch(/item 8.*said no/);
  });
  it('no longer holds after the same field was edited', () => {
    const plan = samplePlan();
    plan[0]!.price = 128;
    const r = review(plan, [change(1, 1, 'price', 168)], {});
    expect((r.get(1) as { why: string }).why).toMatch(/now \$128/);
  });
  it('is worked out each time from the plan as it stands', () => {
    const plan = samplePlan();
    plan[6]!.fabric = 'Cotton poplin';
    const r = review(plan, [change(2, 8, 'fabric', 'Cotton poplin'), change(3, 9, 'fabric', 'Cotton poplin')], {});
    expect(r.get(2)).toEqual({ state: 'needs', with: [3] });
  });
});
