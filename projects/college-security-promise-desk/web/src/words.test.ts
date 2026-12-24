import { describe, expect, it } from "vitest";
import { type Answer, NO_CHOICES, type Plan, type Work } from "./api";
import { changes, day, given, withPromise } from "./words";

const item = (over: Partial<Work>): Work => ({
  id: "a", college: "North", work: "Retest", needs: "scans", hours: 4, due: "2026-10-15", set_by: "contract", risk: "low",
  owner: "Ana", status: "on time", person: "Ana", by: "2026-10-15", finish: "2026-10-14", handover: 0,
  needs_access: false, can_move: "", movable: true, in_notice: true, able: ["Ana"], ...over,
});
const plan = (...work: Work[]) => ({ work }) as Plan;

describe("what changed", () => {
  it("puts a broken promise first and names each change once", () => {
    const before = plan(item({ id: "a" }), item({ id: "b", college: "South", status: "moved", by: "2026-10-29" }));
    const after = plan(item({ id: "a", person: "Ben" }), item({ id: "b", college: "South", status: "late", finish: "2026-10-21" }));
    expect(changes(before, after)).toEqual([
      "South, Retest: misses Thu 15 Oct, done Wed 21 Oct.", "North, Retest: from Ana to Ben."]);
  });
  it("says when a date is saved, and nothing when only the day of work shifts", () => {
    expect(changes(plan(item({ status: "late" })), plan(item({})))).toEqual(["North, Retest: back on Thu 15 Oct."]);
    expect(changes(plan(item({})), plan(item({ finish: "2026-10-13" })))).toEqual([]);
  });
});

it("takes back one answer and leaves the others", () => {
  const choices = { ...NO_CHOICES, dates: { a: "keep" as const, gone: "stop" as const }, funding: { North: "no" as const } };
  const list = given(choices, [item({})]);
  expect(list.map((g) => g.label)).toEqual(["North, Retest: date stays", "North: more hours refused"]);
  expect(list[0].without.dates).toEqual({ gone: "stop" });
  expect(list[0].without.funding).toEqual({ North: "no" });
});

it("adds a promise in the table's own columns", () => {
  const answer = { id: "NEW-1", date: "2026-10-23" } as Answer;
  const wanted = { college: "North", work: 'Policy, "short"', needs: "policy", hours: 8, by: "2026-10-16" };
  expect(withPromise("hours,id,Due,work\n1,a,2026-10-09,x\n", wanted, answer))
    .toBe('hours,id,Due,work\n1,a,2026-10-09,x\n8,NEW-1,2026-10-23,"Policy, ""short"""\n');
  expect(withPromise("id\thours", { ...wanted, work: "x" }, answer)).toBe("id\thours\nNEW-1\t8\n");
});

it("writes dates the same way in every time zone", () => expect(day("2026-10-05")).toBe("Mon 5 Oct"));
