import assert from "node:assert/strict";
import { test } from "node:test";
import { setTimeout as sleep } from "node:timers/promises";
import { createApi } from "../src/api.js";

function visitor(api: ReturnType<typeof createApi>, cookie = "") {
  const call = async (path: string, body?: unknown) => {
    const res = await api.request(path, {
      method: body ? "POST" : "GET",
      headers: cookie ? { cookie } : {},
      body: body ? JSON.stringify(body) : undefined,
    });
    cookie = res.headers.get("set-cookie")?.split(";")[0] ?? cookie;
    return { status: res.status, data: (await res.json()) as any };
  };
  const finish = async (id: string, seen: any[] = []) => {
    for (;;) {
      const { data } = await call(`/api/run/${id}`);
      seen.push(data);
      if (data.state !== "waiting" && data.state !== "running") return data;
      await sleep(20);
    }
  };
  return { call, finish, cookie: () => cookie };
}
const load = { app: "report-export", limits: {} };

test("a second run waits its turn, starts by itself, and both finish", async () => {
  const api = createApi({ runMs: 300 });
  const [a, b] = [visitor(api), visitor(api)];
  const first = await a.call("/api/run", load);
  const second = await b.call("/api/run", load);
  assert.deepEqual([first.status, second.status], [202, 202]);
  const seenA: any[] = [];
  const seenB: any[] = [];
  const done = await Promise.all([a.finish(first.data.id, seenA), b.finish(second.data.id, seenB)]);
  assert.deepEqual(done.map((d) => d.state), ["done", "done"]);
  assert.deepEqual([seenB[0].state, seenB[0].ahead], ["waiting", 1]);
  assert.ok(seenA.some((s) => s.live?.on?.served > 0), "live counts never arrived");
});

test("two tabs of one visitor both get their own result", async () => {
  const a = visitor(createApi({ runMs: 200 }));
  await a.call("/api/state");
  const ids = [await a.call("/api/run", load), await a.call("/api/run", { ...load, app: "product-search" })].map((r) => r.data.id);
  assert.deepEqual((await Promise.all(ids.map((id) => a.finish(id)))).map((d) => d.result.app), ["report-export", "product-search"]);
});

test("a run that breaks says so and does not block the next one", async () => {
  let n = 0;
  const api = createApi({ load: async () => { if (n++ === 0) throw new Error("boom"); return {} as any; } });
  const a = visitor(api);
  const [x, y] = [await a.call("/api/run", load), await a.call("/api/run", load)];
  assert.equal((await a.finish(x.data.id)).state, "failed");
  assert.equal((await a.finish(y.data.id)).state, "done");
});

test("the queue is short, and reset gives the visitor's places back", async () => {
  let release = () => {};
  const gate = new Promise<void>((r) => (release = r));
  const api = createApi({ load: async () => { await gate; return {} as any; } });
  const people = Array.from({ length: 10 }, () => visitor(api));
  const statuses: number[] = [];
  for (const p of people) statuses.push((await p.call("/api/run", load)).status);
  assert.deepEqual(statuses, [...Array(9).fill(202), 409]);
  await people[5].call("/api/reset", {});
  assert.equal((await people[9].call("/api/run", load)).status, 202);
  release();
});

test("one visitor cannot fill the queue", async () => {
  let release = () => {};
  const gate = new Promise<void>((r) => (release = r));
  const a = visitor(createApi({ load: async () => { await gate; return {} as any; } }));
  const statuses: number[] = [];
  for (let i = 0; i < 4; i++) statuses.push((await a.call("/api/run", load)).status);
  assert.deepEqual(statuses, [202, 202, 202, 409]);
  release();
});

test("a reload brings the results back, other visitors do not see them, reset clears them", async () => {
  const api = createApi({ runMs: 200 });
  const [a, b] = [visitor(api), visitor(api)];
  await a.call("/api/deploy", { app: "report-export", useModel: false });
  const { data } = await a.call("/api/run", { ...load, limits: { memoryMb: 48 } });
  assert.equal((await a.call("/api/state")).data.job, data.id);
  assert.equal((await b.call(`/api/run/${data.id}`)).status, 404);
  await a.finish(data.id);
  const state = (await a.call("/api/state")).data;
  assert.equal(state.app, "report-export");
  assert.equal(state.run.limits.memoryMb, 48);
  assert.equal(state.job, undefined);
  assert.deepEqual((await b.call("/api/state")).data, {});
  await a.call("/api/reset", {});
  assert.deepEqual((await a.call("/api/state")).data, {});
});

test("a result that arrives after a reset is dropped", async () => {
  const a = visitor(createApi({ runMs: 200 }));
  await a.call("/api/deploy", { app: "report-export", useModel: false });
  const { data } = await a.call("/api/run", load);
  await a.call("/api/reset", {});
  assert.equal((await a.call(`/api/run/${data.id}`)).status, 404);
  await sleep(1200);
  assert.deepEqual((await a.call("/api/state")).data, {});
});

test("the number of visitors kept is capped, idle ones go first", async () => {
  const api = createApi({ maxVisitors: 2 });
  const [a, b, c] = [visitor(api), visitor(api), visitor(api)];
  for (const v of [a, b]) await v.call("/api/deploy", { app: "admin-helper" });
  await a.call("/api/state");
  await c.call("/api/state");
  assert.equal((await a.call("/api/state")).data.app, "admin-helper");
  assert.deepEqual((await b.call("/api/state")).data, {});
});

test("after a restart an old cookie gets a clear answer and a fresh start", async () => {
  const a = visitor(createApi({ runMs: 100 }), "visitor=00000000-0000-0000-0000-000000000000");
  const lost = await a.call("/api/run/old");
  assert.equal(lost.status, 404);
  assert.match(lost.data.error, /Press "Run the load test" again/);
  const { data } = await a.call("/api/run", load);
  assert.equal((await a.finish(data.id)).state, "done");
});

test("a reload during a second run does not show the first run's result", async () => {
  const a = visitor(createApi({ runMs: 200 }));
  await a.call("/api/deploy", { app: "report-export", useModel: false });
  await a.finish((await a.call("/api/run", load)).data.id);
  const second = await a.call("/api/run", load);
  const state = (await a.call("/api/state")).data;
  assert.deepEqual([state.run, state.job], [undefined, second.data.id]);
});
