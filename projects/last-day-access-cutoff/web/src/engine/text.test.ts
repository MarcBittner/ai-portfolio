import { expect, it } from "vitest";
import { changesWorthMaking } from "./changes";
import { makePlan } from "./planner";
import { SAMPLES } from "./sample";
import { headline, message } from "./text";
import { parseLocal } from "./time";
import type { Way } from "./types";

const FRIDAY = parseLocal("2026-03-06T17:00")!;
const ways = SAMPLES[0].ways;

it("says how far past the limit the last way closes", () => {
  const h = headline(makePlan(ways, 30, 2880), 30, FRIDAY);
  expect(h.good).toBe(false);
  expect(h.title).toBe("The last way into member records closes at 5:49 pm, 19 min past your limit.");
});

it("never calls it closed while a laptop is out of reach", () => {
  expect(headline(makePlan(SAMPLES[1].ways, 60, 0), 60, FRIDAY).good).toBe(false);
});

it("does not tell the security lead that all is closed when the log disagrees", () => {
  const text = message(ways, makePlan(ways, 60, 2880), null, 60, FRIDAY, ["Export key"]);
  expect(text).toContain("Still in use after the cut-off: Export key");
  expect(text).not.toContain("every way into member records is closed");
});

it("plans the largest list it accepts in under two seconds", () => {
  const big = Array.from({ length: 39 }, (_, i): Way => ({ ...ways[8], id: `k${i}`, name: `Key ${i}`, records: i * 7 + 1,
    handover: i < 6 ? ways[8].handover : null }));
  const t = performance.now();
  const list = [ways[0], ...big];
  expect(makePlan(list, 60, 0).steps).toHaveLength(40 + 6);
  changesWorthMaking(list, 60, 0);
  expect(performance.now() - t).toBeLessThan(2000);
});
