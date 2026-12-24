import { describe, expect, it } from "vitest";
import { active, apply, newRun } from "../lib/run";
import { chatWithoutYes, fixChecks, log, notCovered, planRows, randomText, rate, role } from "../lib/text";
import { RACE_RULE, RIGHT_FIX, TOUR, WRONG_FIX } from "../lib/tour";
import type { Coverage, Event, Finding, Look, Plan, RunView } from "../lib/types";

const view = (events: Event[], next: number, state: RunView["state"] = "running"): RunView => ({ state, why: "", place: 0, progress: null, events, next });
const finding = (n: number, race?: Finding["race"]) => ({ n, rule: { id: `rule-${n}`, rule: "" }, text: `broken ${n}`, steps: [], judge: [], race, replays: [], found_ms: 5, ways: [], go_test: "", curl: "" });

describe("a run is built from the events of the server", () => {
  it("keeps what was sent before and adds what is new", () => {
    let run = newRun("1", { kind: "attack" });
    run = apply(run, view([{ type: "phase", data: "search" }, { type: "finding", data: finding(1) }], 2));
    run = apply(run, view([{ type: "finding", data: finding(2) }, { type: "way", data: { n: 1, way: "another way" } }], 4));
    expect(run.findings.map((f) => f.text)).toEqual(["broken 1", "broken 2"]);
    expect(run.findings[0].ways).toEqual(["another way"]);
    expect(active(run)).toBe(true);
    expect(active(apply(run, view([], 4, "done")))).toBe(false);
  });

  it("ignores an older answer that arrives late", () => {
    const run = apply(newRun("1", { kind: "attack" }), view([{ type: "finding", data: finding(1) }], 3));
    expect(apply(run, view([], 1))).toBe(run);
  });
});

describe("what the page says", () => {
  const coverage: Coverage = {
    pairs: 84, pairs_tried: 83, pairs_not_tried: ["Nobody: Read a session"], calls_that_never_succeeded: [], calls_without_a_rule: ["readPolicy"],
    pairs_at_once_not_sent: 1, every_state_up_to_max_length_seen: false, max_length: 6, states: 10, grid: [],
  };

  it("always names the limits of the search", () => {
    const all = notCovered({ ...coverage, pairs_not_tried: [], calls_without_a_rule: [], pairs_at_once_not_sent: 0, every_state_up_to_max_length_seen: true }, (c) => c);
    expect(all).toEqual(["A hole that needs more than 6 calls, and a hole that no rule describes."]);
    expect(notCovered(coverage, () => "Read the age rules").join(" ")).toContain("Calls without a rule: Read the age rules.");
  });

  it("shows a race with the rate that was counted", () => {
    expect(rate(finding(1, { broke: 7, tries: 200 }) as Finding)).toContain("7 of 200");
    expect(rate(finding(1) as Finding)).toBe("");
  });

  it("does not call a fix good when the proof still breaks the rule", () => {
    const bad = { holds: false, proof_gone: false, rule_clean: false, everyday_ok: true, nothing_new: true, still_open: [], new: [], proof_record: "150 of 200" };
    const checks = fixChecks(bad, { broke: 150, tries: 200, valid: true, steps: [] }, [{ name: "a", works: true, steps: [] }]);
    expect(checks.map((c) => c.ok)).toEqual([false, false, true, true]);
    expect(checks[0].text).toContain("150 of 200");
    const lost = fixChecks({ ...bad, proof_gone: false }, { broke: 0, tries: 0, valid: false, why: "Step 2 no longer answers.", steps: [] }, []);
    expect(lost[0]).toEqual({ ok: false, text: "The proof could not be sent again. Step 2 no longer answers." });
  });

  it("compares with the random order as it was measured", () => {
    const broken = [{ rule: "r", text: "t", after_calls: 1, after_ms: 1 }];
    expect(randomText({ calls: 1200, sequences: 3, ms: 1, broken }, 4)).toBe("A plain random order sent 1,200 calls in the same budget and broke 1 rule. The attacker broke 4 rules. The random order sends one call at a time, so it cannot hit a race.");
  });

  it("reads the event list of the service, and survives an answer it cannot read", () => {
    const x = { method: "GET", path: "/", status: 200 };
    const look: Look = { subject: "Child A", read: x, events: { ...x, answer: '{"events":[{"type":"consent.approved","by":"parent","feature":"open_chat"}]}' } };
    expect(log(look)).toEqual([{ type: "consent.approved", by: "parent", about: "feature: open_chat" }]);
    expect(log({ ...look, events: { ...x, answer: "gone" } })).toEqual([]);
  });

  it("says that a yes is missing only when chat is on and the list was read", () => {
    const x = { method: "GET", path: "/", status: 200 };
    const look = (on: boolean, events: string): Look => ({
      subject: "Child B", read: { ...x, answer: JSON.stringify({ features: { open_chat: { enabled: on } } }) }, events: { ...x, answer: events },
    });
    const none = '{"events":[{"type":"session.started"}]}';
    expect(chatWithoutYes(look(true, none))).toBe(true);
    expect(chatWithoutYes(look(false, none))).toBe(false);
    expect(chatWithoutYes(look(true, '{"events":[{"type":"consent.approved"}]}'))).toBe(false);
    expect(chatWithoutYes(look(true, "gone"))).toBe(false);
  });

  it("gives each person one colour", () => {
    expect(["Child B", "The parent", "Game A's server", "The age check partner", "Nobody"].map(role)).toEqual(["child", "parent", "customer", "partner", "nobody"]);
  });
});

describe("the plan", () => {
  it("has one row for each needed value and keeps the guesses marked", () => {
    const plan: Plan = {
      title: "T", notes: null, without_rule: null, starter: "",
      ops: [{ id: "make", method: "POST", path: "/a", summary: "Make" }, { id: "read", method: "GET", path: "/a/{id}", summary: "Read" }],
      graph: { open: [], edges: [
        { from: "make", output: "body:a_id", to: "read", input: "path:id", how: "guess" },
        { from: "read", output: "body:id", to: "read", input: "path:id", how: "name" },
      ] },
    };
    expect(planRows(plan)).toEqual([{ to: "read", input: "id", from: [{ call: "make", output: "a_id", guess: true }, { call: "read", output: "id", guess: false }] }]);
  });
});

it("the tour offers the wrong fix before the right one, on the same rule", () => {
  const cards = TOUR.filter((s) => s.place === `card-${RACE_RULE}`).map((s) => s.button);
  expect(cards).toEqual(["Check the code twice", "Lock the row"]);
  expect(WRONG_FIX.split(".")[0]).toBe(RIGHT_FIX.split(".")[0]);
});
