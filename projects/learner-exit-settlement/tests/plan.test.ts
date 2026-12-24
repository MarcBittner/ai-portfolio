import { describe, expect, it } from "vitest";
import { earned, makePlan, usd, whyPerson, type Item, type State, type Term } from "@/lib/plan";

const term: Term = { rule: "by_day", term_start: "2026-09-01", term_end: "2027-01-15", count_day: null, released: 90_000, left_on: "2026-10-19", notice_on: "2026-11-09" };
let n = 0;
const item = (amount: number, bought_on: string, state: State, kind: Item["kind"] = "claim"): Item => ({ id: ++n, kind, what: "x", amount, bought_on, state });

describe("earned", () => {
  it("by day: 48 of 137 days of $900.00 is $315.32, rounded down", () => {
    // Sep 30 + Oct 1 to 18 = 48. Sep 30, Oct 31, Nov 30, Dec 31, Jan 15 = 137. 90000 * 48 / 137 = 31532.8
    expect(earned(term)).toEqual({ cents: 31_532, why: "48 of 137 days enrolled." });
  });
  it("by count day: all or nothing, and leaving on the day itself is too early", () => {
    const t = { ...term, rule: "count_day" as const, count_day: "2026-10-01" };
    expect(earned({ ...t, left_on: "2026-10-01" }).cents).toBe(0);
    expect(earned({ ...t, left_on: "2026-10-02" }).cents).toBe(90_000);
  });
  it("by month: a month that was started counts, the first of the next does not", () => {
    const t = { ...term, rule: "by_month" as const };
    expect(earned({ ...t, left_on: "2026-11-01" }).cents).toBe(36_000); // 2 of 5
    expect(earned({ ...t, left_on: "2026-11-02" }).cents).toBe(54_000); // 3 of 5
  });
  it("covers the edges of the term", () => {
    expect(earned({ ...term, left_on: "2026-09-01" }).cents).toBe(0);
    expect(earned({ ...term, left_on: "2027-01-16" }).cents).toBe(90_000);
  });
});

describe("plan", () => {
  const items = () => [
    item(21_000, "2026-09-08", "paid", "order"), item(14_550, "2026-09-22", "paid"), item(12_000, "2026-10-12", "review"),
    item(6_400, "2026-10-28", "ordered", "order"), item(4_800, "2026-11-02", "sent"), item(18_900, "2026-10-30", "shipped", "order"),
    item(1_500, "2026-09-10", "active", "renewal"),
  ];
  it("adds up the worked example", () => {
    // 210 + 145.50 + 120 + 48 + 189 = 712.50. Minus 315.32 = 397.18. Back: 900 - 315.32 = 584.68.
    const p = makePlan(term, items());
    expect(p.lines.map((l) => l.action)).toEqual(["keep", "keep", "pay", "cancel", "wait", "pay", "stop"]);
    expect([p.spent, p.shortfall, p.back]).toEqual([71_250, 39_718, 58_468]);
  });
  it("advises the program to pay when all of it was bought before the notice", () => {
    const p = makePlan(term, items());
    expect(p.choices.map((c) => [c.id, c.family, c.program, c.advised])).toEqual([
      ["program", 0, 39_718, true], ["after_leaving", 23_700, 16_018, false]]);
  });
  it("advises billing only what was bought after the notice", () => {
    const p = makePlan(term, [...items(), item(2_500, "2026-11-10", "paid")]);
    expect(p.choices.find((c) => c.advised)).toMatchObject({ id: "after_notice", family: 2_500, program: 39_718 });
  });
  it("never bills more than the gap", () => {
    const p = makePlan({ ...term, left_on: "2026-12-31", notice_on: "2026-12-31" }, [item(80_000, "2026-09-02", "paid"), item(5_000, "2027-01-02", "paid")]);
    // 121 of 137 days = 794.89. 850 - 794.89 = 55.11, but only 50.00 was bought after the notice.
    expect(p.shortfall).toBe(5_511);
    expect(p.choices.find((c) => c.id === "after_notice")!.family).toBe(5_000);
  });
  it("declines an unapproved claim from after the leaving day, but keeps a promise", () => {
    const p = makePlan(term, [item(1_000, "2026-10-19", "review"), item(1_000, "2026-10-19", "approved")]);
    expect(p.lines.map((l) => l.action)).toEqual(["decline", "pay"]);
  });
  it("returns everything unspent when there is no gap", () => {
    const p = makePlan(term, [item(10_000, "2026-09-02", "paid")]);
    expect([p.shortfall, p.back, p.choices]).toEqual([0, 80_000, []]);
  });
});

it("asks a person above the limit or when a family might be billed", () => {
  const p = makePlan(term, [item(33_000, "2026-09-02", "paid")]); // 330.00 - 315.32 = 14.68
  expect(whyPerson(p, 5_000)).toBeNull();
  expect(whyPerson(p, 1_000)).toContain("$14.68");
  expect(whyPerson(makePlan(term, [item(33_000, "2026-11-09", "paid")]), 100_000)).toContain("after the notice");
});

it("asks a person about a claim in review, whether it would be paid or declined", () => {
  for (const day of ["2026-09-02", "2026-10-20"]) expect(whyPerson(makePlan(term, [item(1_000, day, "review")]), 100_000)).toContain("still in review");
});
it("a purchase after the notice needs nobody when there is no gap to bill", () => expect(whyPerson(makePlan(term, [item(1_000, "2026-11-10", "paid")]), 0)).toBeNull());
it("does not say that a claim from after the notice was approved before it", () =>
  expect(makePlan(term, [item(1_000, "2026-11-10", "approved")]).lines[0].why).toBe("Already approved. The family was told yes."));

it("prints cents", () => expect([usd(5), usd(123_456), usd(-160)]).toEqual(["$0.05", "$1,234.56", "-$1.60"]));
