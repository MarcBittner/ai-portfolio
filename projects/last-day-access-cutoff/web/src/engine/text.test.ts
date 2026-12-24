import { describe, expect, it } from "vitest";
import { changesWorthMaking } from "./changes";
import { makePlan, newRun } from "./planner";
import { SAMPLES } from "./sample";
import { advice, headline, message } from "./text";
import { parseLocal } from "./time";
import type { Way } from "./types";

const FRIDAY = parseLocal("2026-03-06T17:00")!;
const ways = SAMPLES[0].ways;

it("says how far past the limit the last way closes", () => {
  const h = headline(makePlan(ways, 30, 2880), 30, FRIDAY);
  expect(h.tone).toBe("bad");
  expect(h.title).toBe("The last way into member records closes at 5:49 pm, 19 min past your limit.");
});

it("never calls it closed while a laptop is out of reach", () => {
  expect(headline(makePlan(SAMPLES[1].ways, 60, 0), 60, FRIDAY).tone).toBe("bad");
});

it("does not tell the security lead that all is closed when the log disagrees", () => {
  const text = message(ways, makePlan(ways, 60, 2880), null, 60, FRIDAY, ["Export key"]);
  expect(text).toContain("Still in use after the cut-off: Export key");
  expect(text).not.toContain("every way into member records is closed");
});

it("plans the largest list it accepts in under two seconds", () => {
  const big = Array.from({ length: 39 }, (_, i): Way => ({ ...ways[8], id: `k${i}`, name: `Key ${i}`, records: i * 7 + 1,
    handover: i < 6 ? ways[8].handover : null }));
  const t = performance.now();
  const list = [ways[0], ...big];
  expect(makePlan(list, 60, 0).steps).toHaveLength(40 + 6);
  changesWorthMaking(list, 60, 0);
  expect(performance.now() - t).toBeLessThan(2000);
});

describe("ticked is not proven", () => {
  const done = { entra: 3, eligibility: 13, reminders: 17, google: 21, forward: 23, phone: 28, laptop: 31, rides: 43 };
  const run = { ...newRun(), now: 43, done, handed: ["care", "phone", "reminders"] };
  const plan = makePlan(ways, 60, 2880, run);

  it("does not go green on ticks alone", () => {
    expect(headline(plan, 60, FRIDAY, "ticked")).toMatchObject({ tone: "wait",
      title: "By your ticks, the last way into member records closed at 5:43 pm. The log has not confirmed it." });
    expect(headline(plan, 60, FRIDAY, "proven")).toMatchObject({ tone: "good",
      title: "Every way into member records is closed, and the log agrees." });
  });
  it("speaks of a missed limit in the past once the work is done", () => {
    const late = makePlan(ways, 30, 2880, run);
    expect(headline(late, 30, FRIDAY, "ticked").title).toBe("By your ticks, the last way into member records closed at 5:43 pm, 13 min past your limit.");
    expect(message(ways, late, run, 30, FRIDAY)).toContain("We missed the limit of 5:30 pm by 13 min.");
  });
  it("tells the security lead which of the two it is", () => {
    expect(message(ways, plan, run, 60, FRIDAY)).toContain("every step is ticked, but the log has not confirmed it yet.");
    expect(message(ways, plan, run, 60, FRIDAY, [], true)).toContain("every way into member records is closed, and the log agrees.");
  });
  it("does not invent a member count", () => {
    const list = ways.map((w) => (w.id === "rides" ? { ...w, records: 1, uncounted: true } : w));
    expect(message(list, makePlan(list, 60, 2880), null, 60, FRIDAY)).toContain("- Ride booking portal (members not counted yet): closes");
  });
});

describe("advice when the limit cannot be met", () => {
  it("hands steps to a second person from now on, not from the leaving time", () => {
    const run = { ...newRun(), now: 3, done: { entra: 3 }, handed: ["care", "phone", "reminders"] };
    expect(advice(makePlan(ways, 30, 2880, run), run, ways, 30, FRIDAY)).toContain("to a second person at 5:03 pm");
  });
  it("blames the failed step, not the amount of work", () => {
    const run = { ...newRun(), now: 53, done: { entra: 3, reminders: 17, google: 21, forward: 23, phone: 28, laptop: 31, rides: 43 },
      retryAt: { eligibility: 83 }, handed: ["care", "phone", "reminders"] };
    expect(advice(makePlan(ways, 60, 2880, run), run, ways, 60, FRIDAY)).toBe(
      "Eligibility portal (shared login) failed and has to wait until 6:23 pm. If you can try it sooner, do.");
  });
  it("says nothing when no way is left to close by hand", () => {
    const run = { ...newRun(), now: 99, done: { entra: 99, eligibility: 9, reminders: 9, google: 9, forward: 9, phone: 9, laptop: 9, rides: 9, care: 9, slack: 9 } };
    expect(advice(makePlan(ways, 60, 0, run), run, ways, 60, FRIDAY)).toBe("");
  });
});
