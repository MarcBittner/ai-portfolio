import { describe, expect, it } from "vitest";
import { buildClaim, payDays, readMessage, splitHours, type Docket } from "../lib/claim";
import { dockets, lines, rates, sampleMessage } from "../lib/data";

const holdOf = (list: Docket[], id: string) => buildClaim(lines, list).checked.find((c) => c.docket.id === id)?.hold;
const patch = (id: string, change: Partial<Docket>) => dockets.map((d) => (d.id === id ? { ...d, ...change } : d));

describe("monthly claim", () => {
  const claim = buildClaim(lines, dockets);

  it("holds each bad docket for its own reason", () => {
    expect(Object.fromEntries(claim.checked.filter((c) => c.hold).map((c) => [c.docket.id, c.hold]))).toEqual({
      "FD-103": "unsigned",
      "FD-105": "duplicate",
      "FD-106": "no-line",
      "FD-107": "over-schedule",
      "FD-109": "wrong-unit",
    });
  });

  it("never claims past the scheduled quantity", () => {
    for (const l of claim.lines) expect(l.toDateQty).toBeLessThanOrEqual(l.line.scheduled);
    const over = claim.checked.find((c) => c.docket.id === "FD-107")!;
    expect([over.claimQty, over.overQty]).toEqual([34, 18]);
  });

  it("adds up, with 5% retention", () => {
    expect(claim.grossCents).toBe(80 * 41500 + 215 * 8800 + 1200 * 1450);
    expect(claim.retentionCents).toBe(Math.round(claim.grossCents * 0.05));
    expect(claim.dueCents).toBe(claim.grossCents - claim.retentionCents);
  });

  it("releases a docket once it is signed", () => {
    expect(holdOf(patch("FD-103", { signedBy: "R. Ortiz" }), "FD-103")).toBeNull();
  });

  it("stops counting an excluded duplicate", () => {
    const after = buildClaim(lines, patch("FD-105", { excluded: true }));
    expect(after.checked.some((c) => c.docket.id === "FD-105")).toBe(false);
    expect(after.grossCents).toBe(claim.grossCents);
  });
});

describe("pay", () => {
  it("splits weekday, Saturday and Sunday hours", () => {
    expect(splitHours("2026-12-07", 11)).toEqual({ ordinary: 8, x15: 2, x2: 1 });
    expect(splitHours("2026-12-12", 6)).toEqual({ ordinary: 0, x15: 2, x2: 4 });
    expect(splitHours("2026-12-13", 3)).toEqual({ ordinary: 0, x15: 0, x2: 3 });
  });

  it("pays unsigned work, marks it not yet billed and pays a duplicate once", () => {
    const days = payDays(dockets, rates, buildClaim(lines, dockets));
    expect(days.find((d) => d.name === "Ana" && d.date === "2026-12-09")).toMatchObject({ hours: 9, unbilled: true, cents: 4600 * 9.5 });
    expect(days.find((d) => d.name === "Cruz" && d.date === "2026-12-09")?.hours).toBe(8);
  });
});

describe("foreman message", () => {
  it("reads every field", () => {
    expect(readMessage(sampleMessage, lines)).toMatchObject({ date: "2026-12-17", crew: "A", lineId: "03-30", qty: 24, unit: "cy", signedBy: "R. Ortiz", missing: [] });
    expect(readMessage(sampleMessage, lines).workers).toEqual([{ name: "Ana", hours: 9.5 }, { name: "Ben", hours: 9.5 }]);
  });

  it("says what is missing instead of guessing", () => {
    const draft = readMessage("2/30 poured some deck", lines);
    expect(draft.date).toBeNull();
    expect(draft.missing).toHaveLength(3);
  });
});
