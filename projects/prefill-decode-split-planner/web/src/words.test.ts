import { expect, test } from "vitest";
import { compare, decide, takeApart } from "./plan";
import { OWN, prepare, SAMPLE, type Setup } from "./setup";
import { headline, spread, why } from "./words";

const small = (part: Partial<Setup>) => prepare({ ...SAMPLE, servers: 4, ...part });

test("the sample case: split wins, and the reason names the wait for prompts", () => {
  const r = small({});
  const v = decide([compare(r.fleet, r.traces[0])], 10);
  expect(headline(v)).toMatch(/^Split them: \d prefill and \d decode/);
  const lost = takeApart(r.fleet, v.best.together.layout, r.traces[0], v.best.split.rate);
  expect(why(lost, r.fleet.limits, r.fleet.server).join(" ")).toMatch(/waits \d+ ms for the prompts.*Smaller steps do not save it/);
});

test("a small gain is not enough, and the words say so", () => {
  const layout = { kind: "split", prefill: 1, decode: 1 } as const;
  const v = decide([{ split: { layout, rate: 10.5 }, together: { layout, rate: 10 } }], 10);
  expect(headline(v)).toBe("Keep them together");
  expect(spread(v, 10)).toContain("does not pay");
});

test.each<[Partial<Setup>, string]>([
  [{ gpus: 1 }, "The weights take 671 GB and one server has 141 GB"],
  [{ servers: 1 }, "Servers must be a whole number from 2 to 16"],
  [{ gbit: NaN }, "Network per GPU must be"],
  [{ model: OWN }, "Paste a config.json"],
  [{ model: OWN, config: "{" }, "not valid JSON"],
  [{ log: "x" }, "no column"],
  [{ decodeMs: 0.1 }, "faster than this hardware"],
  [{ workload: { ...SAMPLE.workload, prompt: 1e9 } }, "Prompt tokens must be"],
])("an impossible case is answered with a sentence", (part, says) => {
  expect(() => small(part)).toThrow(says);
});
