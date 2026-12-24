import type { AddressInfo } from "node:net";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { createApp } from "../src/server/app";
import { IdentityVendor } from "../src/server/vendor";
import type { State } from "../src/shared/model";
import { PARTNERS } from "../src/shared/partners";
import { planFor } from "../src/shared/plan";

const SID = "visitor-0000-0001";
let vendor: IdentityVendor;
let server: ReturnType<ReturnType<typeof createApp>["listen"]>;
let base = "";

const start = () => {
  vendor = new IdentityVendor(120, 40);
  server = createApp({ vendor }).listen(0);
  base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
};
beforeEach(start);
afterEach(() => void server.close());

const call = async (method: string, path: string, body?: unknown, sid = SID, partner = "harbor") => {
  const r = await fetch(`${base}/api/applications/${sid}/${partner}${path}`, { method, headers: { "Content-Type": "application/json" }, body: body === undefined ? undefined : JSON.stringify(body) });
  return { status: r.status, body: await r.json() };
};
const open = async (sid = SID): Promise<State> => (await call("PUT", "", {}, sid)).body;
const plan = (s: State) => planFor(s, PARTNERS.harbor);
const task = (s: State, id: string) => plan(s).tasks.find((t) => t.id === id)!;
const edit = (id: string, set: object, was: object = {}) => ({ edit: { kind: "person", id, set, was } });
const TOMAS = "p2";
const CHECK = { taskId: `identity:${TOMAS}` };

describe("the whole path", () => {
  it("times out, picks up the same check, signs and submits", async () => {
    let s = await open();
    const early = await call("POST", "/submit");
    expect([early.status, early.body.error]).toEqual([409, "not-ready"]);

    const late = await call("POST", "/check", CHECK);
    expect([late.status, late.body.error]).toEqual([424, "provider-timeout"]);
    expect(task(late.body.state, CHECK.taskId).status).toBe("failed");
    await new Promise((r) => setTimeout(r, 60));
    s = (await call("POST", "/check", CHECK)).body;
    expect(task(s, CHECK.taskId).status).toBe("done");
    expect(vendor.started).toBe(1);

    s = (await call("POST", "/sign", { taskId: "certificate", seen: task(s, "certificate").facts })).body;
    expect(plan(s).ready).toBe(true);
    const done = await call("POST", "/submit");
    expect(done.status).toBe(200);
    expect((await call("POST", "/submit")).body.error).toBe("no-change");

    // After opening: a change reopens only its own steps, and can be thrown away.
    const changed = (await call("POST", "/edit", edit("p4", { title: "Treasurer" }))).body;
    expect(plan(changed).tasks.filter((t) => t.status !== "done").map((t) => t.id)).toEqual(["resolution"]);
    expect(changed.submitted.app.parties.find((p: { id: string }) => p.id === "p4").title).toBe("Finance lead");
    expect(plan((await call("POST", "/discard")).body).ready).toBe(true);
  });
});

describe("a signature on a document that has moved", () => {
  it("is refused with the difference, then taken on the new version", async () => {
    const seen = task(await open(), "certificate").facts;
    await call("POST", "/edit", edit(TOMAS, { address: "9 New Road" }));
    const r = await call("POST", "/sign", { taskId: "certificate", seen });
    expect(r.status).toBe(409);
    expect(r.body.changes).toEqual(['Owner Tomas Reyd, home address: "7 Mill Street, Newark, DE" is now "9 New Road"']);
    expect(task(r.body.state, "certificate").status).toBe("reopened");
    const again = await call("POST", "/sign", { taskId: "certificate", seen: task(r.body.state, "certificate").facts });
    expect(task(again.body, "certificate").status).toBe("done");
  });
  it("is taken when the change was not in the document", async () => {
    const seen = task(await open(), "certificate").facts;
    await call("POST", "/edit", edit(TOMAS, { email: "new@example.com" }));
    expect((await call("POST", "/sign", { taskId: "certificate", seen })).status).toBe(200);
  });
});

describe("identity checks", () => {
  it("that finish after the facts moved are kept for the old facts and do not pass the new ones", async () => {
    await open();
    await call("POST", "/check", CHECK);
    await new Promise((r) => setTimeout(r, 55));
    const pending = call("POST", "/check", CHECK);
    await call("POST", "/edit", edit(TOMAS, { address: "9 New Road" }));
    expect((await pending).status).toBe(200);
    const t = task((await call("GET", "")).body, CHECK.taskId);
    expect(t.status).toBe("reopened");
    expect(t.proof!.facts.find((f) => f.key === "address")!.value).toBe("7 Mill Street, Newark, DE");
  });
  it("that do not match are not repeated until a detail changes", async () => {
    await open();
    await call("POST", "/edit", edit(TOMAS, { tax4: "9002" }));
    expect((await call("POST", "/check", CHECK)).body.error).toBe("mismatch");
    expect((await call("POST", "/check", CHECK)).body.error).toBe("same-facts");
    expect(vendor.started).toBe(1);
    await call("POST", "/edit", edit(TOMAS, { tax4: "3131" }));
    expect((await call("POST", "/check", CHECK)).status).toBe(200);
  });
});

