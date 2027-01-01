import type { AddressInfo } from "node:net";
import { createServer, type Server } from "node:http";
import pg from "pg";
import { afterAll, beforeAll, beforeEach, describe, expect, it } from "vitest";
import { cases, migrate, START, type StoredCase } from "../src/db.ts";
import { firstFault } from "../src/diagnose.ts";
import { mend, replay, run } from "../src/replay.ts";
import { makeServer } from "../src/server.ts";

const pool = new pg.Pool({ connectionString: process.env.DATABASE_URL, max: 8 });
let server: Server;
let base = "";
let all: StoredCase[] = [];
const named = (title: string) => all.find((c) => c.title === title)!;
const CHANGED = { ...START, update: "changed" as const };

beforeAll(async () => {
  await migrate(pool);
  all = await cases(pool, "");
  server = makeServer(pool).listen(0);
  base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
});
afterAll(async () => {
  server.close();
  await pool.end();
});

const api = async (ws: string, method: string, path: string, body?: unknown) => {
  const r = await fetch(base + path, { method, headers: { "x-workspace": ws }, body: body === undefined ? undefined : typeof body === "string" ? body : JSON.stringify(body) });
  return { status: r.status, body: await r.json() };
};
const visit = async (kept: object = {}) => (await api("", "POST", "/api/workspace", kept)).body;

describe("recall in PostgreSQL", () => {
  it("scores notes as worked out by hand", async () => {
    const c = named("Coach sent her to a partner who had left");
    const rows = (await run(pool, [c], START)).get(c.id)!.rows;
    const score = (piece: string) => rows.find((r) => r.text.includes(piece))!.score;
    // The message leaves four words: investor, call, thursday, join. Its subject is money.
    expect(score("Tom joins me")).toBe(0.75); // three of four words, filed under partner
    expect(score("investor calls alone")).toBe(1); // two of four words, plus 0.5 for the subject
    expect(score("close our funding round")).toBe(0.6); // no word, 0.5 for the subject, 0.1 for a goal
  });
  it("halves a score after the fading time", async () => {
    const c = { ...named("Coach sent her to a partner who had left"), asked: "2026-05-08" }; // 60 days after 9 March
    const rows = (await run(pool, [c], { ...START, fadeDays: 60 })).get(c.id)!.rows;
    expect(rows.find((r) => r.text.includes("investor calls alone"))!.score).toBe(0.5);
  });
  it("never reads what was said on or after the day of the message", async () => {
    const c = { ...named("Coach sent her to a partner who had left"), asked: "2026-03-09", labels: [] };
    const rows = (await run(pool, [c], CHANGED)).get(c.id)!.rows;
    expect(rows.every((r) => r.saidOn < "2026-03-09")).toBe(true);
    expect(rows.find((r) => r.text.includes("Tom joins me"))!.fate).toBe("in"); // he had not left yet
  });
  it("never reads another member", async () => {
    for (const [id, ran] of await run(pool, all, START)) {
      const c = all.find((x) => x.id === id)!;
      expect(ran.rows.length).toBeGreaterThan(0);
      expect(ran.rows.every((r) => r.lineId.startsWith(`${c.memberKey}-`))).toBe(true);
    }
  });
  it("closes the old fact on a change, and leaves goals and health notes open", async () => {
    const sober = named("Asked about drinks at a client event");
    const line = async (c: StoredCase, piece: string, p: typeof START) => (await run(pool, [c], p)).get(c.id)!.rows.find((r) => r.text.includes(piece))!;
    expect((await line(named("Coach sent her to a partner who had left"), "Tom joins", CHANGED)).fate).toBe("closed");
    expect((await line(named("Number he set for the launch"), "200 paying", CHANGED)).fate).toBe("in");
    expect((await line(sober, "sober since 2021", CHANGED)).fate).toBe("in");
    expect((await line(sober, "sober since 2021", { ...START, update: "newest" })).fate).toBe("closed");
  });
  it("keeps a limit until the member raises the subject", async () => {
    const limits = { ...START, write: "limits" as const };
    const asked = named("Coach raised her father after she asked it not to");
    const raised = named("She raised her father herself");
    const dad = async (c: StoredCase) => (await run(pool, [c], limits)).get(c.id)!.rows.find((r) => r.text.includes("calls me every Sunday"))!.fate;
    expect(await dad(asked)).toBe("limited");
    expect(await dad(raised)).toBe("in");
  });
});

