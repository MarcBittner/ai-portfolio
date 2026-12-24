import { expect, it } from "vitest";
import { compute, fresh, answer, bringWednesday, hold } from "../src/core/desk";
import { loadFile } from "../src/core/load";

const key = (d: ReturnType<typeof compute>, who: string, kind?: string) => d.roster.questions.find((q) => q.who === who && (!kind || q.kind === kind))!;
const verdicts = (d: ReturnType<typeof compute>) => Object.fromEntries(d.plan.divisions.map((x) => [x.id, x.verdict]));

it("Monday: thirteen open questions, and exactly these", () => {
  const d = compute(fresh());
  expect(d.roster.questions.map((q) => `${q.kind} ${q.who}`).sort()).toEqual([
    "GHOST Dale Prentice", "LEFT Elliot Grange", "LEFT Marcus Tilley", "NOPAY Hana Kovac", "PAY Bianca Orsini", "PAY Cleo Marchetti", "PAY Omar Fadel",
    "PAY Samir Qureshi", "PAY Tessa Lindqvist", "SAME Kai Tran", "START Lucia Ferro", "TWICE Zainab Osei", "TYPE Stefan Kruse",
  ]);
});
it("Monday: Rigging waits, because payroll's 120 minutes load more people elsewhere", () => {
  // Payroll minutes: Animation 70, or 50 with one person held out. Lighting 30, Consumer Products 30, Rigging 60.
  // Animation 50 + Lighting 30 + Consumer Products 30 = 110 fits in 120. Adding Rigging needs 150 even with every hold allowed.
  const d = compute(fresh());
  expect(verdicts(d)).toEqual({ Story: "ready", "Finance and Admin": "ready", Animation: "can", Lighting: "can", Sound: "can", "Consumer Products": "can", Rigging: "next" });
  const rigging = d.plan.divisions.find((x) => x.id === "Rigging")!;
  expect(rigging.reason).toMatch(/30 more payroll minutes/);
});
it("thirty more payroll minutes bring Rigging in", () => {
  const s = fresh();
  s.policy.payrollMinutes = 150;
  expect(Object.values(verdicts(compute(s)))).not.toContain("next");
  // At 149 not all seven fit. Animation 50, Lighting 30 and Rigging 60 make 140, and Rigging's 9 people beat the 8 of Consumer Products.
  s.policy.payrollMinutes = 149;
  expect(verdicts(compute(s))).toMatchObject({ Rigging: "can", "Consumer Products": "next" });
});
it("Wednesday's export opens Tessa's answer again, closes two questions and opens one in Story", () => {
  let s = fresh();
  s = answer(s, key(compute(s), "Tessa Lindqvist").key, "payroll");
  s = bringWednesday(s);
  const d = compute(s);
  expect(key(d, "Tessa Lindqvist").reopened!.changes.join()).toMatch(/82,000.*85,000/);
  expect(key(d, "Hana Kovac")).toBeUndefined();
  expect(key(d, "Samir Qureshi")).toBeUndefined();
  expect(key(d, "Theo Moukas").kind).toBe("LEFT");
  expect(verdicts(d).Story).not.toBe("ready");
  expect(d.arrival).toMatchObject({ added: ["Hana Kovac"], changed: ["Theo Moukas", "Tessa Lindqvist", "Samir Qureshi"], removed: [] });
  s = answer(s, key(d, "Tessa Lindqvist").key, "sheet");
  expect(key(compute(s), "Tessa Lindqvist")).toBeUndefined();
  expect(compute(s).plan.use.payroll).toBe(60);
});
it("a file made on Monday is called out when Wednesday changes someone in it", () => {
  let s = fresh();
  const f = loadFile(compute(s), s.policy);
  expect(f.divisions).toEqual(["Finance and Admin", "Story"]);
  expect(f.rows).toHaveLength(15);
  s = { ...s, lastFile: f.fingerprint };
  expect(compute(s).fileChanges).toEqual([]);
  expect(compute(bringWednesday(s)).fileChanges.join()).toMatch(/Theo Moukas/);
});
it("the load file adds up to what payroll pays, with every difference named", () => {
  // Finance and Admin: Rosalind Keane differs by 240, and payroll owns pay, so nothing moves. Story: all agree.
  const s = fresh();
  const f = loadFile(compute(s), s.policy);
  // By hand: Story 118+92+88+90+86+84 = 558 thousand. Finance and Admin 142+98+94+91+88+83+69+73 = 738 thousand.
  expect([f.yearly, f.payrollNow, f.differences]).toEqual([1_296_000, 1_296_000, []]);
  s.policy.owners = { ...s.policy.owners, pay: "sheet" };
  const g = loadFile(compute(s), s.policy);
  expect([g.yearly - g.payrollNow, g.differences.map((x) => x.name)]).toEqual([-240, ["Rosalind Keane"]]);
});
it("holding people out is limited to one in ten", () => {
  let s = fresh();
  const d = compute(s);
  for (const who of ["Tessa Lindqvist", "Zainab Osei"]) s = hold(s, key(d, who).people[0]);
  expect(() => hold(s, d.roster.people.find((p) => p.name === "Freya Colquhoun")!.key)).toThrow(/2 of 20/);
});
