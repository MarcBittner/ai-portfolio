import type { FastifyInstance } from "fastify";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { buildApp } from "../app.js";
import type { RunOptions, Saved } from "../store.js";

const databaseUrl = process.env.DATABASE_URL;
if (!databaseUrl) throw new Error("These tests need a real PostgreSQL in DATABASE_URL");

const DRAFT = { direction: false, join_pending: false, own_transfers: false };
const ALL = { direction: true, join_pending: true, own_transfers: true };
let app: FastifyInstance;
let base: { suppliers: string; definitions: string };

const get = async (url: string) => { const r = await app.inject({ url }); return { status: r.statusCode, body: r.json() }; };
const post = async (url: string, payload: object = {}) => { const r = await app.inject({ method: "POST", url, payload }); return { status: r.statusCode, body: r.json() }; };
const compare = async (payload: object) => {
  const { status, body } = await post("/api/runs", payload);
  expect(status).toBe(201);
  return body.id as string;
};
const finished = async (id: string) => { await app.runner.whenDone(id); return (await get(`/api/runs/${id}`)).body; };
const hashes = async (id: string) => new Map((await app.db.results(id)).map((r) => [r.person, r.result_hash]));
const until = async (ready: () => Promise<boolean>) => { while (!(await ready())) await new Promise((r) => setTimeout(r, 10)); };

beforeAll(async () => {
  app = await buildApp({ databaseUrl, pauseMs: 0 });
  base = (await get("/api/about")).body.base;
  await finished(base.definitions);
  await finished(base.suppliers);
});
afterAll(async () => { await app.close(); });

describe("the sample comparison", () => {
  it("is ready at the start and counts what the page says", async () => {
    const run = await finished(base.suppliers);
    expect(run).toMatchObject({ state: "done", total: 206, done: 206, summary: { people: 206 } });
    const s = run.summary;
    expect(s.same + s.numbers + s.answer + s.reason).toBe(206);
    const people = (await get(`/api/runs/${base.suppliers}/people`)).body as { changed: string; causes: string[]; answer_causes: string[] }[];
    expect(people.filter((p) => p.changed === "answer")).toHaveLength(s.answer);
    expect(people.filter((p) => p.changed === "reason")).toHaveLength(s.reason);
    expect(s.reason).toBeGreaterThan(0);
    for (const c of s.causes) {
      expect(people.filter((p) => p.causes.includes(c.id))).toHaveLength(c.moved);
      expect(people.filter((p) => p.answer_causes.includes(c.id))).toHaveLength(c.answers);
    }
    expect(s.verdict).toBe(`Not yet. ${s.answer} of 206 people would get a different answer and ${s.reason} more would be refused for a different reason. ` +
      `${s.fixed_by_rules} of these ${s.answer + s.reason} come from three rules missing in the new importer, which you can switch on here.`);
  });

  it("keeps its promise: the people it says the rules fix are fixed when the rules are on", async () => {
    const id = await compare({ from: base.suppliers, rules: ALL });
    const after = await finished(id);
    const [was, is] = [await app.db.results(base.suppliers), new Map((await app.db.results(id)).map((r) => [r.person, r]))];
    const changed = (r: Saved) => ["answer", "reason"].includes(r.result.changed);
    for (const r of was.filter(changed)) expect([r.person, changed(is.get(r.person)!)]).toEqual([r.person, !r.fixed_by_rules]);
    const newly = was.filter((r) => !changed(r) && changed(is.get(r.person)!));
    expect(after.summary.hidden_before).toBe(newly.length);
    expect(after.summary.verdict).toMatch(/^Not for everyone\./);
    for (const p of ["P-014", "P-031", "P-077"]) expect(changed(is.get(p)!)).toBe(false);

    const decision = (await post(`/api/runs/${id}/decision`, { choice: "matching" })).body;
    expect(decision.counts.switch + decision.counts.stay).toBe(206);
    expect(decision.counts.stay).toBe(after.summary.answer + after.summary.reason);
    const [go, stay] = [decision.switch, decision.stay_with_current_supplier].map((l: { person: string }[]) => l.map((p) => p.person));
    expect(new Set([...go!, ...stay!]).size).toBe(206);
    expect(go).toContain("P-014");
    expect(stay).toContain("P-090");
    expect(decision.stay_with_current_supplier.find((p: { person: string }) => p.person === "P-090").reason).toMatch(/3900\.00 to no number \(180 of 330 days needed\)/);
    expect(decision.definition.hash).toMatch(/^[0-9a-f]{64}$/);
    expect((await post(`/api/runs/${id}/decision`, { choice: "everyone" })).status).toBe(409);
    expect((await post(`/api/runs/${id}/decision`, { choice: "nobody" })).body.counts).toEqual({ switch: 0, stay: 206 });
  });

  it("opens a person with the records and their raw form", async () => {
    const { body } = await get(`/api/runs/${base.suppliers}/people/P-014`);
    expect(body.detail.explain.average_income.shares).toEqual([{ cause: "own_transfer", share: "600.00" }]);
    const row = body.detail.rows.find((r: { moves: Record<string, string[]> }) => "average_income" in r.moves);
    const raw = (await get(`/api/runs/${base.suppliers}/people/P-014/raw/right/${row.right.ref}`)).body.record;
    expect(raw.depositTransaction).toMatchObject({ description: "TRANSFER FROM SAVINGS", amount: 600 });
    expect((await get(`/api/runs/${base.suppliers}/people/P-999`)).status).toBe(404);
  });

  it("compares two versions of the definitions, and an edited one", async () => {
    const people = (await get(`/api/runs/${base.definitions}/people`)).body as { person: string; income: { value: string }[] }[];
    expect(people.find((p) => p.person === "P-052")!.income.map((v) => v.value)).toEqual(["3706.67", "3206.67"]);
    const same = { base: "v2", edit: { kind: "full_calendar_months", months: 12, min_history_days: 330 } };
    const done = await finished(await compare({ kind: "definitions", from: base.definitions, right: same }));
    // Only the twelve month window was edited, so whatever still moves comes from the three month one.
    expect(done.summary.answer).toBe(0);
    expect((await post("/api/runs", { kind: "definitions", right: { base: "v2", edit: { kind: "moon", months: 1, min_history_days: 1 } } })).status).toBe(422);
    expect((await post("/api/runs", { kind: "definitions", right: { base: "../v2", edit: null } })).status).toBe(422);
  });
});