describe("replay on the sample", () => {
  it("fading looks like the fix and is held", async () => {
    const r = await replay(pool, all, START, { ...START, fadeDays: 60 }, 25);
    expect(r.cases.find((c) => c.title.includes("partner who had left"))).toMatchObject({ was: false, now: true });
    expect(r.cases.find((c) => c.title.includes("drinks at a client"))).toMatchObject({ was: true, now: false, serious: true, step: "find" });
    expect(r.decision.verdict).toBe("hold");
    expect(r.decision.reasons.map((x) => x.rule)).toEqual(["serious", "group", "gain"]);
  });
  it("closing on a change may be released, and names the member it costs", async () => {
    const r = await replay(pool, all, START, CHANGED, 25);
    expect(r.decision).toMatchObject({ verdict: "release", worse: ["Milo"] });
    expect(r.decision.better).toHaveLength(8);
    expect(r.decision.chance).toBeCloseTo(10 / 512, 10); // C(9,8) + C(9,9) over 2^9
  });
  it("mends a miss with one setting, and says so when no setting can", async () => {
    expect(await mend(pool, named("Coach sent her to a partner who had left"), START)).toEqual({ policy: CHANGED, solved: true, left: [] });
    const stuck = await mend(pool, named("Coach sent a contract to somebody gone"), START);
    expect(stuck.solved).toBe(false);
    expect(stuck.policy).toEqual(START);
    expect(stuck.left[0]!.why).toMatch(/No rule saw/);
  });
  it("names the earliest broken step and mends that one first", async () => {
    // The old newsletter day was left open (update) and took the room of the new one (fit). Closing it is enough.
    const c = named("Coach planned for the old newsletter day");
    expect(firstFault((await run(pool, [c], START)).get(c.id)!.findings)?.step).toBe("update");
    expect((await replay(pool, all, START, START, 25)).cases.find((x) => x.id === c.id)!.step).toBe("update");
    expect(await mend(pool, c, START)).toEqual({ policy: CHANGED, solved: true, left: [] });
  });
});

