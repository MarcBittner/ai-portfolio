import assert from "node:assert/strict";
import { test } from "node:test";
import type { AddressInfo } from "node:net";
import { openDb } from "../src/db.ts";
import { createApp } from "../src/server.ts";
import { Service } from "../src/service.ts";

test("http: health, matches, allocate, advance, ask and error codes", async () => {
  const server = await createApp({
    service: new Service(await openDb({ charities: 800 })),
    chat: async () => ({ text: "", tier: "off", label: "none" }),
  });
  await new Promise<void>((r) => server.listen(0, "127.0.0.1", r));
  const base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  const j = async (p: string, method = "GET", body?: unknown) => {
    const r = await fetch(base + p, { method, body: body ? JSON.stringify(body) : undefined });
    return { status: r.status, body: await r.json() as any };
  };
  assert.equal((await j("/health")).status, 200);
  assert.ok((await j("/api/donations/3/matches")).body.length > 0);
  assert.equal((await j("/api/donations/999/matches")).status, 404);
  assert.equal((await j("/api/donations/3/allocate", "POST")).status, 200);
  assert.ok([200, 409].includes((await j("/api/donations/3/allocate", "POST")).status));
  const allocs = (await j("/api/donations/3/allocations")).body;
  assert.equal((await j(`/api/allocations/${allocs[0].id}/advance`, "POST")).body.status, "booked");
  assert.equal((await j("/api/ask", "POST", { q: "" })).status, 400);
  assert.equal((await j("/api/ask", "POST", { q: "pantry in Georgia" })).body.interpretedBy, "built-in rules");
  assert.equal((await j("/api/ask", "POST", { q: "x".repeat(9000) })).status, 413);
  server.close();
});
