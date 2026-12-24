import { describe, expect, it } from "vitest";
import { advise, type Row } from "../web/src/advice.js";
import { changedLines } from "../web/src/diff.js";

const mode = (orders: number, broken = 0, waits = 0, errors = 0) => ({ orders, broken, waits, errors, errorCodes: [], complete: true });
const row = (name: string, needsMigration: boolean, steps: number, m: Partial<Row["result"]> & { broken?: number; waits?: number }): Row => ({
  name, needsMigration,
  result: { verdict: "holds", steps, ms: 1, modes: { alone: mode(1), together: mode(10, m.broken, m.waits), twice: mode(10), resent: mode(5) }, ...m },
});

describe("which version to approve", () => {
  const agent = row("agent", false, 4, { verdict: "broken", broken: 8 });
  const lock = row("lock", false, 5, { waits: 8 });
  const index = row("index", true, 3, { waits: 6 });

  it("takes the shortest safe version", () => {
    expect(advise([agent, lock, index], false)).toMatchObject({ pick: "index" });
  });
  it("changes its mind when the release may not touch the database", () => {
    const a = advise([agent, lock, index], true);
    expect(a.pick).toBe("lock");
    expect(a.reason).toMatch(/index.*database change/);
  });
  it("prefers less waiting between equal steps", () => {
    expect(advise([lock, row("retry", false, 5, { waits: 2 })], false).pick).toBe("retry");
  });
  it("approves nothing when nothing is safe", () => {
    expect(advise([agent, index], true)).toMatchObject({ pick: undefined });
    expect(advise([agent], false).reason).toMatch(/none/i);
  });
});

describe("what changed", () => {
  it("marks lines added and removed", () => {
    expect(changedLines("a\nb\nc", "a\nx\nc\nd")).toEqual([
      { mark: " ", text: "a" }, { mark: "-", text: "b" }, { mark: "+", text: "x" }, { mark: " ", text: "c" }, { mark: "+", text: "d" },
    ]);
  });
});
