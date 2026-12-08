import assert from "node:assert/strict";
import { test } from "node:test";
import { ApiError, McpClient, ScreenClient } from "../src/index.js";

function fakeFetch(routes: Record<string, (body: any) => { status?: number; json: unknown }>) {
  const seen: { url: string; method: string; body: any }[] = [];
  const f = (async (url: string, init: RequestInit = {}) => {
    const path = url.replace("http://h", "");
    const body = init.body ? JSON.parse(init.body as string) : undefined;
    seen.push({ url: path, method: init.method ?? "GET", body });
    const route = routes[`${init.method ?? "GET"} ${path}`];
    if (!route) return new Response("{}", { status: 404 });
    const { status = 200, json } = route(body);
    return new Response(JSON.stringify(json), { status });
  }) as typeof fetch;
  return { f, seen };
}

const screen = {
  id: "s1", mode: "persistent", variant: "base", controller: "agent", page: "login", logged_in: false,
  files: [], dirs: [],
  a11y: [{ id: "n1", role: "button", name: "Sign in", x: 60, y: 214, w: 120, h: 36, interactive: true }],
};

test("create posts options and returns the screen", async () => {
  const { f, seen } = fakeFetch({ "POST /api/screens": () => ({ json: screen }) });
  const s = await new ScreenClient("http://h/", f).create({ mode: "persistent" });
  assert.equal(s.id, "s1");
  assert.deepEqual(seen[0].body, { mode: "persistent" });
});

test("clickByName clicks the centre of the named node", async () => {
  const { f, seen } = fakeFetch({
    "GET /api/screens/s1": () => ({ json: screen }),
    "POST /api/screens/s1/act": () => ({ json: { result: { ok: true, note: "" }, screen } }),
  });
  await new ScreenClient("http://h", f).clickByName("s1", "sign IN");
  assert.deepEqual(seen[1].body, { type: "click", x: 120, y: 232, as: "agent" });
});

test("a refused agent action surfaces as ApiError 409", async () => {
  const { f } = fakeFetch({
    "POST /api/screens/s1/act": () => ({ status: 409, json: { detail: "a human has control" } }),
  });
  await assert.rejects(new ScreenClient("http://h", f).click("s1", 1, 1), (e: ApiError) => e.status === 409);
});

test("mcp client lists tools and unwraps tool results", async () => {
  const { f } = fakeFetch({
    "POST /mcp": (b) =>
      b.method === "tools/list"
        ? { json: { result: { tools: [{ name: "screen_click" }] } } }
        : { json: { result: { content: [{ type: "text", text: JSON.stringify({ ok: true }) }], isError: false } } },
  });
  const m = new McpClient("http://h/mcp", f);
  assert.deepEqual(await m.tools(), ["screen_click"]);
  assert.deepEqual(await m.call("screen_click", { screen_id: "s1", x: 1, y: 1 }), { ok: true });
});
