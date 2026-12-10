import test from "node:test";
import assert from "node:assert/strict";
import { analyze, expectedTrack, wrap } from "../src/analyze";
import { createApp } from "../src/app";
import { gate } from "../src/evals";
import { parseLog } from "../src/log";
import { checkNote } from "../src/model";
import { SCENARIOS, simulate, toJsonl, type Scenario } from "../src/sim";

const flight = (s: Scenario) => analyze(parseLog(toJsonl(simulate(s))));

test("each fault flight is flagged on the right axis, the clean one is not", () => {
  for (const s of Object.keys(SCENARIOS) as Scenario[]) assert.equal(flight(s).first?.axis ?? null, SCENARIOS[s].axis, s);
});

test("a dropped command shows as a missing acknowledgement before the divergence", () => {
  const ids = flight("lost-command").before.map((e) => e.id);
  assert.ok(ids.includes("N-C3"));
  assert.ok(ids.includes("F1"));
});

test("the sustained detector ships and the single-sample one is blocked by noise", () => {
  assert.equal(gate("sustained").ships, true);
  const naive = gate("single-sample");
  assert.equal(naive.ships, false);
  assert.ok(naive.failing.includes("Clean flight"));
});

test("heading error wraps through north", () => {
  assert.equal(wrap(359 - 1), -2);
  const sample = { kind: "telemetry", alt: 1, speed: 1, motorTemp: 1, rssi: 1 };
  const log = parseLog([{ ...sample, t: 0, heading: 350 }, { kind: "command", t: 0, id: "C1", name: "SET_HEADING", value: 10 }, { ...sample, t: 4, heading: 2 }].map((e) => JSON.stringify(e)).join("\n"));
  assert.equal(expectedTrack(log).heading[1], 2);
});

test("bad lines are reported and out-of-order lines re-sorted", () => {
  const ok = (t: number) => JSON.stringify({ t, kind: "telemetry", alt: 1, speed: 1, heading: 1, motorTemp: 1, rssi: 1 });
  const log = parseLog([ok(5), "not json", '{"t":1,"kind":"telemetry","alt":1}', "null", ok(2)].join("\n"));
  assert.deepEqual(log.telemetry.map((s) => s.t), [2, 5]);
  assert.equal(log.problems.length, 4);
});

test("sample logs parse with no problems", () => {
  for (const s of Object.keys(SCENARIOS) as Scenario[]) assert.deepEqual(parseLog(toJsonl(simulate(s))).problems, [], s);
});

test("an empty log says so instead of reporting a clean flight", () => {
  assert.match(analyze(parseLog("not json")).summary, /No telemetry/);
});

test("a model note with an unknown id or an invented number is rejected", () => {
  const events = flight("motor-derate").events;
  assert.deepEqual(checkNote("Altitude left tolerance after the throttle limit [D1] [F2].", events), []);
  assert.ok(checkNote("Altitude fell [D1] by 999 m [F9].", events).length === 2);
  assert.ok(checkNote("All fine.", events).length === 1);
});

test("the API falls back to the rules summary when the model fails or invents", async () => {
  for (const chat of [async () => { throw new Error("down"); }, async () => ({ text: "Wing fell off [Z9].", tier: "fallback", label: "" })]) {
    const server = createApp(chat).listen(0);
    const base = `http://127.0.0.1:${(server.address() as { port: number }).port}`;
    const r = await fetch(`${base}/api/debrief`, { method: "POST", body: JSON.stringify({ log: toJsonl(simulate("motor-derate")) }) });
    const body = (await r.json()) as { by: string; note: string };
    server.close();
    assert.equal(body.by, "rules");
    assert.match(body.note, /First divergence/);
  }
});
