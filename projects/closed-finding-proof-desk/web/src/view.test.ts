import { describe, expect, it } from "vitest";
import type { Finding, Result } from "./types";
import { addRows, changes, headlineAdvice, lateness, problems, status, validDate, validDays } from "./view";

const finding = (ticket: string, verdict: Finding["verdict"], outcome: Finding["outcome"]) =>
  ({ key: ticket, ticket, verdict, outcome }) as Finding;
const result = (pct: number, findings: Finding[]) =>
  ({ reported: { pct: 88 }, proven: { pct }, findings }) as unknown as Result;

describe("view", () => {
  it("appends rows without repeating the header or gluing lines", () => {
    expect(addRows("a,b\n1,2", "a,b\n3,4\n")).toBe("a,b\n1,2\n3,4\n");
  });

  it("lists only the findings whose standing changed", () => {
    const before = result(30, [finding("T1", "no_proof", "unproven"), finding("T2", "open", "overdue")]);
    const after = result(50, [finding("T1", "still_there", "overdue"), finding("T2", "open", "overdue")]);
    expect(changes(before, after)).toEqual([{ ticket: "T1", from: "No proof", to: "Still there" }]);
  });

  it("names a late fix as late, not as proven", () => {
    expect(status(finding("T1", "proven", "late")).label).toBe("Fixed late");
  });

  it("warns against the tracker number only when it is higher than the evidence", () => {
    expect(headlineAdvice(result(32, []))).toContain("Do not report 88%");
    expect(headlineAdvice(result(88, []))).not.toContain("Do not report");
  });

  it("says late, past due or due, by what is known", () => {
    expect(lateness({ verdict: "proven", outcome: "late", days_over: 1 })).toBe("1 day late");
    expect(lateness({ verdict: "still_there", outcome: "overdue", days_over: 16 })).toBe("16 days past due");
    expect(lateness({ verdict: "no_proof", outcome: "unproven", days_over: 17 })).toBe("due 17 days ago");
    expect(lateness({ verdict: "proven", outcome: "on_time", days_over: 0 })).toBe("");
  });

  it("accepts only rules the server can use", () => {
    expect(["1", "730"].every(validDays)).toBe(true);
    expect(["", "0", "731", "1.5", "-3", "1e2"].some(validDays)).toBe(false);
    expect([validDate("2026-12-21"), validDate("0002-12-21"), validDate("")]).toEqual([true, false, false]);
  });

  it("reads both kinds of error body", () => {
    expect(problems({ problems: ["tickets line 2: ticket is empty"] })).toEqual(["tickets line 2: ticket is empty"]);
    expect(problems({ detail: [{ loc: ["body", "as_of"], msg: "bad date" }] })).toEqual(["as_of: bad date"]);
  });
});
