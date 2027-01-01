import { describe, expect, it } from "vitest";
import { samplePlan } from "../src/domain/data";
import { checkChange } from "../src/domain/rules";
import { decide, edit } from "../src/domain/session";
import { hand, offWool, prop, started, versionOf, yes } from "./helpers";

describe("limits held by the program", () => {
  const plan = samplePlan();

  it("locks an item that is already ordered", () => {
    expect(checkChange(plan, { itemId: 6, field: "price", to: 55 })).toContain("ordered");
    const s = started([prop(1, 9, "price", 55)]);
    expect(yes(s, 1)).toMatchObject({ ok: false });
    expect(hand(s, 9, "price", 55)).toMatchObject({ ok: false, status: 409 });
  });

  it("takes only a price step, a library fabric, and one that arrives in time", () => {
    expect(checkChange(plan, { itemId: 1, field: "price", to: 130 })).toContain("price step");
    expect(checkChange(plan, { itemId: 1, field: "fabric", to: "silk" })).toContain("library");
    expect(checkChange(plan, { itemId: 1, field: "fabric", to: "recycled nylon" })).toContain("arrives");
    expect(checkChange(plan, { itemId: 1, field: "fabric", to: "merino knit" })).toContain("not used");
  });

  it("refuses a yes given for an older version of an item", () => {
    const s = started([prop(1, 13, "price", 79)]);
    const seen = versionOf(s, 13);
    hand(s, 13, "month", 3);
    expect(decide(s, { proposalId: 1, yes: true, with: [], versions: { 13: seen }, who: "lead" }))
      .toMatchObject({ ok: false, status: 409 });
    expect(edit(s, { itemId: 13, field: "price", to: 89, version: seen, who: "lead" })).toMatchObject({ ok: false, status: 409 });
    expect(yes(s, 1)).toEqual({ ok: true });
  });

  it("refuses a yes for more or fewer changes than it would take", () => {
    const s = started(offWool());
    expect(decide(s, { proposalId: 1, yes: true, with: [], versions: { 2: 1 }, who: "lead" }))
      .toMatchObject({ ok: false, status: 409 });
    expect(s.items[1].fabric).toBe("wool blend");
  });

  it("does a yes once when it is pressed twice", () => {
    const s = started([prop(1, 13, "price", 79)]);
    const before = versionOf(s, 13);
    const d = { proposalId: 1, yes: true, with: [], versions: { 13: before }, who: "lead" };
    expect(decide(s, d)).toEqual({ ok: true });
    expect(decide(s, d)).toMatchObject({ ok: false, status: 409 });
    expect(versionOf(s, 13)).toBe(before + 1);
  });

  it("lets the pricing colleague say yes to prices only", () => {
    const s = started([prop(1, 13, "price", 79), ...offWool().map((p) => ({ ...p, id: p.id + 1 }))]);
    expect(yes(s, 2, "pricing")).toMatchObject({ ok: false, status: 403 });
    expect(hand(s, 14, "month", 3, "pricing")).toMatchObject({ ok: false, status: 403 });
    expect(yes(s, 1, "somebody")).toMatchObject({ ok: false, status: 403 });
    expect(yes(s, 1, "pricing")).toEqual({ ok: true });
  });
});
