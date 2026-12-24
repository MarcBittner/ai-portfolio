import type { Pool } from "pg";
import { afterAll, beforeAll, describe, expect, test } from "vitest";
import { openPool, transaction } from "../src/server/db.ts";
import { gatherEvidence } from "../src/server/evidence.ts";
import { DEFAULT_SETTINGS, maskOf } from "../src/shared/fixes.ts";
import { explain } from "../src/shared/explain.ts";
import { advise } from "../src/shared/planner.ts";
import { causes } from "../src/shared/rules.ts";
import type { Dataset, FixId } from "../src/shared/types.ts";
import { ev, oneParty, party, testUrl } from "./helpers.ts";

let pool: Pool;
beforeAll(async () => { pool = openPool(await testUrl("t_replay")); });
afterAll(() => pool.end());

async function replay(data: Dataset) {
  const [w] = await transaction(pool, (c) => gatherEvidence(c, data));
  return (...fixes: FixId[]) => {
    const o = w!.outcomes[w!.byMask[maskOf(fixes)]!]!;
    return { headcount: o.headcount, wrong: o.differences.length, clean: o.headcount === w!.headcount && !o.differences.length };
  };
}

const two = party("yes", 2), three = party("yes", 3), no = party("no", 0);

describe("the queue replayed through the worker's SQL", () => {
  test("changes that arrive once and in order are right under every combination", async () => {
    const [w] = await transaction(pool, (c) => gatherEvidence(c, oneParty(three, 2, [ev("a", 1, null, two), ev("b", 2, two, three)])));
    expect(w!.outcomes).toEqual([{ headcount: 3, differences: [] }]);
  });

  test("an event delivered twice is counted twice: 2 + 1 + 1 = 4 instead of 3", async () => {
    const r = await replay(oneParty(three, 2, [ev("a", 1, null, two), ev("b", 2, two, three), ev("b", 2, two, three)]));
    expect(r()).toEqual({ headcount: 4, wrong: 0, clean: false });
    for (const fix of ["ledger", "count", "compare"] as const) expect(r(fix).clean).toBe(true);
    expect(r("marker").clean).toBe(false);
  });

  test("an older change that arrives last overwrites the newer one; the running total still adds up", async () => {
    const r = await replay(oneParty(no, 3, [ev("a", 1, null, two), ev("c", 3, three, no), ev("b", 2, two, three)]));
    expect(r()).toEqual({ headcount: 0, wrong: 1, clean: false });
    // Skipping b also skips its +1: 2 - 3 = -1.
    expect(r("compare")).toEqual({ headcount: -1, wrong: 0, clean: false });
    expect(r("compare", "ledger").clean).toBe(false);
    expect(r("compare", "count").clean).toBe(true);
  });

  test("comparing update times alone breaks a wedding that is right today", async () => {
    const four = party("yes", 4);
    const r = await replay(oneParty(four, 4, [
      ev("a", 1, null, two), ev("c", 3, three, no), ev("b", 2, two, three), ev("d", 4, no, four),
    ]));
    expect(r().clean).toBe(true);
    expect(r("compare")).toEqual({ headcount: 3, wrong: 0, clean: false });
    expect(r("compare", "count").clean).toBe(true);
  });

  test("a late change brings a deleted party back until the delete leaves a marker", async () => {
    const r = await replay(oneParty(null, 0, [ev("a", 1, null, two), ev("c", 3, three, null), ev("b", 2, two, three)]));
    expect(r().wrong).toBe(1);
    expect(r("compare", "count").wrong).toBe(1);
    expect(r("marker", "count").wrong).toBe(1);
    expect(r("compare", "marker", "count")).toEqual({ headcount: 0, wrong: 0, clean: true });
  });

  test("a direct write by an old app is only seen with the trigger", async () => {
    const r = await replay(oneParty(three, 5, [ev("a", 1, null, two)]));
    expect(r("compare", "marker", "ledger", "count")).toMatchObject({ headcount: 2, clean: false });
    expect(r("trigger").clean).toBe(true);
  });

  test("a direct delete is found because the document is gone", async () => {
    const r = await replay(oneParty(null, 0, [ev("a", 1, null, two)]));
    expect(r()).toMatchObject({ headcount: 2, wrong: 1 });
    expect(r("trigger").clean).toBe(true);
  });

  test("an export older than the queue stays wrong whatever is fixed", async () => {
    const [w] = await transaction(pool, (c) => gatherEvidence(c, oneParty(two, 1, [ev("a", 1, null, two), ev("b", 2, two, three)])));
    expect(w!.outcomes.every((o) => o.differences.length === 1)).toBe(true);
  });

  test("a repeated change is blamed for the headcount only when it changed the seats", async () => {
    const vegan = { ...two, meal: "Vegan" };
    const [w] = await transaction(pool, (c) => gatherEvidence(c, oneParty(three, 5,
      [ev("a", 1, null, two), ev("b", 2, two, vegan), ev("b", 2, two, vegan)])));
    expect(causes(w!, 0)).toHaveLength(1);
    expect(causes(w!, 0)[0]).toContain("straight in Firebase");
  });

  test("a wedding that waits for a fix and for an old phone names both", async () => {
    const data = oneParty(three, 2, [ev("a", 1, null, two), ev("b", 2, two, three), ev("b", 2, two, three)]);
    // Seen 28 days before Monday 3 May: outside the window of 30 from Thursday 6 May.
    data.weddings[0]!.phones = [{ owner: "x", app: "5.8", lastSeen: "2027-04-05" }];
    const board = { asOf: data.asOf, shipped: 0, weddings: await transaction(pool, (c) => gatherEvidence(c, data)) };
    const advice = advise(board, [{ name: "M", freeDays: 1, knows: ["Guest API"], busyOn: null }], DEFAULT_SETTINGS);
    expect(advice.plan.moves).toEqual({ w: 3 });
    expect(explain(board.weddings[0]!, board, advice, DEFAULT_SETTINGS).text)
      .toBe("After Count headcount from rows, once the old phone has been silent for more than 30 days.");
  });

  test("nothing of a replay stays behind", async () => {
    await transaction(pool, (c) => gatherEvidence(c, oneParty(two, 1, [ev("a", 1, null, two)])));
    const left = await transaction(pool, (c) => c.query("SELECT count(*)::int AS n FROM replay_event"));
    expect(left.rows[0].n).toBe(0);
  });
});
