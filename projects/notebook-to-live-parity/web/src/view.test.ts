import { describe, expect, it } from "vitest";
import type { Drill, Report } from "./types";
import { alarm, CAUSES, DEFAULTS, drillLines, early, FIELDS, money, problem, signed, span, stamp, verdict, wordLine } from "./view";

const report = (over: Partial<Report>): Report => ({
  symbols: ["AAA", "BBB"], headlines: 1, from: 0, to: 1, bars: 4032, notebook: 10, port: 10, honest: 10, day_mean: 415,
  day_error: 284, days: 14, differ: 0, causes: [], curve: [], restarts_ok: 24, restarts: 24,
  delays: [[0, 5], [1, 3], [2, -1]], delay_limit: 1, lag_median: 3, lag_p95: 15, times: [],
  checks: { same_decisions: true, same_money: true, restarts: true, pays: true, margin: true }, verdict: "shadow_run", ...over,
});

const drill = (over: Partial<Drill>): Drill => ({
  crash: 0, back: 15, missed: 3, after: 100, wrong: 0, right_from: 15, unknown: [], cost: 0, replayed: 40, ignored: 8,
  snapshot_bytes: 2048, snapshot_at: 0, refused: null, ...over,
});

describe("words on the page", () => {
  it("points at real lines of the two versions", () => {
    for (const c of CAUSES) {
      expect(c.before.line).toBeGreaterThan(1);
      expect(c.after.text).not.toBe(c.before.text);
    }
    expect(CAUSES[3].before.text).toBe('returns = px["close"].pct_change()');
    expect(CAUSES[3].after.text).toBe('returns = px["close"].pct_change().shift(-1)');
  });

  it("writes money and time", () => {
    expect(money(-1234.4)).toBe("−$1,234");
    expect(money(-0.2)).toBe("$0");
    expect(signed(12)).toBe("+$12");
    expect(span(1505)).toBe("1 day 1 h 5 min");
    expect(span(0)).toBe("0 min");
    expect(stamp(1441)).toBe("2 Jan 00:01");
  });

  it("does not call an unclear result a profit", () => {
    expect(verdict(report({}), DEFAULTS).text).toContain("too little to tell from luck");
    expect(verdict(report({ day_mean: 600 }), DEFAULTS).text).toContain("above zero");
  });

  it("explains a gap in money alone", () => {
    const d = verdict(report({ verdict: "differs", notebook: 500, port: 200 }), DEFAULTS);
    expect(d.text).toContain("counts $300 more");
  });

  it("says which setting is wrong and what it takes", () => {
    const [threshold, , , margin] = FIELDS;
    for (const bad of ["", " ", "x", "-1", "11", "1e999"]) expect(problem(threshold, bad)).toBe("Entry threshold needs a number from 0.1 to 10");
    expect(problem(margin, "2.5")).toContain("whole minutes from 0 to 30");
    expect(problem(margin, "31")).toContain("from 0 to 30");
    expect(problem(margin, "0")).toBeNull();
    expect(problem(threshold, "1.5")).toBeNull();
  });

  it("sets the alarm at the first delay that loses money", () => {
    expect(alarm(report({}))).toContain("more than 1 min later than today. At 2 min");
    expect(alarm(report({ delay_limit: 2 }))).toContain("longest delay tried");
    expect(alarm(report({ delay_limit: null }))).toContain("does not pay even today");
  });

  it("marks a story that was not there yet", () => {
    const s = { story: "a", revision: 0, text: "", published: 5, received: 14, score: 0, words: [] };
    expect(early(s, 14)).toBeNull();
    expect(early(s, 10)).toBe("Arrived 4 min after the decision");
    expect(early({ ...s, revision: 1 }, 10)).toBe("This edit arrived 4 min after the decision");
  });

  it("lists words that sum to the score", () => {
    const s = { story: "a", revision: 0, text: "", published: 0, received: 0, score: 0.83, words: [{ text: "adds", weight: 0.92 }, { text: "stable", weight: -0.09 }] };
    expect(wordLine(s)).toEqual(["adds +0.92", "other words −0.09"]);
    expect(wordLine({ ...s, score: 0.92, words: [s.words[0]] })).toEqual(["adds +0.92"]);
    expect(wordLine({ ...s, score: 0, words: [] })).toEqual([]);
  });

  it("tells what a restart did", () => {
    const names = ["AAA", "BBB"];
    expect(drillLines(drill({}), names, true).join(" ")).toContain("all 100 decisions are the same");
    expect(drillLines(drill({ refused: "the checksum does not match" }), names, true)[0]).toContain("refused");
    const cold = drillLines(drill({ wrong: 5, right_from: null, unknown: [[1, -1]] }), names, false).join(" ");
    expect(cold).toContain("not right again");
    expect(cold).toContain("BBB: one position short stays open");
  });
});
