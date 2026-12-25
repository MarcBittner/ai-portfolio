import type { NestExpressApplication } from "@nestjs/platform-express";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { build } from "../server/app.js";
import { V4 } from "../server/sample.js";
import { type Db, connect } from "../server/store.js";

type State = Awaited<ReturnType<typeof import("../server/spaces.js").view>> & { space: string; detail: string; run: number };
let db: Db;
let app: NestExpressApplication;
let base: string;

beforeAll(async () => {
  if (!process.env.DATABASE_URL) throw new Error("Set DATABASE_URL to an empty PostgreSQL database.");
  db = connect();
  app = await build(db);
  await app.listen(0, "127.0.0.1");
  base = (await app.getUrl()) + "/api";
});
afterAll(async () => {
  await app?.close();
  await db?.end();
});

async function send(space: string, path: string, body?: unknown): Promise<{ status: number; body: State }> {
  const res = await fetch(`${base}/${path}`, { method: body === undefined ? "GET" : "POST", headers: { "content-type": "application/json", "x-space": space }, body: body === undefined ? undefined : typeof body === "string" ? body : JSON.stringify(body) });
  return { status: res.status, body: (await res.json()) as State };
}
const fresh = async () => (await send("", "spaces", {})).body;
const run = (s: State, order: string) => s.runs.find((r) => r.input.order === order)!;
const ask = (s: State, order: string) => run(s, order).asks.at(-1)!;
const calls = (s: State, order: string, tool: string) => s.outside.filter((o) => o.run === run(s, order).id && o.tool === tool);

describe("the sample", () => {
  it("has 12 sleeping runs, of which 6 move, 4 are asked again and 2 stay", async () => {
    const s = await fresh();
    expect(s.runs.map((r) => r.status)).toEqual(Array(12).fill("waiting"));
    const count = (v: string) => s.plan!.runs.filter((p) => p.verdict === v).length;
    expect([count("moves"), count("ask"), count("stays")]).toEqual([6, 4, 2]);
    expect(s.outside).toHaveLength(3);
  });
});

