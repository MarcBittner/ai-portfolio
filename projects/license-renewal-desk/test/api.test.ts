import type { Server } from "node:http";
import supertest from "supertest";
import { afterAll, beforeAll, beforeEach, describe, expect, it } from "vitest";
import { createApp } from "../src/app.js";
import { openDb, seed, type Db } from "../src/db.js";
import { queueOneQuery, queueRowByRow } from "../src/queries.js";

let db: Db;
let server: Server;
const api = () => supertest(server);

beforeAll(async () => {
  db = await openDb();
  server = createApp(db).listen(0, "127.0.0.1");
});
afterAll(async () => {
  server.close();
  await db.end();
});
beforeEach(() => seed(db));

const idOf = async (licenseNo: string): Promise<number> =>
  (await api().get("/api/renewals")).body.find((r: { license_no: string }) => r.license_no === licenseNo).id;

async function checked(licenseNo: string) {
  const id = await idOf(licenseNo);
  await api().post(`/api/renewals/${id}/check`).expect(200);
  return id;
}

const charges = async (id: number) =>
  (await db.query<{ n: number }>("SELECT count(*)::int AS n FROM finance_charges WHERE renewal_id = $1", [id])).rows[0]!.n;

describe("intake", () => {
  const form = { licenseNo: "rn-130555", holder: "Jordan Okafor", licenseType: "Registered Nurse", email: "jordan@example.org", ceHours: "25" };

  it("names every bad field", async () => {
    const res = await api().post("/api/renewals").send({ licenseNo: "12", holder: "", licenseType: "x", email: "no", ceHours: "a" }).expect(422);
    expect(Object.keys(res.body.fields).sort()).toEqual(["ceHours", "email", "holder", "licenseNo", "licenseType"]);
  });

  it("accepts a good form once and refuses a second open one", async () => {
    await api().post("/api/renewals").send(form).expect(201);
    await api().post("/api/renewals").send(form).expect(409);
  });
});

describe("license check", () => {
  it("passes an active license with enough hours", async () => {
    const res = await api().post(`/api/renewals/${await idOf("RN-104233")}/check`).expect(200);
    expect(res.body.status).toBe("verified");
  });

  it.each([["RN-118907", "24 required"], ["EMT-20981", "suspended"]])("sends back %s", async (licenseNo, reason) => {
    const res = await api().post(`/api/renewals/${await idOf(licenseNo)}/check`).expect(200);
    expect(res.body.status).toBe("needs_fix");
    expect(res.body.problems.join(" ")).toContain(reason);
  });
});

describe("fee charge", () => {
  it("charges twice with the old handler when the reply is lost", async () => {
    const id = await checked("RN-104233");
    await api().post(`/api/renewals/${id}/approve`).send({ financeMode: "reply_lost", handler: "before" }).expect(200);
    expect(await charges(id)).toBe(2);
    expect((await api().get("/api/reconciliation")).body.chargedTwice).toBe(1);
  });

  it("charges once with the fixed handler", async () => {
    const id = await checked("RN-104233");
    await api().post(`/api/renewals/${id}/approve`).send({ financeMode: "reply_lost", handler: "after" }).expect(200);
    expect(await charges(id)).toBe(1);
  });

  it("answers 424 and approves nothing when finance is down", async () => {
    const id = await checked("RN-104233");
    await api().post(`/api/renewals/${id}/approve`).send({ financeMode: "down" }).expect(424);
    expect(await charges(id)).toBe(0);
    await api().post(`/api/renewals/${id}/approve`).send({ financeMode: "healthy" }).expect(200);
    expect(await charges(id)).toBe(1);
  });

  it("starts one charge for two simultaneous approvals", async () => {
    const id = await checked("RN-104233");
    const both = await Promise.all([1, 2].map(() => api().post(`/api/renewals/${id}/approve`).send({ handler: "before" })));
    expect(both.map((r) => r.status).sort()).toEqual([200, 409]);
    expect(await charges(id)).toBe(1);
  });

  it("refuses an unchecked renewal", async () => {
    await api().post(`/api/renewals/${await idOf("RN-104233")}/approve`).send({}).expect(409);
  });
});

describe("queue query", () => {
  it("returns the same rows in one statement", async () => {
    const slow = await queueRowByRow(db, true);
    const fast = await queueOneQuery(db, true);
    expect(fast.rows).toEqual(slow.rows);
    expect(slow.statements).toBe(slow.rows.length + 1);
    expect(fast.statements).toBe(1);
  });
});

it("answers bad input without a server error", async () => {
  await api().post("/api/renewals").set("content-type", "application/json").send("{").expect(400);
  await api().post("/api/renewals/abc/check").expect(404);
  await api().get("/api/nothing").expect(404);
});
