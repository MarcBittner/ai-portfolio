import { describe, expect, it } from "vitest";
import type { Plan, Row } from "./types";
import { approveLabel, daysLeft, groups, pieces, showDate, summary } from "./view";

const row = (id: string, status: Row["status"], after: string | null, start: number | null = null, end: number | null = null): Row => ({
  id, name: id, key: id, kind: "order", source: "", before: "2027-01-01", after, status, why: [], warnings: [], explicit: false, start, end,
});
const plan = (rows: Row[], holds: Plan["holds"] = []): Plan => ({
  rows, holds, refused: [], fingerprint: "", ready: true, changes: rows.filter((r) => r.status === "moves").length, order_date: null,
  version: 1, model_ops: null, label: null,
});

describe("dates", () => {
  it("shows the weekday of the date itself in any time zone", () => {
    expect(showDate("2027-09-20")).toBe("Mon, Sep 20, 2027");
    expect(showDate(null)).toBe("No date");
  });
  it("counts days across a clock change", () => {
    expect(daysLeft("2027-04-02", "2027-01-11")).toBe("in 81 days");
    expect(daysLeft("2027-01-10", "2027-01-11")).toBe("1 day ago");
    expect(daysLeft("2027-01-11", "2027-01-11")).toBe("today");
  });
});

describe("plan view", () => {
  it("puts what waits first and sorts by date", () => {
    const g = groups([row("a", "stays", "2027-05-01"), row("b", "waits", "2027-06-01"), row("c", "stays", "2027-02-01")]);
    expect(g.map((x) => x.title)).toEqual(["Waits for your answer", "Does not move"]);
    expect(g[1].rows.map((r) => r.id)).toEqual(["c", "a"]);
  });
  it("marks the order without losing a letter", () => {
    const text = "Trial moves. Discovery waits. Rest.";
    const hold = { id: "h", kind: "weekday", question: "", start: 13, end: 29, answer: null, suggested: "", options: [] };
    const p = pieces(text, plan([row("t", "moves", "2027-09-20", 0, 12)], [hold]), [0, 12]);
    expect(p.map((x) => x.text).join("")).toBe(text);
    expect(p.map((x) => x.tone)).toEqual(["moves", "", "waits", ""]);
    expect(p[0].active).toBe(true);
  });
  it("sums up what moves and what is still due soon", () => {
    const p = plan([row("a", "moves", "2027-09-20"), row("Experts", "stays", "2027-01-19"), row("c", "stays", "2027-04-02")]);
    expect(summary(p, "2027-01-11")).toBe("1 change, 2 do not. Still due within 14 days: Experts (Tue, Jan 19, 2027).");
  });
  it("says what the button will do", () => {
    const hold = { id: "h", kind: "x", question: "", start: 0, end: 1, answer: null, suggested: "", options: [] };
    expect(approveLabel(plan([row("a", "moves", "2027-01-02")], [hold]))).toBe("Answer 1 question first");
    expect(approveLabel(plan([row("a", "moves", "2027-01-02")]))).toBe("Put 1 change on the calendar");
    expect(approveLabel(plan([]))).toBe("Nothing to change");
  });
});