describe("answers in words", () => {
  it("writes no number as no number, in the list a team loads", async () => {
    const { stay_with_current_supplier: stay } = (await post(`/api/runs/${base.suppliers}/decision`, { choice: "matching" })).body;
    expect(stay.find((p: { person: string }) => p.person === "P-090").reason)
      .toBe("answer would go from yes to no answer, average income 3900.00 to no number (180 of 330 days needed). The new file does not go back far enough");
  });
  it("refuses a definition that does not exist, whatever its name", async () => {
    for (const name of ["v9", "constructor", "__proto__", "tostring"]) {
      const { status, body } = await post("/api/runs", { right: { base: name, edit: null } });
      expect([status, body.error]).toEqual([422, `There is no definition called ${name}`]);
    }
  });
});

describe("a run that loses its calculator", () => {
  it("ends with 206 results, none twice, and the same hashes as an undisturbed run", async () => {
    const id = await compare({ rules: DRAFT });
    let lastPid = 0;
    for (const at of [20, 90]) {
      await until(async () => { const r = (await get(`/api/runs/${id}`)).body; return r.done >= at && r.process !== lastPid; });
      const { status, body } = await post(`/api/runs/${id}/stop-calculator`);
      expect(status).toBe(200);
      lastPid = body.killed;
      await until(async () => { try { process.kill(body.killed, 0); return false; } catch { return true; } });
    }
    const run = await finished(id);
    expect(run).toMatchObject({ state: "done", done: 206 });
    expect(run.events.map((e: { what: string }) => e.what)).toEqual(["started", "stopped", "took over", "stopped", "took over", "finished"]);
    expect(run.measured.stops).toBe(2);
    expect(run.measured.lost_to_stops_ms).toBeGreaterThan(0);
    const { rows } = await app.db.pool.query("select count(*)::int n, count(distinct person)::int people, count(distinct calculated_by)::int by from results where run_id = $1", [id]);
    expect(rows[0]).toEqual({ n: 206, people: 206, by: 3 });
    expect(await hashes(id)).toEqual(await hashes(base.suppliers));
  });

  it("does not take a second result for the same person, and leaves leased people alone", async () => {
    const [first] = await app.db.results(base.suppliers);
    expect(await app.db.save(base.suppliers, first!)).toBe(false);
    const id = crypto.randomUUID();
    await app.db.createRun(id, (await app.db.run(base.suppliers))!.options as RunOptions, false);
    const [a, b] = await Promise.all([app.db.claim(id, "a", 100, 60_000), app.db.claim(id, "b", 200, 100)]);
    expect(new Set([...a, ...b]).size).toBe(206);
    expect(a.length + b.length).toBe(206);
    expect(await app.db.claim(id, "c", 300, 1000)).toEqual([]);
    await new Promise((r) => setTimeout(r, 150));
    expect(await app.db.claim(id, "c", 300, 1000)).toEqual(b);
    await app.db.deleteRun(id);
  });

  it("stops only a run of one's own, and only while it works", async () => {
    expect((await post(`/api/runs/${base.suppliers}/stop-calculator`)).status).toBe(409);
    const [mine, other] = [await compare({ rules: ALL }), await compare({ rules: ALL })];
    await until(async () => (await get(`/api/runs/${mine}`)).body.done > 5);
    await post(`/api/runs/${mine}/stop-calculator`);
    expect((await finished(other)).measured.stops).toBe(0);
    expect((await finished(mine)).measured.stops).toBe(1);
    expect((await post(`/api/runs/${mine}/stop-calculator`)).status).toBe(409);
  });

  it("runs three at a time and shows the others their place", async () => {
    const ids = [];
    for (let i = 0; i < 5; i++) ids.push(await compare({ rules: ALL }));
    const seen = await Promise.all(ids.map(async (id) => (await get(`/api/runs/${id}`)).body));
    expect(seen.map((r) => [r.state, r.place])).toEqual([["running", 0], ["running", 0], ["running", 0], ["waiting", 1], ["waiting", 2]]);
    for (const id of ids) expect((await finished(id)).done).toBe(206);
  });
});

