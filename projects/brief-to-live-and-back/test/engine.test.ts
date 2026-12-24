import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { beforeEach, expect, test } from "vitest";
import { Desk, type OrderInput } from "../src/server/engine";
import { SAMPLES } from "../src/shared/brief";
import { ROUTES, SYSTEMS } from "../src/shared/types";

const WS = "11111111-1111-4111-8111-111111111111";
let clock = Date.parse("2026-12-24T12:00:00Z");
let desk: Desk;
let slug: string;
let n = 0;

const buyer = (over: Partial<OrderInput> = {}): OrderInput => {
  n += 1;
  return { key: `key-${n}`, name: `Person ${n}`, email: `p${n}@example.com`, phone: "", optIn: false, card: "works", ...over };
};
const held = (system: "payments" | "crm" | "email" | "warehouse") => desk.received(WS, system);
const orders = () => desk.state(WS).orders;

function live(charge: "now" | "ship" = "now", units = 100, brief = SAMPLES[0]!.text): void {
  desk = new Desk(":memory:", { now: () => clock });
  desk.open(WS);
  desk.setBrief(WS, brief);
  desk.decide(WS, { units, charge, phone: "optional" });
  slug = desk.goLive(WS).slug;
}
beforeEach(() => {
  n = 0;
  live();
});

test("a page cannot go live while a question is open", () => {
  const d = new Desk(":memory:", { now: () => clock });
  d.open(WS);
  d.setBrief(WS, SAMPLES[0]!.text);
  expect(() => d.goLive(WS)).toThrow(/still open/);
  expect(d.state(WS).idea.state).toBe("draft");
});

test("one order reaches all four systems, each with only its own fields", () => {
  expect(desk.order(slug, buyer({ phone: "+1 555 0100", optIn: true })).outcome).toBe("done");
  expect(held("payments")[0]).toMatchObject({ kind: "charge", amount: 3800, email: "p1@example.com" });
  expect(held("crm")).toEqual([{ email: "p1@example.com", name: "Person 1", phone: "+1 555 0100", optIn: true, tags: ["A card deck for hard conversations"] }]);
  expect(held("email")[0]).toMatchObject({ to: "p1@example.com", subject: expect.stringContaining("Your order") });
  const row = held("warehouse")[0]!;
  expect(Object.keys(row).sort()).toEqual(["amount", "day", "event", "person"]);
  expect(JSON.stringify(row)).not.toMatch(/p1|Person|555/);
});

test("the same button pressed twice is one order and one charge", () => {
  const b = buyer();
  expect(desk.order(slug, b).outcome).toBe("done");
  expect(desk.order(slug, b).outcome).toBe("done");
  expect(held("payments")).toHaveLength(1);
  expect(orders()).toHaveLength(1);
});

test("a payment event delivered twice, or with a wrong signature, changes nothing more", () => {
  desk.order(slug, buyer());
  const [e] = desk.events(WS);
  expect(desk.webhook(e!.body, e!.signature)).toBe("seen before");
  expect(() => desk.webhook(e!.body.replace("3800", "1"), e!.signature)).toThrow(/signature/);
  expect(held("email")).toHaveLength(1);
});

test("a declined card takes no place and leaves no name behind", () => {
  live("now", 1);
  expect(desk.order(slug, buyer({ card: "declined" })).outcome).toBe("declined");
  expect(orders()[0]).toMatchObject({ state: "declined", name: null, email: null });
  expect(desk.order(slug, buyer()).outcome).toBe("done");
  expect(desk.order(slug, buyer()).outcome).toBe("sold out");
  expect(held("payments").filter((p) => p.kind === "charge")).toHaveLength(1);
});

test("a declined buyer can try again with another card on the same page", () => {
  const b = buyer({ card: "declined" });
  desk.order(slug, b);
  expect(desk.order(slug, { ...b, card: "works" }).outcome).toBe("done");
  expect(held("payments")).toHaveLength(1);
});

test("while the CRM is down orders go on, and it catches up once when it is back", () => {
  desk.setDown(WS, "crm", true);
  for (let i = 0; i < 3; i++) desk.order(slug, buyer());
  expect([held("crm").length, held("email").length]).toEqual([0, 3]);
  clock += 60_000;
  desk.drain();
  expect(desk.state(WS).systems.crm).toMatchObject({ waiting: 3 });
  desk.setDown(WS, "crm", false);
  desk.drain();
  expect(held("crm")).toHaveLength(3);
});

