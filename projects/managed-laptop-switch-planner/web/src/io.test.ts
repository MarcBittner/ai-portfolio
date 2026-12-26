import { describe, expect, it } from "vitest";
import { allAtOnce, feed, judge, makePlan } from "./engine";
import { COLUMNS, contactCsv, orphans, parseLists, planText, toCsv } from "./io";
import { NEWS, SETTINGS as S, repairSync, sample } from "./sample";

const NOW = Date.UTC(2026, 2, 9, 6), base = sample(NOW);
const run = (n?: number) => { const r = n === undefined ? {} : NEWS[n].apply(base, S), i = r.input ?? base, s = r.settings ?? S, list = judge(i, s); return { i, s, list, all: allAtOnce(list, s), plan: makePlan(list, s) }; };

describe("devices whose owner is not in the people list", () => {
  it("counts them, and leaves out shelf stock without an owner", () => {
    expect(orphans(base)).toBe(0);
    const [a, b, ...rest] = base.devices;
    expect(orphans({ ...base, devices: [{ ...a, owner: "A.B@old.example" }, { ...b, owner: "" }, ...rest] })).toBe(1);
  });
});
describe("a stopped device list that runs again", () => {
  it("gives the first plan back", () => {
    const i = repairSync(run(0).i);
    expect(feed(i).stale).toBe(false);
    expect(makePlan(judge(i, S), S)).toEqual(run().plan);
  });
});

describe("the sample company", () => {
  it("cannot switch on Monday, and can by the deadline", () => {
    const { all, plan } = run();
    expect(all.out).toBeGreaterThan(15);
    expect(all.hard).toBeGreaterThan(3);
    expect(all.regions.find((r) => r.region === "India")!.has).toBe(0);
    expect(plan.late).toEqual([]);
    expect(plan.waves[0].day).toBe(0);
  });
  it("shows the numbers the README names", () => {
    const { all, plan } = run(), left = (p: typeof plan) => p.waves.reduce((n, w) => n + w.left.length, 0);
    expect([all.out, plan.done, left(plan)]).toEqual([26, 6, 9]);
    const out = run(1);
    expect([out.plan.done, out.plan.waves[out.plan.waves.length - 1].team]).toEqual([7, "Engineering"]);
    const job = base.people.find((p) => p.name === "Deploy job")!;
    expect(makePlan(judge({ ...base, marks: { [job.id]: "done" } }, out.s), out.s).done).toBe(6);
    expect(allAtOnce(judge(run(0).i, S, NOW), S).out).toBeGreaterThan(100);
  });
  it("sees through a dead device sync: the same laptops, and no more people locked out", () => {
    const r = run(0);
    expect(feed(r.i).stale).toBe(true);
    expect(r.all.out).toBe(run().all.out);
    expect(allAtOnce(judge(r.i, r.s, r.i.now), r.s).out).toBeGreaterThan(80);
  });
  it("repairs more before the switch when the Europe desk is out", () => {
    const eu = (p: ReturnType<typeof run>["plan"]) => p.waves.flatMap((w) => w.left).filter((x) => x.person.region === "Europe").length;
    expect(eu(run(1).plan)).toBe(0);
    expect(run(1).plan.waves.reduce((n, w) => n + w.first.filter((x) => x.person.region === "Europe").length, 0)).toBeGreaterThanOrEqual(run().plan.waves.reduce((n, w) => n + w.first.filter((x) => x.person.region === "Europe").length, 0));
  });
  it("says which teams miss an early deadline", () => expect(run(2).plan.late.length).toBeGreaterThan(0));
  it("says when a laptop has to leave, and lists each account outside the rule", () => {
    const { plan, list } = run(), text = planText(plan, list, null);
    const theo = plan.waves.find((w) => w.team === "Engineering")!.first[0];
    expect([theo.person.name, theo.fix!.lead]).toEqual(["Theo Bn.", 3]);
    expect(text).toContain("Theo Bn. (Europe): signs in from a private or unknown machine only. Send a company laptop, start by Thu, week 1.");
    expect(contactCsv(plan)).toContain('"start by Thu, week 1"');
    expect(text.split("## Accounts outside the rule")[1]).toMatch(/Cora Bc\..*end date[^]*Emergency account 1.*alarm/);
  });
  it("writes a plan without holes", () => {
    const { plan, list } = run();
    expect(planText(plan, list, null)).not.toMatch(/undefined|NaN|Infinity/);
    expect(contactCsv(plan).trim().split("\n").length - 1).toBe(plan.waves.reduce((n, w) => n + w.first.length + w.left.length, 0));
  });
});

