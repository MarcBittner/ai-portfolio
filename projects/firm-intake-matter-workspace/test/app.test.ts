import { test } from "node:test";
import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import { buildServer } from "../src/app";
import type { Chat } from "../src/llm";
import { deadlineFor, extractByRules, mergeModel } from "../src/rules";

const down: Chat = async () => {
  throw new Error("no model was available");
};

async function boot(chat: Chat = down) {
  const server = buildServer(chat);
  await new Promise<void>((r) => server.listen(0, "127.0.0.1", r));
  const base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  const call = async (token: string, path: string, body?: unknown) => {
    const res = await fetch(base + path, { method: body === undefined ? "GET" : "POST", headers: { authorization: `Bearer ${token}`, "content-type": "application/json" }, body: body === undefined ? undefined : JSON.stringify(body) });
    return { status: res.status, json: (await res.json()) as any };
  };
  return { call, close: () => server.close() };
}

const PARTNER = "demo-harbor-partner";
const PARALEGAL = "demo-harbor-paralegal";
const RIDGE = "demo-ridgeline-partner";
const CONFLICT_MSG = "My name is Alan Brooks. I am suing Northgate Dental Group for a breach of our supplier agreement on 2026-03-02.";

test("rules extract client, adverse, type and date", () => {
  const x = extractByRules("Hello, my name is Rosa Delgado. I slipped on a wet floor on 2026-11-20. I want to sue Pinecrest Mall Operators. Call me.");
  assert.equal(x.client, "Rosa Delgado");
  assert.equal(x.adverse, "Pinecrest Mall Operators");
  assert.equal(x.matterType, "Personal injury");
  assert.equal(x.incidentDate, "2026-11-20");
});

test("deadline is computed from the matter type and flags a passed date", () => {
  const d = deadlineFor("Employment", "2025-12-20", new Date("2026-12-14T00:00:00Z"));
  assert.equal(d?.date, "2026-12-20");
  assert.equal(d?.daysLeft, 6);
  assert.equal(deadlineFor("Employment", "2024-01-01", new Date("2026-12-14T00:00:00Z"))!.daysLeft < 0, true);
  assert.equal(deadlineFor(null, "2025-12-20"), null);
});

test("a model reply fills gaps but cannot invent a matter type", () => {
  const base = extractByRules("My name is Rosa Delgado. Something happened.");
  const m = mergeModel(base, 'noise {"client":null,"adverse":"Acme Corp","matterType":"Piracy","incidentDate":"2026-01-05"} noise');
  assert.equal(m.client, "Rosa Delgado");
  assert.equal(m.adverse, "Acme Corp");
  assert.equal(m.matterType, null);
  assert.equal(m.incidentDate, "2026-01-05");
  assert.throws(() => mergeModel(base, "no json here"));
});

test("requests without a valid token are refused", async () => {
  const s = await boot();
  try {
    assert.equal((await s.call("nope", "/api/matters")).status, 401);
  } finally { s.close(); }
});

test("conflict is found inside one firm only, and the other firm never sees its data", async () => {
  const s = await boot();
  try {
    const a = await s.call(PARTNER, "/api/intakes", { text: CONFLICT_MSG });
    assert.equal(a.status, 200);
    assert.equal(a.json.conflicts.length, 1);
    assert.equal(a.json.conflicts[0].party, "Northgate Dental Group");
    assert.match(a.json.engine, /built-in rules/);
    const b = await s.call(RIDGE, "/api/intakes", { text: CONFLICT_MSG });
    assert.equal(b.json.conflicts.length, 0);
    assert.equal((await s.call(RIDGE, "/api/intakes")).json.length, 1);
    assert.equal((await s.call(RIDGE, "/api/matters/M-1001")).status, 404);
    assert.equal((await s.call(RIDGE, `/api/intakes/${a.json.id}/approve`, {})).status, 404);
  } finally { s.close(); }
});

test("approval needs a partner, and a conflict needs a written reason", async () => {
  const s = await boot();
  try {
    const a = await s.call(PARTNER, "/api/intakes", { text: CONFLICT_MSG });
    assert.equal((await s.call(PARALEGAL, `/api/intakes/${a.json.id}/approve`, { override: "long enough reason" })).status, 403);
    assert.equal((await s.call(PARTNER, `/api/intakes/${a.json.id}/approve`, {})).status, 409);
    const ok = await s.call(PARTNER, `/api/intakes/${a.json.id}/approve`, { override: "Northgate consented in writing" });
    assert.equal(ok.status, 200);
    assert.match(ok.json.matterId, /^M-/);
    assert.equal((await s.call(PARTNER, `/api/intakes/${a.json.id}/approve`, { override: "Northgate consented in writing" })).status, 409);
    const audit = (await s.call(PARTNER, "/api/audit")).json as { action: string }[];
    assert.ok(audit.some((r) => r.action === "intake.approved.conflict-override"));
  } finally { s.close(); }
});

test("a model that answers is used and labelled", async () => {
  const chat: Chat = async () => ({ text: '{"client":"Rosa Delgado","adverse":"Pinecrest Mall Operators","matterType":"Personal injury","incidentDate":"2026-11-20"}', label: "test-model" });
  const s = await boot(chat);
  try {
    const r = await s.call(PARTNER, "/api/intakes", { text: "She fell in a lobby and wants a lawyer, details to follow soon." });
    assert.equal(r.json.engine, "model: test-model");
    assert.equal(r.json.extracted.adverse, "Pinecrest Mall Operators");
    assert.equal((await s.call(PARTNER, "/api/intakes", { text: "short" })).status, 400);
  } finally { s.close(); }
});
