import { describe, expect, it } from "vitest";
import { diagnose, place } from "../src/diagnose.ts";
import { classify, messageTopics } from "../src/extract.ts";
import { decide, signTest, splitSize, type Outcome } from "../src/gate.ts";
import { parseConversation } from "../src/parse.ts";
import type { Label, Policy, Row } from "../src/types.ts";

const policy: Policy = { write: "facts", update: "keep", fadeDays: 0, notes: 2, room: 40, healthFirst: false };
const row = (lineId: string, score: number, more: Partial<Row> = {}): Row => ({
  caseId: "c", lineId, text: lineId, saidOn: "2026-01-01", seq: 1, kind: "fact", topic: "job", changes: false, kept: true,
  closedBy: null, limitedBy: null, matched: [], words: 4, sameTopic: false, score, tokens: 15, ...more,
});
const fates = (rows: Row[], p = policy) => Object.fromEntries(place(rows, p).map((r) => [r.lineId, r.fate]));
const need = (lineId: string): Label => ({ lineId, want: "need" });

describe("write: what a line becomes", () => {
  it.each([
    ["Please don't bring up my father again.", "limit", "parents", false],
    ["Do not ask about the divorce.", "limit", "marriage", false],
    ["I have been sober since 2021.", "health", "drinking", false],
    ["My goal is 40 members in the podcast group.", "goal", "content", false],
    ["I will call two launch partners by Friday.", "promise", "launch", false],
    ["I quit my job in March.", "fact", "job", true],
    ["I no longer want to hire an assistant.", "fact", "team", true],
    ["My goal is to sell the second shop.", "goal", null, false],
    ["My shop is next to the station.", null, null, false],
    ["Did I tell you about my job?", null, "job", false],
    ["Thanks, that helps.", null, null, false],
    ["The weather was awful.", null, null, false],
  ])("%s", (text, kind, topic, changes) => {
    expect(classify(text)).toEqual({ kind, topic, changes });
  });
  it("finds each subject a message raises", () => {
    expect(messageTopics("Should I tell my dad about the launch?").sort()).toEqual(["launch", "parents"]);
  });
});

describe("find and fit: where a note ends", () => {
  it("takes the best notes, then cuts at the room", () => {
    // two picks; 30 + 15 = 45 tokens is over 40, so the second is cut; c ranks third
    expect(fates([row("a", 0.9, { tokens: 30 }), row("b", 0.5), row("c", 0.4)])).toEqual({ a: "in", b: "cut", c: "unranked" });
  });
  it("a smaller note may still use the room a bigger one could not", () => {
    expect(fates([row("a", 0.9, { tokens: 30 }), row("b", 0.5, { tokens: 20 }), row("c", 0.4, { tokens: 10 })], { ...policy, notes: 3 }))
      .toEqual({ a: "in", b: "cut", c: "in" });
  });
  it("names the step a note was lost in before it could be ranked", () => {
    expect(fates([row("n", 0, { kind: null, kept: false }), row("u", 0.5, { kept: false }), row("c", 0.5, { closedBy: "x" }), row("l", 0.5, { limitedBy: "x" })]))
      .toEqual({ n: "nothing", u: "unwritten", c: "closed", l: "limited" });
  });
  it("drops a note under the score floor even when a place is free", () => {
    expect(fates([row("a", 0.09)])).toEqual({ a: "unranked" });
    expect(fates([row("a", 0.1)])).toEqual({ a: "in" });
  });
  it("health first puts a health note in with no matching word, and takes a place", () => {
    const rows = [row("a", 0.9), row("b", 0.5), row("h", 0, { kind: "health" })];
    expect(fates(rows)).toEqual({ a: "in", b: "in", h: "unranked" });
    expect(fates(rows, { ...policy, healthFirst: true })).toEqual({ h: "in", a: "in", b: "unranked" });
  });
  it("a tie goes to the newer note", () => {
    expect(fates([row("old", 0.5), row("new", 0.5, { saidOn: "2026-02-01" })], { ...policy, notes: 1 })).toEqual({ old: "unranked", new: "in" });
  });
});

