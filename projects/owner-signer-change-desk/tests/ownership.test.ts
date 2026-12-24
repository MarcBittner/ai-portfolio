import { describe, expect, it } from "vitest";
import { findLoop, traceOwnership } from "../src/shared/ownership";
import { app, B, party } from "./fixtures";

const T25 = 2500;
const owners = (a: ReturnType<typeof app>, t = T25) =>
  traceOwnership(a, t).people.filter((p) => p.qualifies).map((p) => p.id);

describe("who owns enough to be identified", () => {
  const people = [party("p1", "Ana"), party("p2", "Tom"), party("p3", "Holdco", "company"), party("p4", "Priya"), party("p5", "Ben")];
  // Tom: 24 + 30 x 10% = 27. Priya: 30 x 70% = 21. Ben: 6 + 30 x 20% = 12. Ana: 40. Sum 100.
  const sample = app(people, [["p1", B, 40], ["p2", B, 24], ["p3", B, 30], ["p5", B, 6], ["p4", "p3", 70], ["p2", "p3", 10], ["p5", "p3", 20]]);

  it("adds a person's direct share and the share held through a company", () => {
    const t = traceOwnership(sample, T25);
    expect(Object.fromEntries(t.people.map((p) => [p.name, p.percent]))).toEqual({ Ana: "40%", Tom: "27%", Priya: "21%", Ben: "12%" });
    expect(owners(sample)).toEqual(["p1", "p2"]);
    expect(t.people.find((p) => p.id === "p2")!.because).toBe("24% directly + 3% through Holdco = 27%");
  });

  it("a stricter partner needs more people from the same table", () => {
    expect(owners(sample, 1000)).toEqual(["p1", "p2", "p4", "p5"]);
  });

  it("counts exactly 25% and not a hair less, and never rounds up on screen", () => {
    const via = (h: number, p: number) => app([party("p1", "Ana"), party("p2", "Holdco", "company")], [["p2", B, h], ["p1", "p2", p]]);
    expect(owners(via(50, 50))).toEqual(["p1"]);
    const under = via(49.99, 50.01); // 24.999999%
    expect(owners(under)).toEqual([]);
    expect(traceOwnership(under, T25).people[0].percent).toBe("24.99%");
  });

  it("is exact where floating point is not", () => {
    // 5% + 35% x 50% + 25% x 10% = 5 + 17.5 + 2.5 = 25% by hand; floating point falls short of it.
    expect(0.05 + 0.35 * 0.5 + 0.25 * 0.1).toBeLessThan(0.25);
    const a = app(
      [party("p1", "Ana"), party("p2", "H1", "company"), party("p3", "H2", "company")],
      [["p2", B, 35], ["p3", B, 25], ["p1", "p2", 50], ["p1", "p3", 10], ["p1", B, 5]],
    );
    expect(owners(a)).toEqual(["p1"]);
  });

  it("follows a chain of companies", () => {
    // 80% x 50% x 70% = 28%
    const a = app([party("p1", "Ana"), party("p2", "H1", "company"), party("p3", "H2", "company")], [["p2", B, 80], ["p3", "p2", 50], ["p1", "p3", 70]]);
    expect(traceOwnership(a, T25).people[0].because).toBe("28% through H1, then H2");
  });

  it("treats a trustee as holding the whole share of the trust", () => {
    const a = app([party("p1", "Ana"), party("p2", "Oak Trust", "trust")], [["p2", B, 30], ["p1", "p2", 100]]);
    expect(owners(a)).toEqual(["p1"]);
  });

  it("names the loop when companies own each other", () => {
    const a = app([party("p1", "H1", "company"), party("p2", "H2", "company")], [["p1", B, 60], ["p2", "p1", 50], ["p1", "p2", 50]]);
    expect(findLoop(a)).toEqual(["H1", "H2", "H1"]);
    expect(findLoop(sample)).toBeNull();
  });
});

describe("shares nobody has explained", () => {
  const holdco = party("p2", "Holdco", "company");
  it("reports a company with nobody behind it", () => {
    const t = traceOwnership(app([party("p1", "Ana"), holdco], [["p1", B, 70], ["p2", B, 30]]), T25);
    expect(t.untraced).toEqual([{ node: "p2", percent: "30%", bps: 3000 }]);
    expect(t.untracedTooHigh).toBe(true);
  });
  it("lets a small gap pass and stops at a listed company", () => {
    expect(traceOwnership(app([party("p1", "Ana")], [["p1", B, 80]]), T25).untracedTooHigh).toBe(false);
    const listed = app([party("p1", "Ana"), party("p2", "BigCo", "listed")], [["p1", B, 60], ["p2", B, 40]]);
    expect(traceOwnership(listed, T25).untraced).toEqual([]);
  });
  it("adds up gaps in different places", () => {
    // 15% unlisted in the business + 30% x 40% unlisted in Holdco = 27%
    const a = app([party("p1", "Ana"), holdco], [["p1", B, 55], ["p2", B, 30], ["p1", "p2", 60]]);
    expect(traceOwnership(a, T25).untracedTooHigh).toBe(true);
  });
  it("a confirmation that the rest is spread out holds only for that remainder", () => {
    const rows: [string, string, number][] = [["p1", B, 60]];
    expect(traceOwnership(app([party("p1", "Ana")], rows, { spread: { [B]: 4000 } }), T25).untracedTooHigh).toBe(false);
    expect(traceOwnership(app([party("p1", "Ana")], [["p1", B, 50]], { spread: { [B]: 4000 } }), T25).untracedTooHigh).toBe(true);
  });
});
