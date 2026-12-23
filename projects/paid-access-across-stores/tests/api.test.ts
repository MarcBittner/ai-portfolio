import type { AddressInfo } from "node:net";
import { afterAll, beforeAll, expect, it } from "vitest";
import { app } from "../src/server/app";

const server = app("src/web");
let base = "";

beforeAll(async () => {
  await new Promise<void>((done) => server.listen(0, done));
  base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
});
afterAll(() => void server.close());

it("serves a customer view and the release check", async () => {
  const view = await (await fetch(`${base}/api/customers/C-103?delivery=reversed`)).json();
  expect(view.entitlement.plan).toBe("free");
  const check = await (await fetch(`${base}/api/release-check?honorDeviceBundle=false`)).json();
  expect(check.verdict).toBe("hold");
});

it("rejects unknown customers and paths outside the web folder", async () => {
  expect((await fetch(`${base}/api/customers/nope`)).status).toBe(404);
  expect((await fetch(`${base}/..%2f..%2fpackage.json`)).status).toBe(404);
});
