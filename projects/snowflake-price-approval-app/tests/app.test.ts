import { beforeAll, beforeEach, expect, test } from "vitest";
import { currentUser } from "@/lib/identity";
import { decide, listRequests, raise } from "@/lib/requests";
import { connectionOptions, reset, warehouse, type Warehouse } from "@/lib/warehouse";

let db: Warehouse;
beforeAll(async () => {
  db = await warehouse();
});
beforeEach(() => reset());

const find = async (user: string, id: string) => (await listRequests(db, user)).find((r) => r.request_id === id)!;
const order = { account: "Nordhaven Water", sku: "VLV-080", quantity: 5, discount_pct: 8, reason: "Volume order" };

test("the views set the approver from the discount and margin rules", async () => {
  const levels = Object.fromEntries((await listRequests(db, "PRIYA.SHAH")).map((r) => [r.request_id, r.required_role]));
  expect(levels["PR-1001"]).toBe("manager");
  expect(levels["PR-1002"]).toBe("rep");
  expect(levels["PR-1003"]).toBe("director");
});

test("a user sees only their region", async () => {
  expect(new Set((await listRequests(db, "IVA.KOVAC")).map((r) => r.region))).toEqual(new Set(["North"]));
  expect(new Set((await listRequests(db, "PRIYA.SHAH")).map((r) => r.region))).toEqual(new Set(["North", "South"]));
  await expect(decide(db, "IVA.KOVAC", "PR-1002", "approved")).rejects.toMatchObject({ status: 404 });
});

test("the update refuses a user below the required level", async () => {
  await expect(decide(db, "IVA.KOVAC", "PR-1003", "approved")).rejects.toMatchObject({ status: 409 });
  expect((await find("IVA.KOVAC", "PR-1003")).status).toBe("open");
});

test("a request is decided once", async () => {
  const results = await Promise.allSettled([decide(db, "IVA.KOVAC", "PR-1001", "approved"), decide(db, "PRIYA.SHAH", "PR-1001", "rejected")]);
  expect(results.filter((r) => r.status === "fulfilled")).toHaveLength(1);
  expect((await find("IVA.KOVAC", "PR-1001")).decided_by).toBeTruthy();
});

test("a new request gets the next number and nobody signs off their own exception", async () => {
  await raise(db, "IVA.KOVAC", { ...order, discount_pct: 15 });
  const row = await find("IVA.KOVAC", "PR-1009");
  expect(row.required_role).toBe("manager");
  expect(row.blocked_reason).toBe("You raised it, so someone else decides.");
});

test("a rep approves their own request within their limit", async () => {
  await raise(db, "NORA.LIND", order);
  await decide(db, "NORA.LIND", "PR-1009", "approved");
  expect((await find("NORA.LIND", "PR-1009")).status).toBe("approved");
});

test("bad input and another region are refused", async () => {
  await expect(raise(db, "NORA.LIND", { ...order, discount_pct: 90 })).rejects.toMatchObject({ status: 422 });
  await expect(raise(db, "NORA.LIND", { ...order, account: "Iberia Chemicals" })).rejects.toMatchObject({ status: 403 });
});

test("behind SPCS the user comes from the ingress header only", () => {
  const spoof = new Headers({ "x-demo-user": "PRIYA.SHAH" });
  expect(() => currentUser(spoof, "snowflake")).toThrow();
  expect(currentUser(new Headers({ "sf-context-current-user": "IVA.KOVAC", "x-demo-user": "PRIYA.SHAH" }), "snowflake")).toBe("IVA.KOVAC");
});

test("the Snowflake connection uses the mounted token", () => {
  const env = { SNOWFLAKE_ACCOUNT: "a", SNOWFLAKE_HOST: "h", SNOWFLAKE_WAREHOUSE: "w", SNOWFLAKE_DATABASE: "d", SNOWFLAKE_SCHEMA: "s" };
  expect(connectionOptions(env, () => "t")).toMatchObject({ authenticator: "OAUTH", token: "t" });
  expect(() => connectionOptions({}, () => "t")).toThrow("SNOWFLAKE_ACCOUNT");
});