describe("two people, a restart and bad input", () => {
  it("keeps visitors apart and refuses to overwrite a colleague", async () => {
    await open();
    await open("visitor-0000-0002");
    await call("POST", "/edit", edit(TOMAS, { address: "1 Theirs" }));
    expect((await call("GET", "", undefined, "visitor-0000-0002")).body.rev).toBe(1);
    const mine = await call("POST", "/edit", edit(TOMAS, { address: "2 Mine" }, { address: "7 Mill Street, Newark, DE" }));
    expect(mine.status).toBe(409);
    expect(mine.body.conflicts).toEqual([{ field: "address", label: "Home address", theirs: "1 Theirs", yours: "2 Mine" }]);
  });
  it("takes the browser's copy back after a restart, and never an older one", async () => {
    const first = await open();
    const mine = (await call("POST", "/edit", edit(TOMAS, { address: "1 Kept" }))).body;
    server.close();
    start();
    expect((await call("GET", "")).body.error).toBe("unknown-session");
    expect((await call("PUT", "", { state: mine })).body.app).toEqual(mine.app);
    expect((await call("PUT", "", { state: first })).body.rev).toBe(mine.rev);
  });
  it("takes back the copy after a signer with a long name signed", async () => {
    await open();
    const s = (await call("POST", "/edit", edit("p1", { name: "Maria ".repeat(19).trim() }))).body;
    const signed = (await call("POST", "/sign", { taskId: "resolution", seen: task(s, "resolution").facts })).body;
    expect(signed.log[0].by.length).toBeGreaterThan(60);
    server.close();
    start();
    expect((await call("PUT", "", { state: signed })).body.app).toEqual(signed.app);
  });
  it("takes back the copy when one edit changed more lines than the history shows", async () => {
    await open();
    const rows = (n: number, name: string) => Array.from({ length: n }, (_, i) => ({ owner: `${name} ${i + 1}`, kind: "person", of: "Larkfield Robotics LLC", bps: 100 }));
    const s = (await call("POST", "/edit", { edit: { kind: "captable", rows: rows(54, "Holder"), was: null } })).body;
    expect(s.app.holdings).toHaveLength(54);
    const mine = (await call("POST", "/edit", { edit: { kind: "captable", rows: rows(30, "Holder").map((r) => ({ ...r, bps: 90 })), was: null } })).body;
    server.close();
    start();
    expect((await call("PUT", "", { state: s })).status).toBe(200);
    expect((await call("PUT", "", { state: mine })).status).toBe(200);
  });
  it("does not start a reset at version 1 when it has lost the application, or the browser's older copy would win", async () => {
    await open();
    server.close();
    start();
    expect((await call("POST", "/reset")).body.error).toBe("unknown-session");
  });
  it("lists a person added to an open account as a change, even without a role", async () => {
    await open();
    await call("POST", "/check", CHECK);
    await new Promise((r) => setTimeout(r, 100));
    const s = (await call("POST", "/check", CHECK)).body;
    await call("POST", "/sign", { taskId: "certificate", seen: task(s, "certificate").facts });
    expect((await call("POST", "/submit")).status).toBe(200);
    const added = (await call("POST", "/edit", edit("new", { name: "Kim Osei" }))).body;
    expect(added.lastChange.what).toEqual(["Kim Osei was added, with no share and no role yet"]);
    expect((await call("POST", "/discard")).body.app.parties).toHaveLength(6);
  });
  it("answers a value that is too long in plain words", async () => {
    await open();
    const r = await call("POST", "/edit", edit(TOMAS, { address: "x".repeat(500) }));
    expect(r.status).toBe(422);
    expect(r.body.message).toBe("Home address: Use at most 120 characters");
  });
  it("refuses a broken copy, broken JSON and an unknown partner", async () => {
    const s = await open();
    const loop = structuredClone({ ...s, rev: 99 });
    loop.app.holdings.push({ owner: "p5", of: "p5", bps: 100 });
    expect((await call("PUT", "", { state: loop })).status).toBe(422);
    expect((await call("POST", "/edit", { edit: { kind: "holdings" } })).status).toBe(422);
    expect((await call("POST", "/edit", edit(TOMAS, { dob: "2020-02-31" }))).body.message).toContain("real date");
    expect((await call("PUT", "", {}, SID, "constructor")).status).toBe(404);
    const raw = await fetch(`${base}/api/applications/${SID}/harbor/edit`, { method: "POST", headers: { "Content-Type": "application/json" }, body: "{" });
    expect(raw.status).toBe(400);
  });
  it("answers /health", async () => expect((await fetch(`${base}/health`)).status).toBe(200));
});
