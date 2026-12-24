import { expect, test } from "vitest";
import type { Plan } from "./api";
import { clock, explain, headline, HORIZON, position, span, stripLabel } from "./view";

const plan = (over: Partial<Plan>): Plan => ({
  id: "as-is", title: "", runbook: "", verdict: "holds", reliefAt: 0, undone: null, gitAt: null, appOff: 0, parentOff: 0,
  tracks: { fix: [{ from: 0, to: 5, state: "in" }, { from: 5, to: HORIZON, state: "out" }], app: [] },
  events: [], failed: [], record: "", ...over,
});
const undone = { at: 5, until: null, by: "intake", text: "self-heal: x", latent: false };

test("the strip runs from 0 to 100 and gives seconds room", () => {
  expect(position(0)).toBe(0);
  expect(position(HORIZON)).toBe(100);
  expect(position(HORIZON * 9)).toBe(100);
  expect(position(5)).toBeGreaterThan(6);
});

test("times read like speech", () => {
  expect(span(5)).toBe("5 s");
  expect(span(730)).toBe("12 min");
  expect(span(185)).toBe("3 min 5 s");
  expect(span(21660)).toBe("6 h 1 min");
  expect(span(86400)).toBe("24 h");
  expect(clock("2026-11-12T03:12:00+00:00", 10260)).toBe("06:03:00");
});

test("the headline names how long the fix lasts", () => {
  expect(headline(plan({ verdict: "undone", undone }))).toBe("This fix lasts 5 s");
  expect(headline(plan({ verdict: "undone", undone: { ...undone, at: 21660 } }))).toContain("6 h 1 min");
});

test("a latent loss says that all looks well", () => {
  const text = explain(plan({ verdict: "undone", undone: { ...undone, latent: true } }), "2026-11-12T03:12:00Z");
  expect(text).toContain("At 03:12:05, Argo CD (app intake) puts the old value back. Self-heal: x.");
  expect(text).toContain("until one restarts");
});

test("the strip can be read without seeing it", () => {
  expect(stripLabel(plan({}))).toBe("Fix in place from 0 s to 5 s, Fix not in place from 5 s to 24 h");
});
