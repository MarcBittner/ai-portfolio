import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import { after, before, test } from "node:test";
import pg from "pg";
import { createApp } from "../src/app.js";
import { seed } from "../src/db.js";

const pool = new pg.Pool({ connectionString: process.env.DATABASE_URL });
const server = createApp(pool, null, "dist/web");
let base = "";

before(async () => {
  await seed(pool);
  await new Promise<void>((r) => server.listen(0, r));
  base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
});
after(async () => { server.close(); await pool.end(); });

async function call(path: string, data?: unknown) {
  const res = await fetch(base + path, data === undefined ? {} : { method: "POST", body: JSON.stringify(data) });
  return { status: res.status, body: (await res.json()) as any };
}

test("draft, block a bad edit, approve an edit, see it in the results", async () => {
  const d = (await call("/api/drafts", { listingId: "alder", channel: "social", version: "v2" })).body;
  assert.equal(d.status, "review");
  const bad = await call(`/api/drafts/${d.id}/review`, { action: "approve", copy: { ...d.copy, caption: `${d.copy.caption} Great for kids.` } });
  assert.equal(bad.status, 422);
  const ok = await call(`/api/drafts/${d.id}/review`, { action: "approve", copy: { ...d.copy, caption: `${d.copy.caption} Coffee is on.` } });
  assert.equal(ok.body.status, "edited");
  assert.equal((await call(`/api/drafts/${d.id}/review`, { action: "reject", reason: "Too long" })).status, 409);
  const v2 = (await call("/api/state")).body.versions.find((v: any) => v.version === "v2");
  assert.equal(v2.drafted, 21);
  assert.equal(v2.edited, 6);
});

test("a product decision is saved and bad input is refused", async () => {
  assert.equal((await call("/api/ideas/1", { status: "Build", note: "first" })).status, 200);
  assert.equal((await call("/api/state")).body.ideas[0].status, "Build");
  assert.equal((await call("/api/drafts", { listingId: "nope", channel: "ad", version: "v1" })).status, 404);
  assert.equal((await call("/api/drafts", { listingId: "alder", channel: "fax", version: "v1" })).status, 422);
});
