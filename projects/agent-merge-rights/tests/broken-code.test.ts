import { beforeAll, describe, expect, it } from "vitest";
import { gate } from "../src/core/gate.ts";
import { buildPolicy, defaultPolicy, type Policy } from "../src/core/policy.ts";
import { partReports } from "../src/core/rights.ts";
import type { Files } from "../src/engine/types.ts";
import { run, sample } from "./helpers.ts";

const CODE = "src/webhooks/delivery.ts";
const TEST = "src/webhooks/delivery.test.ts";
const base = sample();
const only = Object.keys(base).filter((path) => path.startsWith("src/webhooks/") && !path.includes(".test."));

describe("a file with a syntax error", () => {
  let policy: Policy;
  beforeAll(async () => { policy = buildPolicy(defaultPolicy(), partReports(await run(base, only), defaultPolicy(), []), "test"); }, 60_000);
  const decide = (edits: Files) => gate({ before: base, after: { ...base, ...edits }, policy, author: "coding-agent", measure: run });

  it("is a failing test file, with the line", async () => {
    const measured = await run({ ...base, [TEST]: `${base[TEST]}\nit("is cut off", () => {\n` }, only);
    expect(measured.failing.map((one) => one.key)).toEqual([TEST]);
    expect(measured.failing[0]!.error).toMatch(/^SyntaxError: src\/webhooks\/delivery\.test\.ts, line \d+: '}' expected/);
    expect(measured.tests.some((test) => test.file === TEST)).toBe(false);
  });

  it("blocks a request that breaks the code", async () => {
    const decision = await decide({ [CODE]: `${base[CODE]}\nexport function cut(a: number { return a;\n` });
    expect(decision.outcome).toBe("blocked");
    expect(decision.reasons[0]).toContain(`${CODE} (SyntaxError`);
  });

  it("blocks a request that breaks a test", async () => {
    expect((await decide({ [TEST]: `${base[TEST]}\nit("is cut off", () => {\n` })).outcome).toBe("blocked");
  });

  it("blocks a broken new file that no test loads", async () => {
    const decision = await decide({ "src/webhooks/unused.ts": "export const broken = (;\n" });
    expect(decision.outcome).toBe("blocked");
    expect(decision.reasons[0]).toContain("src/webhooks/unused.ts");
  });
});

describe("a part of Vitest that the small engine does not have", () => {
  it("is named in the error", async () => {
    const measured = await run({ ...base, [TEST]: `import { it, vi } from "vitest";\nit("waits", () => { vi.useFakeTimers(); });\n` }, only);
    expect(measured.failing.find((one) => one.file === TEST)!.error).toContain("vi.useFakeTimers is not in the small engine");
  });
});
