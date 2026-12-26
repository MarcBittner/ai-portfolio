import { expect, it } from "vitest";
import type { Checked, Ran } from "./api";
import { consequence, sameAsFirst, signed, ms } from "./view";

const checked = (over: Partial<Checked>): Checked =>
  ({ build: "x", ok: true, flips: [], shift: 0, moved: 0, cells: [], speed: { seconds: 1, reference_seconds: 2, production_seconds: 1 }, ...over });
const ran = (build: string, digest: string): Ran =>
  ({ build, digest, workers: 1, kill: false, draws: 2000, different: 40, seconds: 1, cells: [] });

it("says what a release would change", () => {
  const flip = { group: "55+", video: "Cartoon", from: "unclear", to: "lowers" } as const;
  expect(consequence(checked({ ok: false, flips: [flip] }))).toBe("It would change 1 call in this test.");
  expect(consequence(checked({ ok: false, shift: 1.02 }))).toContain("up to 1.0 points");
  expect(consequence(checked({ ok: false, moved: 0.31 }))).toBe("No call changes in this test, but interval ends move by up to 0.31 points.");
  expect(consequence(checked({ ok: false }))).toContain("On a closer result");
  expect(consequence(checked({}))).toContain("stays the same");
});

it("compares a run only with earlier runs of the same build", () => {
  const runs = [ran("a", "1"), ran("b", "2"), ran("a", "1"), ran("b", "3")];
  expect(runs.map((_, i) => sameAsFirst(runs, i))).toEqual([undefined, undefined, true, false]);
});

it("does not round a short time to nothing", () => {
  expect([ms(0.0004), ms(0.0123)]).toEqual(["0.4 ms", "12 ms"]);
});

it("keeps the sign", () => {
  expect([signed(6.3), signed(-0.44)]).toEqual(["+6.3", "-0.4"]);
});
