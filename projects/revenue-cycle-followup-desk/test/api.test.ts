import "reflect-metadata";
import { INestApplication } from "@nestjs/common";
import { NestFactory } from "@nestjs/core";
import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import { AppModule } from "../src/app.module";
import { PrismaService } from "../src/prisma.service";

let app: INestApplication;
let base = "";
const tokens: Record<string, string> = {};

async function call(who: string, path: string, body?: unknown) {
  const res = await fetch(`${base}/api/${path}`, {
    method: body === undefined ? "GET" : "POST",
    headers: { "content-type": "application/json", authorization: `Bearer ${tokens[who]}` },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const text = await res.text();
  return { status: res.status, body: res.headers.get("content-type")?.includes("json") ? JSON.parse(text) : text };
}

before(async () => {
  app = await NestFactory.create(AppModule, { logger: false });
  await app.listen(0);
  base = await app.getUrl().then((u) => u.replace("[::1]", "127.0.0.1"));
  for (const userId of ["analyst", "lead", "auditor"]) {
    const res = await fetch(`${base}/api/session`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ userId }) });
    tokens[userId] = (await res.json()).token;
  }
  await call("lead", "reset", {});
});

after(async () => {
  await app.close();
});

test("no token, no data", async () => {
  assert.equal((await call("nobody", "overview")).status, 401);
});

test("a refused delivery leaves the accepted data in place and blocks certification", async () => {
  const before = (await call("analyst", "overview")).body;
  await call("analyst", "deliveries", { scenario: "renamed_column" });
  const after = (await call("analyst", "overview")).body;
  assert.deepEqual(after.claims, before.claims);
  assert.match(after.feeds[1].refused.join(" "), /paid_cents/);
  assert.equal((await call("lead", "certifications", {})).status, 403);
  await call("analyst", "deliveries", { scenario: "good" });
});

test("write-off, approval, certification and an intact history", async () => {
  const claims = (await call("analyst", "overview")).body.claims as { claimNo: string; position: string }[];
  const { claimNo } = claims.find((c) => c.position === "denied")!;
  const path = `claims/${claimNo}/actions`;
  assert.equal((await call("analyst", path, { action: "request_writeoff", note: "Past the appeal date." })).status, 201);
  assert.equal((await call("analyst", path, { action: "approve_writeoff" })).status, 403);
  assert.equal((await call("lead", "certifications", {})).status, 403);
  assert.equal((await call("lead", path, { action: "approve_writeoff" })).status, 201);
  const made = await call("lead", "certifications", {});
  assert.equal(made.status, 201);
  assert.match((await call("auditor", `certifications/${made.body.id}/csv`)).body, new RegExp(`${claimNo},.*written_off`));
  assert.equal((await call("auditor", "overview")).body.certifications[0].intact, true);
  assert.equal((await call("auditor", "audit/verify")).body.ok, true);
  const history = (await call("auditor", `claims/${claimNo}`)).body.history as { action: string }[];
  assert.ok(history.some((h) => h.action === "refused"));
});

test("follow-up work survives the next delivery and the database refuses to edit history", async () => {
  await call("analyst", "claims/CLM-10404/actions", { action: "take" });
  await call("analyst", "deliveries", { scenario: "good" });
  assert.equal((await call("analyst", "claims/CLM-10404")).body.owner, "A. Rivera");
  await assert.rejects(app.get(PrismaService).$executeRaw`UPDATE "AuditEvent" SET detail = 'x' WHERE seq = 1`, /append-only/);
});