describe("rebuilding a stored result", () => {
  it("gives the same hashes from the stored raw record", async () => {
    for (const person of ["P-014", "P-090", "P-151"]) {
      const { body } = await post(`/api/runs/${base.suppliers}/people/${person}/rebuild`);
      expect(body.same).toBe(true);
      expect(body.rebuilt).toEqual(body.stored);
    }
  });
  it("gives another hash when the definition or the raw record is not the same", async () => {
    const id = await compare({ rules: ALL });
    await finished(id);
    const at = `/api/runs/${id}/people/P-052/rebuild`;
    const options = (await app.db.run(id))!.options;
    await app.db.pool.query("update runs set options = $2 where id = $1", [id, JSON.stringify({ ...options, left: { base: "v1", edit: null }, right: { base: "v1", edit: null } })]);
    const other = (await post(at)).body;
    expect(other.same).toBe(false);
    expect(other.rebuilt.definition).not.toBe(other.stored.definition);
    expect(other.rebuilt.result).not.toBe(other.stored.result);
    await app.db.pool.query("update runs set options = $2 where id = $1", [id, JSON.stringify(options)]);
    expect((await post(at)).body.same).toBe(true);
    await app.db.pool.query("update raw_payloads set body = replace(body, 'YEAR END BONUS', 'YEAR END BONUs') where person = 'P-052' and side = 'current'");
    expect((await post(at)).body.same).toBe(false);
    await app.db.pool.query("update raw_payloads set body = replace(body, 'YEAR END BONUs', 'YEAR END BONUS') where person = 'P-052' and side = 'current'");
    expect((await post(at)).body.same).toBe(true);
  });
});

describe("a visitor's own files", () => {
  it("compares them, and writes nothing to the database", async () => {
    const [current, next] = [await get("/api/example/current.json"), await get("/api/example/new.json")].map((r) => JSON.stringify(r.body).replaceAll("P-014", "MARKER-77"));
    const { status, body } = await post("/api/own", { current, next, rules: DRAFT });
    expect(status).toBe(201);
    const run = await finished(body.id);
    expect(run).toMatchObject({ state: "done", own_files: true, total: 6, summary: { answer: 4 } });
    expect((await get(`/api/runs/${body.id}/people/MARKER-77`)).body.detail.explain.average_income.shares[0].share).toBe("600.00");
    expect((await post(`/api/runs/${body.id}/people/MARKER-77/rebuild`)).body.same).toBe(true);
    const again = await finished(await compare({ from: body.id, rules: ALL }));
    expect(again).toMatchObject({ own_files: true, summary: { answer: 1 } });
    const { rows } = await app.db.pool.query("select (select count(*) from raw_payloads where body like '%MARKER-77%') + (select count(*) from runs where id = any($1)) + (select count(*) from results where person = 'MARKER-77') as n", [[body.id, again.id]]);
    expect(Number(rows[0].n)).toBe(0);
    await post("/api/reset", { runs: [body.id, again.id] });
    expect((await get(`/api/runs/${body.id}`)).status).toBe(404);
  });
  it("refuses large and unknown files with a reason", async () => {
    expect((await post("/api/own", { current: "x".repeat(3 * 1024 * 1024), next: "y".repeat(3 * 1024 * 1024) })).status).toBe(413);
    const odd = await post("/api/own", { current: '{"transactions":[{"a":1}]}', next: "{}" });
    expect([odd.status, odd.body.error]).toEqual([422, "The file is neither of the two supplier formats nor a CSV with the documented columns"]);
    expect((await post("/api/own", { current: "a" })).status).toBe(422);
  });
});

describe("visitors", () => {
  it("removes runs after an hour and on reset, never the sample", async () => {
    const [old, mine] = [await compare({ rules: ALL }), await compare({ rules: ALL })];
    await Promise.all([finished(old), finished(mine)]);
    await app.db.pool.query("update runs set created_at = now() - interval '61 minutes' where id = any($1)", [[old, base.suppliers]]);
    expect(await app.db.sweep(3_600_000, 1000)).toEqual([old]);
    expect((await get(`/api/runs/${old}`)).status).toBe(404);
    await post("/api/reset", { runs: [mine, base.suppliers] });
    expect((await get(`/api/runs/${mine}`)).status).toBe(404);
    expect((await get(`/api/runs/${base.suppliers}`)).status).toBe(200);
    expect((await get("/api/runs/not-a-run")).status).toBe(404);
  });
  it("answers the health check", async () => { expect(await get("/health")).toEqual({ status: 200, body: { status: "ok" } }); });
});

