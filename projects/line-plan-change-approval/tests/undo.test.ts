import { describe, expect, it } from "vitest";
import { FABRICS, PRICE_STEPS, samplePlan, type Field, type Item } from "../src/domain/data";
import { checkChange, figures, verdict } from "../src/domain/rules";
import { decide, undo, undoPlan } from "../src/domain/session";
import { hand, offWool, prop, started, versionOf, yes } from "./helpers";

const bare = (items: Item[]) => items.map(({ version: _v, ...rest }) => rest);

describe("undo", () => {
  it("puts a whole request back and keeps the record", () => {
    const s = started(offWool());
    expect(yes(s, 1)).toEqual({ ok: true });
    const lines = s.record.length;
    expect(undo(s, "lead")).toEqual({ ok: true });
    expect(bare(s.items)).toEqual(bare(samplePlan()));
    expect(s.record.length).toBeGreaterThan(lines);
    expect(undo(s, "lead")).toMatchObject({ ok: false, status: 409 });
  });

  it("keeps a person's later value and says which, and puts the other fields back", () => {
    const s = started([prop(1, 13, "price", 79), prop(2, 13, "fabric", "cotton canvas")]);
    yes(s, 1);
    yes(s, 2);
    expect(hand(s, 13, "price", 89)).toEqual({ ok: true });
    expect(undoPlan(s)!.kept).toEqual([{ itemId: 13, field: "price", value: 89 }]);
    undo(s, "lead");
    expect(s.items[12]).toMatchObject({ price: 89, fabric: "cotton twill" });
    expect(s.record.at(-1)!.text).toContain("$89");
  });

  it("warns before the press when going back breaks a smallest order", () => {
    const s = started(offWool());
    yes(s, 1);
    // Item 2 stays on twill by hand, so the wool blend returns with two of its three items.
    expect(hand(s, 2, "fabric", "cotton twill")).toEqual({ ok: true });
    expect(undoPlan(s)!.warnings.join(" ")).toContain("wool blend");
  });

  it("goes back all at once or not at all", () => {
    const s = started([prop(1, 11, "fabric", "cotton oxford"), prop(2, 13, "price", 79)]);
    decide(s, { proposalId: 2, yes: true, with: [], versions: { 13: versionOf(s, 13) }, who: "lead" });
    // Forced here, as a second person's order would: the item can no longer take its old value.
    s.items[12] = { ...s.items[12], locked: true };
    s.request!.applied.unshift({ itemId: 7, field: "price", from: 55, to: 59, seq: 1 });
    const before = structuredClone(s.items);
    expect(undoPlan(s)!.blocked).toContain("13");
    expect(undo(s, "lead")).toMatchObject({ ok: false, status: 409 });
    expect(s.items).toEqual(before);
  });

  it("matches the remaining changes played from the start, over 300 random orders", () => {
    let seed = 7;
    const rnd = (n: number) => { seed = (seed * 48271) % 2147483647; return seed % n; };
    const pick = <T,>(list: T[]) => list[rnd(list.length)];
    const value = (f: Field) => f === "price" ? pick(PRICE_STEPS) : f === "fabric" ? pick(FABRICS).name : 1 + rnd(4);
    const seen = { yes: 0, undone: 0, refused: 0, kept: 0, grouped: 0 };

    for (let run = 0; run < 300; run++) {
      const proposals: ReturnType<typeof prop>[] = [];
      let i = 1;
      while (proposals.length < 8) {
        const itemId = 1 + rnd(24), field = pick<Field>(["price", "fabric", "month"]), to = value(field);
        if (checkChange(samplePlan(), { itemId, field, to })) continue;
        if (proposals.some((p) => p.itemId === itemId && p.field === field)) continue;
        proposals.push(prop(i++, itemId, field, to));
      }
      const s = started(proposals);
      const ops: { mine: boolean; itemId: number; field: Field; to: number | string }[] = [];
      let undone = false;
      for (let step = 0; step < 30; step++) {
        const what = rnd(10);
        const waiting = s.request!.proposals.filter((p) => p.status === "waiting");
        if (what < 5 && waiting.length) {
          const p = pick(waiting);
          const v = verdict(s.items, p, waiting.filter((x) => x !== p));
          const set = [p, ...waiting.filter((x) => v.with.includes(x.id))];
          const before = figures(s.items);
          const r = yes(s, p.id);
          expect(r.ok).toBe(v.state !== "blocked");
          if (r.ok) {
            seen.yes++;
            if (set.length > 1) seen.grouped++;
            for (const c of set) ops.push({ mine: true, itemId: c.itemId, field: c.field, to: c.to });
            const after = figures(s.items);
            expect(after.short.filter((x) => !before.short.some((y) => y.fabric === x.fabric))).toEqual([]);
          }
        } else if (what === 5 && waiting.length) {
          decide(s, { proposalId: pick(waiting).id, yes: false, with: [], versions: {}, who: "lead" });
        } else if (what < 9) {
          const field = pick<Field>(["price", "fabric", "month"]);
          const itemId = rnd(2) ? pick(proposals).itemId : 1 + rnd(24), to = value(field);
          if (hand(s, itemId, field, to).ok) ops.push({ mine: false, itemId, field, to });
        } else if (!undone) {
          const plan = undoPlan(s);
          const before = structuredClone(s.items);
          const r = undo(s, "lead");
          if (r.ok) { undone = true; seen.undone++; seen.kept += plan!.kept.length; }
          else { expect(s.items).toEqual(before); if (plan?.blocked) seen.refused++; }
        }
      }
      const replay = samplePlan();
      for (const op of ops) {
        if (!(undone && op.mine)) (replay[op.itemId - 1] as unknown as Record<string, unknown>)[op.field] = op.to;
      }
      expect(bare(s.items)).toEqual(bare(replay));
    }
    for (const n of Object.values(seen)) expect(n).toBeGreaterThan(0);
  });
});
