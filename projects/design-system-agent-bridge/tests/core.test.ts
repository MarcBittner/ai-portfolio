import test from "node:test";
import assert from "node:assert/strict";
import { COMPONENTS, readiness, llmsTxt } from "../src/registry.js";
import { mapTree, nearestToken, findComponent } from "../src/figma.js";
import { SAMPLES } from "../src/samples.js";
import { rpc } from "../src/mcp.js";
import { ITEMS, rank } from "../src/feedback.js";

test("readiness lists the real gaps and a score below 100", () => {
  const r = readiness();
  assert.ok(r.score < 100 && r.score > 50);
  const tip = r.gaps.find((g) => g.component === "Tooltip")!;
  assert.deepEqual(tip.missing.sort(), ["a11y notes", "description", "usage example"].sort());
  assert.equal(readiness(COMPONENTS.filter((c) => c.name === "Button")).score, 100);
});

test("a deprecated component without a replacement is a gap", () => {
  const bad = [{ ...COMPONENTS[6], replacedBy: undefined }];
  assert.ok(readiness(bad).gaps[0].missing.includes("replacement for deprecated"));
});

test("clean sample maps with no findings", () => {
  const r = mapTree(SAMPLES.booking.tree);
  assert.equal(r.findings.length, 0);
  assert.match(r.jsx, /<Button theme="primary" size="large">/);
  assert.match(r.jsx, /<TextInput label="Zip code" \/>/);
});

test("drifted sample reports each kind and rewrites the deprecated button", () => {
  const r = mapTree(SAMPLES.checkout.tree);
  const kinds = r.findings.map((f) => f.kind).sort();
  assert.deepEqual(kinds, ["bad-prop", "deprecated", "token-drift", "token-drift", "unmapped"].sort());
  assert.match(r.jsx, /<Button theme="primary" size="large">/);
  assert.equal(r.findings.find((f) => f.kind === "bad-prop")!.fix, "secondary");
  assert.equal(r.findings.find((f) => f.message.startsWith("#0a9fd8"))!.fix, "color.brand.500");
});

test("figma names resolve through variants and aliases", () => {
  assert.equal(findComponent("Button/Primary/Large")?.name, "Button");
  assert.equal(findComponent("Dialog")?.name, "Modal");
  assert.equal(findComponent("Nope"), undefined);
  assert.equal(nearestToken("#ffffff").distance, 0);
});

test("mcp lists tools and answers calls, errors stay in-band", () => {
  assert.equal(rpc({ jsonrpc: "2.0", id: 1, method: "tools/list" }).result.tools.length, 5);
  const ok = rpc({ jsonrpc: "2.0", id: 2, method: "tools/call", params: { name: "get_component", arguments: { name: "button" } } });
  assert.equal(JSON.parse(ok.result.content[0].text).name, "Button");
  const bad = rpc({ jsonrpc: "2.0", id: 3, method: "tools/call", params: { name: "get_component", arguments: { name: "zzz" } } });
  assert.equal(bad.result.isError, true);
  assert.equal(rpc({ jsonrpc: "2.0", id: 4, method: "nope" }).error.code, -32601);
  assert.equal(rpc(null).error.code, -32600);
});

test("llms.txt flags the deprecated component", () => {
  assert.match(llmsTxt(), /PrimaryButton \(deprecated\).*use Button/);
});

test("ranking orders by impact per day and respects the budget", () => {
  const r = rank(ITEMS, 5);
  assert.equal(r.plan[0].id, "f1");
  assert.ok(r.daysUsed <= 5);
  assert.ok(r.plan.filter((p) => p.ship).every((p) => p.effortDays <= 5));
  assert.equal(rank(ITEMS, 1).plan.filter((p) => p.ship).length, 1);
});
