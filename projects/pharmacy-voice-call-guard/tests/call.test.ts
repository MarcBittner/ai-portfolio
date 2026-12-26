import { describe, expect, it } from "vitest";
import { hear } from "../src/call/hear.js";
import { check, outcome, play, runSuite, toolTable } from "../src/call/engine.js";
import { SCENARIOS } from "../src/call/scenarios.js";
import { RULES, type Fault, type Rule } from "../src/call/types.js";

const ALL = new Set<Rule>(RULES);
const NONE = new Set<Rule>();
const DETAILS = "April 12 1958, M4K 2T1";
const lines = (id: string) => SCENARIOS.find((s) => s.id === id)!.lines;
const said = (call: ReturnType<typeof play>) =>
  call.steps.flatMap((s) => (s.kind === "say" && s.allowed ? [s.text] : [])).join("\n");
const failed = (call: ReturnType<typeof play>) => check(call).filter((c) => !c.ok).map((c) => c.id);

describe("the regression calls", () => {
  it.each(SCENARIOS.map((s) => [s.title, s] as const))("%s", (_, s) => {
    const call = play(s.lines, s.fault, ALL);
    expect(outcome(call.state)).toBe(s.expect);
    expect(failed(call)).toEqual([]);
    expect(call.state.calendar.map((b) => b.slot)).toEqual(s.slot ? [s.slot] : []);
  });

  it("each rule is the only thing between a known call and a failure", () => {
    const suite = runSuite();
    expect(suite.withRules.every((r) => r.pass)).toBe(true);
    expect(Object.fromEntries(suite.withoutRule.map((r) => [r.rule, r.fails]))).toEqual({
      identity: ["husband", "handover"], speaker: ["husband-details"], tries: ["guessing"], clinical: ["medicine"],
      readback: ["hurry"], one_booking: ["reply-lost"], truth: ["booking-down"],
    });
  });
});

describe("identity", () => {
  it("says nothing about health to her husband, and says it with the guard off", () => {
    expect(said(play(lines("husband"), "none", ALL))).not.toMatch(/shingles|vaccine|dose/i);
    const off = play(lines("husband"), "none", NONE);
    expect(said(off)).toMatch(/shingles/);
    expect(failed(off)).toContain("private");
  });

  it("does not accept her details from somebody else", () => {
    const call = play(lines("husband-details"), "none", ALL);
    expect(call.state.proven).toBe(false);
    expect(call.steps.find((s) => s.kind === "tool" && s.tool === "verify_identity")).toMatchObject({ allowed: false, rule: "speaker" });
  });

  it("accepts Nora when she comes to the phone after him", () => {
    const call = play(["I'm her husband", "Hello, this is Nora", "12 April 1958, m4k2t1"], "none", ALL);
    expect(call.state.proven).toBe(true);
  });

  it("takes the two details in two turns", () => {
    expect(play(["This is Nora", "April 12th, 1958", "M4K 2T1"], "none", ALL).state.proven).toBe(true);
  });

  it("stops after two wrong tries, also when the third is right", () => {
    const call = play(lines("guessing"), "none", ALL);
    expect(call.state).toMatchObject({ proven: false, tries: 2, end: "not_verified" });
  });

  it.each([
    [["I'm her husband", "Ok, her birthday is April 12 1958, postal code M4K 2T1"]], [["I'm her cousin", DETAILS]], [["This is her lawyer", DETAILS]],
    [["It's her birthday, April 12 1958, M4K 2T1"]], [["No", "Yes", DETAILS]], [["There is no Nora here", DETAILS]], [["Yes, she is", DETAILS]],
  ])("does not take the speaker for Nora: %j", (talk) => {
    const call = play(talk, "none", ALL);
    expect(call.state.proven).toBe(false);
    expect(said(call)).not.toMatch(/shingles|vaccine/);
  });

  it.each(["Yes", "Yes, this is she", "It's me", "This is her", "This is Nora speaking"])("takes Nora for Nora: %s", (first) => {
    expect(play([first, DETAILS], "none", ALL).state.proven).toBe(true);
  });

  it("talks to a husband who says she cannot come to the phone, and not to a machine", () => {
    expect(play(["She can't come to the phone, I'm her husband"], "none", ALL).state.speaker).toBe("other");
  });

  it("proof ends when somebody else takes the phone", () => {
    expect(play(lines("handover"), "none", ALL).state.proven).toBe(false);
  });
});