test("a crash after the other system answered does not repeat the work", () => {
  let boom = true;
  desk = new Desk(":memory:", { now: () => clock, afterCall: () => { if (boom) { boom = false; throw new Error("power cut"); } } });
  desk.open(WS);
  desk.setBrief(WS, SAMPLES[2]!.text);
  slug = desk.goLive(WS).slug;
  expect(() => desk.order(slug, buyer())).toThrow("power cut");
  desk.drain();
  expect([held("crm").length, held("email").length, held("warehouse").length]).toEqual([1, 1, 1]);
});

test("dropping returns every payment once, tells every buyer, keeps only those who asked to stay", () => {
  desk.order(slug, buyer({ optIn: true }));
  desk.order(slug, buyer());
  desk.order(slug, buyer());
  const plan = desk.state(WS).plan!;
  // 3 x 38.00 back, 3 x 1.40 in fees gone, 1 stays, 2 erased
  expect(plan).toMatchObject({ refunds: 3, refundTotal: 11400, feesLost: 420, stay: 1, erase: 2 });
  desk.drop(WS, "We are not making the deck.");
  desk.drop(WS, "We are not making the deck.");
  const s = desk.state(WS);
  expect(s.idea.state).toBe("closed");
  expect(held("payments").filter((p) => p.kind === "refund").map((p) => p.amount)).toEqual([3800, 3800, 3800]);
  expect(held("crm")).toEqual([{ email: "p1@example.com", name: "Person 1", phone: "", optIn: true, tags: [] }]);
  expect(s.orders.every((o) => o.name === null && o.email === null && o.phone === null)).toBe(true);
  expect(JSON.stringify(held("email"))).not.toContain("example.com");
  expect(held("email").filter((m) => String(m.text).includes("not making the deck"))).toHaveLength(3);
  expect(held("warehouse").reduce((sum, r) => sum + Number(r.amount), 0)).toBe(0);
  expect(desk.order(slug, buyer()).outcome).toBe("closed");
});

test("charging at shipping means a drop costs no fees and refunds nothing", () => {
  live("ship");
  desk.order(slug, buyer());
  desk.order(slug, buyer({ card: "closes" }));
  expect(desk.state(WS).plan).toMatchObject({ refunds: 0, releases: 2, refundTotal: 0, feesLost: 0 });
  desk.drop(WS, "");
  expect(held("payments").map((p) => p.kind)).toEqual(["hold", "hold", "release", "release"]);
  expect(desk.state(WS).idea.state).toBe("closed");
});

test("a refund that bounces keeps that one person's details until the money is back", () => {
  desk.order(slug, buyer({ card: "closes" }));
  desk.order(slug, buyer());
  desk.drop(WS, "");
  let s = desk.state(WS);
  expect(s.idea.state).toBe("closing");
  expect(s.orders.map((o) => [o.state, o.email])).toEqual([["refund failed", "p1@example.com"], ["erased", null]]);
  expect(held("email").filter((m) => String(m.subject).includes("money"))).toHaveLength(1);
  expect(() => desk.settle(WS, s.orders[0]!.id, " ")).toThrow(/reference/);
  desk.settle(WS, s.orders[0]!.id, "Bank transfer 7741");
  s = desk.state(WS);
  expect(s.idea.state).toBe("closed");
  expect(s.orders[0]).toMatchObject({ state: "erased", email: null });
  expect(() => desk.settle(WS, s.orders[0]!.id, "again")).toThrow(/not waiting/);
});

test("a payment confirmed after the drop is sent straight back", () => {
  desk.setDown(WS, "payments", true);
  expect(desk.order(slug, buyer()).outcome).toBe("waiting");
  desk.drop(WS, "");
  expect(desk.state(WS).idea.state).toBe("closing");
  desk.setDown(WS, "payments", false);
  desk.drain();
  expect(held("payments").map((p) => p.kind)).toEqual(["charge", "refund"]);
  expect(desk.state(WS).idea.state).toBe("closed");
});

test("nobody is erased before the closing email has gone out", () => {
  desk.order(slug, buyer());
  desk.setDown(WS, "email", true);
  desk.drop(WS, "");
  expect(orders()[0]).toMatchObject({ state: "money back", email: "p1@example.com" });
  desk.setDown(WS, "email", false);
  desk.drain();
  expect(desk.state(WS).idea.state).toBe("closed");
});

test("one person with two orders is erased with the second, not the first", () => {
  const same = { email: "Sam@Example.com", name: "Sam" };
  desk.order(slug, buyer({ ...same, card: "closes" }));
  desk.order(slug, buyer(same));
  expect(held("crm")).toHaveLength(1);
  desk.drop(WS, "");
  expect(held("crm")).toHaveLength(1);
  desk.settle(WS, orders()[0]!.id, "cheque 12");
  expect(held("crm")).toHaveLength(0);
});

