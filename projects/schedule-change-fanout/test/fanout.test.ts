import assert from "node:assert/strict";
import { test } from "node:test";
import { CONSUMERS, Desk, MAX_ATTEMPTS, Rejected } from "../src/desk.ts";
import { server } from "../src/server.ts";

const count = (d: Desk) => d.state().totals.messages;
const drain = (d: Desk) => {
  for (let i = 0; i < 20 && d.work().processed; i++);
};
const rows = (d: Desk) => d.state().deliveries as { event_seq: number; consumer: string; status: string; attempts: number; note: string }[];

test("a change writes the event and sends nothing until the workers run", () => {
  const d = new Desk();
  d.move(1, "Elm Street", "Sat 15:00");
  assert.equal(d.state().totals.unpublished, 1);
  assert.equal(count(d), 0);
  d.work();
  assert.equal(count(d), 30);
  assert.equal(rows(d).length, CONSUMERS.length);
});

test("redelivered events send no second message", () => {
  const d = new Desk();
  d.move(1, "Elm Street", "Sat 15:00");
  drain(d);
  d.redeliver();
  drain(d);
  assert.equal(count(d), 30);
  assert.equal(d.state().totals.duplicatesSuppressed, 30);
});

test("a dead provider holds only its own channel, then dead letters and replays", () => {
  const d = new Desk();
  d.setProvider("push", false);
  d.cancel(1);
  d.work();
  const others = count(d);
  assert.ok(others > 0 && others < 30);
  drain(d);
  const push = rows(d).find((r) => r.consumer === "notify-push")!;
  assert.equal(push.status, "dead");
  assert.equal(push.attempts, MAX_ATTEMPTS);
  d.setProvider("push", true);
  d.replayDead();
  drain(d);
  assert.equal(count(d), 30);
});

test("a retry of an overtaken change is not sent", () => {
  const d = new Desk();
  d.setProvider("push", false);
  d.move(1, "Elm Street", "Sat 15:00");
  d.work();
  d.cancel(1);
  d.setProvider("push", true);
  drain(d);
  const stale = rows(d).find((r) => r.consumer === "notify-push" && r.event_seq === 1)!;
  assert.match(stale.note, /superseded/);
  const bodies = (d.db.prepare("SELECT m.body FROM messages m JOIN members mb ON mb.id = m.member_id WHERE mb.channel = 'push'").all() as { body: string }[]);
  assert.ok(bodies.every((b) => b.body.includes("cancelled")));
});

test("moving onto a busy field is reported and the feed follows", () => {
  const d = new Desk();
  d.move(1, "Riverside 2", "Sat 09:00");
  drain(d);
  assert.equal(d.state().conflicts.length, 1);
  const game = d.state().games[0] as { field: string; feed_field: string };
  assert.equal(game.feed_field, game.field);
});

test("rejected changes leave no event behind", () => {
  const d = new Desk();
  d.cancel(1);
  assert.throws(() => d.cancel(1), Rejected);
  assert.throws(() => d.move(2, "Nowhere", "Sat 09:00"), Rejected);
  assert.equal(d.state().totals.events, 1);
});

test("the HTTP API keeps each session to itself", async () => {
  await new Promise<void>((resolve) => server.listen(0, resolve));
  const base = `http://127.0.0.1:${(server.address() as { port: number }).port}`;
  const post = (path: string, session: string, payload = {}) =>
    fetch(base + path, { method: "POST", headers: { "x-session": session }, body: JSON.stringify(payload) });
  try {
    assert.equal((await post("/api/cancel", "a", { gameId: 1 })).status, 200);
    assert.equal((await post("/api/cancel", "a", { gameId: 1 })).status, 409);
    assert.equal((await post("/api/cancel", "b", { gameId: 1 })).status, 200);
    assert.equal((await fetch(base + "/health")).status, 200);
  } finally {
    server.close();
  }
});

test("a full rainout cancels all eight games and reaches every member once", () => {
  const d = new Desk();
  assert.equal(d.rainout("*").length, 8);
  drain(d);
  assert.equal(count(d), 240);
});
