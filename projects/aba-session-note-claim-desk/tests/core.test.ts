import assert from "node:assert/strict";
import { test } from "node:test";
import { adjudicate, findOverlaps, unitsFor } from "../src/adjudicate";
import { classifyRules } from "../src/classify";
import { CLIENTS, SCENARIOS } from "../src/data";
import { Ledger } from "../src/ledger";
import { parseNote } from "../src/notes";
import { resolveUnmapped } from "../src/llm";

const day = (id: string) => {
  const sc = SCENARIOS.find((s) => s.id === id)!;
  const segs = parseNote(sc.note).segments.map(classifyRules);
  return { sc, segs, client: structuredClone(CLIENTS.find((c) => c.id === sc.clientId)!) };
};

test("8-minute rule", () => {
  assert.deepEqual([0, 7, 8, 14, 15, 22, 23, 285].map(unitsFor), [0, 0, 1, 1, 1, 1, 2, 19]);
});

test("note parser reports bad lines", () => {
  const r = parseNote("09:00-10:00 ok\nlater something\n11:00-10:00 backwards\n25:00-26:00 nope");
  assert.equal(r.segments.length, 1);
  assert.equal(r.errors.length, 3);
});

test("clean day: minutes are summed per code before units", () => {
  const { sc, segs, client } = day("clean-day");
  assert.ok(segs.every((s) => s.code !== null));
  const a = adjudicate(client, sc.provider.cred, segs);
  assert.equal(a.totals.length, 1);
  assert.equal(a.totals[0].minutes, 285);
  assert.equal(a.totals[0].units, 19);
  assert.equal(a.deniedUnits, 0);
  assert.equal(a.amountCents, 19 * 1450);
});

test("technician cannot bill caregiver guidance; limit caps direct units", () => {
  const { sc, segs, client } = day("messy-day");
  const codes = ["97153", "97153", "NONE", "97156", "97153"];
  const coded = segs.map((s, i) => ({ ...s, code: s.code ?? (codes[i] as never) }));
  const a = adjudicate(client, sc.provider.cred, coded);
  const direct = a.totals.find((t) => t.code === "97153")!;
  assert.equal(direct.units, 17);
  assert.equal(direct.authorized, 12);
  assert.equal(direct.denied, 5);
  const parent = a.totals.find((t) => t.code === "97156")!;
  assert.equal(parent.authorized, 0);
  assert.match(parent.reason, /RBT cannot bill 97156/);
  for (const t of a.totals) assert.equal(t.authorized + t.denied, t.units);
});

test("unauthorized code is denied, not billed", () => {
  const { sc, segs, client } = day("bcba-day");
  const coded = segs.map((s) => ({ ...s, code: s.code ?? ("97156" as const) }));
  const a = adjudicate(client, sc.provider.cred, coded);
  const assess = a.totals.find((t) => t.code === "97151")!;
  assert.equal(assess.authorized, 0);
  assert.match(assess.reason, /no 97151 units are authorized/);
});

test("overlap detection and posting refusal", () => {
  const { sc, segs } = day("overlap");
  assert.deepEqual(findOverlaps(segs), [[0, 1]]);
  const led = new Ledger();
  const coded = segs.map((s) => ({ ...s, code: s.code ?? ("97153" as const) }));
  assert.throws(() => led.post(sc.clientId, sc.provider.name, sc.provider.cred, sc.date, coded), /overlap/);
});

test("posting is idempotent and never passes the authorization", () => {
  const { sc, segs } = day("messy-day");
  const coded = segs.map((s, i) => ({ ...s, code: s.code ?? ((["97153", "97153", "NONE", "97156", "97153"][i]) as never) }));
  const led = new Ledger();
  const first = led.post(sc.clientId, sc.provider.name, sc.provider.cred, sc.date, coded);
  const again = led.post(sc.clientId, sc.provider.name, sc.provider.cred, sc.date, coded);
  assert.equal(first.duplicate, false);
  assert.equal(again.duplicate, true);
  const c = led.client(sc.clientId);
  assert.equal(c.used["97153"], 240);
  assert.ok(c.used["97153"] <= c.limits["97153"]);
});

test("ambiguous line keeps candidates and the model cannot step outside them", async () => {
  const seg = classifyRules({ start: "12:00", end: "12:30", minutes: 30, text: "Parent training over lunch" });
  assert.equal(seg.code, null);
  assert.deepEqual(seg.candidates, ["97156", "NONE"]);
  const r = await resolveUnmapped([seg], async () => ({ code: "97155", tier: "t", label: "l", raw: "97155" }));
  assert.equal(r.segments[0].code, null);
  assert.match(r.segments[0].modelNote!, /outside the rule candidates/);
  const ok = await resolveUnmapped([seg], async () => ({ code: "97156", tier: "t", label: "l", raw: "97156" }));
  assert.equal(ok.segments[0].source, "model");
});
