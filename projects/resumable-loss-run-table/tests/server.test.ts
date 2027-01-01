import { createServer, type Server } from "node:http";
import type { AddressInfo } from "node:net";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { Runner } from "../src/runner.js";
import { app } from "../src/server.js";

const listen = (s: Server) => new Promise<string>((r) => s.listen(0, () => r(`http://127.0.0.1:${(s.address() as AddressInfo).port}`)));
const until = async <T>(f: () => Promise<T>, ok: (v: T) => boolean) => {
  for (let i = 0; i < 600; i++) {
    const v = await f();
    if (ok(v)) return v;
    await new Promise((r) => setTimeout(r, 100));
  }
  throw new Error("timed out");
};

function site(env: Record<string, string>) {
  const runner = new Runner({ pace: 0, env });
  const server = app(runner);
  let base = "";
  return {
    async open() {
      await runner.setup();
      base = await listen(server);
    },
    async close() {
      server.close();
      await runner.close();
    },
    visitor() {
      let cookie = "";
      return async (method: string, path: string, body?: unknown) => {
        const res = await fetch(base + path, { method, headers: { cookie }, body: body === undefined ? undefined : JSON.stringify(body) });
        cookie = res.headers.get("set-cookie")?.split(";")[0] ?? cookie;
        const json = res.headers.get("content-type")?.includes("json");
        return { status: res.status, body: (json ? await res.json() : await res.text()) as any };
      };
    },
  };
}
const built = async (call: ReturnType<ReturnType<typeof site>["visitor"]>) => {
  const { body } = await call("POST", "/api/runs", { threshold: 92 });
  return (await until(() => call("GET", `/api/runs/${body.id}`), (r) => r.body.state === "done")).body;
};

describe("the site", () => {
  const s = site({});
  beforeAll(() => s.open());
  afterAll(() => s.close());

  it("answers health and refuses wrong input", async () => {
    const call = s.visitor();
    expect((await call("GET", "/health")).status).toBe(200);
    expect((await call("POST", "/api/runs", { threshold: 7 })).status).toBe(422);
    expect((await call("POST", "/api/runs", "x".repeat(5000))).status).toBe(422);
    expect((await call("GET", "/api/runs/nothing")).status).toBe(404);
    expect((await call("GET", "/../package.json")).status).toBe(404);
  });

  it("builds the table, takes a person's figure and resets", async () => {
    const call = s.visitor();
    const done = await built(call);
    expect(done.table.waiting).toHaveLength(1);
    expect(done.sentence).toMatch(/11 pages/);
    expect(done.sentence).toMatch(/less than with the large model/);
    const review = `/api/runs/${done.id}/review`;
    expect((await call("POST", review, { claim: "TW-1561", value: -1 })).status).toBe(422);
    expect((await call("POST", review, { claim: "TW-1530", value: 5 })).status).toBe(422);
    const after = (await call("POST", review, { claim: "TW-1561", value: 4200 })).body;
    expect(after.table.waiting).toEqual([]);
    expect(after.wrong).toEqual([]);
    expect((await s.visitor()("GET", `/api/runs/${done.id}`)).status).toBe(404);
    await call("POST", "/api/reset", {});
    expect((await call("GET", `/api/runs/${done.id}`)).status).toBe(404);
  });
});

describe("with a model gateway", () => {
  let mode: "good" | "made-up" | "down" = "good";
  let calls = 0;
  const gateway = createServer((req, res) => {
    let text = "";
    req.on("data", (d) => (text += d));
    req.on("end", () => {
      calls++;
      if (mode === "down") return res.writeHead(500).end("no");
      const claims = mode === "good" ? [] : [{ claim: "ZZ-1", line: 1, paid: 99, status: "open", loss_date: "2024-01-01" }];
      res.writeHead(200, { "content-type": "application/json" });
      res.end(JSON.stringify({ choices: [{ message: { content: JSON.stringify({ valuation_date: "2026-11-01", claims }) } }], usage: { prompt_tokens: 10, completion_tokens: 5 } }));
    });
  });
  let s: ReturnType<typeof site>;
  beforeAll(async () => {
    s = site({ LLM_GATEWAY_URL: await listen(gateway) });
    await s.open();
  });
  afterAll(async () => {
    await s.close();
    gateway.close();
  });

  it("shows the recorded answer, and says so, when the model's answer fails the code check", async () => {
    mode = "made-up";
    const done = await built(s.visitor());
    expect(done.trace.every((t: { source: string }) => t.source === "recorded")).toBe(true);
    expect(done.wrong).toEqual([]);
  });

  it("tries twice, then shows the recorded answer, when the gateway fails", async () => {
    mode = "down";
    calls = 0;
    const done = await built(s.visitor());
    expect(calls).toBe(22);
    expect(done.trace.every((t: { source: string }) => t.source === "recorded")).toBe(true);
  });

  it("says that a page was read live when the answer passes", async () => {
    mode = "good";
    const done = await built(s.visitor());
    expect(done.trace[5].source).toBe("live");
  });
});
