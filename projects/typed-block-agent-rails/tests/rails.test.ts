import test from "node:test";
import assert from "node:assert/strict";
import { review, starter } from "../src/rails.js";
import { run, TASKS } from "../src/tasks.js";
import { handleRpc } from "../src/mcp.js";
import { rank, REQUESTS } from "../src/scope.js";

const all = { allowedTypes: ["event", "course", "discussion", "payment", "directory"] as never, maxOps: 3 };

test("unknown prop is refused at the block-schema gate", () => {
  const v = review(starter(), all, [{ op: "add", id: "e1", type: "event", props: { title: "x", date: "2026-12-20", seats: 5, price: 1 } }]);
  assert.equal(v.accepted, false);
  assert.ok(!v.accepted && v.gate === "block-schema" && v.issues.some((i) => i.code === "unknown_prop"));
});

test("a paid course cannot outlive its payment block", () => {
  const v = review(starter(), all, [{ op: "remove", id: "pay-1" }]);
  assert.ok(!v.accepted && v.gate === "invariants" && v.issues[0].code === "paid_without_payment");
});

test("scope gate stops an agent touching a block type outside its task", () => {
  const v = review(starter(), { allowedTypes: ["discussion"], maxOps: 2 }, [{ op: "remove", id: "pay-1" }]);
  assert.ok(!v.accepted && v.gate === "scope");
});

test("a refused change leaves the space untouched", () => {
  const s = starter();
  review(s, all, [{ op: "remove", id: "pay-1" }]);
  assert.equal(s.blocks.length, 3);
});

test("malformed ops are refused before anything is applied", () => {
  assert.ok(!review(starter(), all, "nope").accepted);
  assert.ok(!review(starter(), all, [{ op: "update", id: "ghost", props: {} }]).accepted);
});

test("every scripted task ends as the brief says", () => {
  const merged = Object.fromEntries(TASKS.map((t) => [t.id, run(t).merged]));
  assert.deepEqual(merged, { "paid-workshop": true, "remove-payments": true, "price-course": true });
  assert.equal(run(TASKS[0]).rounds.length, 3);
});

test("MCP: tools/list names the three tools and propose_change reports refusal as an error result", () => {
  const list = handleRpc({ jsonrpc: "2.0", id: 1, method: "tools/list" }) as { result: { tools: { name: string }[] } };
  assert.deepEqual(list.result.tools.map((t) => t.name), ["list_blocks", "get_space", "propose_change"]);
  const call = handleRpc({ jsonrpc: "2.0", id: 2, method: "tools/call", params: { name: "propose_change", arguments: { ops: [{ op: "remove", id: "pay-1" }] } } }) as { result: { isError: boolean } };
  assert.equal(call.result.isError, true);
  assert.equal((handleRpc({ jsonrpc: "2.0", id: 3, method: "nope" }) as { error: { code: number } }).error.code, -32601);
});

test("scope ranking spends the budget in score order and cuts what does not fit", () => {
  const r = rank(REQUESTS, 8);
  assert.equal(r[0].id, "r2");
  assert.deepEqual(r.filter((x) => x.take).map((x) => x.id), ["r2", "r3"]);
  assert.equal(r.find((x) => x.id === "r4")?.take, false);
});
