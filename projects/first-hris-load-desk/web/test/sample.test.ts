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
it("after Wednesday the advice is to hold Tessa out, and following it keeps the plan", () => {
  let s = fresh();
  const tessa = key(compute(s), "Tessa Lindqvist");
  s = bringWednesday(answer(s, tessa.key, "payroll"));
  const d = compute(s);
  expect(d.plan.divisions.flatMap((x) => x.hold)).toContain(tessa.people[0]);
  const again = compute(answer(s, tessa.key, "payroll"));
  expect([again.plan.loads, again.plan.divisions.filter((x) => x.verdict === "next").length]).toEqual([50, 2]);
  s = hold(s, tessa.people[0]);
  expect([d.plan.loads, compute(s).plan.loads]).toEqual([57, 57]);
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
it("nobody is paid by hand while it is open whether they work here", () => {
  // Animation may hold out 2 of 20. With no ops partner time the question about Marcus Tilley cannot be answered, so Animation waits.
  const s = fresh();
  s.policy.partnerMinutes = { Animation: 0 };
  const d = compute(s);
  expect(verdicts(d).Animation).toBe("next");
  expect(d.plan.divisions.find((x) => x.id === "Animation")!.reason).toMatch(/ops partner has 0 minutes left and its questions need 10/);
  expect(() => hold(s, key(d, "Marcus Tilley").people[0])).toThrow(/still work here/);
});
it("the headcounts and the advice that the guided path names", () => {
  // Sheet: 68 lines less 1 copy, 2 agreed leavers and Elliot Grange. Roster: five people hang on a question, so 68 - 5 = 63.
  let s = fresh();
  const d = compute(s);
  expect(d.roster.systems.map((x) => x.says)).toEqual([64, 56, 11, 68]);
  expect([d.roster.low, d.roster.high]).toEqual([63, 68]);
  // Story 7, Animation 19 of 20, Lighting 10, Sound 6, Consumer Products 8, Finance and Admin 8.
  expect([d.plan.loads, d.plan.loadsNow, d.plan.total]).toEqual([58, 15, 68]);
  const more = compute({ ...s, policy: { ...s.policy, payrollMinutes: 150 } });
  expect([more.plan.loads, more.plan.divisions.flatMap((x) => x.hold).length]).toEqual([65, 3]);
  s = bringWednesday(s);
  // Finance and Admin 738 thousand, Sound 108 + 83 + 81 + 78 = 350 thousand.
  expect(loadFile(compute(s), s.policy)).toMatchObject({ divisions: ["Finance and Admin", "Sound"], yearly: 1_088_000, rows: { length: 14 } });
});
