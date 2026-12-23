import assert from "node:assert/strict";
import { execFile } from "node:child_process";
import { randomUUID } from "node:crypto";
import { mkdirSync, rmSync, writeFileSync } from "node:fs";
import { after, before, test } from "node:test";
import { fileURLToPath } from "node:url";
import { promisify } from "node:util";
import { createApp } from "../src/app.js";
import { RECIPES } from "../src/recipes.js";

const app = createApp({ gateway: "" });
const id = randomUUID();
let base = "";

before(() => new Promise<void>((done) => app.listen(0, "127.0.0.1", () => {
  base = `http://127.0.0.1:${(app.address() as { port: number }).port}`;
  done();
})));
after(() => { app.close(); });

const post = async (path: string, data: unknown) => {
  const res = await fetch(base + path, { method: "POST", headers: { "x-workspace": id }, body: JSON.stringify(data) });
  return { status: res.status, body: (await res.json()) as any };
};

test("every recipe runs over MCP", async () => {
  for (const r of RECIPES) {
    const out = await post("/api/run", { recipe: r.id });
    assert.equal(out.body.ok, true, out.body.outcome);
    assert.deepEqual(out.body.calls.map((c: any) => c.tool), r.tools);
  }
});

test("removed access stops the run, the next run reconnects, and the write-up says what happened", async () => {
  const bad = await post("/api/run", { recipe: "ticket-brief", provider: "crm", revoked: true });
  assert.equal(bad.body.ok, false);
  assert.match(bad.body.outcome, /connect it again/);
  const md = (await post("/api/writeup", { recipe: "ticket-brief" })).body.markdown;
  assert.match(md, /refused the refresh/);
  assert.equal((await post("/api/run", { recipe: "ticket-brief" })).body.ok, true);
});

test("the copied snippet runs as written", async () => {
  const res = await fetch(base + "/api/state", { headers: { "x-workspace": id } });
  const state = (await res.json()) as any;
  const dir = fileURLToPath(new URL("../snippet/", import.meta.url));
  mkdirSync(dir, { recursive: true });
  try {
    for (const r of state.recipes) {
      writeFileSync(dir + "recipe.mjs", r.snippet);
      const { stdout } = await promisify(execFile)("node", [dir + "recipe.mjs"]);
      assert.ok(stdout.trim().length > 10);
    }
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});

test("the code shows the address the page was loaded from", async () => {
  const res = await fetch(base + "/api/state", { headers: { "x-workspace": id, "x-origin": "https://recipes.example" } });
  assert.match(((await res.json()) as any).recipes[0].snippet, /https:\/\/recipes\.example\/mcp\?workspace=/);
});

test("bad input is refused", async () => {
  assert.equal((await post("/api/run", { recipe: "nope" })).status, 404);
  assert.equal((await fetch(base + "/api/state")).status, 400);
  assert.equal((await fetch(base + "/mcp?workspace=x", { method: "POST", body: "{}" })).status, 400);
  assert.equal((await fetch(base + "/..%2fpackage.json")).status, 404);
});
