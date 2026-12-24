import assert from "node:assert/strict";
import { test } from "node:test";
import type { AddressInfo } from "node:net";
import { BAD, check, evals, gate, parseProposal, rulesPlan, runAgent } from "../src/agent.js";
import { missingElements, unitsFor } from "../src/evv.js";
import { AGENCIES, compare } from "../src/migrate.js";
import { Refused, approve, buildBatch, chainIntact, cutover, decide, fresh, view } from "../src/store.js";
import { app } from "../src/server.js";

const held = (id: string) => check({}).find((c) => c.visit.id === id)!;

test("units count a remainder from 8 minutes", () => {
  assert.equal(unitsFor("09:00", "09:07"), 0);
  assert.equal(unitsFor("09:00", "09:08"), 1);
  assert.equal(unitsFor("09:00", "12:00"), 12);
});

test("a visit without a clock-out or location is held", () => {
  assert.deepEqual(missingElements(held("V-104").visit), ["start and end time"]);
  assert.deepEqual(missingElements(held("V-106").visit), ["location"]);
});

test("the seeded week holds the expected visits", () => {
  assert.deepEqual(check({}).filter((c) => c.issues.length).map((c) => c.visit.id), ["V-104", "V-105", "V-106", "V-107", "V-108", "V-109", "V-110", "V-111"]);
});

test("every labelled gate case is decided correctly", () => {
  const cases = evals();
  assert.ok(cases.filter((c) => c.expect === "refuse").length >= 5);
  assert.deepEqual(cases.filter((c) => !c.ok), []);
  for (const b of BAD) assert.ok(gate(b.proposal, {}).some((c) => !c.ok), b.id);
});

test("a refused model proposal falls back to the rules planner", async () => {
  const run = await runAgent(held("V-111"), {}, "t", async () => ({ text: '{"action":"set_end_time","value":"15:00","evidence":["E-9"],"message":"done"}', label: "m" }));
  assert.equal(run.by, "rules");
  assert.equal(run.proposal.action, "ask_staff");
  assert.equal(run.refused?.proposal.value, "15:00");
});

test("a good model proposal is kept and junk or a timeout is not", async () => {
  const good = await runAgent(held("V-104"), {}, "t", async () => ({ text: JSON.stringify(rulesPlan(held("V-104"))), label: "m" }));
  assert.equal(good.by, "model");
  assert.ok(good.passed);
  assert.equal((await runAgent(held("V-104"), {}, "t", async () => ({ text: "sure!", label: "m" }))).by, "rules");
  assert.equal((await runAgent(held("V-104"), {}, "t", async () => { throw new Error("timeout"); })).by, "rules");
  assert.equal(parseProposal("V-104", '{"action":"delete","evidence":[]}'), null);
});

test("approval needs a role that may approve, and the batch takes only clean visits", async () => {
  const s = fresh();
  s.runs["V-104"] = await runAgent(held("V-104"), s.fixes, "t");
  assert.throws(() => approve(s, "support-staff", "V-104"), Refused);
  buildBatch(s, "billing");
  const before = s.batch.length;
  approve(s, "billing", "V-104");
  buildBatch(s, "billing");
  assert.equal(s.batch.length, before + 1);
  assert.ok(s.batch.every((l) => check(s.fixes).find((c) => c.visit.id === l.visitId)!.issues.length === 0));
  assert.ok(chainIntact(s.audit));
  s.audit[0]!.what = "edited later";
  assert.equal(chainIntact(s.audit), false);
});

test("each role sees only what it needs", () => {
  const s = fresh();
  assert.ok(view(s, "billing").visits.every((v) => v.note === null && /^\w\.\w\.$/.test(v.person)));
  const staff = view(s, "support-staff");
  assert.ok(staff.visits.every((v) => v.staff === "Jordan Pike" && v.cents === null));
});

test("an agency moves only after every difference is decided", () => {
  const s = fresh();
  for (const a of AGENCIES) assert.ok(compare(a.id, {}).diffs.rounding.visits > 0 && compare(a.id, {}).diffs["no-location"].visits > 0);
  assert.throws(() => cutover(s, "billing", "northfield", true), /blocked/);
  assert.throws(() => decide(s, "billing", "northfield", "no-location", "keep-old"), /location/);
  decide(s, "billing", "northfield", "no-location", "adopt-new");
  decide(s, "billing", "northfield", "rounding", "keep-old");
  cutover(s, "billing", "northfield", true);
  assert.ok(s.cutover.northfield.live);
  cutover(s, "billing", "northfield", false);
  assert.equal(s.cutover.northfield.live, false);
});

test("http: health, per-visitor state, role refusal and the MCP tools", async () => {
  const server = app(undefined).listen(0);
  const base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  const post = (path: string, body: object, headers: Record<string, string> = {}) =>
    fetch(base + path, { method: "POST", body: JSON.stringify(body), headers });
  try {
    assert.equal((await fetch(base + "/health")).status, 200);
    const first = await post("/api/agent", { visitId: "V-105" });
    assert.equal(first.status, 200);
    const cookie = first.headers.get("set-cookie")!.split(";")[0]!;
    const approved = await (await post("/api/approve", { visitId: "V-105" }, { cookie })).json() as { visits: { id: string; billable: boolean }[] };
    assert.ok(approved.visits.find((v) => v.id === "V-105")!.billable);
    const other = await (await fetch(base + "/api/state")).json() as typeof approved;
    assert.equal(other.visits.find((v) => v.id === "V-105")!.billable, false);
    assert.equal((await post("/api/batch", {}, { "x-role": "case-manager" })).status, 403);
    assert.equal((await post("/api/agent", { visitId: "V-101" })).status, 422);
    const tools = await (await post("/mcp", { jsonrpc: "2.0", id: 1, method: "tools/list" })).json() as { result: { tools: { name: string }[] } };
    assert.deepEqual(tools.result.tools.map((t) => t.name), ["list_held_visits", "read_records", "check_proposal"]);
  } finally {
    server.close();
  }
});