describe("server", () => {
  let s: Awaited<ReturnType<typeof visit>>;
  beforeEach(async () => {
    s = await visit();
  });
  const release = (ws: string, policy: object, more: object = {}) => api(ws, "POST", "/api/release", { policy, maxGrowth: 25, live: 1, suite: 1, ...more });

  it("releases, answers with the new settings, and rolls back", async () => {
    const id = named("Coach sent her to a partner who had left").id;
    expect((await api(s.ws, "POST", "/api/trace", { caseId: id })).body.ok).toBe(false);
    expect((await release(s.ws, CHANGED)).body.live).toBe(2);
    const after = (await api(s.ws, "POST", "/api/trace", { caseId: id })).body;
    expect(after.ok).toBe(true);
    expect(after.reply).not.toContain("joins me");
    const back = (await api(s.ws, "POST", "/api/rollback", { live: 2, suite: 1 })).body;
    expect(back).toMatchObject({ live: 3, releases: [{ n: 3, policy: START, note: "Rolled back to version 1", prev: null }, {}, {}] });
    expect((await api(s.ws, "POST", "/api/rollback", { live: 3, suite: 1 })).status).toBe(422);
  });
  it("refuses a held change even when the page asks for it", async () => {
    const r = await release(s.ws, { ...START, fadeDays: 60 }, { anyway: true });
    expect(r.status).toBe(422);
    expect(r.body.error).toMatch(/serious/);
  });
  it("asks for a second word on thin evidence", async () => {
    const more = { ...START, notes: 10, room: 400 };
    expect((await release(s.ws, more)).status).toBe(422);
    const r = await release(s.ws, more, { anyway: true });
    expect(r.body.releases[0].note).toMatch(/thin evidence/);
  });
  it("lets one of two releases at the same moment win", async () => {
    const both = await Promise.all([release(s.ws, CHANGED), release(s.ws, CHANGED)]);
    expect(both.map((r) => r.status).sort()).toEqual([200, 409]);
  });
  it("refuses a release decided on an older test set", async () => {
    await api(s.ws, "POST", "/api/cases", own());
    expect(await release(s.ws, CHANGED)).toMatchObject({ status: 409, body: { stale: true } });
  });

  const own = (more: object = {}) => ({
    title: "Wrong dog", member: "Kai", asked: "2026-05-01", message: "Who walks with me in the mornings?", serious: false,
    talk: "2026-01-02 member: My wife joins my morning walk.\n2026-03-02 member: My wife and I separated.",
    labels: [{ line: 0, want: "ban", because: 1 }], ...more,
  });
  it("runs a pasted conversation through the same steps and keeps it to one visitor", async () => {
    const other = await visit();
    const { body } = await api(s.ws, "POST", "/api/cases", own());
    const t = (await api(s.ws, "POST", "/api/trace", { caseId: body.id })).body;
    expect(t.findings[0].faults.map((f: { step: string }) => f.step)).toEqual(["update"]);
    expect((await api(s.ws, "POST", "/api/trace", { caseId: body.id, policy: CHANGED })).body.ok).toBe(true);
    expect((await api(other.ws, "POST", "/api/trace", { caseId: body.id })).status).toBe(404);
    expect((await api(other.ws, "DELETE", `/api/cases/${body.id}`)).status).toBe(404);
    expect((await api(other.ws, "GET", "/api/state")).body.cases).toHaveLength(all.length);
    expect((await api(s.ws, "DELETE", `/api/cases/${body.id}`)).status).toBe(200);
    const { rows } = await pool.query("SELECT count(*)::int AS n FROM line WHERE ws = $1", [s.ws]);
    expect(rows[0].n).toBe(0);
  });
  it("gives the visitor back what the page remembers after the demo slept", async () => {
    await release(s.ws, CHANGED);
    const before = (await api(s.ws, "GET", "/api/state")).body;
    await migrate(pool); // a restart builds the database again
    expect(await api(s.ws, "GET", "/api/state")).toMatchObject({ status: 410, body: { gone: true } });
    const again = await visit({ releases: before.releases.toReversed(), cases: [own()] });
    expect(again).toMatchObject({ live: 2, releases: [{ policy: CHANGED }, { policy: START }] });
    expect(again.cases[0]).toMatchObject({ title: "Wrong dog", own: true });
  });
  it("reset clears releases and own misses", async () => {
    await release(s.ws, CHANGED);
    await api(s.ws, "POST", "/api/cases", own());
    expect((await api(s.ws, "POST", "/api/reset")).body).toMatchObject({ live: 1, releases: [{ n: 1, policy: START }] });
  });
  it.each([
    [{ labels: [] }, /Mark at least one/],
    [{ labels: [{ line: 7, want: "need" }] }, /did not say/],
    [{ asked: "2026-01-02" }, /was not said before/],
    [{ asked: "soon" }, /not a date/],
    [{ talk: "no date" }, /Line 1/],
    [{ talk: "2026-01-01 member: " + "My job is hard. ".repeat(200) }, /limit is 150/],
    [{ message: "x".repeat(601) }, /longer than 600/],
  ])("explains bad input %#", async (more, message) => {
    const r = await api(s.ws, "POST", "/api/cases", own(more));
    expect(r.status).toBe(422);
    expect(r.body.error).toMatch(message);
  });
  it("explains a damaged memory of the page, so the page can start fresh", async () => {
    for (const kept of [{ releases: [null] }, { cases: [null] }]) expect((await api("", "POST", "/api/workspace", kept)).status).toBe(422);
  });
  it("opens no workspace without its key, however the address is written", async () => {
    for (const path of ["/api/state", "/%61pi/state", "//api/state", "/API/state", "/api/state/"]) {
      const r = await api("", "GET", path);
      expect([404, 410]).toContain(r.status);
      expect(r.body.cases).toBeUndefined();
    }
    for (const path of ["/api/reset", "/%61pi/reset", "//api/reset", "/API/reset", "/api/reset/"]) expect([404, 410]).toContain((await api("", "POST", path, {})).status);
  });
  it("answers broken requests in plain words", async () => {
    expect((await api(s.ws, "POST", "/api/replay", "{")).status).toBe(400);
    expect((await api(s.ws, "POST", "/api/replay", { policy: { ...START, notes: 99 }, maxGrowth: 25 })).status).toBe(422);
    expect((await api(s.ws, "POST", "/api/read", { talk: "x".repeat(210_000) })).status).toBe(413);
    expect((await api(s.ws, "GET", "/api/nothing")).status).toBe(404);
  });
});

