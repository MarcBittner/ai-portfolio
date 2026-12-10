import assert from "node:assert/strict";
import { test } from "node:test";
import { buildPrompt, newSession, parseLines, review, runBatch, writeBatch, type Chat } from "../src/agent.ts";
import { CHANNELS } from "../src/brand.ts";
import { loopGain } from "../src/eval.ts";
import { findLessons, mergeLessons, type Observed } from "../src/learn.ts";
import { planBatch, templateLine } from "../src/planner.ts";
import { simulate } from "../src/simulate.ts";
import { checkVariant, type Variant } from "../src/variant.ts";

const v = (over: Partial<Variant>): Variant => ({ id: "x", channel: "paid_social", hook: "proof", text: "4.7 stars from 2,300 reviews.", asset: "a2", writer: "planner", ...over });

test("check rejects invented numbers, banned claims, length and voice", () => {
  assert.ok(checkVariant(v({})).ok);
  assert.match(checkVariant(v({ text: "Rated 4.9 by 10,000 people" })).problems.join(), /4\.9/);
  assert.match(checkVariant(v({ text: "Totally waterproof sunscreen" })).problems.join(), /waterproof/);
  assert.match(checkVariant(v({ channel: "email", text: "x".repeat(51) })).problems.join(), /limit 50/);
  assert.match(checkVariant(v({ text: "Best sunscreen ever!" })).problems.join(), /exclamation/);
  assert.match(checkVariant(v({ hook: "nonsense" as never })).problems.join(), /unknown hook/);
});

test("every template line passes the brand check on its channel", () => {
  for (const c of CHANNELS)
    for (const h of ["problem", "proof", "offer", "curiosity", "how_to"] as const)
      for (let r = 0; r < 2; r++) assert.ok(checkVariant({ channel: c.id, hook: h, text: templateLine(c.id, h, r, 0), asset: "a1" }).ok, `${c.id} ${h} ${r}`);
});

test("simulation is deterministic per line and round", () => {
  assert.deepEqual(simulate(v({}), 1), simulate(v({}), 1));
  assert.notDeepEqual(simulate(v({}), 1), simulate(v({}), 2));
});

test("no lesson from a single ad", () => {
  const one: Observed[] = [{ variant: v({ id: "a" }), result: { variantId: "a", impressions: 1000, outcomes: 50, rate: 0.05, spend: 0, costPerOutcome: null } }];
  assert.equal(findLessons("paid_social", one).length, 0);
});

test("lessons keep a person's decision when the numbers refresh", () => {
  const obs: Observed[] = [0.05, 0.06, 0.01, 0.012].map((rate, i) => ({
    variant: v({ id: String(i), hook: i < 2 ? "proof" : "curiosity", text: i < 2 ? "4.7 stars from 2,300 reviews." : "Why the stick?" }),
    result: { variantId: String(i), impressions: 1000, outcomes: rate * 1000, rate, spend: 0, costPerOutcome: null },
  }));
  const found = findLessons("paid_social", obs);
  const proof = found.find((l) => l.id === "paid_social:hook:proof");
  assert.equal(proof?.direction, "do");
  const merged = mergeLessons([{ ...proof!, status: "approved" }], found);
  assert.equal(merged.find((l) => l.id === proof!.id)?.status, "approved");
});

test("planner exploits approved lessons and keeps one explore slot", () => {
  const lesson = { id: "paid_social:hook:proof", channel: "paid_social" as const, feature: "hook" as const, value: "proof", direction: "do" as const, lift: 2, n: 2, nRest: 2, text: "", status: "approved" as const };
  const slots = planBatch("paid_social", [], [lesson], 2);
  assert.equal(slots[0].hook, "proof");
  assert.notEqual(slots[2].hook, "proof");
  assert.match(slots[2].why, /explore/);
});

test("model lines are parsed, checked, and bad ones replaced and labelled", async () => {
  const fake: Chat = async () => ({ text: '1. "Rubs in clear, fits in a pocket."\n2. Rated 4.9 by 9,000 moms\n3) Swipe, rub, done.', tier: "fallback", label: "small-model" });
  const s = newSession();
  const b = await writeBatch(s, "paid_social", { useModel: true, visitor: "t", llm: fake });
  assert.equal(b.variants[0].writer, "model");
  assert.equal(b.variants[0].text, "Rubs in clear, fits in a pocket.");
  assert.equal(b.variants[1].writer, "planner");
  assert.match(b.variants[1].note ?? "", /not in the brand facts/);
  assert.equal(b.model?.tier, "fallback");
});

test("model down falls back to templates and says so", async () => {
  const s = newSession();
  const b = await writeBatch(s, "email", { useModel: true, visitor: "t", llm: async () => null });
  assert.ok(b.variants.every((x) => x.writer === "planner"));
  assert.ok(s.log.some((l) => /unavailable/.test(l.text)));
});

test("prompt carries approved lessons only", () => {
  const s = newSession();
  s.lessons = [
    { id: "a", channel: "email", feature: "hook", value: "offer", direction: "do", lift: 1.4, n: 2, nRest: 4, text: "APPROVED-ONE", status: "approved" },
    { id: "b", channel: "email", feature: "hook", value: "proof", direction: "avoid", lift: 0.7, n: 2, nRest: 4, text: "PROPOSED-ONE", status: "proposed" },
  ];
  const p = buildPrompt("email", planBatch("email", [], s.lessons, 1), s);
  assert.match(p, /APPROVED-ONE/);
  assert.doesNotMatch(p, /PROPOSED-ONE/);
});

test("parseLines tolerates junk and missing lines", () => {
  assert.deepEqual(parseLines("Sure!\n1. a\n3. c", 3), ["a", "", "c"]);
});

test("run before write is refused; write twice returns the open batch", async () => {
  const s = newSession();
  assert.throws(() => runBatch(s, "email"));
  const a = await writeBatch(s, "email", { useModel: false, visitor: "t" });
  const b = await writeBatch(s, "email", { useModel: false, visitor: "t" });
  assert.equal(a, b);
  runBatch(s, "email");
  for (const l of s.lessons) review(s, l.id, "approved");
});

test("with approved lessons the loop beats batch 1 on every channel", async () => {
  for (const c of CHANNELS) {
    const on = await loopGain(c.id, 5, true);
    assert.ok(on.last > on.first, `${c.id}: ${on.first} -> ${on.last}`);
  }
});

test("a line that echoes the instructions is rejected", async () => {
  const fake: Chat = async () => ({ text: "1. Problem hook (names the annoyance), shown over the clip\n2. <ad text>\n3. Swipe, rub, done.", tier: "", label: "m" });
  const b = await writeBatch(newSession(), "paid_social", { useModel: true, visitor: "t", llm: fake });
  assert.deepEqual(b.variants.map((x) => x.writer), ["planner", "planner", "model"]);
  assert.match(b.variants[0].note ?? "", /copied the instructions/);
});
