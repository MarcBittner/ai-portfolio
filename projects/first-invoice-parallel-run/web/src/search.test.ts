import { describe, expect, it } from "vitest";
import { meter, meterChanged, type Rules, STANDARD } from "./engine";
import { loadFiles, SAMPLES } from "./files";
import { type Choices, compare, current, decide, diagnose, findRules, goLive, longMonthEffect } from "./search";

const load = (name: "fernway" | "quillon", october: boolean) => {
  const s = SAMPLES[name];
  const got = loadFiles(s.usage, s.contracts, october ? `${s.october}\n${s.november.split("\n").slice(1).join("\n")}` : s.november);
  expect(got.errors).toEqual([]);
  return got.book!;
};
const november = load("fernway", false);
const both = load("fernway", true);

describe("finding the unwritten rules", () => {
  it("recovers the rules the separate Python script used, once October is in", () => {
    const found = findRules(both, STANDARD, {});
    expect(found.rules).toEqual({
      zone: "America/New_York", clock: "received", copies: "once", round: "day",
      tiers: "volume", fee: "thirty", discount: "usage", minimum: "before",
    });
    expect(found.evidence.filter((e) => e.undecided)).toEqual([]);
  });

  it("says that November alone cannot tell 30 days from the days in the month", () => {
    const found = findRules(november, STANDARD, {});
    const open = found.evidence.filter((e) => e.undecided);
    expect(open.map((e) => e.key)).toEqual(["fee"]);
    expect(open[0].tied.sort()).toEqual(["actual", "thirty"]);
    expect(found.matched).toBe(20);
  });

  it("a confirmed answer settles it without October", () => {
    const found = findRules(november, STANDARD, { fee: "thirty" });
    expect(found.rules.fee).toBe("thirty");
    expect(found.evidence.some((e) => e.undecided)).toBe(false);
  });

  it("a wrong confirmed answer costs invoices and says how many", () => {
    const found = findRules(november, STANDARD, { tiers: "graduated" });
    expect(found.matched).toBeLessThan(20);
    expect(found.evidence.find((e) => e.key === "tiers")!.costs).toBe(20 - found.matched);
  });

  it("starts the second customer closer with the first one's rules", () => {
    const next = load("quillon", false);
    const count = (r: typeof STANDARD) => compare(next, r, {}).filter((x) => x.old === x.ours).length;
    const saved = findRules(both, STANDARD, {}).rules;
    expect(count(saved)).toBeGreaterThan(count(STANDARD) + 4);
    expect(findRules(next, saved, {}).rules).toEqual({ ...saved, zone: "America/Los_Angeles" });
  });
});

describe("accounts no shared rule explains", () => {
  const rules = findRules(both, STANDARD, {}).rules;
  const fits = (account: string) => diagnose(both, rules, account);

  it("names the single cause planted in each account", () => {
    expect(fits("Harrow Dental").map((c) => c.fix)).toEqual([{ discount: 1500 }]);
    expect(fits("Pinecrest Tutors").map((c) => c.fix)).toEqual([{ start: "2026-11-04" }]);
    expect(fits("Lumen Courier").map((c) => c.fix)).toEqual([{ rules: { copies: "each" } }]);
  });

  it("admits when nothing fits", () => {
    expect(fits("Ostrava Print")).toEqual([]);
  });

  it("holds go-live until each one is decided, and reopens a decision when the amount moves", () => {
    const found = findRules(both, STANDARD, {});
    let choices = {};
    expect(goLive(both, found, choices).ready).toBe(false);
    choices = decide(choices, "Harrow Dental", { kind: "fix", fix: { discount: 1500 } });
    choices = decide(choices, "Pinecrest Tutors", { kind: "fix", fix: { start: "2026-11-04" } });
    const difference = goLive(both, found, choices).open.find((o) => o.account === "Lumen Courier")!.difference;
    choices = decide(choices, "Lumen Courier", { kind: "ours", difference });
    expect(goLive(both, found, choices).open.map((o) => o.account)).toEqual(["Ostrava Print"]);
    choices = decide(choices, "Ostrava Print", { kind: "hold" });
    const done = goLive(both, found, choices);
    expect(done).toMatchObject({ ready: true, going: 23, held: 1 });
    const moved = findRules(both, STANDARD, { round: "none" });
    expect(goLive(both, moved, choices).open.map((o) => o.account)).toContain("Lumen Courier");
  });

  it("drops a decision once the rules alone explain the account, or its change no longer fits", () => {
    const choices: Choices = {
      "Harrow Dental": { kind: "fix", fix: { discount: 1500 } }, "Lumen Courier": { kind: "hold" }, "Ostrava Print": { kind: "hold" },
    };
    expect(current(both, rules, choices)).toEqual(choices);
    // Lumen's old invoices count repeats every time, so this rule explains them without a decision.
    expect(Object.keys(current(both, { ...rules, copies: "each" }, choices))).toEqual(["Harrow Dental", "Ostrava Print"]);
    expect(Object.keys(current(both, { ...rules, tiers: "graduated" }, choices))).not.toContain("Harrow Dental");
  });

  it("does not go live on an undecided rule or when most invoices are unexplained", () => {
    expect(goLive(november, findRules(november, STANDARD, {}), {}).undecided).toEqual(["fee"]);
    const broken = { ...november, invoices: november.invoices.map((i) => ({ ...i, total: i.total + 1 })) };
    expect(goLive(broken, findRules(broken, STANDARD, {}), {}).weak).toBe(true);
  });
});

it("prices the 30-day question for a 31-day month by hand", () => {
  // November starters: 12th at 240, 9th at 300, 17th at 360. In 31 days they have 20, 23 and 15 days.
  // 160.00-154.84, 230.00-222.58, 180.00-174.19 = 5.16 + 7.42 + 5.81
  expect(longMonthEffect(november)).toEqual({ cents: 1839, invoices: 3 });
});

describe("one event left out or counted twice", () => {
  it("gives the same units as metering all events again", () => {
    const rules = findRules(both, STANDARD, {}).rules;
    const sets: Rules[] = [STANDARD, rules, { ...rules, copies: "each" }, { ...rules, round: "month" }, { ...rules, round: "event", copies: "each" }];
    for (const account of ["Lumen Courier", "Cobalt Fitness"]) {
      const events = both.events.get(account)!;
      for (const set of sets) {
        const changed = meterChanged(events, set);
        events.forEach((e, i) => {
          for (const month of ["2026-10", "2026-11"]) {
            expect(changed(e, false).get(month) ?? 0).toBe(meter(events.filter((_, j) => j !== i), set).get(month) ?? 0);
            expect(changed(e, true).get(month) ?? 0).toBe(meter([...events, { ...e, id: "again" }], set).get(month) ?? 0);
          }
        });
      }
    }
  });

  it("answers for one account with 20,000 events without freezing the page", () => {
    const from = Date.UTC(2026, 10, 1);
    const events = Array.from({ length: 20_000 }, (_, i) => ({ id: `e${i}`, account: "Ostrava Print", used: from + i * 120_000, received: from + i * 120_000, units: 100 + i }));
    const book = { ...november, events: new Map([["Ostrava Print", events]]) };
    const began = performance.now();
    diagnose(book, STANDARD, "Ostrava Print");
    expect(performance.now() - began).toBeLessThan(4000);
  }, 20_000);
});
