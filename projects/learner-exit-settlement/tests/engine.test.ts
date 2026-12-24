import { afterAll, beforeAll, beforeEach, describe, expect, it } from "vitest";
import { pool, ready, tx } from "@/lib/db";
import { approve, LEASE_SECONDS, load, move, settleWithinLimit, spend, takeOver, work } from "@/lib/engine";
import { auditText } from "@/lib/audit";
import { addCase, createWorkspace, detail, list, readCase, setLimit } from "@/lib/workspace";

if (!process.env.DATABASE_URL) throw new Error("Set DATABASE_URL to an empty PostgreSQL database.");
const REASON = "Bought in good faith before the notice.";
let ws = "";
const wait = (s: number) => new Promise((r) => setTimeout(r, s * 1000));
const now = async (id: string) => (await detail(ws, id)).case;
const go = async (id: string, cover: "program" | "after_notice" | "after_leaving", cut = false) =>
  work(ws, id, await approve(ws, id, { version: (await now(id)).version, cover, note: REASON, who: "You" }), cut);
const allOk = async (id: string) => (await detail(ws, id)).checks.filter((c) => !c.ok);

beforeAll(ready);
beforeEach(async () => { ws = await createWorkspace(); });
afterAll(() => pool().end());

describe("cases that need no person", () => {
  it("settled three of five and left the others open", async () => {
    const { cases } = await list(ws);
    expect(cases.map((c) => [c.id, c.status])).toEqual([["L-2017", "settled"], ["L-2023", "settled"], ["L-2030", "settled"], ["L-2041", "open"], ["L-2052", "open"]]);
    // L-2017: earned 900, spent 380 + 260. L-2023: 3 of 5 months is 540, spent 405. L-2030: 61 of 137 days is 400.72, spent 419.12.
    expect(cases.slice(0, 3).map((c) => [c.plan.earned, c.plan.spent, c.plan.shortfall, c.plan.back])).toEqual([
      [90_000, 64_000, 0, 26_000], [54_000, 40_500, 0, 49_500], [40_072, 41_912, 1_840, 49_928]]);
    for (const id of ["L-2017", "L-2023", "L-2030"]) expect(await allOk(id)).toEqual([]);
  });
  it("a higher limit lets more through, but never past a possible bill to a family", async () => {
    await setLimit(ws, 100_000);
    expect(await settleWithinLimit(ws)).toBe(1);
    expect((await now("L-2041")).status).toBe("settled");
    expect((await now("L-2052")).status).toBe("open");
  });
});

describe("the vendor ships after the approval", () => {
  it("the record names the gap that was approved, not the one that came later", async () => {
    expect(auditText(await detail(ws, "L-2041"))).toContain("Nothing is approved yet.");
    await go("L-2041", "program");
    const paused = auditText(await detail(ws, "L-2041"));
    expect(paused).toContain("Last approval: The program covers it, for a gap of $397.18.");
    expect(paused).not.toContain("Program $461.18");
    await go("L-2041", "program");
    expect(auditText(await detail(ws, "L-2041"))).toContain("Approved: The program covers it. Program $461.18, family $0.00.");
  });
  it("stops, keeps what was done and asks again with the new gap", async () => {
    expect(await go("L-2041", "program")).toBe("paused");
    const d = await detail(ws, "L-2041");
    expect(d.case.approved_shortfall).toBe(39_718);
    expect(d.case.plan.shortfall).toBe(46_118);
    expect(d.steps.map((s) => s.key.split(":")[0])).toEqual(["close", "stop"]);
    expect(d.bank.filter((b) => b.payee !== "family")).toEqual([]);
    expect(await go("L-2041", "program")).toBe("settled");
    expect(await allOk("L-2041")).toEqual([]);
    expect((await detail(ws, "L-2041")).balances).toMatchObject({ wallet: 0, held: 0, spent: 77_650, program_cost: -46_118, district: -31_532 });
  });
});

describe("a worker that dies after the bank said yes", () => {
  it("leaves the payment unrecorded, and the next worker does not pay twice", async () => {
    await go("L-2041", "program");
    expect(await go("L-2041", "program", true)).toBe("cut");
    let d = await detail(ws, "L-2041");
    const paid = d.bank.at(-1)!;
    expect(d.case.status).toBe("running");
    expect(d.steps.some((s) => `L-2041:${s.key}` === paid.key)).toBe(false);
    await expect(takeOver(ws, "L-2041")).rejects.toThrow("may still be alive");
    await wait(LEASE_SECONDS + 0.2);
    expect(await work(ws, "L-2041", await takeOver(ws, "L-2041"))).toBe("settled");
    d = await detail(ws, "L-2041");
    const same = d.bank.filter((b) => b.key === paid.key);
    expect(same.map((b) => b.repeated)).toEqual([false, true]);
    expect(new Set(same.map((b) => b.payment)).size).toBe(1);
    expect(d.balances.spent).toBe(77_650);
    expect(await allOk("L-2041")).toEqual([]);
  });
  it("a worker that comes back from the dead cannot write", async () => {
    await go("L-2041", "program");
    const slow = await approve(ws, "L-2041", { version: (await now("L-2041")).version, cover: "program", note: REASON, who: "You" });
    await wait(LEASE_SECONDS + 0.2);
    const next = await takeOver(ws, "L-2041");
    expect(await work(ws, "L-2041", slow)).toBe("cut");
    expect(await work(ws, "L-2041", next)).toBe("settled");
    expect(await allOk("L-2041")).toEqual([]);
  });
});

