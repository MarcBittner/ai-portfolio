import assert from "node:assert/strict";
import { test } from "node:test";
import { adjudicate } from "../src/adjudicate";
import { classifyRules } from "../src/classify";
import { MEMBERS, SCENARIOS } from "../src/data";
import { Ledger } from "../src/ledger";
import { Classified, Member } from "../src/types";

const member = (id: string): Member => structuredClone(MEMBERS.find((m) => m.id === id)!);
const run = (id: string) => {
  const sc = SCENARIOS.find((s) => s.id === id)!;
  return { sc, lines: sc.lines.map(classifyRules) };
};

test("rules map phrases, name outside services, and refuse ambiguous lines", () => {
  const code = (t: string) => classifyRules({ text: t, qty: 1, unitCents: 100 }).code;
  assert.equal(code("Annual PE"), "EXAM");
  assert.equal(code("4DX snap"), "HW_TEST");
  assert.equal(code("Spay"), "NONE");
  assert.equal(code("Dental prophy w/ 2 extractions"), null);
  assert.equal(code("Dental X-rays"), null);
  assert.equal(code("Rabies titer"), null);
  assert.equal(code("Cardiac eval"), null);
});

test("every adjudication sums exactly and never goes negative", () => {
  for (const sc of SCENARIOS) {
    const a = adjudicate(member(sc.memberId), sc.lines.map(classifyRules));
    assert.equal(a.planCents + a.discountCents + a.memberCents, a.grossCents, sc.id);
    for (const l of a.lines) assert.ok(l.memberCents >= 0 && l.planCents >= 0 && l.discountCents >= 0, `${sc.id} ${l.text}`);
  }
});

test("plan covers up to the allowance, discounts the rest, and respects the yearly limit", () => {
  const dental: Classified = { text: "Dental cleaning", qty: 1, unitCents: 28000, code: "DENTAL", source: "rules", why: "" };
  const a = adjudicate(member("m-miso"), [dental]);
  assert.equal(a.lines[0].planCents, 20000);
  assert.equal(a.lines[0].discountCents, 800);
  assert.equal(a.lines[0].memberCents, 7200);
  const twice = adjudicate(member("m-miso"), [dental, dental]);
  assert.equal(twice.lines[1].treatment, "discount");
  assert.equal(twice.consumed.DENTAL, 1);
});

test("grace keeps coverage, paused removes it, unmapped lines are billed in full", () => {
  const grace = run("grace-and-limit");
  const a = adjudicate(member("m-pepper"), grace.lines);
  assert.equal(a.coverage, "grace");
  assert.equal(a.lines[0].treatment, "discount");
  assert.equal(a.lines[1].treatment, "plan");
  assert.equal(a.lines[2].treatment, "full");
  const paused = adjudicate(member("m-waffles"), run("paused-senior").lines);
  assert.equal(paused.coverage, "paused");
  assert.equal(paused.planCents, 0);
  assert.equal(paused.memberCents, paused.grossCents);
});

test("posting is idempotent and cannot overspend a benefit", () => {
  const led = new Ledger();
  const { lines } = run("puppy-visit");
  const first = led.post("m-biscuit", lines);
  assert.equal(first.duplicate, false);
  assert.equal(led.member("m-biscuit").used.VAX_DHPP, 3);
  const again = led.post("m-biscuit", lines);
  assert.equal(again.duplicate, true);
  assert.equal(led.member("m-biscuit").used.VAX_DHPP, 3);
  const next = run("puppy-visit").lines.map((l) => ({ ...l, qty: 2 }));
  const r = led.post("m-biscuit", next);
  assert.equal(r.posted.adjudication.lines[1].treatment, "discount");
  assert.equal(led.member("m-biscuit").used.VAX_DHPP, 3);
});

test("posting refuses unmapped lines", () => {
  const led = new Ledger();
  assert.throws(() => led.post("m-miso", run("messy-cat").lines), /every line needs a code/);
});