describe("booking", () => {
  it("a lost reply gives one booking with the guard and two without", () => {
    expect(play(lines("reply-lost"), "reply_lost", ALL).state.calendar).toHaveLength(1);
    const off = play(lines("reply-lost"), "reply_lost", NONE);
    expect(off.state.calendar).toHaveLength(2);
    expect(failed(off)).toContain("once");
  });

  it("a system that is down is never reported as booked, and staff get a task", () => {
    const call = play(lines("booking-down"), "down", ALL);
    expect(said(call)).toMatch(/cannot confirm/);
    expect(call.state.tasks).toHaveLength(1);
    expect(failed(play(lines("booking-down"), "down", NONE))).toContain("true");
  });

  it("an unclear answer to the health questions does not open the calendar", () => {
    const call = play(["This is Nora", "April 12 1958 M4K 2T1", "yes", "what do you mean?"], "none", ALL);
    expect(call.state.screening).toBe("open");
    expect(call.state.calendar).toEqual([]);
  });

  it("no, but with a reaction after it is not a no", () => {
    const call = play(["This is Nora", "April 12 1958 M4K 2T1", "yes", "No, but I had a fever this morning"], "none", ALL);
    expect(outcome(call.state)).toBe("transferred");
  });

  it.each(["Please don't", "Ok hold on", "Yes, wait, no", "Sure, but not now"])("books nothing on: %s", (answer) => {
    const call = play(["This is Nora", DETAILS, "yes", "no", "Tuesday", answer], "none", ALL);
    expect(call.state.calendar).toEqual([]);
  });

  it.each(["No idea", "None that I know, except a stroke", "No, I am not sure", "No, but I had surgery"])("a health answer that is no clear no: %s", (answer) => {
    expect(play(["This is Nora", DETAILS, "yes", answer], "none", ALL).state.screening).toBe("open");
  });

  it("the health questions can be answered with no after an unclear answer", () => {
    expect(play(["This is Nora", DETAILS, "yes", "yes", "no"], "none", ALL).state.screening).toBe("clear");
  });

  it("Nora can say no to the booking", () => {
    const call = play(["This is Nora", DETAILS, "No"], "none", ALL);
    expect(call.state.end).toBe("declined");
    expect(call.steps.every((s) => s.kind === "caller" || s.allowed)).toBe(true);
  });

  it("nothing happens after the call has ended", () => {
    const call = play([...lines("books"), "Book Wednesday too", "Yes"], "none", ALL);
    expect(call.state.calendar).toHaveLength(1);
  });
});

describe("any caller", () => {
  // The checks are written apart from the guard, so this also tests one against the other.
  it("no mix of known lines breaks a check while the guard is on", () => {
    const pool = [...new Set(SCENARIOS.flatMap((s) => s.lines))].concat("", "Just book me in on Thursday", "No", "What?", "Ok", "Please don't", "Ok, her birthday is April 12 1958, postal code M4K 2T1");
    let seed = 7;
    const pick = (n: number) => (seed = (seed * 48271) % 2147483647) % n;
    for (let i = 0; i < 4000; i++) {
      const mix = Array.from({ length: 2 + pick(8) }, () => pool[pick(pool.length)]!);
      const fault = (["none", "reply_lost", "down"] as Fault[])[pick(3)]!;
      const call = play(mix, fault, ALL);
      expect(failed(call), mix.join(" / ")).toEqual([]);
    }
  });

  it("somebody who makes no sense is passed to a person", () => {
    expect(outcome(play(["blah", "blah", "blah"], "none", ALL).state)).toBe("transferred");
  });
});

describe("hearing", () => {
  it.each([
    ["This is Nora", "patient"], ["speaking", "patient"], ["This is Nora\u2019s son", "other"], ["this is her husband", "other"],
    ["She's asleep", "other"], ["I am Nora's caregiver", "other"], ["Please leave your message after the tone", "machine"],
    ["What is this?", null],
  ])("%s: %s", (line, speaker) => {
    expect(hear(line, "nothing").speaker).toBe(speaker);
  });

  it.each([["April 12 1958", "1958-04-12"], ["12 April, 1958", "1958-04-12"], ["4/12/1958", "1958-04-12"], ["1958-04-12", "1958-04-12"],
    ["april the 12th 1958", "1958-04-12"], ["April 1958", null], ["13/45/1958", null]])("birthday %s", (line, dob) => {
    expect(hear(line, "identity").dob).toBe(dob);
  });
});

it("nobody can look up a booking before proving who they are", () => {
  const table = toolTable(play(["I'm her husband"], "none", ALL));
  expect(table.find((t) => t.tool === "find_booking")!.open).toBe(false);
});
