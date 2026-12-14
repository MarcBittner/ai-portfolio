import { afterAll, beforeAll, expect, test } from "bun:test";

let server: ReturnType<typeof Bun.serve>;
let base: string;
beforeAll(async () => {
  process.env.STEP_PAUSE_MS = "0";
  const mod = (await import("../src/server.ts")).default;
  server = Bun.serve({ ...mod, port: 0 });
  base = `http://localhost:${server.port}`;
});
afterAll(() => server.stop(true));

const post = (key: string | null, body: object) =>
  fetch(`${base}/api/jobs`, { method: "POST", headers: { "content-type": "application/json", ...(key ? { "idempotency-key": key } : {}) }, body: JSON.stringify(body) });

async function waitDone(id: number) {
  for (let i = 0; i < 100; i++) {
    const v = await (await fetch(`${base}/api/jobs/${id}`)).json();
    if (v.status === "done" || v.status === "failed") return v;
    await new Promise((r) => setTimeout(r, 20));
  }
  throw new Error("job did not finish");
}

test("health and strict CSP", async () => {
  const res = await fetch(`${base}/health`);
  expect(res.status).toBe(200);
  expect(res.headers.get("content-security-policy")).not.toContain("unsafe");
});

test("a job needs an Idempotency-Key", async () => {
  expect((await post(null, { trackId: "night-drive", op: "preview" })).status).toBe(400);
});

test("audio is not served before a job renders it", async () => {
  expect((await fetch(`${base}/audio/glass-hats/hats.wav`)).status).toBe(404);
});

test("job, replay, then Range and ETag delivery", async () => {
  const first = await post("srv-1", { trackId: "night-drive", op: "separate" });
  expect(first.status).toBe(202);
  const { id } = await first.json();
  const replay = await post("srv-1", { trackId: "night-drive", op: "separate" });
  expect(replay.status).toBe(200);
  expect((await replay.json()).replayed).toBe(true);
  expect((await waitDone(id)).status).toBe("done");

  const url = `${base}/audio/night-drive/bass.wav`;
  const full = await fetch(url);
  expect(full.status).toBe(200);
  expect(full.headers.get("cache-control")).toContain("immutable");
  const tag = full.headers.get("etag")!;
  const part = await fetch(url, { headers: { range: "bytes=0-99" } });
  expect(part.status).toBe(206);
  expect((await part.arrayBuffer()).byteLength).toBe(100);
  expect((await fetch(url, { headers: { "if-none-match": tag } })).status).toBe(304);
  expect((await fetch(url, { headers: { range: "bytes=99999999-" } })).status).toBe(416);

  const cost = await (await fetch(`${base}/api/cost`)).json();
  expect(cost.delivery.gets).toBe(3);
});
