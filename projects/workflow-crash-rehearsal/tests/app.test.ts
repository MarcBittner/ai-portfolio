import { createServer, type Server } from "node:http";
import type { AddressInfo } from "node:net";
import type { FastifyInstance } from "fastify";
import { afterAll, afterEach, beforeAll, describe, expect, it } from "vitest";
import { SAMPLE } from "../server/sample";
import { guards, SCENARIOS } from "../server/types";

let app: FastifyInstance;
beforeAll(async () => {
  const { buildApp } = (await import("../dist/server/app.js" as string)) as { buildApp: () => Promise<FastifyInstance> };
  app = await buildApp();
});
afterAll(() => app.close());

const post = async (url: string, payload: object) => {
  const r = await app.inject({ method: "POST", url, payload });
  return { status: r.statusCode, body: r.json() };
};
const lost = SCENARIOS.findIndex((s) => s.step === "proof" && s.fault === "lost");
const job = { ...SAMPLE, guards: guards(true), scenario: lost };

describe("a run", () => {
  it("answers with the verdict and what is left outside", async () => {
    expect(await post("/api/run", job)).toMatchObject({ status: 200, body: { verdict: "right", left: { proofs: 1 } } });
    expect(await post("/api/run", { ...job, guards: guards(false) })).toMatchObject({ status: 200, body: { verdict: "twice", left: { proofs: 2 } } });
    expect(await post("/api/run", { ...job, scenario: -1 })).toMatchObject({ body: { scenario: null, verdict: "right" } });
  });
  it.each([
    ["a value that does not stand in the message", { changes: { phone: "414-555-9999" } }],
    ["no change", { changes: {} }],
    ["an unknown scenario", { scenario: 99 }],
    ["a missing guard", { guards: { keys: true } }],
    ["a very long message", { request: "x".repeat(2001) }],
  ])("refuses %s", async (_, part) => {
    const r = await post("/api/run", { ...job, ...part });
    expect(r.status).toBe(422);
    expect(r.body.error).toContain("cannot be run");
  });
});

describe("a wrong address or a broken request", () => {
  it("leads a visitor back to the page", async () => {
    const r = await app.inject({ url: "/nowhere", headers: { accept: "text/html" } });
    expect([r.statusCode, r.headers.location]).toEqual([302, "/"]);
  });
  it("answers in plain words", async () => {
    const send = (payload: string) => app.inject({ method: "POST", url: "/api/read", headers: { "content-type": "application/json" }, payload });
    expect((await send("{bad")).json().error).toBe("The server could not read this request.");
    expect((await send(`{"request":"${"x".repeat(40_000)}"}`)).json().error).toBe("This message is too long. It may hold 2000 characters.");
    expect((await app.inject({ url: "/api/nowhere" })).json().error).toBe("There is nothing at this address.");
  });
});

describe("the reading", () => {
  let gateway: Server | undefined;
  let sent: { url?: string; auth?: string; body: { model?: string } } | undefined;
  const connect = async (content: string, status = 200) => {
    gateway = createServer(async (req, res) => {
      let text = "";
      for await (const p of req) text += p;
      sent = { url: req.url, auth: req.headers.authorization, body: JSON.parse(text) };
      res.writeHead(status, { "content-type": "application/json" }).end(JSON.stringify({ choices: [{ message: { content } }] }));
    });
    await new Promise<void>((r) => gateway!.listen(0, "127.0.0.1", r));
    process.env.LLM_GATEWAY_URL = `http://127.0.0.1:${(gateway.address() as AddressInfo).port}/v1`;
  };
  afterEach(() => {
    gateway?.close();
    delete process.env.LLM_GATEWAY_URL;
    delete process.env.LLM_API_KEY;
  });
  const read = () => post("/api/read", { request: SAMPLE.request });

  it("goes by rule without a model", async () => {
    expect(await read()).toMatchObject({ status: 200, body: { by: "rule", changes: SAMPLE.changes } });
  });
  it("takes a model's answer that passes the check", async () => {
    process.env.LLM_API_KEY = "test-key";
    await connect('{"phone": "414-555-0142"}');
    expect((await read()).body).toMatchObject({ by: "model", changes: { phone: "414-555-0142" } });
    expect(sent).toMatchObject({ url: "/v1/chat/completions", auth: "Bearer test-key", body: { model: "default" } });
  });
  it("refuses an invented value and goes by rule", async () => {
    await connect('{"phone": "414-555-0199"}');
    expect((await read()).body).toMatchObject({ by: "rule", changes: SAMPLE.changes, why: expect.stringContaining("does not stand in the message") });
  });
  it("goes by rule when the model fails or nobody is there", async () => {
    await connect("", 500);
    expect((await read()).body).toMatchObject({ by: "rule", why: "The model did not answer." });
    process.env.LLM_GATEWAY_URL = "http://127.0.0.1:1";
    expect((await read()).body).toMatchObject({ by: "rule", why: "The model did not answer." });
  });
  it("does not wait long for a model that hangs", async () => {
    gateway = createServer(() => undefined);
    await new Promise<void>((r) => gateway!.listen(0, "127.0.0.1", r));
    process.env.LLM_GATEWAY_URL = `http://127.0.0.1:${(gateway.address() as AddressInfo).port}`;
    const began = Date.now();
    expect((await read()).body).toMatchObject({ by: "rule", why: "The model did not answer." });
    expect(Date.now() - began).toBeLessThan(10_000);
    gateway.closeAllConnections();
  }, 30_000);
  it("says so when there is nothing to read", async () => {
    expect(await post("/api/read", { request: "Hello" })).toMatchObject({ status: 422, body: { error: expect.stringContaining("found none") } });
    expect((await post("/api/read", { request: "" })).status).toBe(422);
  });
});
