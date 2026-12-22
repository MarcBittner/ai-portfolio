import type { AddressInfo } from "node:net";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { createApp } from "../server/app.js";
import { sampleReleases } from "../src/core/sample.js";

const server = createApp("tests");
let url = "";
beforeAll(async () => {
  await new Promise<void>((done) => server.listen(0, "127.0.0.1", done));
  url = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
});
afterAll(() => {
  server.close();
});

const gate = (body: string) => fetch(`${url}/api/gate`, { method: "POST", body });

describe("api", () => {
  it("answers health", async () => {
    expect((await fetch(`${url}/health`)).status).toBe(200);
  });

  it("returns a decision a pipeline can act on", async () => {
    const res = await gate(JSON.stringify(sampleReleases()[1]));
    expect((await res.json()).decision).toBe("halt");
  });

  it("rejects bad input", async () => {
    expect((await gate("{")).status).toBe(400);
    expect((await gate('{"platform":"ios"}')).status).toBe(422);
  });

  it("does not serve files outside the static folder", async () => {
    expect((await fetch(`${url}/..%2fpackage.json`)).status).toBe(404);
  });
});