describe("two people at once", () => {
  it("lets one approval through", async () => {
    const { version } = await now("L-2052");
    const a = () => approve(ws, "L-2052", { version, cover: "after_notice", note: REASON, who: "You" });
    const r = await Promise.allSettled([a(), a(), a()]);
    expect(r.filter((x) => x.status === "fulfilled")).toHaveLength(1);
  });
  it("refuses an approval of numbers that have changed since", async () => {
    const { version } = await now("L-2041");
    await spend(ws, "L-2041", 2_500);
    await expect(approve(ws, "L-2041", { version, cover: "program", note: REASON, who: "You" })).rejects.toThrow("Spent $25.00");
    expect((await now("L-2041")).plan.choices.find((c) => c.advised)).toMatchObject({ id: "after_notice", family: 2_500 });
  });
  it("cannot spend the last money twice", async () => {
    // Free in L-2041: 900 - 776.50 = 123.50
    const r = await Promise.allSettled([spend(ws, "L-2041", 10_000), spend(ws, "L-2041", 10_000)]);
    expect(r.filter((x) => x.status === "fulfilled")).toHaveLength(1);
  });
});

it("bills the family only for what it bought after the notice", async () => {
  // 62 of 137 days is 407.29. Spent 240 + 160 + 219 = 619. Gap 211.71, all of it covered by the tablet from 6 Nov.
  expect(await go("L-2052", "after_notice")).toBe("settled");
  const d = await detail(ws, "L-2052");
  expect(d.balances).toMatchObject({ wallet: 0, held: 0, family_owes: -21_171, district: -40_729 });
  expect(d.balances.program_cost ?? 0).toBe(0);
});

it("closes the wallet once a settlement has begun", async () => {
  await go("L-2041", "program");
  await expect(spend(ws, "L-2041", 100)).rejects.toThrow("closed");
});

it("wants a reason before the program pays more than the limit", async () => {
  await expect(approve(ws, "L-2041", { version: 1, cover: "program", note: "ok", who: "You" })).rejects.toThrow("Write a reason");
  await expect(approve(ws, "L-2041", { version: 1, cover: null, who: "You" })).rejects.toThrow("Choose who covers");
});

describe("the database refuses what the code must not do", () => {
  it("changing or deleting a booking", async () => {
    await expect(pool().query("UPDATE desk.entries SET amount = 1 WHERE ws = $1", [ws])).rejects.toThrow("append-only");
    await expect(pool().query("DELETE FROM desk.journals WHERE ws = $1", [ws])).rejects.toThrow();
  });
  it("a booking that does not add up", async () => {
    await expect(tx(async (c) => {
      const j = await c.query("INSERT INTO desk.journals (ws, case_id, key, memo) VALUES ($1, 'L-2041', 'bad', 'bad') RETURNING id", [ws]);
      await c.query("INSERT INTO desk.entries (journal_id, ws, case_id, account, amount) VALUES ($1, $2, 'L-2041', 'spent', 100)", [j.rows[0].id, ws]);
    })).rejects.toThrow("does not balance");
  });
  it("a wallet below zero, and the same booking twice", async () => {
    await expect(tx((c) => move(c, ws, "L-2041", "x", "x", "wallet", "spent", 99_999))).rejects.toThrow();
    await expect(tx((c) => move(c, ws, "L-2041", "release", "x", "district", "wallet", 1))).rejects.toThrow();
  });
});

it("keeps visitors apart", async () => {
  const other = await createWorkspace();
  await go("L-2052", "after_notice");
  expect((await detail(other, "L-2052")).case.status).toBe("open");
  await expect(tx((c) => load(c, other, "L-9001"))).rejects.toThrow("no case");
});

describe("the reader's own case", () => {
  const own = { rule: "by_day", term_start: "2026-09-01", term_end: "2026-12-31", released: "500", left_on: "2026-10-01", notice_on: "2026-10-02",
    activity: "2026-09-03, order, Books, 120.00, paid\n\n2026-09-20, claim, Lab fee, 15.5, approved" };
  it("is settled by the same rules", async () => {
    // 30 of 122 days of 500.00 is 122.95. Spent 135.50. Gap 12.55.
    const id = await addCase(ws, readCase(own));
    expect((await now(id)).plan).toMatchObject({ earned: 12_295, spent: 13_550, shortfall: 1_255 });
    expect(await settleWithinLimit(ws)).toBe(1);
    expect(await allOk(id)).toEqual([]);
  });
  it("waits for a person while a claim is in review, even without a gap", async () => {
    const id = await addCase(ws, readCase({ ...own, activity: "2026-09-20, claim, Lab fee, 15.5, review" }));
    await setLimit(ws, 999_999);
    await settleWithinLimit(ws);
    expect(await now(id)).toMatchObject({ status: "open", person: expect.stringContaining("still in review") });
  });
  it.each([
    [{ activity: "2026-09-03, order, Books, 120.00" }, "line 1 needs five parts"],
    [{ activity: "2026-09-03, order, Books, 120.00, paid\n2026-13-03, order, Books, 1, paid" }, "line 2"],
    [{ activity: "2026-09-03, gift, Books, 1, paid" }, "order, claim or renewal"],
    [{ activity: "2026-09-03, order, Books, 600, paid" }, "only $500.00 was released"],
    [{ activity: "2026-09-03, order, Books, -5, paid" }, "not an amount"],
    [{ notice_on: "2026-09-30" }, "before the day the learner left"],
    [{ rule: "count_day" }, "Count day is not a date"],
    [{ term_end: "2026-08-01" }, "end after it starts"],
  ])("refuses %j", (change, say) => expect(() => readCase({ ...own, ...change })).toThrow(say));
});
