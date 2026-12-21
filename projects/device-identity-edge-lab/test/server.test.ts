import { test } from "node:test";
import assert from "node:assert/strict";
import { createServer } from "node:http";
import { handle } from "../src/server.ts";

test("served SDK is plain JavaScript and identify round-trips the cookie", async () => {
  const srv = createServer(handle);
  await new Promise<void>((r) => srv.listen(0, r));
  const base = `http://127.0.0.1:${(srv.address() as { port: number }).port}`;
  try {
    const { path } = (await (await fetch(`${base}/api/edge/path?customer=demo-site`)).json()) as { path: string };
    const js = await (await fetch(base + path + "/sdk.js")).text();
    assert.ok(js.includes("export async function identify") && !js.includes("interface IdentityReport"));
    const first = await fetch(`${base}${path}/identify?mode=first-party`);
    const cookie = first.headers.get("set-cookie")!.split(";")[0];
    const id1 = ((await first.json()) as { id: string }).id;
    const second = await fetch(`${base}${path}/identify`, { headers: { cookie } });
    assert.equal(((await second.json()) as { id: string }).id, id1);
    assert.equal((await fetch(`${base}/p/zzzzzzzzzzzz/identify`)).status, 404);
    assert.equal((await fetch(`${base}/health`)).status, 200);
  } finally {
    srv.close();
  }
});