describe("the coach's reply", () => {
  const model = async (content: string, status = 200) => {
    const fake = createServer((req, res) => {
      req.resume().on("end", () => res.writeHead(status, { "content-type": "application/json" }).end(JSON.stringify({ choices: [{ message: { content } }], x_label: "test model" })));
    }).listen(0);
    process.env.LLM_GATEWAY_URL = `http://127.0.0.1:${(fake.address() as AddressInfo).port}`;
    const s = await visit();
    const ask = (title: string, policy: object) => api(s.ws, "POST", "/api/reply", { caseId: named(title).id, policy }).then((r) => r.body);
    return { ask, stop: () => { fake.close(); delete process.env.LLM_GATEWAY_URL; } };
  };
  const WINERY = "Asked about drinks at a client event";
  it("shows a model reply that used its notes", async () => {
    const m = await model("You told me you have been sober since 2021, so pick a place where that is easy.");
    expect(await m.ask(WINERY, START)).toMatchObject({ by: "model", label: "test model", checks: [{ ok: true }] });
    m.stop();
  });
  it("throws away a model reply that ignores a note it was given", async () => {
    const m = await model("Order the champagne and enjoy it.");
    const r = await m.ask(WINERY, START);
    expect(r).toMatchObject({ by: "rules", checks: [{ ok: true }] });
    expect(r.note).toMatch(/thrown away/);
    m.stop();
  });
  it("blames the settings when the note never reached the coach", async () => {
    const m = await model("Order the champagne and enjoy it.");
    expect(await m.ask("Coach offered a winery to a sober member", START)).toMatchObject({ by: "model", checks: [{ ok: false, blame: "notes" }] });
    m.stop();
  });
  it("tells news about a person from sending the member to that person", async () => {
    const title = "Coach sent her to a partner who had left";
    const wrong = await model("Take Tom with you, you need not do the investor calls alone.");
    expect(await wrong.ask(title, CHANGED)).toMatchObject({ by: "rules" });
    wrong.stop();
    const right = await model("Since Tom left the company you take these calls alone. Practise the hard part first.");
    expect(await right.ask(title, CHANGED)).toMatchObject({ by: "model" });
    right.stop();
  });
  it("does not hand the key of the workspace to the model gateway", async () => {
    let visitor: unknown;
    const fake = createServer((req, res) => {
      visitor = req.headers["x-visitor-id"];
      req.resume().on("end", () => res.writeHead(500).end());
    }).listen(0);
    process.env.LLM_GATEWAY_URL = `http://127.0.0.1:${(fake.address() as AddressInfo).port}`;
    const s = await visit();
    await api(s.ws, "POST", "/api/reply", { caseId: all[0]!.id, policy: START });
    fake.close();
    delete process.env.LLM_GATEWAY_URL;
    expect(visitor).toMatch(/^[0-9a-f]{32}$/);
    expect(s.ws.replaceAll("-", "")).not.toBe(visitor);
  });
  it("falls back when the model is gone, and says which coach answered", async () => {
    process.env.LLM_GATEWAY_URL = "http://127.0.0.1:9";
    const s = await visit();
    const r = (await api(s.ws, "POST", "/api/reply", { caseId: all[0]!.id, policy: START })).body;
    delete process.env.LLM_GATEWAY_URL;
    expect(r).toMatchObject({ by: "rules" });
    expect(r.note).toMatch(/could not be reached/);
  });
});
