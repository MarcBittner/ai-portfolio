import { describe, it, expect } from "vitest";
import { buildGuestDemo } from "../convex/lib/guestDemo";

describe("guest demo data", () => {
  const demo = buildGuestDemo();
  const by = (n: string) => demo.find((d) => d.invoiceNumber === n)!;

  it("builds all three bundled invoices", () => {
    expect(demo.map((d) => d.invoiceNumber)).toEqual(["INV-1009", "INV-1010", "INV-1011"]);
    for (const d of demo) expect(d.lines.length).toBeGreaterThan(0);
  });

  it("clean invoice is never red and recovers less than the padded one", () => {
    expect(by("INV-1009").recoverableUsd).toBeLessThan(by("INV-1010").recoverableUsd);
    expect(by("INV-1009").lines.every((l) => l.flag !== "red")).toBe(true);
  });

  it("padded invoice flags overcharges with recoverable dollars", () => {
    const d = by("INV-1010");
    expect(d.worstFlag).toBe("red");
    expect(d.recoverableUsd).toBeGreaterThan(0);
  });

  it("error invoice catches the math error and the unmatched fee", () => {
    const d = by("INV-1011");
    expect(d.lines.some((l) => !l.mathOk)).toBe(true);
    expect(d.lines.some((l) => l.matchedBy === "none")).toBe(true);
  });
});
