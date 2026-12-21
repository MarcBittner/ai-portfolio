import test from "node:test";
import assert from "node:assert/strict";
import { createGraph } from "../src/graph.js";
import { createEngine } from "../src/engine.js";
import { makeGraphCall } from "../src/client.js";
import { issueToken, sign, verify } from "../src/jwt.js";

function setup() {
  const graph = createGraph();
  const transport = async (method, path, headers, body) => {
    if (path === "/auth/token") {
      const r = issueToken(body);
      return { status: r.error ? 400 : 200, body: r };
    }
    return graph.handle({ method, headers }, path, body);
  };
  return { graph, engine: createEngine({ graphCall: makeGraphCall(transport) }) };
}

test("small expense is auto-approved and recorded without a human step", async () => {
  const { engine, graph } = setup();
  const { run } = await engine.start("expense", { requester: "alex", title: "Lunch", amount: 120 });
  assert.equal(run.status, "done");
  assert.equal(run.outcome, "auto-approved");
  assert.equal(graph.items[0].fields.Status, "auto-approved");
  assert.equal(graph.messages.length, 0);
});

test("mid-size expense waits for the manager, and finance cannot decide it", async () => {
  const { engine, graph } = setup();
  const { run } = await engine.start("expense", { requester: "alex", title: "Travel", amount: 1800 });
  assert.equal(run.status, "waiting");
  assert.equal(graph.messages[0].channelId, "managers");
  assert.equal((await engine.decide(run.id, "approve", "raj")).status, 403);
  const ok = await engine.decide(run.id, "approve", "mia");
  assert.equal(ok.run.outcome, "approved");
  assert.equal(graph.items[0].fields.Status, "approved");
});

test("a requester cannot approve their own request", async () => {
  const { engine } = setup();
  const { run } = await engine.start("access", { requester: "mia", title: "Admin", amount: 3 });
  assert.equal((await engine.decide(run.id, "approve", "mia")).status, 403);
});

test("reminder fires at the deadline and escalation lets the director decide", async () => {
  const { engine, graph } = setup();
  const { run } = await engine.start("expense", { requester: "alex", title: "Travel", amount: 1800 });
  await engine.tick(23);
  assert.equal(graph.messages.length, 1);
  await engine.tick(1);
  assert.match(graph.messages[1].body.content, /Reminder/);
  assert.equal((await engine.decide(run.id, "approve", "dana")).status, 403);
  await engine.tick(24);
  assert.match(graph.messages[2].body.content, /Escalated to director/);
  assert.equal((await engine.decide(run.id, "reject", "dana")).run.outcome, "rejected");
  assert.match(graph.messages.at(-1).body.content, /Declined/);
});

test("a decided run cannot be decided twice", async () => {
  const { engine } = setup();
  const { run } = await engine.start("expense", { requester: "alex", title: "Travel", amount: 1800 });
  await engine.decide(run.id, "reject", "mia");
  assert.equal((await engine.decide(run.id, "approve", "mia")).status, 409);
});

test("invalid input is rejected before a run exists", async () => {
  const { engine } = setup();
  assert.match((await engine.start("expense", { requester: "alex", title: " ", amount: 5 })).error, /title/);
  assert.match((await engine.start("expense", { requester: "alex", title: "x", amount: -1 })).error, /amount/);
  assert.equal(engine.runs.length, 0);
});

test("graph rejects missing, tampered, expired and under-scoped tokens", () => {
  const { graph } = setup();
  const call = (token) => graph.handle({ method: "POST", headers: token ? { authorization: `Bearer ${token}` } : {} }, "/graph/v1.0/teams/t/channels/c/messages", { body: { content: "x" } });
  assert.equal(call("").status, 401);
  const good = sign({ scp: "ChatMessage.Send" });
  assert.equal(call(good).status, 201);
  assert.equal(call(good.slice(0, -2) + "xx").status, 401);
  assert.equal(call(sign({ scp: "ChatMessage.Send" }, 1000, 60)).status, 401);
  assert.equal(call(sign({ scp: "Sites.ReadWrite.All" })).status, 403);
});

test("token endpoint refuses scopes a client was not granted", () => {
  assert.equal(issueToken({ client_id: "flow-runtime", client_secret: "demo-secret", scope: "Mail.Send" }).error, "invalid_scope");
  assert.equal(issueToken({ client_id: "flow-runtime", client_secret: "nope", scope: "ChatMessage.Send" }).error, "invalid_client");
  assert.equal(verify(issueToken({ client_id: "flow-runtime", client_secret: "demo-secret", scope: "ChatMessage.Send" }).access_token).ok, true);
});
