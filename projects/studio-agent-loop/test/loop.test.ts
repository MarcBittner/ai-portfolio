import { readFileSync } from "node:fs";
import { describe, expect, test } from "vitest";
import { generated } from "../scripts/sources.mjs";
import { BAD_CHANGES, CLIENTS, TICKETS } from "../web/lib/data";
import { guardrails, runLoop } from "../web/lib/engine";
import { summary } from "../web/lib/money";
import { judgeAll, parseCase } from "../web/lib/trust";

const limits = { attempts: 3, costDollars: 2, lines: 40 };
const prices = { inputPerM: 3, outputPerM: 15, reviewHour: 120 };
const run = (id: string, over = {}) => runLoop(TICKETS.find((t) => t.id === id)!, { ...limits, ...over }, prices);
const end = (id: string, over = {}) => {
  const last = run(id, over).steps.at(-1)!;
  return last.kind === "stop" ? last.why : last.kind;
};

describe("loop", () => {
  test("a failed eval goes back to the agent, and the next attempt opens a pull request", () => {
    const r = run("refund");
    expect(r.outcome).toBe("pr");
    expect(r.attempts).toBe(2);
    const second = r.steps.filter((s) => s.kind === "change")[1];
    expect(second.kind === "change" && second.feedback).toContain("exactly 48 hours");
  });
  test("each ticket ends for its own reason", () => {
    expect([end("seat"), end("ship"), end("code"), end("member"), end("group")]).toEqual(["guardrail", "attempts", "guardrail", "pr", "cost"]);
  });
  test("the limits decide", () => {
    expect(end("refund", { attempts: 1 })).toBe("attempts");
    expect(end("group", { costDollars: 3 })).toBe("pr");
    expect(end("ship", { attempts: 5 })).toBe("recording");
    expect(run("refund", { costDollars: 0 }).inputTokens).toBe(0);
  });
});

describe("guardrails", () => {
  const failing = (path: string, before: string, after: string) => guardrails([{ path, before, after }], 0, limits).filter((c) => !c.ok).map((c) => c.id);
  test("size, at the limit and over it", () => {
    const text = (n: number) => "x\n".repeat(n);
    expect(failing("a.ts", "", text(40))).toEqual([]);
    expect(failing("a.ts", "", text(41))).toEqual(["size"]);
  });
  test("protected paths and weakened tests", () => {
    expect(failing("db/migrations/1.sql", "", "a")).toEqual(["paths"]);
    expect(failing(".env.local", "", "a")).toEqual(["paths"]);
    expect(failing("a.test.ts", `test("a", () => expect(1).toBe(1));`, `test("a", () => expect(1).toBeTruthy());`)).toEqual(["tests"]);
    expect(failing("a.test.ts", `test("a", f);`, `test.skip("a", f);`)).toEqual(["tests"]);
  });
});

describe("trust", () => {
  test("one known bad change slips through, and an added case catches it", () => {
    expect(judgeAll(limits).filter((r) => !r.caughtBy).map((r) => r.bad.id)).toEqual(["each"]);
    const p = parseCase("member", "[[105, 105], true]", "189");
    expect(p.ok).toBe(true);
    if (p.ok) expect(judgeAll(limits, { member: [p.value] }).filter((r) => r.caughtBy)).toHaveLength(BAD_CHANGES.length);
  });
  test("a wrong case is refused and names the field", () => {
    expect(parseCase("member", "105", "1")).toMatchObject({ ok: false, field: "inputs" });
    expect(parseCase("member", `["a", true]`, "1")).toMatchObject({ ok: false, field: "inputs" });
    expect(parseCase("member", "[[105, 105], true]", "190")).toMatchObject({ ok: false, field: "expected" });
  });
});

test("a missed estimate gives its reason, a kept one none", () => {
  expect(summary(CLIENTS[0], [], prices).why).toBeNull();
  expect(summary(CLIENTS[2], [], prices).why).toContain("Seat map redraw");
  expect(summary(CLIENTS[0], [{ what: "Big one", inputTokens: 0, outputTokens: 0, reviewHours: 20 }], prices).why).toContain("Big one");
});

test("the diff text on the page is the code that runs", () => {
  expect(readFileSync(new URL("../web/lib/sources.gen.ts", import.meta.url), "utf8")).toBe(generated);
});
