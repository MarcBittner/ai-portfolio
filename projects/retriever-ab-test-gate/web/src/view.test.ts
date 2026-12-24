import { expect, test } from "vitest";
import type { Range, Review, Run } from "./api";
import { change, headline, reason, scale, swapText, trialText } from "./view";

const r = (value: number, half: number): Range => ({ value, low: value - half, high: value + half });
const run = (key: string, logged: number, corrected: number, lift: Range) =>
  ({ key, name: `Run ${key.toUpperCase()}`, logged: r(logged, 0), corrected: r(corrected, 0), lift }) as Run;
const review = (pick: string | null): Review => ({
  pick, runs: [run("a", 0.3, 0.2, r(-0.1, 0.05)), run("b", 0.5, 0.1, r(0.08, 0.05))],
  production: { logged: r(0.7, 0), corrected: r(0.09, 0), saves: 0.7 }, log: {} as Review["log"],
});

test("signs are shown and a rounded zero has none", () => {
  expect([change(0.107), change(-0.2), change(-0.0001)]).toEqual(["+10.7%", "−20.0%", "0.0%"]);
});

test("the headline names all three winners when they differ", () => {
  const h = headline(review("b"));
  expect(h.title).toBe("Give the A/B slot to Run B");
  expect(h.why).toContain("Logged recall ranks production first. Corrected recall ranks Run A first, but replayed on the log that run changes saves per session by −10.0%.");
  expect(headline(review(null)).title).toBe("Leave the A/B slot empty");
});

test("each answer gives the limit that decided it", () => {
  expect(reason({ answer: "stop", days_needed: null }, r(-0.1, 0.05), 28, 0.03, 0.02)).toContain("top of the range, −5.0%");
  expect(reason({ answer: "test", days_needed: null }, r(0.08, 0.05), 28, 0.03, 0.02)).toContain("bottom of the range, +3.0%");
  expect(reason({ answer: "wait", days_needed: 41 }, r(0.08, 0.12), 28, 0.03, 0.02)).toContain("About 41 days of log");
  expect(reason({ answer: "wait", days_needed: null }, r(0.0, 0.5), 28, 0.03, 0.02)).toContain("even traffic");
});

test("the swap says whether it pays", () => {
  const base = { name: "Run A", swapped: 19, taken_out: 3.6, put_in: 2.8 } as Run;
  expect(swapText(base, 20)).toContain("not the pins they save most often");
  expect(swapText({ ...base, put_in: 4 }, 20)).toContain("The swap pays");
});

test("a test against the replay is said so", () => {
  const t = { lift: r(-0.05, 0.02) } as never;
  expect(trialText(t, r(0.1, 0.2))).toContain("a loss");
  expect(trialText(t, r(0.1, 0.2))).toContain("the other direction");
});

test("the scale keeps every range inside the box", () => {
  const at = scale([r(-0.2, 0.2), r(0.1, 0.1)], [0.03]);
  expect(at(-0.4)).toBeGreaterThan(0);
  expect(at(0.2)).toBeLessThan(100);
});
