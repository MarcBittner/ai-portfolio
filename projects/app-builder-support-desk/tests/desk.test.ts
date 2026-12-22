import assert from "node:assert/strict";
import { test } from "node:test";
import { buildServer } from "../src/server/app.js";
import { runChecks } from "../src/server/checks.js";
import { TICKETS } from "../src/server/tickets.js";

for (const ticket of TICKETS) {
  test(`${ticket.id}: the shipped file fails and the suggested fix passes`, async () => {
    assert.equal((await runChecks(ticket.id, ticket.broken)).passed, false);
    const fixed = await runChecks(ticket.id, ticket.suggestedFix);
    assert.deepEqual(fixed.checks.filter((c) => !c.pass), []);
  });
}

test("a hard-coded user id does not pass the leak check", async () => {
  const result = await runChecks("T-1041", "SELECT client, service, starts_at FROM bookings WHERE client_id = 1 ORDER BY starts_at");
  assert.equal(result.passed, false);
});

test("writes are refused and a runaway query is stopped", async () => {
  assert.equal((await runChecks("T-1043", "DELETE FROM tasks")).passed, false);
  const forever = "WITH x(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM x) SELECT count(*) AS title FROM x";
  const result = await runChecks("T-1043", forever);
  assert.equal(result.passed, false);
  assert.match(result.checks[0].detail, /too long/);
});

test("a ticket resolves only after green checks, and its rule joins the prompt", async () => {
  const server = buildServer("unused").listen(0);
  const { port } = server.address() as { port: number };
  const call = async (path: string, payload?: unknown, session = "test-session-1") => {
    const res = await fetch(`http://127.0.0.1:${port}${path}`, {
      method: payload ? "POST" : "GET",
      headers: { "x-session": session },
      body: payload ? JSON.stringify(payload) : undefined,
    });
    return { status: res.status, data: (await res.json()) as any };
  };
  try {
    const reply = "Fixed it, please publish the latest version.";
    assert.equal((await call("/api/tickets/T-1043/resolve", { reply, addRule: true })).status, 409);
    const run = await call("/api/tickets/T-1043/run", { source: TICKETS[2].suggestedFix });
    assert.equal(run.data.status, "verified");
    assert.equal((await call("/api/tickets/T-1043/resolve", { reply, addRule: true })).data.status, "resolved");
    assert.equal((await call("/api/desk")).data.rules.length, 1);
    assert.equal((await call("/api/desk", undefined, "another-visitor")).data.rules.length, 0);
  } finally {
    server.close();
  }
});
