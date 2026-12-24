import type { AddressInfo } from "node:net";
import type { Server } from "node:http";
import { randomUUID } from "node:crypto";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { createApp } from "../server/app";
import { openDb, type Db } from "../server/db";

let db: Db, server: Server, base: string;
beforeAll(async () => {
  db = await openDb();
  server = createApp(db, { fetcher: async () => { throw new Error("offline"); } }).listen(0);
  base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
});
afterAll(async () => { server.close(); await db.close(); });

const client = (visitor: string = randomUUID()) => async (role: string, path: string, body?: unknown) => {
  const res = await fetch(base + path, {
    method: body === undefined ? "GET" : "POST",
    headers: { "x-visitor": visitor, "x-role": role, "content-type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  return { status: res.status, body: (await res.json()) as any };
};
const request = { unitId: "BU-01", day: 0 };

describe(`REST API on ${process.env.SQLSERVER_URL ? "SQL Server" : "SQLite"}`, () => {
  it("runs request, mitigation, approval and the log", async () => {
    const api = client();
    const made = await api("planner", "/api/requests", request);
    expect(made.status).toBe(201);
    const path = `/api/requests/${made.body.id}/decision`;
    expect((await api("planner", path, { decision: "approved" })).status).toBe(403);
    expect((await api("officer", path, { decision: "approved" })).status).toBe(422);
    expect((await api("officer", path, { decision: "approved", note: "Light before 11 and notify the school" })).status).toBe(200);
    expect((await api("officer", path, { decision: "returned", note: "changed my mind" })).status).toBe(409);
    const units = await api("viewer", "/api/units?day=0");
    expect(units.body[0].request.status).toBe("approved");
    expect((await api("viewer", "/api/audit")).body.map((e: any) => e.action)).toEqual(["Approved ignition", "Requested ignition"]);
  });
  it("refuses a second open request and an out-of-prescription day", async () => {
    const api = client();
    await api("planner", "/api/requests", request);
    expect((await api("planner", "/api/requests", request)).status).toBe(409);
    expect((await api("planner", "/api/requests", { unitId: "BU-01", day: 2 })).status).toBe(409);
  });
  it("keeps visitors apart and resets only one", async () => {
    const a = client(), b = client();
    const made = await a("planner", "/api/requests", request);
    expect((await b("officer", `/api/requests/${made.body.id}/decision`, { decision: "returned", note: "not your request" })).status).toBe(404);
    await b("planner", "/api/reset", {});
    expect((await a("viewer", "/api/audit")).body).toHaveLength(1);
  });
  it("validates input", async () => {
    const api = client();
    expect((await api("viewer", "/api/units?day=99")).status).toBe(422);
    expect((await api("planner", "/api/requests", { unitId: "nope", day: 0 })).status).toBe(404);
    expect((await client("x")("viewer", "/api/audit")).status).toBe(400);
  });
  it("answers 424 when the weather service is down", async () => {
    const res = await client()("viewer", "/api/units/BU-01/live?day=0");
    expect(res.status).toBe(424);
  });
});
