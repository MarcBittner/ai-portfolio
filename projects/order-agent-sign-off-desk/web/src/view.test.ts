import { expect, test } from "vitest";
import type { Check, Replay } from "./types";
import { advice, agentKey, FRESH, idle, longerTerms, marked, open, request, slug, steps, TABS, tabOf, toggled } from "./view";

const line = { on: ["a", "b"], limit: 5 };

test("a month is proof only for the agent that met it first", () => {
  let s = open({ ...FRESH, line }, "oct", "q3", line);
  expect(request(s).proof).toEqual(["oct"]);
  s = { ...s, line: toggled(line, "b") };
  expect(request(s)).toMatchObject({ proof: [], opened: ["oct"] });
  s = open(s, "nov", "q3", s.line!);
  expect(request(s).proof).toEqual(["nov"]);
  s = open(s, "oct", "q3", s.line!);
  expect(request(s).proof).toEqual(["nov"]);
  expect(request({ ...s, line: { on: ["b", "a"], limit: 5 } }).proof).toEqual(["oct"]);
});

test("the months the line is set on are never written down as a test", () => {
  expect(open({ ...FRESH, line }, "q3", "q3", line).opened).toEqual({});
});

test("a model that starts to read makes it another agent", () => {
  expect(agentKey(line, { x: {} })).not.toBe(agentKey(line, {}));
});

const check: Check = { id: "x", name: "x", control: false, on: true, stops: 3, wrong: 0, wrong_value: 0, needless: 2, minutes: 60 };
const replay = { terms: { orders: 2400 }, counts: { cases: 240 }, own: false } as Replay;

test("the advice scales the minutes of the sample to a quarter", () => {
  expect(advice(check, replay)).toEqual({ tone: "warn", text: "Alone it caught nothing here. Costs 10 h a quarter" });
  expect(advice({ ...check, wrong: 2, wrong_value: 1500 }, replay).text).toBe("Without it: 2 wrong bookings, $1,500");
  expect(advice({ ...check, id: "limit", on: false, needless: 0 }, replay).text).toBe("No limit is set. Type one to see what it stops");
});

const words = (t: string, kept: object) => marked(t, kept as never).filter((p) => p.field).map((p) => `${p.field}=${p.text}`);

test("marks the quantity in its column and not in the item name or another number", () => {
  const t = "DEV-1K  Device certificates, 1,000 devices | 5 | 250.00 | 1,250.00\nTotal USD 1,250.00\n";
  expect(words(t, { lines: [{ sku: "DEV-1K", item: "DEV-1K", qty: "5", price: "250.00" }], total: "1,250.00" })).toEqual([
    "quantity=5", "price=250.00", "total=1,250.00"]);
  const mail = "  5 x TLS-OV at $5.00 each\n";
  expect(words(mail, { lines: [{ sku: "TLS-OV", item: "TLS-OV", qty: "5", price: "5.00" }] })).toEqual(["quantity=5", "price=5.00"]);
});

test("the marked pieces put together are the order again", () => {
  const t = "We need five wildcard certificates for 600.00 apiece. (Net 30)";
  const kept = { lines: [{ sku: "TLS-WILD", item: "wildcard certificates", qty: "five", price: "600.00" }], terms: "Net 30", buyer: "Nobody (" };
  expect(marked(t, kept as never).map((p) => p.text).join("")).toBe(t);
  expect(words(t, kept)).toEqual(["quantity=five", "price=600.00", "terms=Net 30"]);
});

test("longer terms", () => {
  expect(longerTerms("Payment terms: Net 30")).toBe("Payment terms: Net 90");
  expect(longerTerms("PAY_TERMS=NET 45")).toBe("PAY_TERMS=NET 90");
  expect(longerTerms("Payment: 30 days net")).toBe("Payment: 90 days net");
});

test("the next step under each verdict", () => {
  const at = (kind: string, period: string, more: object) =>
    steps({ verdict: { kind }, period, periods: [{ id: "q3" }, { id: "oct" }], repair: null, trimmed: null, next: null, ...more } as never).map((x) => x[1]);
  const trimmed = { on: [], limit: null, dropped: ["a", "b"] };
  expect(at("untested", "q3", { trimmed, next: { id: "oct", label: "October" } })).toEqual(["Drop the 2 checks that caught nothing", "Try it on October"]);
  expect(at("stop", "oct", { trimmed, repair: { id: "twin", name: "The customer has one account in finance" } })).toEqual([
    "Switch on: The customer has one account in finance"]);
  expect(at("used", "oct", { trimmed, next: { id: "nov", label: "November" } })).toEqual(["Try it on November"]);
  expect(at("confirm", "oct", {})).toEqual(["Read the memo"]);
  expect(at("used", "oct", {})).toEqual([]);
});

test("each tab has an address, and an unknown one leads to the checks", () => {
  for (const t of TABS) expect(tabOf("#" + slug(t))).toBe(t);
  expect(tabOf("#nothing")).toBe("Checks");
  expect(tabOf("")).toBe("Checks");
});

test("the page names the checks before it drops them", () => {
  expect(idle(["The customer has ordered before", "The order is not above the limit"])).toBe(
    '"The customer has ordered before" and "The order is not above the limit" caught no wrong one here that the other checks missed.');
});
