import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { createServer, type Server } from "node:http";
import type { AddressInfo } from "node:net";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { afterEach, describe, expect, it } from "vitest";
import { type AppOptions, createApp } from "../src/node/app.ts";
import { SAMPLE } from "./helpers.ts";

const web = mkdtempSync(join(tmpdir(), "merge-rights-web-"));
writeFileSync(join(web, "index.html"), "<h1>page</h1>");
const open: Server[] = [];
afterEach(() => { for (const server of open.splice(0)) { server.closeAllConnections(); server.close(); } });

async function listen(server: Server): Promise<string> {
  open.push(server);
  await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve));
  return `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
}
const app = (more: Partial<AppOptions> = {}) => listen(createApp({ web, requirements: join(SAMPLE, "requirements"), ...more }));

const wanted = { part: "call-transfer", testFile: "it('x', () => {})", change: { file: "src/call-transfer/transfer.ts", line: 20, before: "20_000", after: "200_000" } };
const ask = (at: string, body: unknown = wanted, visitor = "1.1.1.1") =>
  fetch(`${at}/api/suggest-test`, { method: "POST", headers: { "x-forwarded-for": visitor }, body: typeof body === "string" ? body : JSON.stringify(body) });

describe("the server", () => {
  it("is healthy and works without a model", async () => {
    const at = await app();
    expect(await (await fetch(`${at}/health`)).json()).toEqual({ status: "ok", model: "none" });
    const response = await ask(at);
    expect(response.status).toBe(409);
    expect(await response.json()).toEqual({ error: "No model is connected to this demo." });
  });

  it("has no route that takes code to run", async () => {
    const at = await app();
    for (const path of ["/api/run", "/api/measure", "/api/gate", "/api/eval", "/"]) {
      const response = await fetch(`${at}${path}`, { method: "POST", body: "process.exit(1)" });
      expect(response.status, path).toBe(405);
    }
    expect((await fetch(`${at}/health`)).status).toBe(200);
  });

  it("does not leave its folder", async () => {
    const at = await app();
    for (const path of ["/..%2f..%2fetc%2fpasswd", "/%2e%2e/%2e%2e/package.json", "/missing.js"]) expect((await fetch(`${at}${path}`)).status, path).toBe(404);
  });

  it("limits size, shape and rate", async () => {
    const at = await app({ perVisitor: 4 });
    expect((await ask(at, "x".repeat(40_000))).status).toBe(413);
    expect((await ask(at, "{")).status).toBe(422);
    expect((await ask(at, { ...wanted, part: "../../package" })).status).toBe(422);
    expect((await ask(at, { ...wanted, tries: Array(3).fill({ code: "it()", problem: "no" }) })).status).toBe(422);
    expect((await ask(at)).status).toBe(429);
    expect((await ask(at, wanted, "2.2.2.2")).status).toBe(409);
  });

  it("sends the requirement, the test file, the change and earlier failures to the model", async () => {
    let seen = "";
    const gateway = await listen(createServer((request, response) => {
      request.on("data", (chunk) => { seen += chunk; });
      request.on("end", () => response.end(JSON.stringify({ x_label: "test model", choices: [{ message: { content: "```ts\nit('waits', () => { expect(1).toBe(1); });\n```" } }] })));
    }));
    const at = await app({ gateway });
    const response = await ask(at, { ...wanted, tries: [{ code: "it('first')", problem: "It passes on the wrong change too." }] });
    expect(await response.json()).toEqual({ code: "it('waits', () => { expect(1).toBe(1); });", by: "test model" });
    for (const text of ["After 20 seconds of ringing", "200_000", "it('x'", "It passes on the wrong change too."]) expect(seen).toContain(text);
  });

  it("answers 424 when the model is too slow, and never 502 or 504", async () => {
    const slow = await listen(createServer(() => {}));
    expect((await ask(await app({ gateway: slow, timeoutMs: 100 }))).status).toBe(424);
    expect((await ask(await app({ gateway: "http://127.0.0.1:1" }))).status).toBe(409);
    const broken = await listen(createServer((_, response) => response.writeHead(502).end()));
    expect((await ask(await app({ gateway: broken }))).status).toBe(409);
    const chatty = await listen(createServer((_, response) => response.end(JSON.stringify({ choices: [{ message: { content: "Sure, I can help." } }] }))));
    expect((await ask(await app({ gateway: chatty }))).status).toBe(422);
    rmSync(web, { recursive: true, force: true });
  });
});
