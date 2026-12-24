import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { CASES } from "../src/cases.js";
import { Engine } from "../src/engine/engine.js";
import type { Job } from "../src/engine/types.js";

let engine: Engine;
beforeAll(async () => { engine = await Engine.start(process.env.DATABASE_URL!, 6); });
afterAll(() => engine.stop());

const job = (caseId: string, versionId: string): Job => {
  const c = CASES.find((x) => x.id === caseId)!;
  const v = c.versions.find((x) => x.id === versionId)!;
  return { ...c, code: v.code, setup: `${c.setup}\n${v.migration ?? ""}` };
};

// Worked out from the code of each version: which of the three situations must break a rule.
const EXPECTED: [string, string, { together: boolean; twice: boolean; resent: boolean }, string][] = [
  ["seat", "agent", { together: true, twice: true, resent: true }, "broken"],
  ["seat", "lock", { together: false, twice: true, resent: true }, "broken"],
  ["seat", "lock-repeat", { together: false, twice: false, resent: false }, "holds"],
  ["seat", "unique", { together: false, twice: false, resent: false }, "holds"],
  ["refund", "agent", { together: true, twice: true, resent: true }, "broken"],
  ["refund", "serializable", { together: true, twice: true, resent: true }, "broken"],
  ["refund", "lock", { together: false, twice: false, resent: true }, "broken"],
  ["refund", "lock-key", { together: false, twice: false, resent: false }, "holds"],
  ["duty", "agent", { together: true, twice: true, resent: true }, "broken"],
  ["duty", "own-row", { together: true, twice: true, resent: true }, "broken"],
  ["duty", "lock-all", { together: false, twice: true, resent: true }, "broken"],
  ["duty", "lock-repeat", { together: false, twice: false, resent: false }, "holds"],
  ["duty", "serializable", { together: false, twice: false, resent: false }, "holds"],
];

describe.concurrent("the sample versions", () => {
  it.each(EXPECTED)("%s, %s", async (caseId, versionId, breaks, verdict) => {
    const r = await engine.check(job(caseId, versionId));
    expect(r.modes.alone).toMatchObject({ orders: 1, broken: 0, errors: 0 });
    expect({ together: r.modes.together.broken > 0, twice: r.modes.twice.broken > 0, resent: r.modes.resent.broken > 0 }).toEqual(breaks);
    expect(r.verdict).toBe(verdict);
  });

  // Both read before either commits: 48 of 50 for two members. A second tap always breaks one of the rules: 25 of 25.
  // The server that dies breaks a rule only when it dies after the commit: 1 of 4.
  it("counts 74 broken orders of 80 for the agent's booking handler", async () => {
    const m = Object.values((await engine.check(job("seat", "agent"))).modes);
    expect([m.reduce((n, x) => n + x.broken, 0), m.reduce((n, x) => n + x.orders, 0)]).toEqual([74, 80]);
  });

  it("covers every version", () => {
    expect(EXPECTED.map((e) => `${e[0]}/${e[1]}`)).toEqual(CASES.flatMap((c) => c.versions.map((v) => `${c.id}/${v.id}`)));
  });
});
