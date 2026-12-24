import { describe, expect, it } from "vitest";
import type { Case, LogEvent } from "./types";
import { claimCsv, csvCell, duration, keepSettled, lanes, monthName, pieces } from "./view";

const T0 = Date.parse("2026-11-10T15:00:00Z");
const iso = (m: number) => new Date(T0 + m * 60_000).toISOString();
const e = (m: number, by: string, event: string, proof = ""): LogEvent =>
  ({ case: "C1", time: iso(m), by, event, detail: "", reference: "", proof });

const paused: Case = {
  id: "C1", alert_type: "Test", severity: "critical", outcome: "contest", started_at: iso(0), incident: true,
  triage: { limit: 15, minutes: 9, met: true, paused: 0, stopped_at: iso(9) },
  escalate: { limit: 30, minutes: 90, met: false, paused: 0, stopped_at: iso(90) },
  why: [{ clause: null, text: "Late, by an hour." }], rests_on: [], if_confirmed: null, if_confirmed_why: null, split: null,
  contained_minutes: 10, over_minutes: 60, notice: null, pauses: [{ from: iso(10), to: iso(80) }], counted_pauses: [],
  reported: { triage: 1, escalate: 20, met: true }, asset: "x", data: "none",
  events: [e(0, "siem", "alert_fired"), e(9, "provider", "analyst_started"), e(24, "provider", "escalated", "claimed"),
    e(90, "provider", "escalated"), e(100, "us", "contained")],
};

describe("the two clocks", () => {
  it("cuts a run at the limit and leaves counted pauses out of it", () => {
    expect(pieces(0, 100, [[10, 40]], 30)).toEqual([
      { kind: "in", from: 0, to: 10 }, { kind: "pause", from: 10, to: 40 },
      { kind: "in", from: 40, to: 60 }, { kind: "over", from: 60, to: 100 }]);
  });
  it("draws their pause on their clock and none on the contract clock", () => {
    const [theirs, contract, us] = lanes(paused)!.lanes;
    expect(theirs.bars.map((b) => [b.kind, b.width])).toEqual([["in", 10], ["pause", 70], ["in", 10]]);
    expect(contract.bars.map((b) => [b.kind, b.width])).toEqual([["in", 30], ["over", 60]]);
    expect([theirs.end, contract.end, us.end]).toEqual(["20 min", "1 h 30 min", "10 min"]);
  });
  it("leaves unconfirmed proof off the line but keeps the row numbers", () => {
    expect(lanes(paused)!.marks.map((m) => m.n)).toEqual([1, 2, 4, 5]);
  });
  it("keeps event marks apart and on the line", () => {
    const busy = { ...paused, events: [0, 97, 98, 99, 100].map((m) => e(m, "provider", "finding")) };
    const left = lanes(busy)!.marks.map((m) => m.left);
    expect(left.at(-1)).toBeLessThanOrEqual(100);
    for (let i = 1; i < left.length; i++) expect(left[i] - left[i - 1]).toBeGreaterThanOrEqual(4.99);
  });
});

it("writes durations the way the server does", () => {
  expect([duration(59), duration(60), duration(477)]).toEqual(["59 min", "1 h", "7 h 57 min"]);
});

it("does not let a case name become a formula", () => {
  expect(csvCell("=HYPERLINK(1)")).toBe("'=HYPERLINK(1)");
  expect(csvCell('a, "b"')).toBe('"a, ""b"""');
  expect(csvCell(-3)).toBe("-3");
  expect(claimCsv([paused]).split("\r\n")[1]).toBe('C1,Test,critical,20,9,15,90,30,"Late, by an hour."');
});

it("keeps a settled claim settled when the reply is read again", () => {
  const row = (id: string, proof: string) => ({ ...e(5, "provider", "escalated", proof), case: id, quote: "", found_by: "rules" as const });
  const reply = (...rows: ReturnType<typeof row>[]) => ({ rows, dropped: [], source: "" });
  const again = keepSettled(reply(row("A", "claimed"), row("B", "claimed")), reply(row("A", "refused")));
  expect(again.rows.map((r) => r.proof)).toEqual(["refused", "claimed"]);
});

it("writes the month in words and leaves anything else alone", () => {
  expect([monthName("2026-11"), monthName("Q4"), monthName("2026-13")]).toEqual(["November 2026", "Q4", "2026-13"]);
});