describe("a move", () => {
  it("survives a worker that is killed after it acted and before it wrote that down", async () => {
    const s = await fresh();
    const dead = (await send(s.space, "ship", { mark: s.mark, kill: true })).body;
    expect(dead.job).toMatchObject({ state: "stopped", workers: 1 });
    const left = dead.plan!.runs.filter((p) => p.state === "checked" || p.state === "started").map((p) => p.run);
    expect(left.length).toBeGreaterThan(0);
    const half = dead.outside.filter((o) => o.tool === "payouts.hold" && left.includes(o.run));
    expect(half).toHaveLength(1);
    expect(dead.runs.find((r) => r.id === half[0].run)!.version).toBe(3);

    const both = await Promise.all([send(s.space, "resume", {}), send(s.space, "resume", {})]);
    expect(both.map((r) => r.status).sort()).toEqual([200, 409]);
    const end = (await send(s.space, "state")).body;
    expect(end.job).toMatchObject({ state: "done", workers: 2 });
    expect(end.plan!.runs.map((p) => p.state).sort()).toEqual([...Array(10).fill("moved"), "stayed", "stayed"]);
    const holds = end.outside.filter((o) => o.tool === "payouts.hold");
    expect(holds.filter((h) => h.calls === 2).map((h) => h.run)).toEqual([half[0].run]);
    // One hold for each run that moved and is not paid yet: 10 moved, 1 of them paid.
    expect(holds).toHaveLength(9);
  });

  it("refuses the old question, takes the new one, and pays what was approved, once", async () => {
    const s = await fresh();
    const old = ask(s, "A-7148");
    expect(old.state).toBe("yes");
    let now = (await send(s.space, "ship", { mark: s.mark })).body;
    const again = ask(now, "A-7148");
    expect(again.covers.show.pay).toBe("$472");
    const refused = await send(s.space, `asks/${old.id}`, { answer: "yes" });
    expect(refused.status).toBe(409);
    expect(refused.body.detail).toContain(`replaced by question ${again.id}`);

    // The window closes before anyone says yes again. Nothing may be paid.
    now = (await send(s.space, "clock", { to: "2027-03-25" })).body;
    expect(calls(now, "A-7148", "payouts.send")).toEqual([]);
    now = (await send(s.space, `asks/${again.id}`, { answer: "yes" })).body;
    expect(calls(now, "A-7148", "payouts.send")).toMatchObject([{ calls: 1, input: { amount: 472 } }]);
    expect(run(now, "A-7148").waiting).toBe("bill_ok");
  });

  it("keeps a yes that still holds and lets that run pay on its date", async () => {
    const s = await fresh();
    await send(s.space, "ship", { mark: s.mark });
    const now = (await send(s.space, "clock", { to: "2027-03-22" })).body;
    expect(calls(now, "A-7140", "payouts.send")).toMatchObject([{ input: { amount: 208 }, calls: 1 }]);
    expect(run(now, "A-7140").version).toBe(4);
  });

  it("finishes a paid run on version 3 with the amount that was paid", async () => {
    const s = await fresh();
    let now = (await send(s.space, "ship", { mark: s.mark })).body;
    now = (await send(s.space, `asks/${ask(now, "A-7115").id}`, { answer: "yes" })).body;
    expect(run(now, "A-7115")).toMatchObject({ version: 3, status: "done" });
    expect(calls(now, "A-7115", "invoices.add")).toMatchObject([{ input: { amount: 579 } }]);
  });

  it("leaves a run alone that someone answers while the move is on", async () => {
    const s = await fresh();
    const dead = (await send(s.space, "ship", { mark: s.mark, kill: true })).body;
    const order = dead.runs.filter((r) => dead.plan!.runs.some((p) => p.run === r.id && p.state === "checked" && !dead.outside.some((o) => o.run === r.id))).map((r) => r.input.order as string).at(-1)!;
    await send(s.space, `asks/${ask(dead, order).id}`, { answer: "yes" });
    const end = (await send(s.space, "resume", {})).body;
    expect(end.plan!.runs.find((p) => p.run === run(end, order).id)!.state).toBe("changed");
    expect(run(end, order)).toMatchObject({ version: 3, waiting: "window" });
  });

  it("takes no answer and no date for a run whose hold is out but not written down", async () => {
    const s = await fresh();
    const dead = (await send(s.space, "ship", { mark: s.mark, kill: true })).body;
    const open = dead.plan!.runs.filter((p) => p.state === "started");
    expect(open).toHaveLength(1);
    const { id } = run(dead, "A-7160");
    expect(open[0].run).toBe(id);
    const asked = await send(s.space, `asks/${ask(dead, "A-7160").id}`, { answer: "yes" });
    expect(asked.status).toBe(409);
    // Its window closes while no worker is there. Version 3 would now pay $157.50 beside the hold of version 4.
    const later = (await send(s.space, "clock", { to: "2027-03-26" })).body;
    expect(calls(later, "A-7160", "payouts.send")).toEqual([]);
    const end = (await send(s.space, "resume", {})).body;
    expect(run(end, "A-7160")).toMatchObject({ version: 4, waiting: "pay_ok" });
    expect(calls(end, "A-7160", "payouts.hold")).toMatchObject([{ calls: 2 }]);
  });

  it("refuses an answer to an open question of a run in the middle of its move", async () => {
    const s = await fresh();
    await send(s.space, "ship", { mark: s.mark, kill: true });
    await db.query("update plans set state = 'started' where space = $1 and run = $2", [s.space, run(s, "A-7186").id]);
    const r = await send(s.space, `asks/${ask(s, "A-7186").id}`, { answer: "yes" });
    expect([r.status, r.body.detail]).toEqual([409, expect.stringContaining("Start a new worker")]);
    expect((await send(s.space, "resume", {})).body.job!.state).toBe("done");
  });

  it("moves runs to a date written in words", async () => {
    const s = await fresh();
    const source = V4.replace('wait: "{{order.returns_until}}"', 'wait: "March 2028"');
    const { mark } = (await send(s.space, "check", { source })).body;
    expect((await send(s.space, "ship", { mark })).body.job).toMatchObject({ state: "done", workers: 1 });
  });

  it("can be followed by a version 5 that takes the runs left on version 3 into account", async () => {
    const s = await fresh();
    await send(s.space, "ship", { mark: s.mark });
    expect((await send(s.space, "check", { source: V4 })).body.detail).toContain("has to be version 5");
    const next = (await send(s.space, "check", { source: V4.replace("version: 4", "version: 5") })).body;
    expect(next.plan!.runs.filter((p) => p.verdict === "stays")).toHaveLength(2);
    expect(next.plan!.runs.filter((p) => p.verdict === "moves")).toHaveLength(10);
  });
});

describe("two people at once", () => {
  it("serves twelve visitors who act at the same moment", async () => {
    const all = await Promise.all(Array.from({ length: 12 }, fresh));
    const answers = await Promise.all(all.map((s) => send(s.space, `asks/${ask(s, "A-7121").id}`, { answer: "yes" })));
    expect(answers.map((r) => r.status)).toEqual(Array(12).fill(200));
    expect(answers.map((r) => run(r.body, "A-7121").status)).toEqual(Array(12).fill("done"));
  });
  it("takes one of two answers and pays once", async () => {
    const s = await fresh();
    const path = `asks/${ask(s, "A-7121").id}`;
    const both = await Promise.all([send(s.space, path, { answer: "yes" }), send(s.space, path, { answer: "no" }), send(s.space, path, { answer: "yes" })]);
    expect(both.map((r) => r.status).sort()).toEqual([200, 409, 409]);
  });
  it("ships once, and not what another tab changed", async () => {
    const s = await fresh();
    await send(s.space, "check", { source: V4.replace("approval: finance", "approval: finance lead") });
    expect((await send(s.space, "ship", { mark: s.mark })).status).toBe(409);
    const { mark } = (await send(s.space, "state")).body;
    const both = await Promise.all([send(s.space, "ship", { mark }), send(s.space, "ship", { mark })]);
    expect(both.map((r) => r.status).sort()).toEqual([200, 409]);
  });
  it("does not ship a page that is older than an answer", async () => {
    const s = await fresh();
    const now = (await send(s.space, `asks/${ask(s, "A-7180").id}`, { answer: "yes" })).body;
    expect(now.plan!.runs.find((p) => p.run === run(now, "A-7180").id)).toMatchObject({ verdict: "ask", waiting: "pay_ok" });
    expect((await send(s.space, "ship", { mark: s.mark })).status).toBe(409);
    expect((await send(s.space, "ship", { mark: now.mark })).status).toBe(200);
  });
  it("keeps visitors apart", async () => {
    const [a, b] = await Promise.all([fresh(), fresh()]);
    await send(a.space, "ship", { mark: a.mark });
    expect((await send(b.space, "state")).body).toMatchObject({ live: 3, job: null });
  });
});

