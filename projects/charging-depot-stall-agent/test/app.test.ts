import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import { test } from "node:test";
import { type Chat, validate } from "../src/agent.ts";
import { runEval } from "../src/eval.ts";
import { allocate, seedChargers, SITES } from "../src/fleet.ts";
import { makeServer } from "../src/server.ts";
import { Depot } from "../src/state.ts";

delete process.env.LLM_GATEWAY_URL;

const reply = (text: string): Chat => async () => ({ text, tier: "test", label: "test model" });
const down: Chat = async () => { throw new Error("no model configured"); };
const ids = (d: Depot) => d.alerts().map((a) => a.id).sort();

test("the scripted incidents raise exactly the expected alerts", () => {
  const d = new Depot();
  assert.deepEqual(ids(d), ["NOR-18:will-miss-departure"]);
  d.tick(15);
  assert.deepEqual(ids(d), ["BAY-07:stalled", "NOR-18:will-miss-departure", "RIV-12:fault"]);
  d.tick(20);
  assert.deepEqual(ids(d), ["BAY-07:stalled", "NOR-18:will-miss-departure", "RIV-05:offline", "RIV-12:fault"]);
});

test("a full vehicle that paused itself is not flagged", () => {
  const d = new Depot();
  d.tick(60);
  assert.equal(d.alerts().some((a) => a.chargerId === "NOR-03"), false);
});

test("site allocation never exceeds the site power cap and serves priority first", () => {
  const cs = seedChargers();
  for (const s of SITES) {
    const total = [...allocate(s, cs).values()].reduce((a, b) => a + b, 0);
    assert.ok(total <= s.capKw + 0.5, `${s.id} ${total}`);
  }
  const nor = SITES.find((s) => s.id === "NOR")!;
  assert.ok(allocate(nor, cs).get("NOR-18")! < 150);
  cs.find((c) => c.id === "NOR-18")!.session!.priority = true;
  assert.equal(allocate(nor, cs).get("NOR-18"), 150);
});

test("approving a model-proposed restart resumes charging and is audited", async () => {
  const d = new Depot();
  d.tick(15);
  const p = await d.propose("BAY-07:stalled", reply('{"action":"remote-restart","target":"","note":"BAY-07 stopped. Restart it."}'), "t");
  assert.equal(p.source, "model");
  assert.match(p.ocpp[0], /^RemoteStopTransaction BAY-07/);
  d.decide("BAY-07:stalled", true);
  d.tick(5);
  const c = d.chargers.find((x) => x.id === "BAY-07")!;
  assert.equal(c.status, "Charging");
  assert.ok(c.powerKw > 1);
  assert.ok(!ids(d).includes("BAY-07:stalled"));
  assert.equal(d.audit[0].decision, "approved");
});

test("a fault moves the truck to a free charger at the same site", async () => {
  const d = new Depot();
  d.tick(15);
  const truck = d.chargers.find((c) => c.id === "RIV-12")!.session!.vehicle;
  const p = await d.propose("RIV-12:fault", reply('{"action":"move-vehicle","target":"RIV-31","note":"RIV-12 has a ground fault. Move to RIV-31."}'), "t");
  assert.equal(p.target, "RIV-31");
  d.decide("RIV-12:fault", true);
  assert.equal(d.chargers.find((c) => c.id === "RIV-31")!.session!.vehicle, truck);
  assert.ok(!ids(d).includes("RIV-12:fault"));
  d.tick(15);
  assert.ok(!d.alerts().some((a) => a.chargerId === "RIV-31"));
});

test("an unsafe model proposal is replaced by the rules plan and labelled", async () => {
  const d = new Depot();
  d.tick(15);
  const p = await d.propose("BAY-07:stalled", reply('{"action":"reset-site","target":"","note":"Reset everything."}'), "t");
  assert.equal(p.source, "rules");
  assert.equal(p.action, "remote-restart");
  assert.match(p.rejected!, /not an allowed action/);
});

test("with no model the rules plan answers and says so", async () => {
  const d = new Depot();
  const p = await d.propose("NOR-18:will-miss-departure", down, "t");
  assert.equal(p.source, "rules");
  assert.equal(p.tier, "none");
  assert.equal(p.action, "raise-priority");
});

test("rejecting changes nothing but the audit log", async () => {
  const d = new Depot();
  await d.propose("NOR-18:will-miss-departure", down, "t");
  d.decide("NOR-18:will-miss-departure", false);
  assert.equal(d.chargers.find((c) => c.id === "NOR-18")!.session!.priority, false);
  assert.equal(d.audit[0].decision, "rejected");
  assert.throws(() => d.decide("NOR-18:will-miss-departure", true), /proposal first/);
});

test("the eval passes on every class and every gate case", () => {
  const r = runEval();
  assert.deepEqual(r.misses, []);
  for (const row of r.detector) assert.equal(row.recall, 1);
});

test("validate rejects ids the model invented", () => {
  const d = new Depot();
  d.tick(15);
  const a = d.alerts().find((x) => x.id === "BAY-07:stalled")!;
  const v = validate('{"action":"remote-restart","note":"Restart BAY-99."}', a, d.chargers);
  assert.equal(v.ok, false);
});

test("GraphQL API serves state per visitor and health is up", async () => {
  const server = await makeServer(down);
  await new Promise<void>((r) => server.listen(0, r));
  const url = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  const gql = async (visitor: string, query: string) =>
    (await (await fetch(`${url}/graphql`, { method: "POST", headers: { "content-type": "application/json", "x-demo-session": visitor }, body: JSON.stringify({ query }) })).json()) as any;
  try {
    assert.equal((await fetch(`${url}/health`)).status, 200);
    assert.equal((await gql("a", "mutation { tick(minutes: 30) }")).data.tick, 30);
    assert.equal((await gql("b", "{ clock }")).data.clock, 0);
    const r = await gql("a", "{ sites { id chargers { id } } alerts { id } evalReport { pass } }");
    assert.equal(r.data.sites.length, 3);
    assert.equal(r.data.sites[0].chargers.length, 40);
    assert.equal(r.data.evalReport.pass, true);
    const p = await gql("a", 'mutation { propose(alertId: "BAY-07:stalled") { source action } }');
    assert.deepEqual(p.data.propose, { source: "rules", action: "remote-restart" });
  } finally {
    server.close();
  }
});
