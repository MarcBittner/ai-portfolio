import assert from "node:assert/strict";
import { createServer } from "node:http";
import { test } from "node:test";
import { bucket, evaluate, FlagStore, HISTORY } from "../src/flags";
import { SdkClient, type Applied } from "../src/sdk";
import { createStream } from "../src/stream";

const flag = { key: "f", name: "F", enabled: true, percent: 30 };

async function until(condition: () => boolean, ms = 5000): Promise<void> {
  const end = Date.now() + ms;
  while (!condition()) {
    if (Date.now() > end) throw new Error("timed out");
    await new Promise((r) => setTimeout(r, 10));
  }
}

test("rollout is stable per user and only grows as the percentage grows", () => {
  const users = Array.from({ length: 2000 }, (_, i) => `u${i}`);
  const at = (percent: number) => new Set(users.filter((u) => evaluate({ ...flag, percent }, u) === "on"));
  const small = at(20);
  const large = at(60);
  assert.ok([...small].every((u) => large.has(u)));
  assert.ok(Math.abs(small.size / users.length - 0.2) < 0.03);
  assert.equal(at(0).size, 0);
  assert.equal(at(100).size, users.length);
  assert.equal(bucket("f", "u1"), bucket("f", "u1"));
  assert.equal(evaluate({ ...flag, enabled: false, percent: 100 }, "u1"), "off");
});

test("replay covers exactly what was missed, otherwise asks for a snapshot", () => {
  const s = new FlagStore([flag], "e1");
  s.update("f", { percent: 40 });
  s.update("f", { percent: 50 });
  assert.deepEqual(s.since("e1:1")?.map((c) => c.version), [2]);
  assert.deepEqual(s.since("e1:2"), []);
  assert.equal(s.since(undefined), null);
  assert.equal(s.since("other:1"), null);
  assert.equal(s.since("e1:9"), null);
  for (let i = 0; i < HISTORY; i++) s.update("f", { percent: 10 });
  assert.equal(s.since("e1:1"), null);
  assert.throws(() => s.update("f", { percent: 101 }), RangeError);
  assert.throws(() => s.update("nope", {}), RangeError);
});

test("a client that was cut off receives the missed changes over a real stream", async () => {
  const store = new FlagStore([flag], "e1");
  const server = createServer(createStream(() => store));
  await new Promise<void>((r) => server.listen(0, "127.0.0.1", r));
  const applied: Applied[] = [];
  const address = server.address() as { port: number };
  const client = new SdkClient(`http://127.0.0.1:${address.port}/`, (a) => applied.push(a));
  client.connect();
  await until(() => client.flags.size === 1);
  store.update("f", { percent: 40 });
  await until(() => client.version === 1);
  client.cut(100);
  store.update("f", { percent: 70 });
  store.update("f", { enabled: false });
  assert.equal(client.version, 1);
  await until(() => client.version === 3);
  assert.deepEqual(applied.map((a) => [a.version, a.replay]), [[1, false], [2, true], [3, true]]);
  assert.equal(client.flags.get("f")?.enabled, false);
  client.stop();
  server.closeAllConnections();
  server.close();
});
