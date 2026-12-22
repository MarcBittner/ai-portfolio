import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import { test } from "node:test";
import { app } from "../src/server";

test("the API serves the board and refuses bad decisions", async () => {
  const server = app().listen(0);
  const base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  const post = (path: string, data: string) => fetch(base + path, { method: "POST", body: data });
  try {
    assert.equal((await fetch(`${base}/health`)).status, 200);
    const board = (await (await fetch(`${base}/api/board?kind=agency`)).json()) as { problems: unknown[] };
    assert.equal(board.problems.length, 7);
    assert.equal((await post("/api/problems/1/decision", '{"choice":"not now"}')).status, 400);
    assert.equal((await post("/api/problems/99/decision", '{"choice":"ship"}')).status, 404);
    assert.equal((await post("/api/calls", "nonsense")).status, 400);
    assert.equal((await post("/api/reset", "{}")).status, 200);
  } finally {
    server.close();
  }
});
