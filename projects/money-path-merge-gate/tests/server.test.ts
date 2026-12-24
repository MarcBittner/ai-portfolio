import type { AddressInfo } from "node:net";
import { afterAll, beforeAll, expect, it } from "vitest";
import { createApp } from "../src/server/app.js";

const app = createApp("/nonexistent");
let base = "";
beforeAll(() => new Promise<void>((done) => app.listen(0, () => { base = `http://127.0.0.1:${(app.address() as AddressInfo).port}`; done(); })));
afterAll(() => { app.close(); });

const post = (path: string, body: unknown, session = "a") =>
  fetch(base + path, { method: "POST", headers: { "x-session": session }, body: JSON.stringify(body) });
const order = { market: "BTC-PERP", side: "buy", dollars: 100, leverage: 2 };

it("answers health", async () => {
  expect((await fetch(base + "/health")).status).toBe(200);
});
it("keeps a kill switch to the session that set it", async () => {
  await post("/api/switch", { path: "matching", on: false });
  expect((await (await post("/api/order", order)).json()).accepted).toBe(false);
  expect((await (await post("/api/order", order, "b")).json()).accepted).toBe(true);
});
it("answers 422 to bad input and 404 to unknown names", async () => {
  expect((await post("/api/quote", { ...order, market: "nope" })).status).toBe(422);
  expect((await post("/api/switch", { path: "toString", on: false })).status).toBe(404);
  expect((await post("/api/gate", { id: "zz" })).status).toBe(404);
});
