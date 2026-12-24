import { describe, expect, it } from "vitest";
import { addBusinessDays, localToUtc, openMinutes } from "./calendar";
import { explainClock, runClock } from "./clock";
import { contract, provider, ticket } from "./testkit";
import { CLOCK_RULES, type RuleId } from "./types";

const ALL = new Set<RuleId>(CLOCK_RULES);
const NONE = new Set<RuleId>();
const run = (lines: string, rules = ALL) => runClock(ticket(lines), provider(), contract(), rules);
const utc = (s: string) => Date.parse(s + "Z");

// November 2026 in US Pacific time is UTC-8 from Sunday the 1st, 02:00. The report month is November.
const OPEN_P2 = `
2026-11-10 17:00:00 | caller | short_description | VPN drops
2026-11-10 17:00:00 | caller | priority | 2
2026-11-10 17:00:00 | caller | state | New
2026-11-10 17:00:00 | us | assignment_group | Net NOC`;

describe("service calendar", () => {
  const cal = provider().calendar;
  it("counts only service hours: Friday 17:00 to Monday 09:00 is two hours", () => {
    expect(openMinutes(cal, utc("2026-11-14T01:00:00"), utc("2026-11-16T17:00:00"))).toBe(120);
  });
  it("skips the holidays in the contract: Wednesday 17:00 to Monday 09:00", () => {
    expect(openMinutes(cal, utc("2026-11-26T01:00:00"), utc("2026-11-30T17:00:00"))).toBe(120);
  });
  it("keeps 08:00 local on both sides of the clock change", () => {
    expect(new Date(localToUtc(cal.timezone, "2026-10-30", 480)).toISOString()).toBe("2026-10-30T15:00:00.000Z");
    expect(new Date(localToUtc(cal.timezone, "2026-11-02", 480)).toISOString()).toBe("2026-11-02T16:00:00.000Z");
    // Friday 30 October 17:00 PDT to Monday 2 November 09:00 PST
    expect(openMinutes(cal, utc("2026-10-31T00:00:00"), utc("2026-11-02T17:00:00"))).toBe(120);
  });
  it("counts ten business days from Thursday 3 December to Thursday 17 December", () => {
    expect(addBusinessDays(cal, "2026-12-03", 10)).toBe("2026-12-17");
    expect(addBusinessDays(cal, "2026-11-25", 1)).toBe("2026-11-30");
  });
});

describe("holds", () => {
  // Asked 19:00, caller answered 19:40, hold lifted next day 04:30, resolved 06:00: 13 h elapsed.
  const afterReply = `${OPEN_P2}
2026-11-10 19:00:00 | provider | comments | Which floor were you on?
2026-11-10 19:00:00 | provider | hold_reason | Awaiting Caller
2026-11-10 19:00:00 | provider | state | On Hold
2026-11-10 19:40:00 | caller | comments | Level 14.
2026-11-11 04:30:00 | provider | state | In Progress
2026-11-11 06:00:00 | provider | state | Resolved`;

  it("ends the pause when the caller replies, not when the hold is lifted", () => {
    expect(run(afterReply)).toMatchObject({ minutes: 740, met: false });
    expect(run(afterReply, NONE)).toMatchObject({ minutes: 210, met: true });
  });

  it("pauses again when the provider asks a second question in the same hold", () => {
    const again = afterReply.replace(
      "2026-11-11 04:30:00",
      "2026-11-10 20:40:00 | provider | comments | And is it still happening?\n2026-11-11 04:30:00",
    );
    expect(run(again).minutes).toBe(120 + 60 + 90);
  });

  it("does not pause a hold on the caller when nobody asked the caller anything", () => {
    const silent = afterReply.replace(/.*comments.*\n/g, "");
    expect(run(silent)).toMatchObject({ minutes: 780, met: false });
  });

  it("starts the pause at the question when the question came late", () => {
    const late = `${OPEN_P2}
2026-11-10 19:00:00 | provider | hold_reason | Awaiting Caller
2026-11-10 19:00:00 | provider | state | On Hold
2026-11-10 22:00:00 | provider | comments | Still there?
2026-11-11 04:00:00 | provider | state | Resolved`;
    expect(run(late).minutes).toBe(300);
  });

  it("does not take a remark made before the hold as the answer, once we grant they asked by phone", () => {
    const phoned = `${OPEN_P2}
2026-11-10 18:50:00 | caller | comments | It dropped again.
2026-11-10 19:00:00 | provider | hold_reason | Awaiting Caller
2026-11-10 19:00:00 | provider | state | On Hold
2026-11-11 04:30:00 | provider | state | In Progress
2026-11-11 06:00:00 | provider | state | Resolved`;
    expect(run(phoned).minutes).toBe(780);
    expect(run(phoned, new Set(CLOCK_RULES.filter((r) => r !== "hold-not-asked"))).minutes).toBe(210);
  });

  it("does not pause for a reason the contract does not list", () => {
    const vendor = `${OPEN_P2}
2026-11-10 18:00:00 | provider | hold_reason | Awaiting Vendor
2026-11-10 18:00:00 | provider | state | On Hold
2026-11-11 04:00:00 | provider | state | In Progress
2026-11-11 05:00:00 | provider | state | Resolved`;
    expect(run(vendor)).toMatchObject({ minutes: 720, met: false });
    expect(run(vendor, NONE).minutes).toBe(120);
    expect(run(vendor.replace(/Vendor/g, "Change"))).toMatchObject({ minutes: 120, met: true });
  });
});

