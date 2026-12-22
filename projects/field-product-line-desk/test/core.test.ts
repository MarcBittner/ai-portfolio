import assert from "node:assert/strict";
import { test } from "node:test";
import { approve, gate, sequence } from "../src/core.ts";
import { seed } from "../src/data.ts";
import { modelTitle } from "../src/model.ts";
import { act } from "../src/server.ts";

const desk = () => structuredClone(seed);

test("prerequisites land before dependants and capacity holds", () => {
  const d = desk();
  const plan = sequence(d);
  const at = new Map(plan.iterations.flatMap((x) => x.items.map((id) => [id, x.n] as const)));
  for (const i of d.items) for (const dep of i.deps) assert.ok(at.get(dep)! <= at.get(i.id)!, `${dep} after ${i.id}`);
  assert.ok(plan.iterations.every((x) => x.points <= d.capacity));
  assert.deepEqual(plan.late, []);
});

test("a commitment that cannot fit is reported", () => {
  const d = desk();
  d.capacity = 3;
  assert.ok(sequence(d).late.some((l) => l.id === "PL-2" || l.id === "PL-4"));
});

test("only the authorizing official can sign", () => {
  const d = desk();
  assert.equal(approve(d, "ATO", "buyer").ok, false);
  assert.equal(d.approvals.length, 0);
  assert.equal(approve(d, "ATO", "authorizing_official").ok, true);
});

test("a buyer-only request blocks the prototype until it is stopped", async () => {
  assert.ok(gate(desk()).reasons.some((r) => r.startsWith("PL-6")));
  let s = await act({ action: "drop", id: "PL-5" }, "t");
  s = await act({ action: "drop", id: "PL-6", desk: s.desk }, "t");
  assert.deepEqual(s.gate.reasons, []);
});

test("production needs ATO, ATC and a package", async () => {
  const d = desk();
  d.stage = "demo";
  assert.equal(gate(d).reasons.length, 3);
  let s = await act({ action: "approve", kind: "ATO", by: "authorizing_official", desk: d }, "t");
  s = await act({ action: "approve", kind: "ATC", by: "authorizing_official", desk: s.desk }, "t");
  s = await act({ action: "package", desk: s.desk }, "t");
  assert.deepEqual(s.gate.reasons, []);
});

test("an unreachable model leaves the local draft in charge", async () => {
  process.env.LLM_GATEWAY_URL = "http://gateway.invalid";
  const down = (async () => { throw new Error("offline"); }) as unknown as typeof fetch;
  assert.equal(await modelTitle("note", "t", down), null);
  delete process.env.LLM_GATEWAY_URL;
  const s = await act({ action: "draft", note: "Printer jams at the counter.", useModel: true }, "t");
  assert.match(s.message, /model unavailable/);
  assert.equal(s.desk.items.at(-1)!.evidence.length, 1);
});
