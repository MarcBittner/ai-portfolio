import { beforeAll, describe, expect, test } from "bun:test";
import { runAgent, type Event } from "../src/agent.ts";
import { openDb, accounts, type Db } from "../src/db.ts";
import { evaluate } from "../src/eval.ts";
import { mcp } from "../src/mcp.ts";
import { parsePlan } from "../src/plan.ts";

let db: Db;
beforeAll(async () => { db = await openDb(); });

const ask = async (message: string, chat: Parameters<typeof runAgent>[0]["chat"] = null) => {
  const events: Event[] = [];
  await runAgent({ db, chat }, { tenant: "t_ledgerly", message, useModel: Boolean(chat), visitor: "t" }, (e) => events.push(e));
  return events;
};
const answer = (events: Event[]) => events.map((e) => (e.type === "delta" ? e.text : "")).join("");

describe("agent", () => {
  test("eval gate passes", async () => {
    for (const row of await evaluate(db)) expect([row.class, row.passed]).toEqual([row.class, row.total]);
  });
  test("row-level security hides other tenants even without a filter", async () => {
    const rows = await db.asTenant("t_orbit", (tx) => tx.select().from(accounts));
    expect(rows.map((r) => r.name)).toEqual(["Bluepeak Studios"]);
  });
  test("business case numbers come from code", async () => {
    expect(answer(await ask("Build a business case for Northwind"))).toContain("$237,600 vs price $69,120 (3.4x)");
  });
  test("the playbook entry follows the account signal, not the wording", async () => {
    expect(answer(await ask("Build a business case for expanding Northwind"))).toContain("Expansion trigger");
  });
  test("an invented number from the model is rejected", async () => {
    const events = await ask("Build a business case for Northwind", async (system) => ({
      text: system.includes("JSON") ? '{"tools":["build_business_case"]}' : "ROI is 99x.", tier: "free", label: "stub",
    }));
    expect(answer(events)).not.toContain("99x");
    expect(events.at(-1)).toMatchObject({ type: "done", note: expect.stringContaining("rejected") });
  });
  test("a model that proposes an email nobody asked for is blocked", async () => {
    const events = await ask("Tell me about Cascade", async () => ({ text: '{"tools":["draft_followup"]}', tier: "free", label: "stub" }));
    expect(events[0]).toMatchObject({ blocked: ["draft_followup"] });
    expect(events.some((e) => e.type === "approval")).toBe(false);
  });
  test("a dead gateway still answers and says so", async () => {
    const events = await ask("Tell me about Cascade", async () => { throw new Error("down"); });
    expect(events.at(-1)).toMatchObject({ note: expect.stringContaining("busy or too slow") });
    expect(answer(events)).toContain("38% used");
  });
  test("unknown tools in a model plan are rejected", () => {
    expect(parsePlan('{"tools":["delete_account"]}')).toBeNull();
    expect(parsePlan("no json")).toBeNull();
  });
  test("MCP lists only read tools and scopes calls to the tenant", async () => {
    const list: any = await mcp(db, "t_orbit", { id: 1, method: "tools/list" });
    expect(list.result.tools.map((t: any) => t.name)).not.toContain("draft_followup");
    const call: any = await mcp(db, "t_orbit", { id: 2, method: "tools/call", params: { name: "lookup_account", arguments: { account: "Northwind Freight" } } });
    expect(call.result.isError).toBe(true);
  });
});