describe("reopened tickets", () => {
  // Resolved after 7 h, reopened next day, resolved again after 2 h.
  const reopened = (day: string) => `${OPEN_P2}
2026-11-11 00:00:00 | provider | state | Resolved
2026-11-${day} 17:00:00 | caller | state | In Progress
2026-11-${day} 19:00:00 | provider | state | Resolved`;

  it("carries the clock on inside the reopen window, without the time spent resolved", () => {
    expect(run(reopened("11"))).toMatchObject({ minutes: 540, met: false });
    expect(run(reopened("11"), NONE)).toMatchObject({ minutes: 120, met: true });
  });
  it("starts a new clock for both sides after the window", () => {
    // Resolved Tuesday 10 November local; the fifth business day after is Tuesday the 17th.
    expect(run(reopened("17")).minutes).toBe(540);
    expect(run(reopened("18")).minutes).toBe(120);
  });
  it("does not count a ticket in the month when it was reopened just after month end", () => {
    const late = `
2026-11-30 17:00:00 | caller | priority | 2
2026-11-30 17:00:00 | caller | state | New
2026-11-30 17:00:00 | us | assignment_group | Net NOC
2026-11-30 19:00:00 | provider | state | Resolved
2026-12-01 18:00:00 | caller | state | In Progress`;
    expect(run(late)).toMatchObject({ counted: false, reason: "reopened-after-month" });
    expect(run(late, NONE)).toMatchObject({ counted: true, minutes: 120 });
  });
});

describe("priority and handoffs", () => {
  const lowered = (side: string) => `${OPEN_P2}
2026-11-11 02:00:00 | ${side} | priority | 3
2026-11-11 21:00:00 | provider | state | Resolved`;

  it("keeps the opened priority when the provider lowered it", () => {
    expect(run(lowered("provider"))).toMatchObject({ level: "P2", minutes: 1680, met: false });
    // As P3: Tuesday 09:00 to 18:00 and Wednesday 08:00 to 13:00.
    expect(run(lowered("provider"), NONE)).toMatchObject({ level: "P3", minutes: 840, met: true });
  });
  it("accepts a lower priority set by our own staff", () => {
    expect(run(lowered("us"))).toMatchObject({ level: "P3", minutes: 840, met: true });
  });
  it("starts the clock afresh when the priority is raised", () => {
    const raised = OPEN_P2.replace("| 2", "| 3") + `
2026-11-11 17:00:00 | us | priority | 2
2026-11-11 20:00:00 | provider | state | Resolved`;
    expect(run(raised)).toMatchObject({ level: "P2", minutes: 180 });
  });

  const bounced = `${OPEN_P2}
2026-11-10 22:00:00 | provider | assignment_group | Laptop Team
2026-11-11 03:00:00 | provider | assignment_group | Net Field
2026-11-11 07:00:00 | provider | state | Resolved`;
  it("adds up time in the provider's queues and leaves out time held by others", () => {
    expect(run(bounced)).toMatchObject({ minutes: 540, met: false });
    expect(run(bounced, NONE)).toMatchObject({ minutes: 240, met: true });
  });
  it("does not count a ticket another team resolved", () => {
    const other = bounced.replace("| Net Field", "| Laptop Team");
    expect(run(other)).toMatchObject({ counted: false, reason: "resolved-by-other" });
  });
});

describe("explaining a clock", () => {
  it("names each rule's minutes and they add up from their clock to the contract clock", () => {
    const steps = explainClock(
      ticket(`${OPEN_P2}
2026-11-10 18:00:00 | provider | hold_reason | Awaiting Vendor
2026-11-10 18:00:00 | provider | state | On Hold
2026-11-10 20:00:00 | provider | state | In Progress
2026-11-10 21:00:00 | provider | assignment_group | Laptop Team
2026-11-10 22:00:00 | provider | assignment_group | Net NOC
2026-11-11 00:00:00 | provider | state | Resolved`),
      provider(),
      contract(),
    );
    expect(steps.lenient.minutes).toBe(120);
    expect(steps.steps).toEqual([
      expect.objectContaining({ rule: "handoff", added: 120 }),
      expect.objectContaining({ rule: "hold-reason", added: 120 }),
    ]);
    expect(steps.contract.minutes).toBe(360);
  });
});
