import test from "node:test";
import assert from "node:assert/strict";
import { server } from "../server.mjs";

test("the server gives the page and nothing outside it", async () => {
  await new Promise((done) => server.listen(0, "127.0.0.1", done));
  const get = (path) => fetch(`http://127.0.0.1:${server.address().port}${path}`);
  try {
    for (const path of ["/", "/app.mjs", "/cut.mjs", "/app.css", "/health"]) assert.equal((await get(path)).status, 200, path);
    for (const path of ["/server.mjs", "/__proto__", "/constructor", "/..%2fpackage.json"]) assert.equal((await get(path)).status, 404, path);
  } finally {
    server.close();
  }
});
