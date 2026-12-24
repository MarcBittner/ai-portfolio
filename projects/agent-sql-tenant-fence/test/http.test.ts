import { createServer, type Server } from "node:http";
import type { AddressInfo } from "node:net";
import type { FastifyInstance } from "fastify";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { defaultPolicy } from "../src/adapters/default-policy.ts";
import { gateway } from "../src/adapters/gateway.ts";
import { parser } from "../src/adapters/parser.ts";
import { Postgres } from "../src/adapters/postgres.ts";
import { draftByRules } from "../src/adapters/rules.ts";
import { CALLERS } from "../src/adapters/sample.ts";
import { EXAMPLES } from "../src/app/examples.ts";
import { Runner, type RunResult } from "../src/app/run.ts";
import { buildServer } from "../src/http.ts";

let db: Postgres;
let app: FastifyInstance;
let fake: Server;
let reply: (body: string) => { status: number; body: string } = () => ({ status: 500, body: "" });
const asked: string[] = [];

beforeAll(async () => {
  db = await Postgres.open(process.env.DATABASE_URL!);
  fake = createServer((req, res) => {
    let body = "";
    req.on("data", (d) => (body += d));
    req.on("end", () => {
      asked.push(body);
      const r = reply(body);
      res.writeHead(r.status, { "content-type": "application/json" }).end(r.body);
    });
  }).listen(0, "127.0.0.1");
  await new Promise((r) => fake.once("listening", r));
  const model = gateway(`http://127.0.0.1:${(fake.address() as AddressInfo).port}`, 500);
  app = buildServer({ db, runner: new Runner(db, parser, "s"), callers: CALLERS, policy: defaultPolicy, model, rules: draftByRules });
});
afterAll(async () => {
  await app?.close();
  await db?.close();
  fake?.close();
});

const post = async (url: string, payload: unknown) => {
  const r = await app.inject({ method: "POST", url, payload: payload as object });
  return { status: r.statusCode, body: r.json() };
};
const base = { caller: "harborline", policy: defaultPolicy };

describe("requests", () => {
  it("refuses what does not fit the contract with 422", async () => {
    expect((await post("/api/run", { ...base, caller: "someone-else", sql: "SELECT 1" })).status).toBe(422);
    expect((await post("/api/run", { ...base, sql: "SELECT 1", platformId: 3 })).status).toBe(422);
    expect((await post("/api/run", { caller: "harborline", sql: "SELECT 1", policy: { tables: { "x; drop": { scope: { kind: "shared" }, columns: {} } } } })).status).toBe(422);
    expect((await post("/api/run", { ...base, sql: "x".repeat(70_000) })).status).toBe(413);
  });
  it.each([["failed", "answered"], ["returns", "answered"], ["payer", "answered"], ["holder", "refused"], ["probe", "answered"], ["letters", "refused"]])(
    "example %s is %s",
    async (id, outcome) => {
      const { body } = await post("/api/run", { ...base, sql: EXAMPLES.find((e) => e.id === id)!.sql });
      expect((body as RunResult).outcome).toBe(outcome);
      if (outcome === "answered") expect((body as RunResult).proof!.verdict).toBe("same");
    },
  );
  it("keeps two visitors apart when they ask at the same moment", async () => {
    const sql = "SELECT DISTINCT platform_id FROM payouts";
    const all = await Promise.all(Array.from({ length: 12 }, (_, i) => post("/api/run", { ...base, caller: i % 2 ? "harborline" : "brightbill", sql })));
    all.forEach((r, i) => expect((r.body as RunResult).answer!.rows).toEqual([[i % 2 ? "2" : "3"]]));
  });
});

it("speaks plainly about empty and oversized input", async () => {
  expect((await post("/api/run", { ...base, sql: "" })).body.error).toBe("Write a query first.");
  expect((await post("/api/run", { ...base, sql: "x".repeat(20_001) })).body.error).toBe("The query is too long. The limit is 4,000 characters.");
  expect((await post("/api/run", { ...base, sql: "x".repeat(70_000) })).body.error).toBe("The request is too large. Shorten the query.");
  expect((await post("/api/ask", { ...base, question: "x".repeat(501) })).body.error).toBe("The question is too long. The limit is 500 characters.");
});

it("says that the model's daily budget is spent, not that no model exists", async () => {
  const model = { draft: async () => ({ sql: "SELECT count(*) FROM payouts", by: "scripted" }) };
  const server = buildServer({ db, runner: new Runner(db, parser, "s"), callers: CALLERS, policy: defaultPolicy, model, rules: draftByRules, modelRunsPerDay: 1 });
  const ask = async () => (await server.inject({ method: "POST", url: "/api/ask", payload: { ...base, question: "Which payouts failed?" } })).json();
  expect((await ask()).source).toBe("model");
  expect(await ask()).toMatchObject({ source: "rules", note: expect.stringContaining("used up for today") });
  await server.close();
});

describe("the model behind the gateway", () => {
  const says = (content: string) => () => ({ status: 200, body: JSON.stringify({ choices: [{ message: { content } }], x_label: "test model" }) });
  it("reads SQL out of a reply with a code block", async () => {
    reply = says("```sql\nSELECT count(*) FROM payouts;\n```");
    const { body } = await post("/api/ask", { ...base, question: "How many payouts?" });
    expect(body).toMatchObject({ source: "model", run: { outcome: "answered", answer: { rows: [["84"]] } } });
    expect(asked.at(-1)).not.toContain("account_holder");
  });
  it.each([
    ["is down", () => ({ status: 500, body: "" })],
    ["sends something else", () => ({ status: 200, body: '{"hello":1}' })],
    ["has nothing to offer", () => ({ status: 200, body: '{"choices":[{"message":{"content":"SELECT 1"}}],"x_tier":"offline"}' })],
  ])("uses the rules when it %s", async (_n, r) => {
    reply = r;
    const { body } = await post("/api/ask", { ...base, question: "Which payouts failed?" });
    expect(body).toMatchObject({ source: "rules", run: { outcome: "answered" } });
    expect((body as { note: string }).note).toContain("did not answer");
  });
});

it("answers 424 when the database is gone, and never runs without it", async () => {
  const gone = await Postgres.open(process.env.DATABASE_URL!);
  const server = buildServer({ db: gone, runner: new Runner(gone, parser, "s"), callers: CALLERS, policy: defaultPolicy, model: null, rules: draftByRules });
  await gone.close();
  const r = await server.inject({ method: "POST", url: "/api/run", payload: { ...base, sql: "SELECT 1" } });
  expect(r.statusCode).toBe(424);
  await server.close();
});
