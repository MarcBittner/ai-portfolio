import { describe, expect, it } from "vitest";
import { parseHistory } from "./parse";
import { reviewProvider, type Choices } from "./review";
import { contract, HEAD, history, report } from "./testkit";
import type { RuleId } from "./types";

const day = (n: number) => String(n).padStart(2, "0");

/** A P2 resolved after `hours` hours in Net NOC, never paused. */
const plain = (n: number, hours: number) =>
  history(
    `INC${n}`,
    `
2026-11-${day(n)} 00:00:00 | caller | priority | 2
2026-11-${day(n)} 00:00:00 | caller | state | New
2026-11-${day(n)} 00:00:00 | us | assignment_group | Net NOC
2026-11-${day(n)} ${day(hours)}:00:00 | provider | state | Resolved`,
  );

/** A P2 on hold for the caller with no question asked: 2 h on their clock, 12 h on the contract's. */
const silentHold = (n: number) =>
  history(
    `INC${n}`,
    `
2026-11-${day(n)} 00:00:00 | caller | priority | 2
2026-11-${day(n)} 00:00:00 | caller | state | New
2026-11-${day(n)} 00:00:00 | us | assignment_group | Net NOC
2026-11-${day(n)} 01:00:00 | provider | hold_reason | Awaiting Caller
2026-11-${day(n)} 01:00:00 | provider | state | On Hold
2026-11-${day(n)} 11:00:00 | provider | state | In Progress
2026-11-${day(n)} 12:00:00 | provider | state | Resolved`,
  );

const row = (n: number, minutes: number, met: boolean) => `Northnet,INC${n},P2,${minutes},${met ? "yes" : "no"}`;

function review(histories: string[], rows: string[], choices: Partial<Choices> = {}, edit?: (y: string) => string) {
  const c = contract(edit);
  return reviewProvider(c.providers[0], c, parseHistory(HEAD + histories.join("\n")).value, report(rows.join("\n")), {
    today: "2026-12-14",
    dropped: new Set<RuleId>(),
    conceded: new Set<string>(),
    ...choices,
  });
}

// Ten P2 tickets. They report ten met. Two had a silent hold and INC12, also late, is not in the report.
const HIST = [2, 3, 4, 5, 6, 7, 8, 9].map((n) => plain(n, 3)).concat([silentHold(10), silentHold(11), plain(12, 13)]);
const ROWS = [2, 3, 4, 5, 6, 7, 8, 9].map((n) => row(n, 180, true)).concat([row(10, 120, true), row(11, 120, true)]);

describe("what is owed", () => {
  it("recomputes attainment and the credit tier", () => {
    const r = review(HIST, ROWS);
    const p2 = r.levels.find((l) => l.level === "P2")!;
    expect(p2.reported).toMatchObject({ met: 10, total: 10, credit: 0 });
    // 8 of 11 is 72.7 %, below 80: 12 % of 10,000.
    expect(p2.contract).toMatchObject({ met: 8, total: 11, credit: 1200 });
    expect(r).toMatchObject({ offered: 0, due: 1200, gain: 1200, decision: "dispute", deadline: "2026-12-17" });
  });

  it("holds the total at the cap", () => {
    expect(review(HIST, ROWS, {}, (y) => y.replace("credit_cap_percent: 15", "credit_cap_percent: 10")).due).toBe(1000);
  });

  it("uses the low volume clause for a handful of tickets", () => {
    // One miss of two is 50 %, but under three tickets one miss is allowed.
    expect(review([plain(2, 3), silentHold(3)], [row(2, 180, true), row(3, 120, true)]).due).toBe(0);
    expect(review([silentHold(2), silentHold(3)], [row(2, 120, true), row(3, 120, true)]).due).toBe(1200);
  });

  it("notices the third failed month", () => {
    expect(review(HIST, ROWS).plan).toEqual(["P2"]);
    expect(review(HIST, ROWS, {}, (y) => y.replace("P2: 2", "P2: 1")).plan).toEqual([]);
  });
});

describe("what the claim survives", () => {
  it("gives the worst credit for each number of tickets they win back", () => {
    // 1200 stands on 72.7 %. One lost: 9/11 = 81.8 % or 8/10 = 80 %, so 400.
    // Two lost: 10/11 = 90.9 % or 9/10 = 90 %, so 400. Three lost: 10/10.
    expect(review(HIST, ROWS).ladder).toEqual([1200, 400, 400, 0]);
  });

  it("gives the credit left if one point of the contract is lost", () => {
    const points = review(HIST, ROWS).points;
    expect(points.find((p) => p.rule === "hold-not-asked")).toMatchObject({ tickets: 2, creditWithout: 400 });
    expect(points.find((p) => p.rule === "missing")).toMatchObject({ tickets: 1, creditWithout: 400 });
  });

  it("changes the advice when tickets and points are given up", () => {
    const one = review(HIST, ROWS, { conceded: new Set(["INC10"]) });
    expect(one).toMatchObject({ due: 400, decision: "dispute" });
    const all = review(HIST, ROWS, { conceded: new Set(["INC12"]), dropped: new Set<RuleId>(["hold-not-asked"]) });
    expect(all).toMatchObject({ due: 0, gain: 0, decision: "accept" });
  });
});