describe("pasted lists", () => {
  it("give the same plan after a round trip", () => {
    const i = parseLists(toCsv(base));
    expect(i.people).toEqual(base.people); expect(i.devices).toEqual(base.devices); expect(i.signIns).toEqual(base.signIns);
    const plan = (x: typeof base) => makePlan(judge(x, S), S).waves.map((w) => [w.team, w.day, w.first.map((y) => y.person.id), w.left.map((y) => y.person.id)]);
    expect(plan(i)).toEqual(plan(base));
  });
  const t = { people: `${COLUMNS.people}\na,Ann,Ops,EU,employee,yes`, devices: `${COLUMNS.devices}\nS1,A,yes,yes,macOS 15,yes,2026-03-01 10:00`, signIns: `${COLUMNS.signIns}\nA,Mail,S1,2026-03-02T09:00:00+01:00` };
  it("match people without regard to case, and end with the newest line", () => {
    const i = parseLists(t);
    expect(judge(i, S)[0].state).toBe("ok");
    expect(i.now).toBe(Date.UTC(2026, 2, 2, 8));
  });
  it.each([
    [{ people: "" }, /People: the box is empty/], [{ devices: "serial,owner" }, /Devices: .*Missing: managed, os/],
    [{ people: `${t.people}\na,Ann,Ops,EU,employee,no` }, /People, line 3: "a" is there twice/],
    [{ people: `${COLUMNS.people}\na,Ann,Ops,EU,robot,no` }, /kind "robot"/],
    [{ devices: `${COLUMNS.devices}\nS1,a,yes,maybe,macOS 15,yes,` }, /line 2: managed "maybe"/],
    [{ signIns: `${COLUMNS.signIns}\nghost,Mail,S1,2026-03-02` }, /Sign-ins: none of the accounts is in the people list/],
    [{ devices: `${COLUMNS.devices}\nS1,a,yes,yes,macOS 15,yes,2126-03-02` }, /Devices, line 2: last_seen "2126-03-02" lies in the future/],
    [{ signIns: `${COLUMNS.signIns}\na,Mail,S1,2026-02-30` }, /is no date/],
    [{ people: `${COLUMNS.people}\n${Array.from({ length: 9 }, (_, n) => `p${n},,T${n},EU,,`).join("\n")}` }, /9 teams are too many/],
  ])("name the list and the line they cannot read", (more, message) => expect(() => parseLists({ ...t, ...more })).toThrow(message));
  it("leave out sign-ins of accounts nobody has listed, and name those accounts", () => {
    const i = parseLists({ ...t, signIns: `${t.signIns}\nghost,Mail,S1,2026-03-02\nGhost,Chat,S1,2026-03-02` });
    expect(i.signIns).toHaveLength(1);
    expect(i.strangers).toEqual(["ghost"]);
  });
  it("do not hand a formula to a spreadsheet", () => {
    const i = parseLists({ ...t, people: `${COLUMNS.people}\na,=1+1,Ops,EU,employee,yes`, devices: `${COLUMNS.devices}\nS1,a,yes,no,macOS 15,yes,` });
    expect(contactCsv(makePlan(judge(i, S), S))).toContain("'=1+1");
  });
  it("stay quick at the size limit", () => {
    const people = Array.from({ length: 2000 }, (_, n) => `p${n},P,T${n % 7},EU,employee,no`), signs = Array.from({ length: 60_000 }, (_, n) => `p${n % 2000},Mail,S${n % 2000},2026-03-0${1 + (n % 8)} 10:00`);
    const devices = people.map((_, n) => `S${n},p${n},yes,${n % 3 ? "yes" : "no"},macOS 15,yes,2026-03-08 10:00`), start = performance.now();
    const i = parseLists({ people: [COLUMNS.people, ...people].join("\n"), devices: [COLUMNS.devices, ...devices].join("\n"), signIns: [COLUMNS.signIns, ...signs].join("\n") });
    makePlan(judge(i, S), S);
    expect(performance.now() - start).toBeLessThan(2500);
  });
});
