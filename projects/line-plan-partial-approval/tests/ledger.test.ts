import { describe, expect, it } from 'vitest';
import { FABRICS, PRICE_STEPS, samplePlan } from '../src/core/data';
import * as ledger from '../src/core/ledger';
import { harm, review } from '../src/core/rules';
import type { Change, Field, Plan } from '../src/core/types';

type Draft = Omit<Change, 'id' | 'from'>;
const ask = (s: ledger.Session, drafts: Draft[]) =>
  ledger.ask(s, { text: 'test request', who: 'merchandiser', changes: drafts, kind: 'proposed', say: '' });
const versions = (s: ledger.Session) => Object.fromEntries(s.plan.map((i) => [i.n, i.version]));
const yes = (s: ledger.Session, id: number, role: ledger.Role = 'merchandiser') =>
  ledger.decide(s, { change: id, answer: 'yes', role, versions: versions(s) });
const edit = (s: ledger.Session, item: number, field: Field, value: number | string) =>
  ledger.edit(s, { item, field, value, role: 'merchandiser', version: s.plan[item - 1]!.version });
const price = (item: number, to: number): Draft => ({ item, field: 'price', to, reason: 'r' });
const offLinen: Draft[] = [7, 8, 9].map((item) => ({ item, field: 'fabric', to: 'Cotton poplin', reason: 'r' }));
const values = (p: Plan) => p.map((i) => [i.price, i.fabric, i.month]);

describe('answers', () => {
  it('nothing moves before a yes', () => {
    const s = ledger.newSession();
    ask(s, [price(1, 168)]);
    expect(s.plan).toEqual(samplePlan());
  });
  it('a locked item cannot be moved', () => {
    const s = ledger.newSession();
    ask(s, [price(2, 148)]);
    expect(yes(s, 1)).toMatchObject({ ok: false, status: 409 });
    expect(s.plan[1]!.price).toBe(128);
  });
  it('a price between steps and a late fabric cannot be moved', () => {
    const s = ledger.newSession();
    ask(s, [price(1, 19), { item: 11, field: 'fabric', to: 'Tencel twill', reason: 'r' }]);
    expect(yes(s, 1)).toMatchObject({ ok: false });
    expect(yes(s, 2)).toMatchObject({ ok: false });
    expect(s.plan).toEqual(samplePlan());
  });
  it('refuses a yes given for an older version of the item', () => {
    const s = ledger.newSession();
    ask(s, [price(1, 168)]);
    const seen = versions(s);
    edit(s, 1, 'fabric', 'Cotton twill');
    const r = ledger.decide(s, { change: 1, answer: 'yes', role: 'merchandiser', versions: seen });
    expect(r).toMatchObject({ ok: false, status: 409 });
    expect(s.plan[0]!.price).toBe(148);
  });
  it('two presses of yes do it once', () => {
    const s = ledger.newSession();
    ask(s, [price(1, 168)]);
    const seen = versions(s);
    const press = () => ledger.decide(s, { change: 1, answer: 'yes', role: 'merchandiser', versions: seen });
    expect(press()).toMatchObject({ ok: true });
    const lines = s.record.length;
    expect(press()).toMatchObject({ ok: true, already: true });
    expect(s.record.length).toBe(lines);
    expect(s.plan[0]!.version).toBe(2);
  });
  it('the pricing lead may say yes to a price and not to a fabric', () => {
    const s = ledger.newSession();
    ask(s, [price(1, 168), ...offLinen]);
    expect(yes(s, 1, 'pricing')).toMatchObject({ ok: true });
    expect(yes(s, 2, 'pricing')).toMatchObject({ ok: false, status: 403 });
    expect(s.plan[6]!.fabric).toBe('Linen blend');
  });
  it('the pricing lead may not edit a fabric by hand or undo one', () => {
    const s = ledger.newSession();
    expect(ledger.edit(s, { item: 1, field: 'fabric', value: 'Cotton twill', role: 'pricing', version: 1 })).toMatchObject({ status: 403 });
    ask(s, offLinen);
    yes(s, 1);
    expect(ledger.undo(s, { request: 1, role: 'pricing' })).toMatchObject({ ok: false, status: 403 });
  });
  it('a yes to changes that only work together takes all of them in one step', () => {
    const s = ledger.newSession();
    ask(s, offLinen);
    expect(yes(s, 1)).toMatchObject({ ok: true });
    expect(s.plan.slice(6, 9).map((i) => i.fabric)).toEqual(Array(3).fill('Cotton poplin'));
    expect(s.record.filter((l) => l.kind === 'yes')).toHaveLength(1);
  });
});

