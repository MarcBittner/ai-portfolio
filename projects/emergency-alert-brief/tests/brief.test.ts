import { test } from "node:test";
import assert from "node:assert/strict";
import { createServer } from "node:http";
import type { AddressInfo } from "node:net";
import { buildIncidents } from "../src/brief.js";
import { ALERTS } from "../src/data.js";
import { evaluate } from "../src/eval.js";
import { checkProposals, readWithRules } from "../src/extract.js";
import { parseProposals } from "../src/llm.js";
import { handler } from "../src/server.js";

const all = () => buildIncidents(ALERTS, { merge: true, readText: true });
const byAlert = (id: string) => all().find((i) => i.alerts.some((a) => a.id === id))!;

test("three reports of one crash become one card with the best location", () => {
  const crash = byAlert("A1");
  assert.deepEqual(crash.alerts.map((a) => a.id), ["A1", "A2", "A3"]);
  assert.equal(crash.location.accuracyM, 8);
  assert.ok(crash.send.includes("fire engine"));
  assert.equal(crash.priority, 1);
});

test("a fire and a chest pain call in one building stay separate", () => {
  assert.notEqual(byAlert("B1").id, byAlert("B2").id);
});

test("a denied hazard is not reported", () => {
  const facts = readWithRules(ALERTS.find((a) => a.id === "F1")!);
  assert.ok(!facts.some((f) => f.field === "hazard" || f.field === "injury"));
});

test("the check blocks invented, negated and unsupported model facts", () => {
  const { facts, blocked } = checkProposals(ALERTS, [
    { alertId: "A2", field: "injury", value: "bleeding", quote: "my dad is bleeding" },
    { alertId: "A2", field: "hazard", value: "fire", quote: "the car is on fire" },
    { alertId: "F1", field: "hazard", value: "fire", quote: "fire" },
    { alertId: "B3", field: "people", value: "5", quote: "two kids still inside" },
    { alertId: "A2", field: "name", value: "dad", quote: "my dad" },
  ]);
  assert.equal(facts.length, 1);
  assert.equal(blocked.length, 4);
  const moved = checkProposals(ALERTS, [{ alertId: "A1", field: "type", value: "crash", quote: "car went in the creek by the old bridge, nobody hurt, no fire." }]);
  assert.equal(moved.facts[0]!.alertId, "F1");
});

test("model replies wrapped in prose still parse", () => {
  const out = parseProposals('Sure: {"facts":[{"id":"A2","field":"injury","value":"Bleeding","quote":"bleeding"}]} done');
  assert.equal(out[0]!.value, "bleeding");
  assert.throws(() => parseProposals("no json"));
});

test("the shipped version has no wrong joins or wrong facts and leaves fewer questions", () => {
  const [raw, , shipped] = evaluate();
  assert.equal(shipped!.wronglyMerged, 0);
  assert.equal(shipped!.wrongFacts, 0);
  assert.ok(shipped!.questions < raw!.questions);
  assert.ok(shipped!.factsFound > raw!.factsFound);
});

test("the server answers health, takes a visitor text and falls back without a model", async () => {
  delete process.env.LLM_GATEWAY_URL;
  const server = createServer(handler);
  await new Promise<void>((done) => server.listen(0, done));
  const base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  try {
    assert.equal((await fetch(`${base}/health`)).status, 200);
    const added = [{ note: "3 people hurt, smoke from the engine", near: "A1" }];
    const post = (path: string, body: unknown) => fetch(`${base}${path}`, { method: "POST", body: JSON.stringify(body) });
    const list = (await (await post("/api/incidents", { added })).json()) as { alerts: number };
    assert.equal(list.alerts, ALERTS.length + 1);
    const read = (await (await post("/api/read", { added, incident: "A1" })).json()) as { model: boolean };
    assert.equal(read.model, false);
    assert.equal((await post("/api/incidents", "x".repeat(30_000))).status, 400);
  } finally {
    server.close();
  }
});

test("a visitor report that disagrees on people is raised as a question", () => {
  const extra = { ...ALERTS[1]!, id: "V1", note: "3 people hurt, smoke from the engine" };
  const crash = buildIncidents([...ALERTS, extra], { merge: true, readText: true }).find((i) => i.id === "A1")!;
  assert.equal(crash.type, "crash");
  assert.ok(crash.ask.some((q) => q.includes("2 or 3")));
});
