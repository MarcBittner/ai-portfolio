import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { StreamableHTTPClientTransport } from "@modelcontextprotocol/sdk/client/streamableHttp.js";
import { createApp } from "../src/app.js";

const app = createApp();
let base = "";
before(() => new Promise<void>((done) => app.listen(0, "127.0.0.1", () => {
  base = `http://127.0.0.1:${(app.address() as { port: number }).port}`;
  done();
})));
after(() => { app.close(); });

const post = (path: string, data: unknown) => fetch(base + path, { method: "POST", body: JSON.stringify(data) });

test("an outside MCP client sees the tools of the stage it asks for", async () => {
  for (const [stage, count] of [[1, 2], [2, 3], [3, 4]]) {
    const client = new Client({ name: "t", version: "1" });
    await client.connect(new StreamableHTTPClientTransport(new URL(`${base}/mcp?stage=${stage}`)));
    assert.equal((await client.listTools()).tools.length, count);
    await client.close();
  }
});

test("wrong input names the field", async () => {
  for (const [data, field] of [[{ question: " ", stage: 1 }, /question/], [{ question: "DM-1001", stage: 9 }, /stage/]] as const) {
    const r = await post("/api/ask", data);
    assert.equal(r.status, 400);
    assert.match(((await r.json()) as { error: string }).error, field);
  }
});

test("the page and its parts are served, source files are not", async () => {
  for (const p of ["/", "/app.css", "/build/app.js", "/api/source"]) assert.equal((await fetch(base + p)).status, 200);
  assert.equal((await fetch(base + "/..%2fpackage.json")).status, 404);
});
