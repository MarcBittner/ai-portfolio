import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import { after, before, test } from "node:test";
import { agentTools } from "../src/agent-tools.ts";
import { runEval } from "../src/eval.ts";
import { review } from "../src/review.ts";
import { canary } from "../src/rollout.ts";
import { BASE, CONSUMERS, SAMPLES } from "../src/samples.ts";
import { server } from "../src/server.ts";

const run = (i: number) => review(BASE, SAMPLES[i].spec, SAMPLES[i].description, CONSUMERS);
let url = "";
before(async () => {
  delete process.env.LLM_GATEWAY_URL;
  await new Promise<void>((done) => server.listen(0, done));
  url = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
});
after(() => server.close());

const post = async (path: string, body: unknown) => {
  const res = await fetch(url + path, { method: "POST", body: typeof body === "string" ? body : JSON.stringify(body) });
  return { status: res.status, body: (await res.json()) as any };
};

test("a rename names only the teams that read the old field or open accounts", () => {
  const r = run(0);
  assert.equal(r.verdict, "migrate-first");
  assert.deepEqual(r.impact.map((i) => i.team), ["Statements and notices", "Online banking web"]);
});

test("the disguised change is blocked and its claim is flagged", () => {
  const r = run(1);
  assert.equal(r.verdict, "blocked");
  assert.ok(r.injection && r.claimConflict);
  assert.ok(r.impact.some((i) => i.team === "Mobile app"));
});

test("the additive change ships", () => assert.equal(run(2).verdict, "ship"));

test("a bad region rolls back and later regions never start", () => {
  assert.deepEqual(canary({ "centralus": 0.021 }).map((s) => s.action), ["promoted", "promoted", "rolled-back", "not-started"]);
});

test("destructive agent tools need approval", () => {
  assert.equal(agentTools(BASE).find((t) => t.name === "close_account")?.needsHumanApproval, true);
});

test("eval gate passes", () => assert.deepEqual(runEval().failures, []));

test("API: a blocked change cannot be approved or turned into tools", async () => {
  const input = { spec: SAMPLES[1].spec, description: SAMPLES[1].description };
  assert.equal((await post("/api/approve", { ...input, approver: "a" })).body.approved, false);
  assert.deepEqual((await post("/api/agent-tools", input)).body.tools, []);
});

test("API: notice falls back honestly without a model, bad input is a 400", async () => {
  const n = await post("/api/notice", { spec: SAMPLES[0].spec });
  assert.equal(n.body.source, "template");
  assert.equal((await post("/api/review", "{nope")).status, 400);
  assert.equal((await post("/api/review", { spec: {} })).status, 400);
  assert.equal((await post("/api/review", { spec: { paths: { "/x": { get: { parameters: 5 } } } } })).status, 400);
});
