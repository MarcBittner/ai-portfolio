import "reflect-metadata";
import { INestApplication } from "@nestjs/common";
import { Test } from "@nestjs/testing";
import request from "supertest";
import { afterAll, beforeAll, beforeEach, describe, expect, it } from "vitest";
import { AppModule } from "../src/app.module";
import { run } from "../src/evaluate";
import { diff } from "../src/hcl";
import * as model from "../src/model";
import { MergeQueue } from "../src/queue";
import { applyEdits, draftFix, review, verify } from "../src/rules";
import { SAMPLES, db, plan, rc, sgRule } from "../src/samples";

const PUBLIC = SAMPLES.public.plan;
let app: INestApplication;

beforeAll(async () => {
  const mod = await Test.createTestingModule({ imports: [AppModule] }).compile();
  app = mod.createNestApplication();
  await app.init();
});
afterAll(() => app.close());
beforeEach(() => {
  delete process.env.LLM_GATEWAY_URL;
});

const post = (path: string, body: unknown) => request(app.getHttpServer()).post(path).send(body as object);

describe("rules", () => {
  it("labelled cases and drafted fixes", () => {
    const r = run();
    expect(r.gate_correct).toBe(r.total);
    expect(r.fixes_ok).toBe(r.fixes_total);
    expect(r.fixes_total).toBeGreaterThan(0);
    expect(r.baseline_correct).toBeLessThan(r.total);
  });

  it("a fix cannot invent resources or widen access", () => {
    expect(verify(PUBLIC, { "aws_db_instance.ghost": { publicly_accessible: false } }).accepted).toBe(false);
    expect(verify(PUBLIC, { "aws_security_group_rule.analyst_access": { cidr_blocks: ["10.0.0.0/8"] } }).accepted).toBe(false);
    expect(verify(PUBLIC, { "aws_db_instance.members": { publicly_accessible: false } }).accepted).toBe(false);
    expect(verify(PUBLIC, null).accepted).toBe(false);
  });

  it("the drafted fix clears the plan", () => {
    const fixed = applyEdits(PUBLIC, draftFix(PUBLIC));
    expect(review(fixed).verdict).toBe("pass");
  });

  it("flags the world on a port range and a rule inside a security group", () => {
    const p = plan(rc("aws_security_group.web", ["create"], { ingress: [{ from_port: 0, to_port: 6000, protocol: "tcp", cidr_blocks: ["0.0.0.0/0"] }] }));
    expect(review(p).findings.map((f) => f.rule)).toEqual(["NET-5432"]);
    expect(verify(p, draftFix(p)).accepted).toBe(true);
  });

  it("rejects an existing database that loses encryption with no code fix", () => {
    const p = plan(rc("aws_db_instance.legacy", ["update"], db({ storage_encrypted: false }), db()));
    expect(review(p).findings[0].fixable).toBe(false);
    expect(Object.keys(draftFix(p))).toHaveLength(0);
  });

  it("renders a diff for the changed resources only", () => {
    const d = diff(PUBLIC, applyEdits(PUBLIC, draftFix(PUBLIC)));
    expect(d).toContain("+  publicly_accessible = false");
    expect(d).toContain("-  publicly_accessible = true");
    expect(d).toContain("database/analyst_access.tf");
  });

  it("checks model notes against the plan", () => {
    expect(model.noteProblem("This is safe to apply.", PUBLIC)).not.toBe("");
    expect(model.noteProblem("aws_db_instance.ghost is public.", PUBLIC)).not.toBe("");
    expect(model.noteProblem("aws_db_instance.members gets a public address.", PUBLIC)).toBe("");
  });
});

describe("api", () => {
  it("blocks, fixes, then approves", async () => {
    expect((await post("/api/review", { plan: PUBLIC })).body.verdict).toBe("block");
    expect((await post("/api/approve", { plan: PUBLIC, approver: "a" })).body.approved).toBe(false);
    const fix = (await post("/api/fix", { plan: PUBLIC })).body;
    expect(fix.accepted).toBe(true);
    expect(fix.diff).toContain("+  publicly_accessible = false");
    expect((await post("/api/approve", { plan: fix.plan, approver: "a" })).body.approved).toBe(true);
    expect((await post("/api/approve", { plan: fix.plan, approver: " " })).body.approved).toBe(false);
  });

  it("rejects a bad fix", async () => {
    const r = (await post("/api/bad-fix", { plan: PUBLIC })).body;
    expect(r.accepted).toBe(false);
    expect(r.problems.join(" ")).toContain("deletion_protection");
  });

  it("has no code fix for a rename", async () => {
    expect((await post("/api/fix", { plan: SAMPLES.rename.plan })).status).toBe(409);
  });

  it("falls back to code when no gateway is set", async () => {
    expect((await post("/api/model-fix", { plan: PUBLIC })).body.accepted).toBe(false);
    expect((await post("/api/note", { plan: PUBLIC })).body.source).toContain("written by code");
  });

  it("rejects unreadable input and answers health", async () => {
    expect((await post("/api/review", { plan: {} })).status).toBe(422);
    expect((await post("/api/review", {})).status).toBe(422);
    const h = await request(app.getHttpServer()).get("/health");
    expect(h.body.status).toBe("ok");
    expect((await request(app.getHttpServer()).get("/")).text).toContain("merge queue");
  });
});

describe("merge queue", () => {
  it("ejects blocked changes, amends them, and merges only with a gate pass and an approver", () => {
    const q = new MergeQueue();
    q.seed();
    q.run();
    const byId = (id: number) => q.list().entries.find((e) => e.id === id)!;
    expect(byId(1).status).toBe("ejected");
    expect(byId(2).status).toBe("ready");
    expect(() => q.merge(1, "a")).toThrow();
    expect(() => q.merge(2, "")).toThrow();
    q.merge(2, "a");
    expect(byId(2).status).toBe("merged");
    q.amend(1);
    expect(byId(1).status).toBe("queued");
    q.run();
    expect(byId(1).status).toBe("ready");
    expect(byId(5).status).toBe("ejected");
    expect(() => q.amend(5)).toThrow();
  });

  it("runs over http", async () => {
    await post("/api/queue/seed", {});
    const run = (await post("/api/queue/run", {})).body;
    expect(run.counts.ejected).toBe(4);
    expect(run.counts.ready).toBe(1);
    expect((await post("/api/queue/1/amend", {})).status).toBe(201);
    expect((await post("/api/queue/1/merge", { approver: "a" })).status).toBe(409);
    await post("/api/queue/run", {});
    expect((await post("/api/queue/1/merge", { approver: "a" })).body.counts.merged).toBe(1);
    const add = await post("/api/queue/enqueue", { title: "x", author: "agent", plan: plan(rc("aws_security_group_rule.a", ["create"], sgRule({ cidr_blocks: ["0.0.0.0/0"] }))) });
    expect(add.body.entries.at(-1).status).toBe("queued");
    expect((await post("/api/queue/enqueue", { author: "robot", plan: PUBLIC })).status).toBe(400);
  });
});