describe("a ticket that breaks two rules", () => {
  // 1 h work, 9 h waiting for a supplier, 1 h away with another team after 1 h more, 1 h, resolved.
  const both = history(
    "INC30",
    `
2026-11-19 00:00:00 | caller | priority | 2
2026-11-19 00:00:00 | caller | state | New
2026-11-19 00:00:00 | us | assignment_group | Net NOC
2026-11-19 01:00:00 | provider | assignment_group | Laptop Team
2026-11-19 02:00:00 | provider | assignment_group | Net NOC
2026-11-19 03:00:00 | provider | hold_reason | Awaiting Vendor
2026-11-19 03:00:00 | provider | state | On Hold
2026-11-19 12:00:00 | provider | state | In Progress
2026-11-19 13:00:00 | provider | state | Resolved`,
  );
  it("stands on the other rule and states the shorter clock when one is given up", () => {
    const at = (dropped: RuleId[]) => review([both], [row(30, 120, true)], { dropped: new Set(dropped) }).tickets[0];
    expect(at([])).toMatchObject({ standing: true, claimed: { minutes: 720 } });
    expect(at(["handoff"])).toMatchObject({ standing: true, claimed: { minutes: 660 } });
    expect(at(["hold-reason"])).toMatchObject({ standing: false });
  });
});

describe("when not to dispute", () => {
  it("says the window has closed on the day after the last day", () => {
    expect(review(HIST, ROWS, { today: "2026-12-17" }).decision).toBe("dispute");
    const late = review(HIST, ROWS, { today: "2026-12-18" });
    expect(late).toMatchObject({ decision: "too-late", gain: 1200, daysLeft: 0 });
  });

  it("corrects a report that is too hard on the provider, whatever is given up", () => {
    const rows = ROWS.slice(0, 7).concat(row(9, 900, false));
    const r = review(HIST.slice(0, 8), rows);
    expect(r).toMatchObject({ offered: 400, due: 0, gain: -400, decision: "correct" });
    expect(r.tickets.find((t) => t.number === "INC9")).toMatchObject({ favour: "provider" });
    expect(review(HIST.slice(0, 8), rows, { dropped: new Set<RuleId>(["arithmetic"]) }).due).toBe(0);
  });

  it("accepts a report that matches", () => {
    expect(review(HIST.slice(0, 8), ROWS.slice(0, 8)).decision).toBe("accept");
  });
});

describe("evidence that is not there", () => {
  it("keeps the provider's figure for a ticket whose history is cut off", () => {
    const cut = HIST.slice(0, 9).concat(history("INC11", "2026-11-11 12:00:00 | provider | state | Resolved"));
    const r = review(cut, ROWS);
    expect(r.unjudged).toEqual([expect.objectContaining({ number: "INC11" })]);
    expect(r.levels[0].contract).toMatchObject({ met: 9, total: 10 });
  });

  it("lists a cut off ticket that they resolved in the month and left out, without claiming it", () => {
    const cut = (n: string, month: string) => history(n, `2026-${month}-11 12:00:00 | us | assignment_group | Net NOC\n2026-${month}-11 13:00:00 | provider | state | Resolved`);
    const r = review(HIST.slice(0, 8).concat(cut("INC40", "11"), cut("INC41", "10")), ROWS.slice(0, 8));
    expect(r.unjudged.map((u) => u.number)).toEqual(["INC40"]);
    expect(r.unjudged[0].why).toContain("not in the report");
    expect(r.levels[0].contract).toMatchObject({ met: 8, total: 8 });
  });

  it("claims a ticket whose reported clock is wrong even by their own method", () => {
    const r = review(HIST.slice(0, 8).concat(plain(13, 9)), ROWS.slice(0, 8).concat(row(13, 400, true)));
    expect(r.tickets.find((t) => t.number === "INC13")).toMatchObject({ rules: ["arithmetic"], favour: "us" });
  });

  it("shows a long wait that broke nobody's target", () => {
    const bounce = history(
      "INC20",
      `
2026-11-19 00:00:00 | caller | priority | 2
2026-11-19 00:00:00 | caller | state | New
2026-11-19 00:00:00 | us | assignment_group | Net NOC
2026-11-19 05:00:00 | provider | assignment_group | Laptop Team
2026-11-19 12:00:00 | provider | assignment_group | Net NOC
2026-11-19 14:00:00 | provider | state | Resolved`,
    );
    const r = review([bounce], [row(20, 120, true)]);
    expect(r.gaps).toEqual([
      expect.objectContaining({ number: "INC20", waited: 840, target: 480, byHolder: { "Net NOC": 420, "Laptop Team": 420 } }),
    ]);
  });
});
