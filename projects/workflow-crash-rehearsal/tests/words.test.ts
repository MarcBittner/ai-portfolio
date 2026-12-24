import { expect, it } from "vitest";
import type { Outcome, Verdict } from "../server/types";
import { difference, headline, tally } from "../web/src/words";

const runs = (...v: Verdict[]) => v.map((verdict) => ({ verdict }) as Outcome);

it("the headline counts what went wrong, and waits for the last run", () => {
  expect(headline(runs("twice"), 3)).toContain("Does it survive");
  expect(headline(runs("twice", "asks", "right"), 3)).toContain("1 of 3 runs go wrong");
  expect(headline(runs("right", "asks", "right"), 3)).toContain("none goes wrong, 1 stop");
});
it("the tally names each kind", () => {
  expect(tally(runs("twice", "twice", "wrong", "right"))).toBe("2 do something twice, 1 leaves a wrong value, 1 ends right");
});
it("the difference compares run by run", () => {
  expect(difference(runs("twice", "right"), runs("right", "wrong"))).toContain("1 run saved, 1 run broken");
  expect(difference(runs("right"), runs("asks"))).toContain("no run went");
  expect(difference(null, runs("right"))).toBe("");
});
