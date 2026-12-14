import { strict as assert } from "node:assert";
import { test } from "node:test";
import { OFFERS, PARTS, SAMPLE_ORDERS } from "../src/catalog";
import { evaluate } from "../src/eval";
import { matchLine, parseOrders } from "../src/match";
import { Chat, suggest } from "../src/model";
import { buildPlan, substitutionProblems } from "../src/plan";

const part = (id: string) => PARTS.find((p) => p.id === id)!;
const lines = parseOrders(SAMPLE_ORDERS);
const matches = lines.map((l) => matchLine(l.text, PARTS, OFFERS));
const plan = (subs = new Map<string, string>()) => buildPlan(lines, matches, 40, 5, PARTS, OFFERS, subs);

test("every labelled line is matched or deliberately left for a person", () => {
  for (const r of evaluate()) {
    assert.equal(r.wrong, 0, r.kind);
    assert.equal(r.passed, r.total, r.kind);
  }
});

test("sample list leaves exactly the vague pads line and the mistyped battery number", () => {
  assert.deepEqual(lines.filter((_, i) => !matches[i].partId).map((l) => l.ref), ["PADS-X", "BAT-X"]);
});

test("sample queue is short three parts", () => {
  const p = plan();
  assert.deepEqual(p.parts.filter((x) => x.short).map((x) => [x.partId, x.short]).sort(),
    [["bat-a", 22], ["belt-a", 28], ["pad-trn-a", 24]]);
  assert.equal(p.ready, 12);
});

test("approved substitutes close the gap", () => {
  const p = plan(new Map([["pad-trn-a", "pad-trn-o"], ["bat-a", "bat-c"], ["belt-a", "belt-b"]]));
  assert.equal(p.shortParts, 0);
  assert.equal(p.ready, 40);
});

test("two lines using one part share its stock", () => {
  const orders = parseOrders("BRK-F, 1, RB-PAD-TRN-F-CER\nBRK-2, 1, FL-PAD-TA");
  const p = buildPlan(orders, orders.map((l) => matchLine(l.text, PARTS, OFFERS)), 10, 5, PARTS, OFFERS, new Map());
  assert.equal(p.parts.length, 1);
  assert.equal(p.parts[0].short, 4);
});

test("unsafe substitutes are refused with a reason", () => {
  assert.match(substitutionProblems(part("bat-a"), part("bat-d")).join(), /below the 650 CCA/);
  assert.match(substitutionProblems(part("bat-a"), part("bat-e")).join(), /fits H7/);
  assert.match(substitutionProblems(part("bat-a"), part("bat-b")).join(), /family differs/);
  assert.match(substitutionProblems(part("pad-trn-a"), part("pad-spr")).join(), /fits SPR/);
  assert.match(substitutionProblems(part("pad-trn-a"), part("pad-trn-e")).join(), /grade 3/);
  assert.deepEqual(substitutionProblems(part("pad-trn-a"), part("pad-trn-o")), []);
  assert.deepEqual(substitutionProblems(part("belt-a"), part("belt-b")), []);
});

test("a superseded part number is flagged", () => {
  const belt = plan().parts.find((p) => p.partId === "belt-a")!;
  assert.ok(belt.flags.some((f) => /superseded/.test(f)));
});

test("bad rows are rejected", () => {
  assert.throws(() => parseOrders("BRK, many, pads"));
  assert.throws(() => parseOrders(""));
});

const says = (text: string, tier = "fallback"): Chat => async () => ({ text, tier, label: "" });
const pads = ["pad-trn-a", "pad-trn-o", "pad-trn-e", "pad-spr"].map(part);

test("a model pick that passes the checks is offered, not applied", async () => {
  const s = await suggest("brake pads for the transit van", pads, says("A"), "v");
  assert.equal(s.partId, "pad-trn-a");
  assert.equal(s.accepted, true);
});

test("a model pick that contradicts the line is rejected by code", async () => {
  const s = await suggest("brake pads for the transit van", [part("pad-spr")], says("A."), "v");
  assert.equal(s.accepted, false);
  assert.match(s.reason, /Rejected by code/);
});

test("model noise, outage and offline text never become a match", async () => {
  const outage: Chat = async () => { throw new Error("timeout"); };
  for (const chat of [says("A capable choice would be Z"), says("NONE"), says("A", "offline"), outage]) {
    const s = await suggest("pads for the big vans", pads, chat, "v");
    assert.equal(s.accepted, false, s.reply);
  }
});
