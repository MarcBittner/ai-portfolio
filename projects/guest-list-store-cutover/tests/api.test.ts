import type { FastifyInstance } from "fastify";
import type { Pool } from "pg";
import { afterAll, beforeAll, beforeEach, describe, expect, test } from "vitest";
import { buildApp } from "../src/server/app.ts";
import { openPool } from "../src/server/db.ts";
import { compareSides, prepare } from "../src/server/store.ts";
import { EXAMPLE } from "../src/shared/example.ts";
import { explain } from "../src/shared/explain.ts";
import { DEFAULT_SETTINGS, DEFAULT_TEAM } from "../src/shared/fixes.ts";
import { advise } from "../src/shared/planner.ts";
import { blockers, causes, isClean } from "../src/shared/rules.ts";
import type { Evidence } from "../src/shared/types.ts";
import { at, party, testUrl } from "./helpers.ts";

let pool: Pool, app: FastifyInstance, url: string;
beforeAll(async () => {
  url = await testUrl("t_api");
  pool = openPool(url);
  await prepare(pool);
  app = await buildApp(pool);
});
afterAll(async () => { await app.close(); await pool.end(); });
beforeEach(async () => { await post("/api/reset"); });

const post = async (path: string, payload?: object) => {
  const r = await app.inject({ method: "POST", url: path, ...(payload ? { payload } : {}) });
  return { status: r.statusCode, body: r.json() };
};
const board = async (): Promise<Evidence> => (await app.inject("/api/board")).json().board;
const rules = { freezeDays: 14, phoneWindow: 30 };
const READY = ["ellery-santos", "vance-adeyemi", "rosales-quist", "whitaker-duarte", "guerrin-achterberg", "romero-tindall", "beaumont-castillo"];
const get = (b: Evidence, id: string) => b.weddings.find((w) => w.id === id)!;

describe("the sample week", () => {
  test("seven weddings are ready, eighteen of 24 move with the plan, 22 with one more Firebase day", async () => {
    const b = await board();
    const advice = advise(b, DEFAULT_TEAM, DEFAULT_SETTINGS);
    expect(advice.today.sort()).toEqual([...READY].sort());
    expect(advice.plan.score.weddings).toBe(18);
    expect(advice.fixes.map((f) => [f.fix.id, f.verdict])).toEqual(
      [["compare", "do"], ["marker", "do"], ["ledger", "stop"], ["count", "do"], ["trigger", "short"]]);
    const more = DEFAULT_TEAM.map((p) => (p.name === "Dario" ? { ...p, freeDays: 3 } : p));
    expect(advise(b, more, DEFAULT_SETTINGS).plan.score.weddings).toBe(22);
  });

  test("one fix repairs the list of Marchetti & Cole but moves the headcount from 79 to 77", async () => {
    const w = get(await board(), "marchetti-cole");
    expect([0, 1, 9].map((mask) => w.outcomes[w.byMask[mask]!]!).map((o) => [o.headcount, o.differences.length])).toEqual([[79, 1], [77, 0], [79, 0]]);
  });

  test("two errors that cancel out in the headcount are still found", async () => {
    const w = get(await board(), "halvorsen-iqbal");
    expect(w.outcomes[w.byMask[0]!]!.headcount).toBe(w.headcount);
    expect(isClean(w, 0)).toBe(false);
    expect(causes(w, 0)).toHaveLength(2);
  });
});

describe("moving", () => {
  test("only what may move is moved, and the rest is refused with its reason", async () => {
    const r = await post("/api/moves", { weddings: ["ellery-santos", "harlow-reyes", "novak-ferreira", "nobody"], ...rules });
    expect(r.status).toBe(200);
    expect(r.body.moved).toEqual(["ellery-santos"]);
    expect(r.body.refused.map((x: { id: string }) => x.id)).toEqual(["harlow-reyes", "novak-ferreira", "nobody"]);
    expect(get(r.body.board, "ellery-santos").store).toBe("postgres");
  });

  test("two managers press Move at the same moment: one moves, the other is told", async () => {
    const both = await Promise.all([1, 2].map(() => post("/api/moves", { weddings: READY, ...rules })));
    expect(both.map((r) => r.status).sort()).toEqual([200, 409]);
    expect(both.find((r) => r.status === 409)!.body.error).toContain("already moved");
  });
});

describe("shipping fixes", () => {
  test("comparing update times alone is refused, and its partner is named", async () => {
    const r = await post("/api/ship", { fixes: ["compare"] });
    expect(r.status).toBe(409);
    expect(r.body.shipWith).toEqual(["count"]);
    expect(r.body.broken).toContain("lindqvist-osei");
    expect((await board()).shipped).toBe(0);
  });

  test("shipped together, the repaired weddings may move", async () => {
    const r = await post("/api/ship", { fixes: ["compare", "count"] });
    expect(r.status).toBe(200);
    expect(blockers(get(r.body.board, "novak-ferreira"), r.body.board.asOf, r.body.board.shipped, DEFAULT_SETTINGS)).toEqual([]);
    expect((await post("/api/ship", { fixes: ["count"] })).status).toBe(409);
  });
});

