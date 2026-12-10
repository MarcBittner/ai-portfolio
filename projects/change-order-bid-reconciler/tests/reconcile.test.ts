import { describe, expect, it } from "vitest";
import { reconcile } from "@/lib/reconcile";
import { LINES, ORDERS } from "@/lib/seed";

const row = (orders = ORDERS, code = "09-290") => reconcile(LINES, orders).rows.find((r) => r.code === code)!;
const drywall = (status: "pending" | "approved" | "rejected") => [
  ...ORDERS,
  { code: "09-290", quantity: 58, status, note: "", readBy: "" },
];

describe("reconcile", () => {
  it("flags installed work beyond bid plus approved changes and prices it at the bid rate", () => {
    expect(row()).toMatchObject({ overQty: 58, atRiskCents: 58 * 3900, flag: "overrun" });
  });
  it("counts approved changes toward what is authorized", () => {
    expect(row(ORDERS, "03-300")).toMatchObject({ authorizedQty: 128, overQty: 6 });
  });
  it("keeps a pending change at risk until it is approved", () => {
    expect(row(drywall("pending"))).toMatchObject({ overQty: 58, flag: "waiting" });
    expect(row(drywall("approved"))).toMatchObject({ overQty: 0, flag: "near" });
  });
  it("ignores rejected changes", () => {
    expect(row(drywall("rejected")).flag).toBe("overrun");
  });
});