describe('undo', () => {
  it('puts the whole request back and keeps every line of the record', () => {
    const s = ledger.newSession();
    ask(s, [price(1, 168), price(3, 128)]);
    yes(s, 1);
    yes(s, 2);
    const before = s.record.length;
    expect(ledger.undo(s, { request: 1, role: 'merchandiser' })).toMatchObject({ ok: true });
    expect(values(s.plan)).toEqual(values(samplePlan()));
    expect(s.record.length).toBe(before + 1);
    expect(ledger.undo(s, { request: 1, role: 'merchandiser' })).toMatchObject({ ok: false });
  });
  it('keeps a later hand edit, names it, and puts the other field of that item back', () => {
    const s = ledger.newSession();
    ask(s, [price(1, 168), { item: 1, field: 'fabric', to: 'Cotton twill', reason: 'r' }]);
    yes(s, 1);
    yes(s, 2);
    edit(s, 1, 'price', 198);
    const p = ledger.previewUndo(s, 1);
    expect(p.kept).toEqual([expect.stringMatching(/item 1.*price.*\$198.*by hand/i)]);
    ledger.undo(s, { request: 1, role: 'merchandiser' });
    expect(s.plan[0]).toMatchObject({ price: 198, fabric: 'Cotton canvas' });
  });
  it('refuses, all or nothing, when going back would leave a fabric short', () => {
    const s = ledger.newSession();
    // The request brought yards to the linen that later changes rely on.
    ask(s, [{ item: 13, field: 'fabric', to: 'Linen blend', reason: 'r' }]);
    yes(s, 1);
    for (const item of [7, 8, 9]) edit(s, item, 'fabric', 'Cotton poplin');
    expect(s.plan[12]!.fabric).toBe('Linen blend');
    ask(s, [{ item: 15, field: 'fabric', to: 'Linen blend', reason: 'r' }]);
    yes(s, 1);
    const before = values(s.plan);
    const p = ledger.previewUndo(s, 1);
    expect(p.blocked).toMatch(/Linen blend.*smallest order/);
    expect(ledger.undo(s, { request: 1, role: 'merchandiser' })).toMatchObject({ ok: false, status: 409 });
    expect(values(s.plan)).toEqual(before);
  });
});

/** The plan made by playing every change that still counts, from the sample, in order. */
type Played = { request: number | null; item: number; field: Field; value: number | string };
const replay = (log: Played[], undone: Set<number>) => {
  const plan = samplePlan();
  for (const w of log)
    if (w.request === null || !undone.has(w.request))
      (plan[w.item - 1] as unknown as Record<string, unknown>)[w.field] = w.value;
  return values(plan);
};

function random(seed: number) {
  let a = seed;
  return (n: number) => {
    a = (a * 1103515245 + 12345) % 2147483648;
    return Math.floor((a / 2147483648) * n);
  };
}

describe('300 random orders of proposals, answers, hand edits and undos', () => {
  it('always match the remaining changes played from the start', () => {
    const totals = { yes: 0, undo: 0, refusedUndo: 0, kept: 0, needs: 0 };
    for (let run = 0; run < 300; run++) {
      const r = random(run + 1);
      const pick = <T>(l: readonly T[]) => l[r(l.length)]!;
      const target = (field: Field, item: number) => {
        const group = samplePlan()[item - 1]!.group;
        const cloths = FABRICS.filter((f) => f.groups.includes(group) && f.arrives < 2);
        return field === 'price' ? pick(PRICE_STEPS.slice(3, 16)) : field === 'month' ? 1 + r(3) : pick(cloths).name;
      };
      const draft = (): Draft => {
        const field = pick(['price', 'fabric', 'fabric', 'month'] as const);
        // Few items, so that fields are written twice and fabrics run short.
        const item = pick([1, 3, 7, 7, 8, 8, 9, 9, 10, 13]);
        return { item, field, to: target(field, item), reason: 'r' };
      };
      const s = ledger.newSession();
      const log: Played[] = [];
      const undone = new Set<number>();
      let request = 0;
      for (let step = 0; step < 30; step++) {
        const op = r(10);
        if (op === 0 || request === 0) {
          ask(s, [draft(), draft(), draft(), draft()]);
          request++;
        } else if (op <= 4) {
          const id = 1 + r(4);
          const before = s.plan.map((i) => ({ ...i }));
          const state = review(s.plan, s.current!.changes, s.current!.answers).get(id);
          const res = ledger.decide(s, { change: id, answer: op === 4 ? 'no' : 'yes', role: 'merchandiser', versions: versions(s) });
          if (res.ok && !res.already && op !== 4) {
            totals.yes++;
            const ids = [id, ...(state?.state === 'needs' ? state.with : [])];
            if (ids.length > 1) totals.needs++;
            for (const c of s.current!.changes.filter((c) => ids.includes(c.id)))
              log.push({ request, item: c.item, field: c.field, value: c.to });
            expect(harm(before, s.plan)).toBeNull();
          }
        } else if (op <= 7) {
          const d = draft();
          const was = s.plan[d.item - 1]![d.field];
          if (edit(s, d.item, d.field, d.to).ok && was !== d.to)
            log.push({ request: null, item: d.item, field: d.field, value: d.to });
        } else {
          const id = 1 + r(request);
          const p = ledger.previewUndo(s, id);
          const before = values(s.plan);
          const res = ledger.undo(s, { request: id, role: 'merchandiser' });
          if (res.ok) {
            totals.undo++;
            totals.kept += p.kept.length;
            undone.add(id);
          } else {
            if (p.blocked) totals.refusedUndo++;
            expect(values(s.plan)).toEqual(before);
          }
        }
        expect(values(s.plan)).toEqual(replay(log, undone));
      }
    }
    // The orders must actually reach the hard cases.
    for (const [name, count] of Object.entries(totals)) expect(count, name).toBeGreaterThan(15);
  });
});