describe("an old phone comes back after the move", () => {
  const conflicted = "guerrin-achterberg", simple = "vance-adeyemi";

  test("nothing to reconnect before a move", async () => {
    expect((await post("/api/reconnect")).status).toBe(409);
  });

  test("one side changed: carried over. Both changed: refused until somebody chooses", async () => {
    await post("/api/moves", { weddings: READY, ...rules });
    const r = await post("/api/reconnect");
    expect(r.body.weddings).toEqual([conflicted, simple]);
    expect(get(r.body.board, simple).split).toMatchObject([{ conflict: false }]);
    const [hard] = get(r.body.board, conflicted).split;
    expect(hard).toMatchObject({ conflict: true, website: { rsvp: "no", seats: 0 } });

    const easy = await post(`/api/weddings/${simple}/settle`, { action: "carry" });
    expect(get(easy.body.board, simple).split).toEqual([]);
    expect(get(easy.body.board, simple).headcount).toBe(get(r.body.board, simple).headcount + 1);

    const refused = await post(`/api/weddings/${conflicted}/settle`, { action: "carry" });
    expect(refused).toMatchObject({ status: 409, body: { conflicts: [hard!.party] } });
    const chosen = await post(`/api/weddings/${conflicted}/settle`, { action: "carry", choices: { [hard!.party]: "website" } });
    const w = get(chosen.body.board, conflicted);
    expect(w).toMatchObject({ store: "postgres", split: [] });
    // The website already said nobody comes, and its answer counts, so the headcount stays.
    expect(w.headcount).toBe(get(r.body.board, conflicted).headcount);
  });

  test("sent back, the settled answer is in both stores and the active phone blocks the next move", async () => {
    await post("/api/moves", { weddings: [conflicted], ...rules });
    const r = await post("/api/reconnect");
    const id = get(r.body.board, conflicted).split[0]!.party;
    const back = await post(`/api/weddings/${conflicted}/settle`, { action: "back", choices: { [id]: "website" } });
    const w = get(back.body.board, conflicted);
    expect(w.store).toBe("firebase");
    expect(isClean(w, 0)).toBe(true);
    expect(blockers(w, back.body.board.asOf, 0, DEFAULT_SETTINGS)).toEqual(["old-phone"]);
    expect((await post(`/api/weddings/${conflicted}/settle`, { action: "back" })).status).toBe(409);
  });

  test("with the trigger live the simple write carries itself over", async () => {
    await post("/api/moves", { weddings: READY, ...rules });
    expect((await post("/api/ship", { fixes: ["trigger"] })).status).toBe(200);
    const r = await post("/api/reconnect");
    expect(get(r.body.board, simple).split).toEqual([]);
    expect(get(r.body.board, conflicted).split).toHaveLength(1);
  });

  test("a delete on one side and a change on the other is a conflict", () => {
    const base = new Map([["p", party("yes", 2)]]);
    expect(compareSides(base, new Map(), new Map([["p", party("yes", 3)]]))[0]).toMatchObject({ conflict: true, phone: null });
    expect(compareSides(base, new Map(), base)[0]).toMatchObject({ conflict: false });
  });
});

