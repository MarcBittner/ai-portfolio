import { describe, expect, it } from "vitest";
import { plan, type Member } from "../src/server/rules.js";

const NOW = new Date("2026-12-11T14:30:00Z");
const member = (id: string, over: Partial<Member> = {}): Member => ({
  id, phone: `+1-202-555-01${id.slice(-2)}`, city: "New York", zone: "America/New_York",
  balanceCents: 7500, optedOut: false, textsThisWeek: 0, ...over,
});
const only = (m: Member) => plan([m], NOW)[0];

describe("send-time rules", () => {
  it("sends to a member who still owes and may be texted", () => {
    expect(only(member("M-01"))).toMatchObject({ send: true, reason: null, amountCents: 7500 });
  });
  it("holds a repaid, opted-out or capped member", () => {
    expect(only(member("M-01", { balanceCents: 0 })).reason).toBe("repaid");
    expect(only(member("M-01", { optedOut: true })).reason).toBe("opted_out");
    expect(only(member("M-01", { textsThisWeek: 3 })).reason).toBe("weekly_cap");
  });
  it("applies quiet hours in the member's own time zone, 8 AM to 9 PM", () => {
    const la = member("M-01", { zone: "America/Los_Angeles" });
    expect(plan([la], NOW)[0].reason).toBe("quiet_hours");
    expect(plan([la], new Date("2026-12-11T16:00:00Z"))[0].send).toBe(true);
    expect(plan([member("M-01")], new Date("2026-12-12T02:00:00Z"))[0].reason).toBe("quiet_hours");
  });
  it("texts a shared phone once, and a STOP from one profile covers the phone", () => {
    const a = member("M-01");
    const b = member("M-02", { phone: a.phone });
    expect(plan([a, b], NOW).map((v) => v.reason)).toEqual([null, "duplicate_phone"]);
    expect(plan([a, { ...b, optedOut: true }], NOW).map((v) => v.reason)).toEqual(["opted_out", "opted_out"]);
  });
});
