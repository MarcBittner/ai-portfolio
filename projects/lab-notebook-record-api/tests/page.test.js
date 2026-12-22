import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { buildServer } from "../src/server.js";

function visit(base) {
  const html = readFileSync(new URL("../public/index.html", import.meta.url), "utf8");
  const script = html.match(/<script>([\s\S]*)<\/script>/)[1];
  const els = {};
  const document = { getElementById: (id) => (els[id] ??= { textContent: "" }) };
  new Function("document", "fetch", script)(document, (path, opts) => fetch(base + path, opts));
  return async (id) => {
    await els[id].onclick();
    return els.api.textContent;
  };
}

test("one visitor's tampered audit log does not reach the next visitor", async () => {
  const server = buildServer();
  await new Promise((r) => server.listen(0, "127.0.0.1", r));
  const base = `http://127.0.0.1:${server.address().port}`;
  try {
    const first = visit(base);
    await first("b1");
    assert.match(await first("b8"), /"ok": false/);
    const second = visit(base);
    await second("b1");
    assert.match(await second("b7"), /"ok": true/);
  } finally {
    server.close();
  }
});