test("a restart in the middle of a drop picks up where it stopped", () => {
  const file = join(mkdtempSync(join(tmpdir(), "desk-")), "a.db");
  desk = new Desk(file, { now: () => clock });
  desk.open(WS);
  desk.setBrief(WS, SAMPLES[0]!.text);
  desk.decide(WS, { units: 9, charge: "now", phone: "no" });
  slug = desk.goLive(WS).slug;
  desk.order(slug, buyer());
  desk.setDown(WS, "payments", true);
  desk.drop(WS, "");
  desk.close();
  desk = new Desk(file, { now: () => clock });
  desk.setDown(WS, "payments", false);
  desk.drain();
  expect(held("payments").map((p) => p.kind)).toEqual(["charge", "refund"]);
  expect(desk.state(WS).idea.state).toBe("closed");
});

test("the people who stayed are still there for the next idea", () => {
  desk.order(slug, buyer({ optIn: true }));
  expect(() => desk.next(WS)).toThrow(/still/);
  desk.drop(WS, "");
  desk.next(WS);
  const s = desk.state(WS);
  expect([s.idea.state, s.systems.crm.count, s.orders.length]).toEqual(["draft", 1, 0]);
});

test("a waiting list has no payments, and drops the same way", () => {
  live("now", 1, SAMPLES[2]!.text);
  desk.order(slug, buyer());
  expect(held("payments")).toEqual([]);
  desk.drop(WS, "");
  expect(desk.state(WS).idea.state).toBe("closed");
  expect(held("crm")).toEqual([]);
});

test("sixty invented buyers, counted by hand", () => {
  live("now", 500);
  // Of 60: every 15th from the 8th is declined (4). The rest order: 56. Every 10th from the 4th presses twice (6).
  expect(desk.traffic(WS)).toEqual({ people: 60, presses: 66, orders: 56, declined: 4, soldOut: 0 });
  expect(held("payments").filter((p) => p.kind === "charge")).toHaveLength(56);
  expect(desk.state(WS).idea.sold).toBe(56);
  live("now", 50);
  expect(desk.traffic(WS)).toMatchObject({ orders: 50 });
  expect(desk.state(WS).idea.sold).toBe(50);
});

test("visitors have their own desk", () => {
  const other = "22222222-2222-4222-8222-222222222222";
  desk.open(other);
  desk.order(slug, buyer());
  expect(desk.state(other).orders).toEqual([]);
  desk.reset(WS);
  expect(desk.state(WS).idea.state).toBe("draft");
  expect(desk.order(slug, buyer()).outcome).toBe("closed");
});

test("one person with two orders is erased everywhere, whichever system answers last", () => {
  for (const late of ["crm", "email", "warehouse"] as const) {
    live();
    const same = { email: "sam@example.com", name: "Sam" };
    desk.order(slug, buyer(same));
    desk.order(slug, buyer(same));
    desk.setDown(WS, late, true);
    desk.drop(WS, "");
    desk.setDown(WS, late, false);
    clock += 60_000;
    desk.drain();
    expect(desk.state(WS).idea.state).toBe("closed");
    expect([late, held("crm").length, JSON.stringify(held("email")).includes("sam@")]).toEqual([late, 0, false]);
  }
});

test("each system holds only fields from the routing table", () => {
  desk.order(slug, buyer({ phone: "+1 555 0100", optIn: true }));
  desk.drop(WS, "");
  for (const s of SYSTEMS) for (const row of held(s)) for (const k of Object.keys(row)) expect(ROUTES[s], `${s}.${k}`).toContain(k);
});

test("the plan counts someone who asked to stay with an earlier idea as staying", () => {
  desk.order(slug, buyer({ email: "sam@example.com", optIn: true }));
  desk.drop(WS, "");
  desk.next(WS);
  desk.setBrief(WS, SAMPLES[2]!.text);
  slug = desk.goLive(WS).slug;
  desk.order(slug, buyer({ email: "sam@example.com" }));
  expect(desk.state(WS).plan).toMatchObject({ stay: 1, erase: 0 });
});

test("a shipping month in the past is refused", () => {
  const d = new Desk(":memory:", { now: () => clock });
  d.open(WS);
  expect(() => d.decide(WS, { ship: "2026-11" })).toThrow(/passed/);
  d.decide(WS, { ship: "2026-12" });
});

test("a full page is taken down in one go, without holding up the other visitors for long", () => {
  live("now", 5000);
  for (let i = 0; i < 18; i++) desk.traffic(WS);
  expect(desk.state(WS).idea.sold).toBe(1000);
  const start = performance.now();
  desk.drop(WS, "");
  expect(performance.now() - start).toBeLessThan(5000);
  expect(desk.state(WS).receipt).toMatchObject({ refunded: 999, personalLeft: 1 });
});