describe("an export of the reader's own", () => {
  const doc = (seats: number) => ({ name: "Eze", rsvp: "yes", seats, meal: "" });
  const own = () => ({
    asOf: "2027-05-03",
    weddings: [{ id: "w", couple: "A & B", date: "2027-08-01", parties: [{ id: "p", updateTime: at(2), ...doc(3) }] }],
    events: [
      { id: "a", wedding: "w", party: "p", op: "set", updateTime: at(1), before: null, after: doc(2) },
      { id: "b", wedding: "w", party: "p", op: "set", updateTime: at(2), before: doc(2), after: doc(3) },
      { id: "b", wedding: "w", party: "p", op: "set", updateTime: at(2), before: doc(2), after: doc(3) },
    ],
  });

  test("is judged by the same rules and leaves the board alone", async () => {
    const before = await board();
    const r = await post("/api/check", own());
    expect(r.body.board.weddings[0].outcomes[0].headcount).toBe(4);
    expect(await board()).toEqual(before);
  });

  test("microseconds decide the order", async () => {
    const data = own();
    data.events = [data.events[1]!, data.events[0]!];
    data.events[0]!.updateTime = "2027-05-01T10:00:00.123457Z";
    data.weddings[0]!.parties[0]!.updateTime = "2027-05-01T10:00:00.123457Z";
    data.events[1]!.updateTime = "2027-05-01T10:00:00.123456Z";
    const [w] = (await post("/api/check", data)).body.board.weddings;
    expect(isClean(w, 0)).toBe(false);
    expect(isClean(w, 9)).toBe(true);
  });

  test.each([
    ["seats as text", (d: any) => { d.weddings[0].parties[0].seats = "3"; }, "weddings[0].parties[0].seats"],
    ["an unknown wedding", (d: any) => { d.events[1].wedding = "x"; }, "events[1]"],
    ["a party listed twice", (d: any) => { d.weddings[0].parties.push(d.weddings[0].parties[0]); }, "twice"],
    ["a date that does not exist", (d: any) => { d.weddings[0].date = "2027-02-30"; }, "not a real date"],
    ["a set without a document", (d: any) => { d.events[0].after = null; }, "events[0]"],
    ["a NUL character", (d: any) => { d.weddings[0].parties[0].name = "a\0"; }, "NUL"],
    ["no weddings", (d: any) => { d.weddings = []; }, "weddings"],
  ])("%s is refused with the place", async (_name, spoil, message) => {
    const data = own();
    spoil(data);
    const r = await post("/api/check", data);
    expect(r.status).toBe(422);
    expect(r.body.error).toContain(message);
  });

  test("many at once: some are told to wait, the board still answers", async () => {
    const all = await Promise.all(Array.from({ length: 8 }, () => post("/api/check", own())));
    expect(new Set(all.map((r) => r.status))).toEqual(new Set([200, 429]));
    expect((await post("/api/check", own())).status).toBe(200);
  });
});

test("the database gone: health says so and a move answers in words", async () => {
  const lost = openPool(url);
  const other = await buildApp(lost);
  await lost.end();
  expect((await other.inject("/health")).statusCode).toBe(503);
  const r = await other.inject({ method: "POST", url: "/api/moves", payload: { weddings: ["ellery-santos"], ...rules } });
  expect(r.statusCode).toBe(500);
  expect(r.json().error).toContain("Nothing was changed");
});

test("a database connection that dies during a request does not take the server with it", async () => {
  const other = openPool(url);
  const small = await buildApp(other);
  const kill = `SELECT pg_terminate_backend(pid) FROM pg_stat_activity
    WHERE pid <> pg_backend_pid() AND query LIKE '%pg_temp.replay%' AND state <> 'idle'`;
  const answer = small.inject({ method: "POST", url: "/api/check", payload: EXAMPLE });
  let killed = 0;
  for (let i = 0; i < 500 && !killed; i++) killed = (await pool.query(kill)).rowCount ?? 0;
  expect(killed).toBeGreaterThan(0);
  expect((await answer).statusCode).toBe(500);
  expect((await small.inject({ method: "POST", url: "/api/check", payload: EXAMPLE })).statusCode).toBe(200);
  await small.close();
  await other.end();
});

test("a wrong address leads back to the board, a wrong API path answers in words", async () => {
  expect(await app.inject("/nope")).toMatchObject({ statusCode: 302, headers: { location: "/" } });
  const r = await app.inject("/api/nope");
  expect(r.statusCode).toBe(404);
  expect(r.json().error).toBe("There is no such address.");
});

test("the example the screen offers is accepted, and shows one wedding wrong in the headcount and one in the list", async () => {
  const r = await post("/api/check", EXAMPLE);
  expect(r.status).toBe(200);
  expect(r.body.board.weddings.map((w: Evidence["weddings"][number]) => [w.id, isClean(w, 0), isClean(w, 9)]))
    .toEqual([["w2", false, true], ["w1", false, true]]);
});

test("every wedding gets a reason that fits its place in the plan", async () => {
  const b = await board();
  const advice = advise(b, DEFAULT_TEAM, DEFAULT_SETTINGS);
  const text = (id: string) => explain(get(b, id), b, advice, DEFAULT_SETTINGS).text;
  expect(text("ellery-santos")).toBe("Both lists match. Move it today.");
  expect(text("bakshi-thorne")).toBe("After Compare update times + Count headcount from rows.");
  expect(text("harlow-reyes")).toBe("Once the wedding is over.");
  expect(text("marchetti-cole")).toBe("Hold until the wedding is over. Then it needs Compare update times + Count headcount from rows.");
  expect(text("mbeki-rowntree")).toBe("Needs Catch direct Firebase writes. Not in this week's plan.");
  const later = DEFAULT_TEAM.map((p) => (p.name === "Dario" ? { ...p, freeDays: 3 } : p));
  const fuller = advise(b, later, DEFAULT_SETTINGS);
  // Three days of work are live on Thursday 6 May. The wedding on 20 May has 14 days left that morning.
  expect(fuller.plan.moves["castell-moreau"]).toBe(3);
});