describe("a server that lost everything", () => {
  it("says so, and takes the visitor's work back from the browser", async () => {
    const s = await fresh();
    const dead = (await send(s.space, "ship", { mark: s.mark, kill: true })).body;
    const saved = (await send(s.space, "saved")).body;
    await db.query("delete from spaces where id = $1", [s.space]);
    expect((await send(s.space, "state")).status).toBe(410);
    const back = (await send("", "spaces", { saved })).body;
    expect(back.runs).toEqual(dead.runs);
    expect((await send(back.space, "resume", {})).body.job!.state).toBe("done");
  });
  it("refuses damaged work", async () => {
    for (const saved of [{ space: 1 }, { space: { clock: "x", live: 3, draft: "" }, versions: [], runs: [], journal: [], asks: [], plans: [], jobs: [], outside: [] }]) {
      expect((await send("", "spaces", { saved })).status).toBe(422);
    }
  });
});

describe("events and input", () => {
  it("starts a run when a trigger fits, and says why not when none does", async () => {
    const s = await fresh();
    const ok = await send(s.space, "events/linear.issue", { label: "underpaid", order: "A-7195", text: "Paid 10%, agreed 14%" });
    expect(ok.body.runs.find((r) => r.id === ok.body.run)).toMatchObject({ waiting: "pay_ok", version: 3 });
    const off = await send(s.space, "events/slack.message", { channel: "random", order: "A-7195", text: "hi" });
    expect([off.status, off.body.detail]).toEqual([404, 'No run started: channel is "random", not "commission-help".']);
    expect((await send(s.space, "events/http", { order: "A-7195" })).body.detail).toContain("the event has no text");
    expect((await send(s.space, "events/cron", {})).body.detail).toContain("no trigger listens to cron");
  });
  it("starts one run when the same event comes twice, also at the same moment", async () => {
    const s = await fresh();
    const event = { id: "msg-88", order: "A-7195", text: "Paid 10%, agreed 14%" };
    const both = await Promise.all([send(s.space, "events/http", event), send(s.space, "events/http", event)]);
    expect(new Set(both.map((r) => r.body.run)).size).toBe(1);
    expect((await send(s.space, "state")).body.runs).toHaveLength(13);
  });
  it("stops a run whose message names no rate", async () => {
    const s = await fresh();
    const r = await send(s.space, "events/http", { order: "A-7195", text: "This looks wrong" });
    expect(r.body.runs.find((x) => x.id === r.body.run)).toMatchObject({ status: "stuck" });
  });
  it("refuses values it cannot keep or show", async () => {
    const s = await fresh();
    const cases: [object, number, string][] = [
      [{ order: { a: 1 }, text: "agreed 14%" }, 404, "order holds a list or an object"],
      [{ id: "a\u0000b", order: "A-7195", text: "agreed 14%" }, 422, "cannot be stored"],
      [{ id: "a\ud800", order: "A-7195", text: "agreed 14%" }, 422, "cannot be stored"],
      [{ order: "A-7195", text: "x".repeat(20_001) }, 422, "at most 20,000"],
    ];
    for (const [event, status, text] of cases) {
      const r = await send(s.space, "events/http", event);
      expect([r.status, r.body.detail]).toEqual([status, expect.stringContaining(text)]);
    }
    expect((await send(s.space, "state")).body.runs).toHaveLength(12);
  });
  it("shows a way back from an unknown address", async () => {
    const res = await fetch(base.replace(/api$/, "nowhere"));
    expect([res.status, await res.text()]).toEqual([404, expect.stringContaining('href="/"')]);
  });
  it("answers broken input with the line and keeps the last good check", async () => {
    const s = await fresh();
    const cases: [string, string][] = [
      ["version: 4\nsteps: [", ""],
      [V4.replace("payouts.hold", "payouts.freeze"), "Line 29: There is no tool payouts.freeze."],
      [V4.replace("{{contract.rate}}", "{{contrct.rate}}"), "No earlier step is called contrct"],
    ];
    for (const [source, text] of cases) {
      const r = await send(s.space, "check", { source });
      expect(r.status).toBe(422);
      expect(r.body.detail).toContain(text);
    }
    expect((await send(s.space, "check", "{")).status).toBe(400);
    expect((await send(s.space, "check", { source: "x".repeat(1_100_000) })).status).toBe(413);
    expect((await send(s.space, "state")).body.draft).toBe(V4);
  });
});