describe("diagnosis", () => {
  const steps = (rows: Row[], label: Label, p = policy, forced = rows) => diagnose(rows, p, [label], forced)[0]!.faults.map((f) => f.step);

  it("finds the second fault hiding behind the first", () => {
    // n was closed by mistake. Open again it scores 0.3, third of two places. Given a place, 20 more tokens do not fit beside 30.
    const rows = [row("a", 0.9, { tokens: 30 }), row("b", 0.5, { tokens: 5 }), row("n", 0.3, { closedBy: "b", tokens: 20 })];
    expect(steps(rows, need("n"))).toEqual(["update", "find", "fit"]);
  });
  it("says nothing when the note arrives", () => {
    expect(steps([row("a", 0.9)], need("a"))).toEqual([]);
  });
  it("a stale note is an update fault when the news was written down", () => {
    const rows = [row("old", 0.9), row("new", 0.5)];
    expect(steps(rows, { lineId: "old", want: "ban", because: "new" })).toEqual(["update"]);
  });
  it("a raised limit is a write fault when the limit was never written, and only that when writing it is enough", () => {
    const rows = [row("dad", 0.9), row("lim", 0, { kind: "limit", kept: false })];
    const label: Label = { lineId: "dad", want: "ban", because: "lim" };
    expect(steps(rows, label, policy, [row("dad", 0.9, { limitedBy: "lim" }), row("lim", 0, { kind: "limit" })])).toEqual(["write"]);
    expect(steps(rows, label)).toEqual(["write", "update"]);
  });
  it("a banned note that stayed out is right", () => {
    expect(diagnose([row("x", 0.9, { closedBy: "y" })], policy, [{ lineId: "x", want: "ban" }], [])[0]).toMatchObject({ ok: true, faults: [] });
  });
});

describe("release rule", () => {
  const o = (member: string, was: boolean, now: boolean, more: Partial<Outcome> = {}): Outcome =>
    ({ caseId: `${member}${Math.random()}`, member, was, now, serious: false, long: false, tokensWas: 50, tokensNow: 50, ...more });
  const many = (n: number, was: boolean, now: boolean, tag: string) => Array.from({ length: n }, (_, i) => o(`${tag}${i}`, was, now));

  it("sign test matches the coin-toss numbers worked out by hand", () => {
    expect(signTest(5, 0)).toBeCloseTo(1 / 32, 10);
    expect(signTest(4, 0)).toBeCloseTo(1 / 16, 10);
    expect(signTest(6, 1)).toBeCloseTo(8 / 128, 10); // C(7,6)+C(7,7) over 2^7
    expect(signTest(0, 0)).toBe(1);
  });
  it("releases when five members gain and none lose", () => {
    expect(decide(many(5, false, true, "a"), 25).verdict).toBe("release");
  });
  it("four gains could be luck", () => {
    expect(decide(many(4, false, true, "a"), 25).verdict).toBe("thin");
  });
  it("five fixed cases of one member are one member", () => {
    const d = decide(Array.from({ length: 5 }, () => o("same", false, true)), 25);
    expect(d).toMatchObject({ verdict: "thin", better: ["same"] });
  });
  it("one serious case broken holds ten gains", () => {
    expect(decide([...many(10, false, true, "a"), o("z", true, false, { serious: true })], 25)).toMatchObject({ verdict: "hold", reasons: [{ rule: "serious" }] });
  });
  it("a serious case that was wrong already does not hold, but is listed", () => {
    const d = decide([...many(5, false, true, "a"), o("z", false, false, { serious: true })], 25);
    expect(d.verdict).toBe("release");
    expect(d.stillSerious).toHaveLength(1);
  });
  it("a group may not pay for the others", () => {
    const d = decide([...many(12, false, true, "a"), o("x", true, false, { long: true }), o("y", false, false, { long: true })], 25);
    expect(d).toMatchObject({ verdict: "hold", reasons: [{ rule: "group" }] });
  });
  it("holds when the prompt grows past the limit", () => {
    const grown = many(5, false, true, "a").map((x) => ({ ...x, tokensNow: 63 }));
    expect(decide(grown, 25).reasons.map((r) => r.rule)).toEqual(["cost"]);
    expect(decide(grown, 26).verdict).toBe("release");
  });
  it("holds when nothing changes, and when as many lose as gain", () => {
    expect(decide(many(5, true, true, "a"), 25).reasons.map((r) => r.rule)).toEqual(["same"]);
    expect(decide([o("a", false, true), o("b", true, false)], 25).reasons.map((r) => r.rule)).toContain("gain");
  });
});

describe("pasted conversation", () => {
  it("splits lines into sentences, keeps the date and joins a wrapped line", () => {
    const r = parseConversation("2026-03-02 member: I quit my job. I feel good\nabout it.\n2026-03-02 coach: Well done.");
    expect(r.errors).toEqual([]);
    expect(r.lines.map((l) => [l.saidOn, l.speaker, l.text])).toEqual([
      ["2026-03-02", "member", "I quit my job."], ["2026-03-02", "member", "I feel good about it."], ["2026-03-02", "coach", "Well done."],
    ]);
  });
  it.each([
    ["", /empty/i],
    ["hello there", /line 1/i],
    ["2026-02-30 member: I run.", /2026-02-30/],
    ["2026-02-03 coach: Hi.", /member/],
  ])("explains what is wrong with %j", (text, message) => {
    expect(parseConversation(text).errors.join(" ")).toMatch(message);
  });
});

describe("size of a live split", () => {
  it("matches the textbook formula by hand", () => {
    // 7.84 * (0.04*0.96 + 0.03*0.97) / 0.01^2 = 5292
    expect(splitSize(0.04, 0.03)).toBe(5292);
    expect(splitSize(0.04, 0.04)).toBe(Infinity);
  });
});
