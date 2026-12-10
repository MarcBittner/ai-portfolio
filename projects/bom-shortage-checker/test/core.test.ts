import { strict as assert } from "node:assert";
import { test } from "node:test";
import { OFFERS, PARTS, SAMPLE_BOM } from "../src/catalog";
import { evaluate } from "../src/eval";
import { matchLine, parseBom } from "../src/match";
import { Chat, suggest } from "../src/model";
import { buildPlan, substitutionProblems } from "../src/plan";

const part = (id: string) => PARTS.find((p) => p.id === id)!;
const lines = parseBom(SAMPLE_BOM);
const matches = lines.map((l) => matchLine(l.text, PARTS, OFFERS));
const plan = (subs = new Map<string, string>()) => buildPlan(lines, matches, 500, 42, PARTS, OFFERS, subs);

test("every labelled line is matched or deliberately left for a person", () => {
  for (const r of evaluate()) {
    assert.equal(r.wrong, 0, r.kind);
    assert.equal(r.passed, r.total, r.kind);
  }
});

test("sample BOM leaves exactly the vague socket and the mistyped capacitor", () => {
  assert.deepEqual(lines.filter((_, i) => !matches[i].partId).map((l) => l.ref), ["J1", "C7"]);
});

test("sample build is short three parts", () => {
  const p = plan();
  assert.deepEqual(p.parts.filter((x) => x.short).map((x) => [x.partId, x.short]).sort(),
    [["c100n-16", 500], ["ldo-ks", 320], ["mcu", 30]]);
  assert.equal(p.buildable, 180);
});

test("approved substitutes close the gap", () => {
  const p = plan(new Map([["c100n-16", "c100n-25"], ["ldo-ks", "ldo-ad"], ["mcu", "mcu-new"]]));
  assert.equal(p.shortParts, 0);
  assert.equal(p.buildable, 500);
});

test("two lines using one part share its stock", () => {
  const bom = parseBom("U1, 1, KS7333-33T\nU9, 1, VM-KS7333");
  const p = buildPlan(bom, bom.map((l) => matchLine(l.text, PARTS, OFFERS)), 100, 30, PARTS, OFFERS, new Map());
  assert.equal(p.parts.length, 1);
  assert.equal(p.parts[0].short, 20);
});

test("unsafe substitutes are refused with a reason", () => {
  assert.match(substitutionProblems(part("c100n-16"), part("c100n-6")).join(), /below the 16 V/);
  assert.match(substitutionProblems(part("c100n-16"), part("c100n-0603")).join(), /footprint/);
  assert.match(substitutionProblems(part("ldo-ks"), part("ldo-18")).join(), /1.8 V/);
  assert.deepEqual(substitutionProblems(part("c100n-16"), part("c100n-25")), []);
});

test("bad rows are rejected", () => {
  assert.throws(() => parseBom("R1, many, 10k"));
  assert.throws(() => parseBom(""));
});

const says = (text: string, tier = "fallback"): Chat => async () => ({ text, tier, label: "" });
const connectors = ["usbc", "usbmicro", "batt"].map(part);

test("a model pick that passes the checks is offered, not applied", async () => {
  const s = await suggest("usb type c socket", connectors, says("A"), "v");
  assert.equal(s.partId, "usbc");
  assert.equal(s.accepted, true);
});

test("a model pick that contradicts the line is rejected by code", async () => {
  const s = await suggest("100nF 16V 0402 capacitor", [part("c100n-6")], says("A."), "v");
  assert.equal(s.accepted, false);
  assert.match(s.reason, /Rejected by code/);
});

test("model noise, outage and offline text never become a match", async () => {
  const outage: Chat = async () => { throw new Error("timeout"); };
  for (const chat of [says("A capable choice would be Z"), says("NONE"), says("A", "offline"), outage]) {
    const s = await suggest("usb socket", connectors, chat, "v");
    assert.equal(s.accepted, false, s.reply);
  }
});
