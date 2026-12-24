import { createServer, type Server } from "node:http";
import type { AddressInfo } from "node:net";
import type { INestApplication } from "@nestjs/common";
import { NestFactory } from "@nestjs/core";
import { afterAll, afterEach, beforeAll, describe, expect, it } from "vitest";
import { AppModule } from "../src/app.js";
import { CASES } from "../src/cases.js";
import { Engine } from "../src/engine/engine.js";
import { lockReads, serializable } from "../src/fix-rules.js";

let app: INestApplication;
let base: string;
let gateway: Server | undefined;
const [seat, refund, duty] = CASES;
const body = (c = seat, version = 0) => ({ code: c.versions[version].code, setup: c.setup, rules: c.rules, a: c.a, b: c.b });
const post = async (path: string, data: unknown) => {
  const r = await fetch(base + path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(data) });
  return { status: r.status, body: (await r.json()) as any };
};

beforeAll(async () => {
  app = await NestFactory.create(AppModule.with(await Engine.start(process.env.DATABASE_URL!, 6)), { logger: false });
  await app.listen(0, "127.0.0.1");
  base = await app.getUrl();
});
afterAll(() => app.close());
afterEach(() => {
  delete process.env.LLM_GATEWAY_URL;
  gateway?.close();
  gateway = undefined;
});

async function model(content: string | number): Promise<string[]> {
  const seen: string[] = [];
  gateway = createServer((req, res) => {
    let text = "";
    req.on("data", (d) => (text += d)).on("end", () => {
      seen.push(`${req.url} ${text}`);
      if (typeof content === "number") return res.writeHead(content).end("{}");
      res.setHeader("content-type", "application/json");
      res.end(JSON.stringify({ choices: [{ message: { content } }] }));
    });
  });
  await new Promise<void>((ok) => gateway!.listen(0, "127.0.0.1", ok));
  process.env.LLM_GATEWAY_URL = `http://127.0.0.1:${(gateway!.address() as AddressInfo).port}`;
  return seen;
}

describe("the API", () => {
  it("answers /health and lists the cases", async () => {
    expect((await fetch(`${base}/health`)).status).toBe(200);
    expect(((await (await fetch(`${base}/api/cases`)).json()) as any).cases).toHaveLength(3);
  });

  it("checks one request alone when asked for that only", async () => {
    const r = await post("/api/check", { ...body(), modes: ["alone"] });
    expect(r.body.modes).toMatchObject({ alone: { orders: 1, broken: 0 }, together: { orders: 0 } });
  });

  it.each([
    [{}, 400, /Handler: text is missing/],
    [{ ...body(), a: "x" }, 400, /Request A must be a JSON object/],
    [{ ...body(), b: [1] }, 400, /Request B must be a JSON object/],
    [{ ...body(), code: "export async function handle(db) { return db.query('DROP TABLE class') }" }, 422, /DROP is not allowed/],
  ])("answers wrong input with a sentence", async (data, status, message) => {
    const r = await post("/api/check", data);
    expect(r.status).toBe(status);
    expect(r.body.message).toMatch(message);
  });
});

describe("a suggested fix", () => {
  it("is written by plain rules without a model, and passes the check it is shown with", async () => {
    const { body: fix } = await post("/api/fix", body(seat));
    expect(fix).toMatchObject({ by: "rules", check: { verdict: "holds" } });
    expect(fix.why).toMatch(/no model is connected/i);
    expect(fix.migration).toMatch(/request_log/);
    // Locking alone was tried first and is not enough.
    expect(fix.tried[0]).toMatchObject({ name: "lock the rows it reads", outcome: expect.stringMatching(/breaks a rule/) });
  });

  it("gives the outside call a key", async () => {
    const { body: fix } = await post("/api/fix", body(refund));
    expect(fix.check.verdict).toBe("holds");
  });

  it("falls back to serializable where a count cannot be locked", async () => {
    const { body: fix } = await post("/api/fix", body(duty));
    expect(fix.check.verdict).toBe("holds");
    expect(fix.code).toMatch(/SERIALIZABLE/);
  });

  it("takes the model's code when every order holds", async () => {
    const seen = await model("Here:\n```ts\n" + seat.versions[2].code + "```");
    const { body: fix } = await post("/api/fix", body(seat));
    expect(fix).toMatchObject({ by: "model", check: { verdict: "holds" } });
    expect(seen[0]).toMatch(/^\/v1\/chat\/completions .*waits for a lock|^\/v1\/chat\/completions .*Two different|^\/v1\/chat\/completions .*two different/);
  });

  it("refuses the model's code when an order breaks a rule", async () => {
    await model("```ts\n" + seat.versions[1].code + "```");
    const { body: fix } = await post("/api/fix", body(seat));
    expect(fix).toMatchObject({ by: "rules", check: { verdict: "holds" } });
    expect(fix.why).toMatch(/refused: breaks a rule in \d+ orders/);
  });

  it.each([["I cannot help", /does not run/], [500, /did not answer \(it answered with status 500\)/]])("goes on when the model says %s", async (answer, why) => {
    await model(answer);
    const { body: fix } = await post("/api/fix", body(seat));
    expect(fix.by).toBe("rules");
    expect(fix.why).toMatch(why);
  });

  it("goes on when the address is dead", async () => {
    process.env.LLM_GATEWAY_URL = "http://127.0.0.1:9";
    expect((await post("/api/fix", body(refund))).body).toMatchObject({ by: "rules", check: { verdict: "holds" }, why: expect.stringMatching(/address cannot be reached/) });
  });

  it("has nothing to do for a handler that holds", async () => {
    expect((await post("/api/fix", body(seat, 2))).status).toBe(422);
  });
});

describe("the plain rules", () => {
  it("lock plain reads and leave the rest", () => {
    expect(lockReads('q("SELECT a FROM t WHERE id = $1")')).toBe('q("SELECT a FROM t WHERE id = $1 FOR UPDATE")');
    for (const same of ['q("SELECT count(*) FROM t")', 'q("SELECT a FROM t FOR SHARE")', 'q("UPDATE t SET a = 1")', '"SELECT 1"']) expect(lockReads(same)).toBe(same);
  });
  it("replace an isolation level that is there", () => {
    const code = serializable('export async function handle(db) { return db.transaction("REPEATABLE READ", async (tx) => 1) }');
    expect(code).toContain('db.transaction("SERIALIZABLE", async (tx) => 1)');
    expect(code).not.toContain("REPEATABLE");
  });
});
