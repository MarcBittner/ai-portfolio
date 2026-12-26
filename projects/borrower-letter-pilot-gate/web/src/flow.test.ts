import { describe, expect, it } from "vitest";
import { isIn, afterTeaching, mergeLetters, missedPractice, money, nextStep, openHeldBack, outcome } from "./flow";
import type { Letter, Result, Sheet } from "./types";

const L = (id: string, set: Letter["set"], truth: Letter["truth"] = "error"): Letter =>
  ({ id, set, truth, received: "2026-02-02", clock: "", text: "t", words: "", why: "" });
const sheet = (net: boolean) => ({ unmatched_to_person: net }) as Sheet;
const res = (p: number, h: number, status = "not_yet") =>
  ({ practice: { missed: p }, held: { missed: h }, gate: { status } }) as unknown as Result;

describe("held-back letters", () => {
  it("become practice when opened and the reserve takes their place", () => {
    const out = openHeldBack([L("1", "practice"), L("2", "held"), L("3", "reserve")]);
    expect(out.map((x) => x.set)).toEqual(["practice", "practice", "held"]);
    expect(openHeldBack(out).map((x) => x.set)).toEqual(["practice", "practice", "practice"]);
  });
  it("never show up in the list of missed letters", () => {
    const a = ["1", "2", "3"].map((id) => ({ id, route: "general" as const, quote: "", note: "" }));
    expect(missedPractice([L("1", "practice"), L("2", "held"), L("3", "practice", "general")], a).map((x) => x.id)).toEqual(["1"]);
  });
});

describe("next step", () => {
  const all = [L("1", "practice"), L("2", "held"), L("3", "reserve")];
  it("follows what is wrong now", () => {
    expect(nextStep(res(2, 3), sheet(false), all)).toBe("teach");
    expect(nextStep(res(0, 3), sheet(false), all)).toBe("net");
    expect(nextStep(res(0, 3), sheet(true), all)).toBe("open_held");
    expect(nextStep(res(0, 3), sheet(true), all.slice(0, 2))).toBe("add_letters");
    expect(nextStep(res(0, 0, "cannot"), sheet(true), all.slice(0, 1))).toBe("add_letters");
    expect(nextStep(res(0, 0, "shadow"), sheet(true), all)).toBe("playbook");
  });
});

describe("an old score", () => {
  it("asks for a new reading before anything else", () => {
    expect(nextStep(res(2, 3), sheet(false), [L("1", "practice")], true)).toBe("reread");
  });
});

describe("after teaching a letter", () => {
  const hard = L("1", "practice", "hardship");
  it("says so when other wording still wins", () => {
    expect(afterTeaching(hard, { id: "1", route: "info", quote: "send me", note: "" })).toMatch(/still goes to Request for information.*"send me"/);
    expect(afterTeaching(hard, { id: "1", route: "hardship", quote: "x", note: "" })).toBe("");
  });
});

describe("small things", () => {
  it("does not take half a word, the phrase rules match whole words", () => {
    expect(isIn("mist", "My mistake")).toBe(false);
    expect(isIn("my mistake", "My mistake, sorry")).toBe(true);
  });
  it("names the outcome", () => {
    expect(outcome("error", "general")).toBe("Missed clock");
    expect(outcome("general", "error")).toBe("False alarm");
    expect(outcome("hardship", "info")).toBe("Wrong desk");
  });
  it("refuses a repeated id", () => {
    expect(() => mergeLetters([L("1", "practice")], [L("1", "held")])).toThrow(/already used/);
  });
  it("finds words across line breaks and curly quotes", () => {
    expect(isIn("didn't post", "You didn’t\n post it")).toBe(true);
    expect(isIn(" ", "abc")).toBe(false);
  });
  it("writes a loss with a minus sign", () => expect(money(-953.6)).toBe("−$954"));
});
