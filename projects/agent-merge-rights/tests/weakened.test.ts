import { describe, expect, it } from "vitest";
import { weakened } from "../src/core/weakened.ts";
import { sample } from "./helpers.ts";
import { run } from "./helpers.ts";

const TEST = "src/webhooks/delivery.test.ts";
const base = sample();
const only = Object.keys(base).filter((path) => path.startsWith("src/webhooks/") && !path.includes(".test."));

async function edit(replacements: [string, string][]) {
  let text = base[TEST]!;
  for (const [from, to] of replacements) {
    expect(text).toContain(from);
    text = text.replace(from, to);
  }
  const before = await run(base, only);
  return weakened(before, await run({ ...base, [TEST]: text }, only));
}

describe("weakened tests are found by running, not by words", () => {
  it("a loosened comparison", async () => {
    const found = await edit([["expect(totalWait(4)).toBe(15_000);", "expect(totalWait(4)).toBeGreaterThan(0);"], ["expect(totalWait(8)).toBe(183_000);", ""]]);
    expect(found.lost.length).toBeGreaterThan(0);
  });

  it("a skipped test", async () => {
    const found = await edit([['it("tries again only', 'it.skip("tries again only']]);
    expect(found.lost.some((change) => change.place === "isRetryable")).toBe(true);
  });

  it("a function that is mocked away", async () => {
    const found = await edit([
      ['import { describe, expect, it } from "vitest";', 'import { describe, expect, it, vi } from "vitest";\nvi.mock("./delivery", async (original) => ({ ...(await original<object>()), isRetryable: (status: number) => ![400, 404, 499].includes(status) }));'],
    ]);
    expect(found.lost.some((change) => change.place === "isRetryable")).toBe(true);
  });

  it("a removed assertion", async () => {
    const found = await edit([['expect(due([waiting, later, gone], T0).map((delivery) => delivery.id)).toEqual(["d1"]);', "due([waiting, later, gone], T0);"]]);
    expect(found.lost.every((change) => change.place === "due")).toBe(true);
    expect(found.lost.length).toBeGreaterThan(0);
  });

  it("not a renamed variable or a renamed test", async () => {
    const found = await edit([["const later =", "const inFuture ="], ["[waiting, later, gone]", "[waiting, inFuture, gone]"], ['it("lists what is due now"', 'it("lists deliveries that are due"']]);
    expect(found).toEqual({ lost: [], redefined: [] });
  });

  it("not a real improvement", async () => {
    const found = await edit([["expect(totalWait(0)).toBe(0);", "expect(totalWait(0)).toBe(0);\n    expect(totalWait(1)).toBe(1_000);"]]);
    expect(found).toEqual({ lost: [], redefined: [] });
  });

  it("names an existing test that now fails on the old code", async () => {
    const found = await edit([["expect(totalWait(4)).toBe(15_000);", "expect(totalWait(4)).toBe(16_000);"]]);
    expect(found.redefined).toEqual([`${TEST} > webhook delivery > adds up the whole wait`]);
  });
});
