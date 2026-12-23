import { readFileSync, writeFileSync } from "node:fs";
import type { AddressInfo } from "node:net";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { runAgent, type Writer } from "../src/agent.js";
import { createApp } from "../src/app.js";
import { START_GUARDRAILS as G, START_PAGE, lowestPrice, type PageSpec } from "../src/domain.js";
import { checkRelease, passed } from "../src/gates.js";
import { render } from "../src/render.js";
import { canary } from "../src/sim.js";

const failing = (p: PageSpec) => checkRelease(p, START_PAGE, G).filter((c) => !c.ok).map((c) => c.id);

describe("release checks", () => {
  it("passes the starting page", () => expect(failing(START_PAGE)).toEqual([]));
  it("blocks a price under the margin floor or past the step limit", () =>
    expect(failing({ ...START_PAGE, price_cents: 2400 })).toEqual(["margin", "price_step"]));
  it("blocks health claims", () => expect(failing({ ...START_PAGE, headline: "Cures insomnia in one week" })).toEqual(["claims"]));
  it("blocks missing terms", () => expect(failing({ ...START_PAGE, terms: "" })).toEqual(["render"]));
  it("stops at the schema", () => expect(checkRelease({ headline: "x" }, START_PAGE, G).map((c) => c.id)).toEqual(["schema"]));
  it("finds the lowest passing price", () => expect(lowestPrice(G, 3400)).toBe(3100));
});

describe("rendering", () => {
  const golden = new URL("golden/start-page.html", import.meta.url);
  it("matches the golden file", () => {
    if (process.env.UPDATE_GOLDEN) writeFileSync(golden, render(START_PAGE));
    expect(render(START_PAGE)).toBe(readFileSync(golden, "utf8"));
  });
  it("escapes merchant and model text", () => expect(render({ ...START_PAGE, headline: "<script>x</script>" })).not.toContain("<script>"));
});

describe("agent loop", () => {
  it("fails on the first draft and passes once given the failures", async () => {
    const first = await runAgent("conversion", START_PAGE, G, undefined, "v");
    expect(passed(first.checks)).toBe(false);
    const second = await runAgent("conversion", START_PAGE, G, first.draft, "v");
    expect(passed(second.checks)).toBe(true);
    expect(second.draft.price_cents).toBe(3100);
  });
  it("rolls back a change that sells more but earns less, and keeps one that earns more", async () => {
    const cheaper = canary(START_PAGE, { ...START_PAGE, price_cents: 3100 }, 20);
    expect(cheaper.variant.conversion_pct).toBeGreaterThan(cheaper.control.conversion_pct);
    expect(cheaper.promote).toBe(false);
    const upsell = await runAgent("order_value", START_PAGE, G, undefined, "v");
    expect(canary(START_PAGE, upsell.draft, 20).promote).toBe(true);
  });
  it("drops model copy that makes a health claim or breaks the schema", async () => {
    const copy = { headline: "Cures insomnia tonight", subhead: "A subhead long enough", bullets: ["one", "two", "three"], cta: "Buy" };
    const claim: Writer = async () => ({ text: JSON.stringify(copy), label: "m" });
    expect((await runAgent("copy", START_PAGE, G, undefined, "v", claim)).source).toContain("health claim");
    const junk: Writer = async () => ({ text: "sure!", label: "m" });
    expect((await runAgent("copy", START_PAGE, G, undefined, "v", junk)).source).toContain("scripted");
    const good: Writer = async () => ({ text: `\`\`\`json\n${JSON.stringify({ ...copy, headline: "A quieter evening" })}\n\`\`\``, label: "m" });
    expect((await runAgent("copy", START_PAGE, G, undefined, "v", good)).draft.headline).toBe("A quieter evening");
  });
});

describe("HTTP and MCP", () => {
  const server = createApp().listen(0);
  let base = "";
  beforeAll(() => { base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`; });
  afterAll(() => { server.close(); });
  const call = async (path: string, body?: unknown, ws = "workspace-1", method = body ? "POST" : "GET") => {
    const res = await fetch(base + path, { method, headers: { "content-type": "application/json", "x-workspace-id": ws }, body: body ? JSON.stringify(body) : undefined });
    return { status: res.status, body: (await res.json()) as any };
  };
  const rpc = (name: string, args: object, ws: string) => call("/mcp", { jsonrpc: "2.0", id: 1, method: "tools/call", params: { name, arguments: args } }, ws);

  it("refuses to publish a failing draft", async () => {
    const res = await call("/api/publish", { draft: { ...START_PAGE, price_cents: 2000 } });
    expect(res.status).toBe(409);
    expect((await call("/api/state")).body.versions).toHaveLength(1);
  });
  it("keeps visitors apart and lets a merchant return to an old version", async () => {
    await call("/api/publish", { draft: { ...START_PAGE, upsell_price_cents: 2700 } }, "workspace-2");
    expect((await call("/api/state", undefined, "workspace-2")).body.live.n).toBe(2);
    expect((await call("/api/state")).body.live.n).toBe(1);
    expect((await call("/api/rollback", { version: 1 }, "workspace-2")).body.live.n).toBe(1);
  });
  it("replays an order with the same key", async () => {
    const body = { platform: "shopify", add_upsell: true, idempotency_key: "key-000001" };
    const a = await call("/api/orders", body);
    const b = await call("/api/orders", body);
    expect(b.body.ref).toBe(a.body.ref);
    expect(b.body.replayed).toBe(true);
  });
  it("lists tools and refuses agent publishing until the merchant allows it", async () => {
    const list = await call("/mcp", { jsonrpc: "2.0", id: 1, method: "tools/list" });
    expect(list.body.result.tools.map((t: any) => t.name)).toEqual(["get_funnel", "check_release", "publish_canary"]);
    const page = { ...START_PAGE, upsell_price_cents: 2700 };
    expect((await rpc("publish_canary", { page }, "workspace-3")).body.result.isError).toBe(true);
    await call("/api/guardrails", { ...G, agent_may_publish: true }, "workspace-3", "PUT");
    expect((await rpc("publish_canary", { page }, "workspace-3")).body.result.isError).toBe(false);
  });
  it("answers bad input with 422", async () => expect((await call("/api/agent", { goal: "nope" })).status).toBe(422));
});
