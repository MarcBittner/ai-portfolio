import { expect, test } from "vitest";
import type { Check, Limits, Offer, Run } from "./api";
import { CHANGES, nextId, notFound, outcome, whoPicked, withRequest, yuan } from "./view";

const offers = [{ id: "a", name: "Offer A" }, { id: "d", name: "Offer D" }, { id: "e", name: "Offer E" }] as Offer[];
const failed = { decision: "reject", conditions: [{ key: "waterproof", label: "Waterproof", result: "fail", says: "Only water repellent." }] } as unknown as Check;
const good = { decision: "buy", conditions: [], total: { usd: 32.714 } } as unknown as Check;
const step = (offer: string, check: Check) => ({ offer, check, source: "rules", detail: "", claims: [] }) as never;

test("the outcome names the price, the first mistake and the open offer", () => {
  const run: Run = { steps: [step("a", failed), step("e", good)], end: "buy", offer: "e", ask: ["d"], rest: [] };
  const o = outcome(run, offers);
  expect(o.title).toBe("The agent may buy Offer E for $32.71");
  expect(o.text).toBe("Its first pick, Offer A, was refused. Only water repellent. Offer D would also do if the seller gives the right answer.");
});

test("no offer and an open offer read differently", () => {
  expect(outcome({ steps: [step("a", failed)], end: "none", offer: null, ask: [], rest: [] }, offers).title).toContain("No offer");
  expect(outcome({ steps: [step("a", failed)], end: "ask", offer: null, ask: ["d"], rest: [] }, offers).tone).toBe("ask");
});

test("a sentence without a price keeps the price in the field", () => {
  const old = { height: 140, most: 40, waterproof: true } as Limits;
  const got = withRequest(old, { height: 120, weight: null, colour: null, most: null, by: null, waterproof: false, no_down: false, returns: false });
  expect([got.height, got.most, got.waterproof]).toEqual([120, 40, false]);
});

test("the reader is told what the sentence left out", () => {
  const none = { height: null, weight: null, colour: null, most: null, by: null, waterproof: true, no_down: false, returns: false };
  expect(notFound(none, { height: 140, most: 40 } as Limits)).toBe("Fields filled. Not in the sentence: height (still 140 cm), weight (not checked), highest total (still $40), date (not checked).");
  expect(notFound({ ...none, height: 120, weight: 25, most: 30, by: "2026-03-20" }, {} as Limits)).toContain("Check them");
});

test("changes at the checkout edit the line of the chosen size only", () => {
  const text = "外套 ¥99起\n130码 ¥119\n140码 ¥129";
  const check = { conditions: [{ key: "size", quotes: [{ line: 3, text: "140码 ¥129" }] }] } as unknown as Check;
  const by = (label: string) => CHANGES.find((c) => c.label === label)!.apply(text, check);
  expect(by("Price up ¥20")).toBe("外套 ¥99起\n130码 ¥119\n140码 ¥149");
  expect(by("Size sells out")).toBe("外套 ¥99起\n130码 ¥119\n140码 ¥129 已售罄");
  expect(by("Nothing")).toBe(text);
});

test("a new listing takes the next free letter", () => {
  expect(nextId(offers)).toEqual({ id: "b", name: "Offer B" });
  expect(yuan(-20)).toBe("−¥20");
});

test("the reader is told when a model dropped out halfway", () => {
  const s = (source: string, detail = "") => ({ source, detail }) as never;
  const said = (...steps: never[]) => whoPicked({ steps } as unknown as Run);
  expect(said(s("model"))).toBe("A model picked.");
  expect(said(s("rules", "No model is connected."))).toBe("No model is connected. Plain rules picked: the cheapest title first, like a hasty shopper.");
  expect(said(s("model"), s("rules", "The model did not answer."))).toContain("A model picked 1 of 2, plain rules the rest");
});
