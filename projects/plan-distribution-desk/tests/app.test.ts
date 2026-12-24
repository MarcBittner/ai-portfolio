import pg from "pg";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { buildApp } from "../src/app.js";
import { Store, type RequestRow } from "../src/store.js";

const url = process.env.DATABASE_URL ?? "postgresql://postgres@localhost:5432/postgres";
let reply = '{"type":"loan","amount":5000,"reason":null,"delivery":null}';
const store = new Store(url, async () => ({ text: reply, tier: "test", tokens: 10 }));
const app = buildApp(store);
const as = (role: string, visitor = `t-${Date.now()}`) => ({ "x-role": role, "x-visitor": visitor });
const h = as("services");

beforeAll(() => store.init());
afterAll(() => store.close());

const list = async (headers = h) => (await app.inject({ url: "/api/requests", headers })).json() as RequestRow[];
const post = (url: string, headers: Record<string, string>, payload?: object) => app.inject({ method: "POST", url, headers, payload });

describe("desk", () => {
  it("seeds a queue with all four routes and stores masked text", async () => {
    const rows = await list();
    expect(new Set(rows.map((r) => r.route)).size).toBe(4);
    expect(JSON.stringify(rows)).not.toContain("900-12-4471");
  });

  it("finds the plan section by vector and keyword search", async () => {
    const borrow = await store.search("How much can I borrow if I paid off a loan this year?");
    expect(borrow.map((c) => c.id)).toContain("7.3");
    expect((await store.search("how much is withheld for tax on a cash payment"))[0].id).toBe("10.3");
  });

  it("uses a model reading that passes, and holds one that disagrees", async () => {
    const a = await post("/api/requests", h, { participant: "P-1041", message: "A $5,000 loan please." });
    const first = (await list()).find((r) => r.id === a.json().id)!;
    expect(first.result.readBy).toBe("model");
    expect(first.route).toBe("Ready to approve");
    reply = '{"type":"in_service","amount":5000}';
    const b = await post("/api/requests", h, { participant: "P-1210", message: "A $5,000 loan please." });
    expect((await list()).find((r) => r.id === b.json().id)!.route).toBe("Compliance review");
    expect((await post(`/api/requests/${b.json().id}/approve`, h)).statusCode).toBe(403);
    expect((await post(`/api/requests/${b.json().id}/approve`, as("compliance", h["x-visitor"]))).statusCode).toBe(200);
  });

  it("refuses approval while information is missing, whoever asks", async () => {
    const grace = (await list()).find((r) => r.participant === "P-1102")!;
    expect((await post(`/api/requests/${grace.id}/approve`, h)).statusCode).toBe(403);
    reply = "not json";
    const c = await post("/api/requests", h, { participant: "P-1264", message: "I left the company. What happens to my money?" });
    const r = await post(`/api/requests/${c.json().id}/approve`, as("compliance", h["x-visitor"]));
    expect(r.statusCode).toBe(409);
  });

  it("gives the auditor no names and no writes", async () => {
    const auditor = as("auditor", h["x-visitor"]);
    expect((await list(auditor))[0].name).toBe("Name hidden");
    expect((await post("/api/reset", auditor)).statusCode).toBe(403);
  });

  it("chains the audit log and refuses updates", async () => {
    const res = (await app.inject({ url: "/api/audit", headers: h })).json();
    expect(res.check.ok).toBe(true);
    expect(res.alteredCopy).toMatchObject({ ok: false, brokenAt: 2 });
    const client = new pg.Client({ connectionString: url });
    await client.connect();
    await expect(client.query("update audit set hash='x'")).rejects.toThrow("cannot be updated");
    await client.end();
  });

  it("exposes read-only MCP tools", async () => {
    const tools = (await post("/mcp", h, { jsonrpc: "2.0", id: 1, method: "tools/list" })).json();
    expect(tools.result.tools.map((t: { name: string }) => t.name)).toEqual(["search_plan_document", "list_requests"]);
    const out = (await post("/mcp", h, { jsonrpc: "2.0", id: 2, method: "tools/call", params: { name: "list_requests" } })).json();
    expect(out.result.content[0].text).not.toContain("Whitfield");
  });
});
